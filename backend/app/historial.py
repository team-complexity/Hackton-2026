"""Historial de cobros, corte diario y exportación CSV (spec 006, #38)."""

import csv
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from io import StringIO
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from app.almacen import (
    Almacen,
    AlmacenEnMemoria,
    Cuenta,
    ErrorDeAlmacen,
    ErrorDeDatos,
    registrar_falla,
)
from app.almacen_postgres import AlmacenPostgres
from app.eventos import LimitePorIp
from app.reloj import Reloj

EstadoHistorial = Literal["pagado", "pendiente", "vencido", "cancelado"]
ZONA_HORARIA = ZoneInfo("America/Mexico_City")
AHORRO_TARJETA = Decimal("0.035")
CENTAVOS = Decimal("0.01")
MENSAJE_ALMACEN = "No se pudo consultar el historial. Intenta de nuevo."
MENSAJE_LIMITE = "Hiciste muchas consultas seguidas. Espera un minuto e inténtalo de nuevo."


class AlmacenHistorialEnMemoria:
    """Proyecta los cobros y pagos del almacén de memoria existente."""

    def __init__(self, almacen: AlmacenEnMemoria, reloj: Reloj) -> None:
        self._almacen = almacen
        self._reloj = reloj

    async def listar(
        self,
        negocio_id: str,
        desde: int,
        hasta: int,
        estado: EstadoHistorial | None,
        limite: int,
    ) -> list[dict[str, object]]:
        ahora = self._reloj.ahora()
        filas = []
        for plano in self._almacen.datos.cobros.values():
            creado_en = int(plano["creado_en"])
            if plano["negocio_id"] != negocio_id or not desde <= creado_en < hasta:
                continue
            estado_cobro = _estado_en_memoria(plano, ahora)
            if estado is not None and estado_cobro != estado:
                continue
            pagos = plano["pagos"]
            total_recibido = sum((Decimal(pago["monto_recibido"]) for pago in pagos), Decimal("0"))
            monto = plano["monto"] if plano["monto"] is not None else total_recibido
            filas.append(
                {
                    "cobro_id": plano["id"],
                    "fecha": datetime.fromtimestamp(creado_en, UTC).isoformat(),
                    "monto": _formatear_monto(Decimal(monto)),
                    "estado": estado_cobro,
                    "concepto": plano["concepto"],
                    "canal": plano["canal"],
                    "uso_cupon": bool(plano.get("cupon_id")),
                    "_orden": creado_en,
                }
            )
        filas.sort(key=lambda fila: (int(fila["_orden"]), str(fila["cobro_id"])), reverse=True)
        return [
            {clave: valor for clave, valor in fila.items() if clave != "_orden"}
            for fila in filas[:limite]
        ]

    async def corte(self, negocio_id: str, desde: int, hasta: int) -> dict[str, int | Decimal]:
        ahora = self._reloj.ahora()
        pagos_del_dia = []
        conteos = {"pendientes": 0, "vencidos": 0, "cancelados": 0}
        for plano in self._almacen.datos.cobros.values():
            if plano["negocio_id"] != negocio_id:
                continue
            creado_en = int(plano["creado_en"])
            if desde <= creado_en < hasta:
                estado = _estado_en_memoria(plano, ahora)
                if estado == "pendiente":
                    conteos["pendientes"] += 1
                elif estado == "vencido":
                    conteos["vencidos"] += 1
                elif estado == "cancelado":
                    conteos["cancelados"] += 1
            for pago in plano["pagos"]:
                pagado_en = int(pago["pagado_en"])
                if desde <= pagado_en < hasta:
                    pagos_del_dia.append(Decimal(pago["monto_recibido"]))
        return {
            "total_cobrado": sum(pagos_del_dia, Decimal("0")),
            "numero_de_pagos": len(pagos_del_dia),
            **conteos,
        }


class AlmacenHistorialPostgres:
    """Lee la vista de historial y los pagos reales con el pool existente."""

    def __init__(self, almacen: AlmacenPostgres) -> None:
        self._almacen = almacen

    async def listar(
        self,
        negocio_id: str,
        desde: int,
        hasta: int,
        estado: EstadoHistorial | None,
        limite: int,
    ) -> list[dict[str, object]]:
        async def trabajo() -> list[dict[str, object]]:
            async with self._almacen._conexion(5) as conexion:
                cursor = await conexion.execute(
                    """
                    select cobro_id, fecha, monto, estado, concepto, canal, uso_cupon
                    from historial_transacciones
                    where negocio_id = %s and fecha >= %s and fecha < %s
                      and (%s::text is null or estado = %s)
                    order by fecha desc, cobro_id desc
                    limit %s
                    """,
                    (
                        negocio_id,
                        _instante(desde),
                        _instante(hasta),
                        estado,
                        estado,
                        limite,
                    ),
                )
                return [_fila_publica(fila) for fila in await cursor.fetchall()]

        return await self._almacen._correr("consultar historial", 5, trabajo)

    async def corte(self, negocio_id: str, desde: int, hasta: int) -> dict[str, int | Decimal]:
        async def trabajo() -> dict[str, int | Decimal]:
            async with self._almacen._conexion(5) as conexion:
                cursor = await conexion.execute(
                    """
                    select
                      coalesce((
                        select sum(p.monto_recibido)
                        from pagos p
                        join cobros c on c.id = p.cobro_id
                        where c.negocio_id = %s and p.pagado_en >= %s and p.pagado_en < %s
                      ), 0) as total_cobrado,
                      (
                        select count(*)
                        from pagos p
                        join cobros c on c.id = p.cobro_id
                        where c.negocio_id = %s and p.pagado_en >= %s and p.pagado_en < %s
                      ) as numero_de_pagos,
                      count(*) filter (where estado = 'pendiente') as pendientes,
                      count(*) filter (where estado = 'vencido') as vencidos,
                      count(*) filter (where estado = 'cancelado') as cancelados
                    from historial_transacciones
                    where negocio_id = %s and fecha >= %s and fecha < %s
                    """,
                    (
                        negocio_id,
                        _instante(desde),
                        _instante(hasta),
                        negocio_id,
                        _instante(desde),
                        _instante(hasta),
                        negocio_id,
                        _instante(desde),
                        _instante(hasta),
                    ),
                )
                fila = await cursor.fetchone()
                return {
                    "total_cobrado": _decimal(fila["total_cobrado"]),
                    "numero_de_pagos": int(fila["numero_de_pagos"]),
                    "pendientes": int(fila["pendientes"]),
                    "vencidos": int(fila["vencidos"]),
                    "cancelados": int(fila["cancelados"]),
                }

        return await self._almacen._correr("consultar corte", 5, trabajo)


class _NoAlmacenarHistorial:
    """Evita cachear respuestas de historial, incluidos errores y validaciones."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope.get("path", "").startswith("/api/historial"):
            await self._app(scope, receive, send)
            return

        async def enviar(mensaje: dict) -> None:
            if mensaje["type"] == "http.response.start":
                cabeceras = [
                    (nombre, valor)
                    for nombre, valor in mensaje.get("headers", [])
                    if nombre.lower() != b"cache-control"
                ]
                cabeceras.append((b"cache-control", b"no-store"))
                mensaje = {**mensaje, "headers": cabeceras}
            await send(mensaje)

        await self._app(scope, receive, enviar)


def incluir_historial(
    app: FastAPI,
    almacen: Almacen,
    reloj: Reloj,
    autenticar: Callable[[Request], Awaitable[Cuenta]],
) -> None:
    """Registra las consultas de historial, corte y descarga CSV."""
    if isinstance(almacen, AlmacenPostgres):
        lector = AlmacenHistorialPostgres(almacen)
    elif isinstance(almacen, AlmacenEnMemoria) or hasattr(almacen, "datos"):
        lector = AlmacenHistorialEnMemoria(almacen, reloj)
    else:
        raise TypeError("El almacén no permite consultar historial")

    limite_ip = LimitePorIp(60, reloj)
    router = APIRouter()

    async def preparar_consulta(
        request: Request, fecha: date | None
    ) -> tuple[Cuenta, date, int, int]:
        cuenta = await autenticar(request)
        ip = request.client.host if request.client else "desconocida"
        if not limite_ip.permitir(ip):
            raise HTTPException(429, MENSAJE_LIMITE)
        fecha_consulta = fecha or datetime.fromtimestamp(reloj.ahora(), ZONA_HORARIA).date()
        desde, hasta = _limites_del_dia(fecha_consulta)
        return cuenta, fecha_consulta, desde, hasta

    @router.get("/api/historial")
    async def consultar_historial(
        request: Request,
        fecha: date | None = None,
        estado: EstadoHistorial | None = None,
        limite: int = Query(default=50, ge=1, le=100),
    ) -> dict[str, object]:
        cuenta, fecha_consulta, desde, hasta = await preparar_consulta(request, fecha)
        try:
            filas = await lector.listar(cuenta.id, desde, hasta, estado, limite)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error)
            raise HTTPException(503, MENSAJE_ALMACEN) from None
        return {"fecha": fecha_consulta.isoformat(), "cobros": filas}

    @router.get("/api/historial/corte")
    async def consultar_corte(request: Request, fecha: date | None = None) -> dict[str, object]:
        cuenta, fecha_consulta, desde, hasta = await preparar_consulta(request, fecha)
        try:
            resumen = await lector.corte(cuenta.id, desde, hasta)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error)
            raise HTTPException(503, MENSAJE_ALMACEN) from None
        total = Decimal(resumen["total_cobrado"])
        return {
            "fecha": fecha_consulta.isoformat(),
            "zona_horaria": "America/Mexico_City",
            "total_cobrado": _formatear_monto(total),
            "numero_de_pagos": resumen["numero_de_pagos"],
            "pendientes": resumen["pendientes"],
            "vencidos": resumen["vencidos"],
            "cancelados": resumen["cancelados"],
            "ahorro_estimado": _formatear_monto(
                (total * AHORRO_TARJETA).quantize(CENTAVOS, rounding=ROUND_HALF_UP)
            ),
        }

    @router.get("/api/historial/exportar.csv")
    async def exportar_historial(
        request: Request,
        fecha: date | None = None,
        estado: EstadoHistorial | None = None,
    ) -> Response:
        cuenta, fecha_consulta, desde, hasta = await preparar_consulta(request, fecha)
        try:
            filas = await lector.listar(cuenta.id, desde, hasta, estado, 100)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error)
            raise HTTPException(503, MENSAJE_ALMACEN) from None
        salida = StringIO(newline="")
        escritor = csv.writer(salida)
        columnas = ("cobro_id", "fecha", "monto", "estado", "concepto", "canal", "uso_cupon")
        escritor.writerow(columnas)
        for fila in filas:
            escritor.writerow(_proteger_celda(fila[columna]) for columna in columnas)
        return Response(
            salida.getvalue(),
            media_type="text/csv",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="corte-{fecha_consulta.isoformat()}.csv"'
                )
            },
        )

    app.add_middleware(_NoAlmacenarHistorial)
    app.include_router(router)


def _estado_en_memoria(plano: dict, ahora: float) -> EstadoHistorial:
    if plano["pagos"]:
        return "pagado"
    if plano["cancelado_en"] is not None:
        return "cancelado"
    expira_en = plano["expira_en"]
    if expira_en is not None and ahora >= expira_en:
        return "vencido"
    return "pendiente"


def _limites_del_dia(fecha: date) -> tuple[int, int]:
    inicio = datetime.combine(fecha, time.min, tzinfo=ZONA_HORARIA)
    fin = datetime.combine(fecha + timedelta(days=1), time.min, tzinfo=ZONA_HORARIA)
    return int(inicio.timestamp()), int(fin.timestamp())


def _instante(momento: int) -> datetime:
    return datetime.fromtimestamp(momento, UTC)


def _fila_publica(fila: dict[str, object]) -> dict[str, object]:
    return {
        "cobro_id": str(fila["cobro_id"]),
        "fecha": _fecha_iso(fila["fecha"]),
        "monto": _formatear_monto(_decimal(fila["monto"])),
        "estado": str(fila["estado"]),
        "concepto": str(fila["concepto"]),
        "canal": str(fila["canal"]),
        "uso_cupon": bool(fila["uso_cupon"]),
    }


def _fecha_iso(valor: object) -> str:
    if isinstance(valor, datetime):
        fecha = valor if valor.tzinfo is not None else valor.replace(tzinfo=UTC)
        return fecha.isoformat()
    if isinstance(valor, int):
        return datetime.fromtimestamp(valor, UTC).isoformat()
    raise ErrorDeDatos("consultar historial", "DataError")


def _decimal(valor: object) -> Decimal:
    try:
        return valor if isinstance(valor, Decimal) else Decimal(str(valor))
    except (InvalidOperation, TypeError, ValueError):
        raise ErrorDeDatos("consultar historial", "DataError") from None


def _formatear_monto(monto: Decimal) -> str:
    return f"{monto.quantize(CENTAVOS, rounding=ROUND_HALF_UP):.2f}"


def _proteger_celda(valor: object) -> str:
    texto = str(valor)
    if texto.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + texto
    return texto
