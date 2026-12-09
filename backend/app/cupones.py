"""Promoción del negocio, emisión única de cupón al pagar QR y página pública (#128 / N-13)."""

from __future__ import annotations

import asyncio
import html
import logging
import re
import secrets
import uuid
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from weakref import WeakValueDictionary

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, field_validator

from app.almacen import Almacen, Cuenta, ErrorDeAlmacen
from app.cobros import Cobro, Pago, RepositorioCobros
from app.config import Configuracion
from app.eventos import LimitePorIp
from app.reloj import Reloj

registro = logging.getLogger("pago_facil")

_ALFABETO_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_TOKEN_VALIDO = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
_SEGUNDOS_POR_DIA = 86_400

MENSAJE_CUPON_NO_ENCONTRADO = "Este cupón no está disponible."
MENSAJE_LIMITE_PUBLICO = "Demasiadas consultas. Espera un minuto."
MENSAJE_ERROR_ALMACEN = "No pudimos consultar los cupones. Intenta de nuevo."


def _iso(segundos: float) -> str:
    return datetime.fromtimestamp(segundos, tz=UTC).isoformat().replace("+00:00", "Z")


def _instante(segundos: float) -> datetime:
    return datetime.fromtimestamp(segundos, tz=UTC)


def _dinero(valor: Decimal) -> str:
    return f"{valor.quantize(Decimal('0.01'))}"


def _beneficio_texto(tipo: str, valor: Decimal) -> str:
    if tipo == "porcentaje":
        limpio = f"{valor.normalize():f}"
        if "." in limpio:
            limpio = limpio.rstrip("0").rstrip(".")
        return f"{limpio} % de descuento"
    return f"${_dinero(valor)} MXN de descuento"


def _generar_codigo() -> str:
    sufijo = "".join(secrets.choice(_ALFABETO_CODIGO) for _ in range(8))
    return f"PF-{sufijo}"


@dataclass
class PromocionCupon:
    """Configuración de la promoción de cupones de un negocio."""

    negocio_id: str
    activa: bool
    tipo: str
    valor: Decimal
    vigencia_dias: int
    monto_minimo: Decimal
    mensaje: str | None
    actualizada_en: float

    def publica(self) -> dict[str, Any]:
        return {
            "activa": self.activa,
            "tipo": self.tipo,
            "valor": _dinero(self.valor),
            "vigencia_dias": self.vigencia_dias,
            "monto_minimo": _dinero(self.monto_minimo),
            "mensaje": self.mensaje,
            "actualizada_en": _iso(self.actualizada_en),
        }


@dataclass
class CuponEmitido:
    """Cupón anónimo de un solo uso emitido al confirmarse el pago de un cobro QR."""

    id: str
    negocio_id: str
    negocio_nombre: str
    cobro_origen_id: str
    codigo: str
    token_publico: str
    tipo: str
    valor: Decimal
    vigente_desde: float
    vigente_hasta: float
    usos_maximos: int
    usos: int
    activo: bool
    mensaje: str | None
    creado_en: float

    def estado(self, ahora: float) -> str:
        if not self.activo or self.usos >= self.usos_maximos:
            return "usado"
        if ahora >= self.vigente_hasta:
            return "vencido"
        return "vigente"

    def para_negocio(self, ahora: float) -> dict[str, Any]:
        return {
            "id": self.id,
            "cobro_origen_id": self.cobro_origen_id,
            "codigo": self.codigo,
            "tipo": self.tipo,
            "valor": _dinero(self.valor),
            "beneficio": _beneficio_texto(self.tipo, self.valor),
            "usos_maximos": self.usos_maximos,
            "usos": self.usos,
            "estado": self.estado(ahora),
            "vigente_desde": _iso(self.vigente_desde),
            "vigente_hasta": _iso(self.vigente_hasta),
            "mensaje": self.mensaje,
            "url_publica": f"/cupon/{self.token_publico}",
            "creado_en": _iso(self.creado_en),
        }

    def para_publico(self, ahora: float) -> dict[str, Any]:
        return {
            "negocio_nombre": self.negocio_nombre,
            "codigo": self.codigo,
            "tipo": self.tipo,
            "valor": _dinero(self.valor),
            "beneficio": _beneficio_texto(self.tipo, self.valor),
            "estado": self.estado(ahora),
            "vigente_hasta": _iso(self.vigente_hasta),
            "mensaje": self.mensaje,
        }


class PromocionEntrada(BaseModel):
    """Datos para configurar la promoción de cupones del negocio."""

    model_config = ConfigDict(extra="forbid")

    activa: bool
    tipo: str
    valor: Decimal
    vigencia_dias: int = 7
    monto_minimo: Decimal = Decimal("0")
    mensaje: str | None = None

    @field_validator("tipo")
    @classmethod
    def _tipo(cls, valor: str) -> str:
        if valor not in ("porcentaje", "monto"):
            raise ValueError("El tipo debe ser 'porcentaje' o 'monto'")
        return valor

    @field_validator("valor", mode="before")
    @classmethod
    def _valor(cls, bruto: Any) -> Decimal:
        try:
            numero = Decimal(str(bruto))
        except (InvalidOperation, ValueError):
            raise ValueError("El valor del descuento no es válido") from None
        if not numero.is_finite() or numero <= 0:
            raise ValueError("El valor del descuento debe ser mayor a cero")
        return numero.quantize(Decimal("0.01"))

    @field_validator("vigencia_dias")
    @classmethod
    def _vigencia(cls, dias: int) -> int:
        if not (1 <= dias <= 365):
            raise ValueError("La vigencia debe estar entre 1 y 365 días")
        return dias

    @field_validator("monto_minimo", mode="before")
    @classmethod
    def _monto_minimo(cls, bruto: Any) -> Decimal:
        if bruto is None:
            return Decimal("0.00")
        try:
            numero = Decimal(str(bruto))
        except (InvalidOperation, ValueError):
            raise ValueError("El monto mínimo no es válido") from None
        if not numero.is_finite() or numero < 0:
            raise ValueError("El monto mínimo no puede ser negativo")
        return numero.quantize(Decimal("0.01"))

    @field_validator("mensaje")
    @classmethod
    def _mensaje(cls, texto: str | None) -> str | None:
        if texto is None:
            return None
        limpio = texto.strip()
        if not limpio:
            return None
        if len(limpio) > 120:
            raise ValueError("El mensaje no puede pasar de 120 caracteres")
        return limpio


class AlmacenCupones(ABC):
    """Persistencia de promociones y cupones emitidos."""

    @abstractmethod
    async def obtener_promocion(self, negocio_id: str) -> PromocionCupon | None: ...

    @abstractmethod
    async def guardar_promocion(self, promocion: PromocionCupon) -> None: ...

    @abstractmethod
    async def emitir_si_no_existe(self, cupon: CuponEmitido) -> CuponEmitido: ...

    @abstractmethod
    async def por_cobro(self, negocio_id: str, cobro_id: str) -> CuponEmitido | None: ...

    @abstractmethod
    async def por_token_publico(self, token: str) -> CuponEmitido | None: ...

    @abstractmethod
    async def listar_de_negocio(self, negocio_id: str, limite: int = 50) -> list[CuponEmitido]: ...

    @abstractmethod
    async def nombre_de_negocio(self, negocio_id: str) -> str: ...


class AlmacenCuponesEnMemoria(AlmacenCupones):
    """Almacén en memoria para desarrollo y pruebas rápidas."""

    def __init__(self, almacen_cuentas: Almacen) -> None:
        self._almacen_cuentas = almacen_cuentas
        self._promociones: dict[str, PromocionCupon] = {}
        self._por_cobro: dict[str, CuponEmitido] = {}
        self._por_token: dict[str, CuponEmitido] = {}
        self._por_negocio: dict[str, list[CuponEmitido]] = {}

    async def obtener_promocion(self, negocio_id: str) -> PromocionCupon | None:
        return self._promociones.get(negocio_id)

    async def guardar_promocion(self, promocion: PromocionCupon) -> None:
        self._promociones[promocion.negocio_id] = promocion

    async def emitir_si_no_existe(self, cupon: CuponEmitido) -> CuponEmitido:
        existente = self._por_cobro.get(cupon.cobro_origen_id)
        if existente is not None:
            return existente
        self._por_cobro[cupon.cobro_origen_id] = cupon
        self._por_token[cupon.token_publico] = cupon
        self._por_negocio.setdefault(cupon.negocio_id, []).insert(0, cupon)
        return cupon

    async def por_cobro(self, negocio_id: str, cobro_id: str) -> CuponEmitido | None:
        cupon = self._por_cobro.get(cobro_id)
        if cupon is None or cupon.negocio_id != negocio_id:
            return None
        return cupon

    async def por_token_publico(self, token: str) -> CuponEmitido | None:
        return self._por_token.get(token)

    async def listar_de_negocio(self, negocio_id: str, limite: int = 50) -> list[CuponEmitido]:
        return list(self._por_negocio.get(negocio_id, [])[:limite])

    async def nombre_de_negocio(self, negocio_id: str) -> str:
        cuenta = await self._almacen_cuentas.cuenta_por_id(negocio_id)
        if cuenta is not None:
            return cuenta.nombre
        return "Negocio PAGO FÁCIL"


class AlmacenCuponesPostgres(AlmacenCupones):
    """Almacén en PostgreSQL/Supabase compartiendo el pool de AlmacenPostgres."""

    def __init__(self, almacen_postgres: Any) -> None:
        self._almacen = almacen_postgres

    async def obtener_promocion(self, negocio_id: str) -> PromocionCupon | None:
        async def trabajo() -> PromocionCupon | None:
            async with self._almacen._conexion(5) as conn:
                cur = await conn.execute(
                    """
                    select negocio_id::text, activa, tipo, valor, vigencia_dias,
                           monto_minimo, mensaje, extract(epoch from actualizada_en)
                    from promociones_cupon
                    where negocio_id = %s
                    """,
                    (negocio_id,),
                )
                fila = await cur.fetchone()
                if fila is None:
                    return None
                return PromocionCupon(
                    negocio_id=fila[0],
                    activa=fila[1],
                    tipo=fila[2],
                    valor=Decimal(str(fila[3])),
                    vigencia_dias=fila[4],
                    monto_minimo=Decimal(str(fila[5])),
                    mensaje=fila[6],
                    actualizada_en=float(fila[7]),
                )

        return await self._almacen._correr("obtener promocion", 5, trabajo)

    async def guardar_promocion(self, promocion: PromocionCupon) -> None:
        async def trabajo() -> None:
            async with self._almacen._conexion(5) as conn:
                await conn.execute(
                    """
                    insert into promociones_cupon (
                        negocio_id, activa, tipo, valor, vigencia_dias,
                        monto_minimo, mensaje, actualizada_en
                    )
                    values (%s, %s, %s, %s, %s, %s, %s, %s)
                    on conflict (negocio_id) do update set
                        activa = excluded.activa,
                        tipo = excluded.tipo,
                        valor = excluded.valor,
                        vigencia_dias = excluded.vigencia_dias,
                        monto_minimo = excluded.monto_minimo,
                        mensaje = excluded.mensaje,
                        actualizada_en = excluded.actualizada_en
                    """,
                    (
                        promocion.negocio_id,
                        promocion.activa,
                        promocion.tipo,
                        promocion.valor,
                        promocion.vigencia_dias,
                        promocion.monto_minimo,
                        promocion.mensaje,
                        _instante(promocion.actualizada_en),
                    ),
                )

        await self._almacen._correr("guardar promocion", 5, trabajo)

    async def emitir_si_no_existe(self, cupon: CuponEmitido) -> CuponEmitido:
        async def trabajo() -> CuponEmitido:
            async with self._almacen._conexion(5) as conn:
                await conn.execute(
                    """
                    insert into cupones (
                        id, negocio_id, codigo, tipo, valor,
                        vigente_desde, vigente_hasta, usos_maximos, usos,
                        activo, creado_en, cobro_origen_id, token_publico
                    )
                    values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    on conflict (cobro_origen_id) where cobro_origen_id is not null do nothing
                    """,
                    (
                        cupon.id,
                        cupon.negocio_id,
                        cupon.codigo,
                        cupon.tipo,
                        cupon.valor,
                        _instante(cupon.vigente_desde),
                        _instante(cupon.vigente_hasta),
                        cupon.usos_maximos,
                        cupon.usos,
                        cupon.activo,
                        _instante(cupon.creado_en),
                        cupon.cobro_origen_id,
                        cupon.token_publico,
                    ),
                )
            existente = await self.por_cobro(cupon.negocio_id, cupon.cobro_origen_id)
            return existente or cupon

        return await self._almacen._correr("emitir cupon", 5, trabajo)

    def _cupon_de_fila(self, fila: tuple[Any, ...]) -> CuponEmitido:
        return CuponEmitido(
            id=fila[0],
            negocio_id=fila[1],
            negocio_nombre=fila[2],
            cobro_origen_id=fila[3],
            codigo=fila[4],
            token_publico=fila[5],
            tipo=fila[6],
            valor=Decimal(str(fila[7])),
            vigente_desde=float(fila[8]),
            vigente_hasta=float(fila[9]),
            usos_maximos=fila[10],
            usos=fila[11],
            activo=fila[12],
            mensaje=fila[13],
            creado_en=float(fila[14]),
        )

    async def por_cobro(self, negocio_id: str, cobro_id: str) -> CuponEmitido | None:
        async def trabajo() -> CuponEmitido | None:
            async with self._almacen._conexion(5) as conn:
                cur = await conn.execute(
                    """
                    select c.id::text, c.negocio_id::text, n.nombre, c.cobro_origen_id,
                           c.codigo, c.token_publico, c.tipo, c.valor,
                           extract(epoch from c.vigente_desde),
                           extract(epoch from c.vigente_hasta),
                           coalesce(c.usos_maximos, 1), c.usos, c.activo,
                           p.mensaje, extract(epoch from c.creado_en)
                    from cupones c
                    join negocios n on n.id = c.negocio_id
                    left join promociones_cupon p on p.negocio_id = c.negocio_id
                    where c.negocio_id = %s and c.cobro_origen_id = %s
                    """,
                    (negocio_id, cobro_id),
                )
                fila = await cur.fetchone()
                return None if fila is None else self._cupon_de_fila(fila)

        return await self._almacen._correr("buscar cupon por cobro", 5, trabajo)

    async def por_token_publico(self, token: str) -> CuponEmitido | None:
        async def trabajo() -> CuponEmitido | None:
            async with self._almacen._conexion(5) as conn:
                cur = await conn.execute(
                    """
                    select c.id::text, c.negocio_id::text, n.nombre, c.cobro_origen_id,
                           c.codigo, c.token_publico, c.tipo, c.valor,
                           extract(epoch from c.vigente_desde),
                           extract(epoch from c.vigente_hasta),
                           coalesce(c.usos_maximos, 1), c.usos, c.activo,
                           p.mensaje, extract(epoch from c.creado_en)
                    from cupones c
                    join negocios n on n.id = c.negocio_id
                    left join promociones_cupon p on p.negocio_id = c.negocio_id
                    where c.token_publico = %s
                    """,
                    (token,),
                )
                fila = await cur.fetchone()
                return None if fila is None else self._cupon_de_fila(fila)

        return await self._almacen._correr("buscar cupon publico", 5, trabajo)

    async def listar_de_negocio(self, negocio_id: str, limite: int = 50) -> list[CuponEmitido]:
        async def trabajo() -> list[CuponEmitido]:
            async with self._almacen._conexion(5) as conn:
                cur = await conn.execute(
                    """
                    select c.id::text, c.negocio_id::text, n.nombre, c.cobro_origen_id,
                           c.codigo, c.token_publico, c.tipo, c.valor,
                           extract(epoch from c.vigente_desde),
                           extract(epoch from c.vigente_hasta),
                           coalesce(c.usos_maximos, 1), c.usos, c.activo,
                           p.mensaje, extract(epoch from c.creado_en)
                    from cupones c
                    join negocios n on n.id = c.negocio_id
                    left join promociones_cupon p on p.negocio_id = c.negocio_id
                    where c.negocio_id = %s and c.cobro_origen_id is not null
                    order by c.creado_en desc
                    limit %s
                    """,
                    (negocio_id, limite),
                )
                filas = await cur.fetchall()
                return [self._cupon_de_fila(f) for f in filas]

        return await self._almacen._correr("listar cupones", 5, trabajo)

    async def nombre_de_negocio(self, negocio_id: str) -> str:
        async def trabajo() -> str:
            async with self._almacen._conexion(5) as conn:
                cur = await conn.execute(
                    "select nombre from negocios where id = %s",
                    (negocio_id,),
                )
                fila = await cur.fetchone()
                return fila[0] if fila is not None else "Negocio PAGO FÁCIL"

        return await self._almacen._correr("nombre de negocio", 5, trabajo)


class ServicioCupones:
    """Gestiona promociones y emite un único cupón anónimo cuando un cobro QR pasa a pagado."""

    def __init__(self, almacen: AlmacenCupones, reloj: Reloj) -> None:
        self._almacen = almacen
        self._reloj = reloj
        self._candados: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

    def _candado(self, cobro_id: str) -> asyncio.Lock:
        candado = self._candados.get(cobro_id)
        if candado is None:
            candado = asyncio.Lock()
            self._candados[cobro_id] = candado
        return candado

    async def obtener_promocion(self, negocio_id: str) -> PromocionCupon:
        existente = await self._almacen.obtener_promocion(negocio_id)
        if existente is not None:
            return existente
        return PromocionCupon(
            negocio_id=negocio_id,
            activa=False,
            tipo="porcentaje",
            valor=Decimal("10.00"),
            vigencia_dias=7,
            monto_minimo=Decimal("0.00"),
            mensaje=None,
            actualizada_en=self._reloj.ahora(),
        )

    async def guardar_promocion(self, negocio_id: str, entrada: PromocionEntrada) -> PromocionCupon:
        if entrada.tipo == "porcentaje" and entrada.valor > Decimal("100"):
            raise HTTPException(422, "El porcentaje de descuento no puede pasar de 100")
        promocion = PromocionCupon(
            negocio_id=negocio_id,
            activa=entrada.activa,
            tipo=entrada.tipo,
            valor=entrada.valor,
            vigencia_dias=entrada.vigencia_dias,
            monto_minimo=entrada.monto_minimo,
            mensaje=entrada.mensaje,
            actualizada_en=self._reloj.ahora(),
        )
        await self._almacen.guardar_promocion(promocion)
        return promocion

    async def al_pagar(self, cobro: Cobro, pago: Pago) -> CuponEmitido | None:
        """Oyente: emite a lo sumo un cupón en la primera transición a pagado (Principio II)."""
        if pago.numero != 1 or cobro.negocio_id is None or cobro.canal != "qr":
            return None
        async with self._candado(cobro.id):
            promocion = await self._almacen.obtener_promocion(cobro.negocio_id)
            if promocion is None or not promocion.activa:
                return None
            if pago.monto_recibido < promocion.monto_minimo:
                return None
            ahora = self._reloj.ahora()
            nombre_negocio = await self._almacen.nombre_de_negocio(cobro.negocio_id)
            cupon = CuponEmitido(
                id=str(uuid.uuid4()),
                negocio_id=cobro.negocio_id,
                negocio_nombre=nombre_negocio,
                cobro_origen_id=cobro.id,
                codigo=_generar_codigo(),
                token_publico=secrets.token_urlsafe(24),
                tipo=promocion.tipo,
                valor=promocion.valor,
                vigente_desde=ahora,
                vigente_hasta=ahora + promocion.vigencia_dias * _SEGUNDOS_POR_DIA,
                usos_maximos=1,
                usos=0,
                activo=True,
                mensaje=promocion.mensaje,
                creado_en=ahora,
            )
            emitido = await self._almacen.emitir_si_no_existe(cupon)
            registro.info("Cupón emitido cobro=%s codigo=%s", cobro.id, emitido.codigo)
            return emitido

    async def por_cobro(self, negocio_id: str, cobro_id: str) -> CuponEmitido | None:
        return await self._almacen.por_cobro(negocio_id, cobro_id)

    async def listar(self, negocio_id: str) -> list[CuponEmitido]:
        return await self._almacen.listar_de_negocio(negocio_id)

    async def por_token_publico(self, token: str) -> CuponEmitido | None:
        if _TOKEN_VALIDO.fullmatch(token) is None:
            return None
        return await self._almacen.por_token_publico(token)


def _html_cupon(datos: dict[str, Any]) -> str:
    negocio = html.escape(datos["negocio_nombre"])
    codigo = html.escape(datos["codigo"])
    beneficio = html.escape(datos["beneficio"])
    estado = datos["estado"]
    etiqueta_estado = {
        "vigente": "Vigente · Un solo uso",
        "usado": "Cupón ya utilizado",
        "vencido": "Cupón vencido",
    }.get(estado, "Cupón")
    color_estado = "#0f766e" if estado == "vigente" else "#b91c1c"
    mensaje_html = (
        f'<p class="mensaje">{html.escape(datos["mensaje"])}</p>' if datos.get("mensaje") else ""
    )
    vence = html.escape(datos["vigente_hasta"][:10])
    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Cupón de {negocio} — PAGO FÁCIL</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 0; padding: 16px;
           background: #f8fafc; color: #0f172a; display: flex; justify-content: center; }}
    .tarjeta {{ width: 100%; max-width: 420px; background: #fff; border-radius: 16px;
                padding: 24px; box-shadow: 0 6px 24px rgba(15, 23, 42, 0.08); text-align: center; }}
    .insignia {{ display: inline-block; padding: 6px 12px; border-radius: 999px;
                 color: #fff; background: {color_estado}; font-size: 0.85rem; font-weight: 600; }}
    h1 {{ font-size: 1.25rem; margin: 14px 0 6px; }}
    .beneficio {{ font-size: 1.75rem; font-weight: 800; margin: 10px 0; color: #0f172a; }}
    .codigo {{ font-family: ui-monospace, monospace; font-size: 1.5rem; letter-spacing: 0.08em;
               padding: 12px 16px; border: 2px dashed #94a3b8; border-radius: 12px;
               background: #f1f5f9; margin: 16px 0; word-break: break-all; }}
    .mensaje {{ color: #334155; margin: 8px 0 14px; }}
    .pie {{ font-size: 0.85rem; color: #64748b; margin-top: 16px; }}
  </style>
</head>
<body>
  <main class="tarjeta">
    <span class="insignia">{etiqueta_estado}</span>
    <h1>{negocio}</h1>
    <p class="beneficio">{beneficio}</p>
    {mensaje_html}
    <div class="codigo">{codigo}</div>
    <p class="pie">Muestra este código en tu siguiente compra. Válido hasta {vence}.</p>
  </main>
</body>
</html>"""


def _crear_almacen_cupones(almacen: Almacen) -> AlmacenCupones:
    if getattr(almacen, "configurado", False) and hasattr(almacen, "_conexion"):
        return AlmacenCuponesPostgres(almacen)
    return AlmacenCuponesEnMemoria(almacen)


def incluir_cupones(
    app: FastAPI,
    config: Configuracion,
    almacen: Almacen,
    cobros: RepositorioCobros,
    reloj: Reloj,
    *,
    autenticar: Callable[[Request], Awaitable[Cuenta]],
) -> ServicioCupones:
    """Registra rutas de promoción, cupones emitidos y página pública en la app."""
    almacen_cupones = _crear_almacen_cupones(almacen)
    servicio = ServicioCupones(almacen_cupones, reloj)
    cobros.agregar_oyente(servicio.al_pagar)
    limite_publico = LimitePorIp(30, reloj)
    router = APIRouter()

    def _ip(request: Request) -> str:
        return request.client.host if request.client else "desconocida"

    @router.get("/api/cupones/promocion")
    async def ver_promocion(request: Request) -> dict[str, Any]:
        cuenta = await autenticar(request)
        try:
            promocion = await servicio.obtener_promocion(cuenta.id)
        except ErrorDeAlmacen:
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None
        return promocion.publica()

    @router.put("/api/cupones/promocion")
    async def configurar_promocion(request: Request, entrada: PromocionEntrada) -> dict[str, Any]:
        cuenta = await autenticar(request)
        try:
            promocion = await servicio.guardar_promocion(cuenta.id, entrada)
        except ErrorDeAlmacen:
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None
        return promocion.publica()

    @router.get("/api/cupones")
    async def listar_cupones(request: Request) -> dict[str, Any]:
        cuenta = await autenticar(request)
        ahora = reloj.ahora()
        try:
            emitidos = await servicio.listar(cuenta.id)
        except ErrorDeAlmacen:
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None
        return {"cupones": [c.para_negocio(ahora) for c in emitidos]}

    @router.get("/api/cobros/{cobro_id}/cupon")
    async def cupon_de_cobro(cobro_id: str, request: Request) -> dict[str, Any]:
        cuenta = await autenticar(request)
        try:
            cupon = await servicio.por_cobro(cuenta.id, cobro_id)
        except ErrorDeAlmacen:
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None
        if cupon is None:
            raise HTTPException(404, MENSAJE_CUPON_NO_ENCONTRADO)
        return cupon.para_negocio(reloj.ahora())

    @router.get("/api/cupones/publico/{token}")
    async def ver_cupon_publico_json(token: str, request: Request) -> dict[str, Any]:
        if not limite_publico.permitir(_ip(request)):
            raise HTTPException(429, MENSAJE_LIMITE_PUBLICO)
        try:
            cupon = await servicio.por_token_publico(token)
        except ErrorDeAlmacen:
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None
        if cupon is None:
            raise HTTPException(404, MENSAJE_CUPON_NO_ENCONTRADO)
        return cupon.para_publico(reloj.ahora())

    @router.get("/cupon/{token}", response_class=HTMLResponse)
    async def ver_cupon_publico_html(token: str, request: Request) -> HTMLResponse:
        if not limite_publico.permitir(_ip(request)):
            raise HTTPException(429, MENSAJE_LIMITE_PUBLICO)
        try:
            cupon = await servicio.por_token_publico(token)
        except ErrorDeAlmacen:
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None
        if cupon is None:
            raise HTTPException(404, MENSAJE_CUPON_NO_ENCONTRADO)
        cabeceras = {
            "Content-Security-Policy": (
                "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"
            ),
            "Cache-Control": "no-store",
        }
        return HTMLResponse(_html_cupon(cupon.para_publico(reloj.ahora())), headers=cabeceras)

    app.include_router(router)
    app.state.cupones = servicio
    return servicio
