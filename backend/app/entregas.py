"""Pedidos a domicilio, enlace del repartidor y estado de entrega (#130 / N-15, spec 009)."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import uuid
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from weakref import WeakValueDictionary

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, field_validator

from app.almacen import Almacen, Cuenta, ErrorDeAlmacen, ErrorDeDatos, registrar_falla
from app.cobros import Cobro, NoSePuedeCancelar, RepositorioCobros
from app.config import Configuracion
from app.eventos import Difusor, LimiteDeCanales, LimitePorIp
from app.pey import ErrorPey
from app.reloj import Reloj
from app.respaldo import ConsultaDeRespaldo

registro = logging.getLogger("pago_facil")

_TOKEN_VALIDO = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
_TELEFONO_VALIDO = re.compile(r"^[0-9]{10}$")

PENDIENTE_ENTREGA = "pendiente_entrega"
ENTREGADO = "entregado"
CANCELADO = "cancelado"

MENSAJE_NO_DISPONIBLE = "Este pedido no está disponible."
MENSAJE_LIMITE = "Demasiadas peticiones. Espera un minuto."
MENSAJE_SIN_PAGO = "El pago aún no se confirma. Espera la confirmación antes de entregar."
MENSAJE_YA_CANCELADO = "Este pedido fue cancelado."
MENSAJE_YA_PAGADO = "Este pedido ya tiene un pago registrado y no puede cancelarse."
MENSAJE_ERROR_ALMACEN = "No pudimos procesar el pedido. Intenta de nuevo."


def _iso(segundos: float | None) -> str | None:
    if segundos is None:
        return None
    return datetime.fromtimestamp(segundos, tz=UTC).isoformat().replace("+00:00", "Z")


def _instante(segundos: float | None) -> datetime | None:
    if segundos is None:
        return None
    return datetime.fromtimestamp(segundos, tz=UTC)


def _dinero(valor: Decimal) -> str:
    return f"{valor.quantize(Decimal('0.01'))}"


@dataclass
class PedidoEntrega:
    """Pedido a domicilio con estado de entrega separado del estado de pago (Principio VIII)."""

    id: str
    negocio_id: str
    negocio_nombre: str
    cobro_id: str
    token_repartidor: str
    concepto: str
    cliente_nombre: str
    direccion_entrega: str
    referencia: str | None
    cliente_telefono: str | None
    estado_entrega: str
    creado_en: float
    entregado_en: float | None = None
    cancelado_en: float | None = None

    def para_negocio(self, cobro: Cobro, ahora: float) -> dict[str, Any]:
        return {
            "id": self.id,
            "negocio_nombre": self.negocio_nombre,
            "monto": _dinero(cobro.monto) if cobro.monto is not None else "0.00",
            "concepto": self.concepto,
            "cliente_nombre": self.cliente_nombre,
            "direccion_entrega": self.direccion_entrega,
            "referencia": self.referencia,
            "cliente_telefono": self.cliente_telefono,
            "estado_pago": cobro.estado(ahora),
            "estado_entrega": self.estado_entrega,
            "enlace_repartidor": f"/repartidor.html?t={self.token_repartidor}",
            "creado_en": _iso(self.creado_en),
            "entregado_en": _iso(self.entregado_en),
            "cancelado_en": _iso(self.cancelado_en),
        }

    def para_repartidor(self, cobro: Cobro, ahora: float) -> dict[str, Any]:
        estado_pago = cobro.estado(ahora)
        abierto = self.estado_entrega == PENDIENTE_ENTREGA
        mostrar_qr = abierto and estado_pago == "pendiente" and cobro.canal == "qr"
        return {
            "negocio_nombre": self.negocio_nombre,
            "monto": _dinero(cobro.monto) if cobro.monto is not None else "0.00",
            "concepto": self.concepto,
            "cliente_nombre": self.cliente_nombre if abierto else None,
            "direccion_entrega": self.direccion_entrega if abierto else None,
            "referencia": self.referencia if abierto else None,
            "cliente_telefono": self.cliente_telefono if abierto else None,
            "modalidad": "puerta" if cobro.canal == "qr" else "distancia",
            "estado_pago": estado_pago,
            "estado_entrega": self.estado_entrega,
            "qr_imagen": cobro.qr_imagen if mostrar_qr else None,
            "expira_en": _iso(cobro.expira_en) if mostrar_qr else None,
            "hora_servidor": _iso(ahora),
            "pagos": [
                {
                    "monto_recibido": _dinero(p.monto_recibido),
                    "monto_distinto": p.monto_distinto,
                    "tardio": cobro.expira_en is not None and p.pagado_en > cobro.expira_en,
                    "pagado_en": _iso(p.pagado_en),
                }
                for p in cobro.pagos
            ],
            "entregado_en": _iso(self.entregado_en),
            "cancelado_en": _iso(self.cancelado_en),
        }


class PedidoEntrada(BaseModel):
    """Datos de entrada para crear un pedido a domicilio (spec 009, RF-001, RF-005)."""

    model_config = ConfigDict(extra="forbid")

    monto: Decimal
    concepto: str
    cliente_nombre: str
    direccion_entrega: str
    referencia: str | None = None
    cliente_telefono: str | None = None
    duracion_segundos: int | None = None

    @field_validator("monto", mode="before")
    @classmethod
    def _monto(cls, bruto: Any) -> Decimal:
        try:
            numero = Decimal(str(bruto))
        except (InvalidOperation, ValueError):
            raise ValueError("El monto no es válido") from None
        if not numero.is_finite() or numero <= 0:
            raise ValueError("El monto debe ser mayor a cero")
        return numero.quantize(Decimal("0.01"))

    @field_validator("concepto")
    @classmethod
    def _concepto(cls, texto: str) -> str:
        limpio = texto.strip()
        if not (1 <= len(limpio) <= 80):
            raise ValueError("El concepto debe tener entre 1 y 80 caracteres")
        return limpio

    @field_validator("cliente_nombre")
    @classmethod
    def _cliente_nombre(cls, texto: str) -> str:
        limpio = texto.strip()
        if not (1 <= len(limpio) <= 80):
            raise ValueError("El nombre del cliente debe tener entre 1 y 80 caracteres")
        return limpio

    @field_validator("direccion_entrega")
    @classmethod
    def _direccion_entrega(cls, texto: str) -> str:
        limpio = texto.strip()
        if not (1 <= len(limpio) <= 300):
            raise ValueError("La dirección debe tener entre 1 y 300 caracteres")
        return limpio

    @field_validator("referencia")
    @classmethod
    def _referencia(cls, texto: str | None) -> str | None:
        if texto is None:
            return None
        limpio = texto.strip()
        if not limpio:
            return None
        if len(limpio) > 200:
            raise ValueError("La referencia no puede pasar de 200 caracteres")
        return limpio

    @field_validator("cliente_telefono")
    @classmethod
    def _cliente_telefono(cls, texto: str | None) -> str | None:
        if texto is None:
            return None
        limpio = texto.strip()
        if not limpio:
            return None
        if _TELEFONO_VALIDO.fullmatch(limpio) is None:
            raise ValueError("El teléfono debe tener exactamente 10 dígitos")
        return limpio


class AlmacenEntregas(ABC):
    """Persistencia de pedidos a domicilio."""

    @abstractmethod
    async def guardar(self, pedido: PedidoEntrega) -> None: ...

    @abstractmethod
    async def listar_de_negocio(self, negocio_id: str, limite: int = 50) -> list[PedidoEntrega]: ...

    @abstractmethod
    async def por_id(self, negocio_id: str, pedido_id: str) -> PedidoEntrega | None: ...

    @abstractmethod
    async def por_token(self, token: str) -> PedidoEntrega | None: ...

    @abstractmethod
    async def marcar_entregado(self, pedido_id: str, hora: float) -> PedidoEntrega | None: ...

    @abstractmethod
    async def marcar_cancelado(self, pedido_id: str, hora: float) -> PedidoEntrega | None: ...


class AlmacenEntregasEnMemoria(AlmacenEntregas):
    """Almacén en memoria para desarrollo y pruebas."""

    def __init__(self) -> None:
        self._por_id: dict[str, PedidoEntrega] = {}
        self._por_token: dict[str, PedidoEntrega] = {}
        self._por_negocio: dict[str, list[PedidoEntrega]] = {}

    async def guardar(self, pedido: PedidoEntrega) -> None:
        self._por_id[pedido.id] = pedido
        self._por_token[pedido.token_repartidor] = pedido
        self._por_negocio.setdefault(pedido.negocio_id, []).insert(0, pedido)

    async def listar_de_negocio(self, negocio_id: str, limite: int = 50) -> list[PedidoEntrega]:
        return list(self._por_negocio.get(negocio_id, [])[:limite])

    async def por_id(self, negocio_id: str, pedido_id: str) -> PedidoEntrega | None:
        pedido = self._por_id.get(pedido_id)
        if pedido is None or pedido.negocio_id != negocio_id:
            return None
        return pedido

    async def por_token(self, token: str) -> PedidoEntrega | None:
        return self._por_token.get(token)

    async def marcar_entregado(self, pedido_id: str, hora: float) -> PedidoEntrega | None:
        pedido = self._por_id.get(pedido_id)
        if pedido is None:
            return None
        if pedido.estado_entrega == PENDIENTE_ENTREGA:
            pedido.estado_entrega = ENTREGADO
            pedido.entregado_en = hora
        return pedido

    async def marcar_cancelado(self, pedido_id: str, hora: float) -> PedidoEntrega | None:
        pedido = self._por_id.get(pedido_id)
        if pedido is None:
            return None
        if pedido.estado_entrega == PENDIENTE_ENTREGA:
            pedido.estado_entrega = CANCELADO
            pedido.cancelado_en = hora
        return pedido


class AlmacenEntregasPostgres(AlmacenEntregas):
    """Almacén PostgreSQL compartiendo el pool de AlmacenPostgres."""

    def __init__(self, almacen_postgres: Any) -> None:
        self._almacen = almacen_postgres

    def _de_fila(self, fila: tuple[Any, ...]) -> PedidoEntrega:
        return PedidoEntrega(
            id=fila[0],
            negocio_id=fila[1],
            negocio_nombre=fila[2],
            cobro_id=fila[3],
            token_repartidor=fila[4],
            concepto=fila[5],
            cliente_nombre=fila[6],
            direccion_entrega=fila[7],
            referencia=fila[8],
            cliente_telefono=fila[9],
            estado_entrega=fila[10],
            creado_en=float(fila[11]),
            entregado_en=None if fila[12] is None else float(fila[12]),
            cancelado_en=None if fila[13] is None else float(fila[13]),
        )

    async def guardar(self, pedido: PedidoEntrega) -> None:
        async def trabajo() -> None:
            async with self._almacen._conexion(5) as conn:
                await conn.execute(
                    """
                    insert into pedidos_entrega (
                        id, negocio_id, cobro_id, token_repartidor, concepto,
                        cliente_nombre, direccion_entrega, referencia,
                        cliente_telefono, estado_entrega, creado_en
                    )
                    values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        pedido.id,
                        pedido.negocio_id,
                        pedido.cobro_id,
                        pedido.token_repartidor,
                        pedido.concepto,
                        pedido.cliente_nombre,
                        pedido.direccion_entrega,
                        pedido.referencia,
                        pedido.cliente_telefono,
                        pedido.estado_entrega,
                        _instante(pedido.creado_en),
                    ),
                )

        await self._almacen._correr("guardar pedido entrega", 5, trabajo)

    async def listar_de_negocio(self, negocio_id: str, limite: int = 50) -> list[PedidoEntrega]:
        async def trabajo() -> list[PedidoEntrega]:
            async with self._almacen._conexion(5) as conn:
                cur = await conn.execute(
                    """
                    select p.id::text, p.negocio_id::text, n.nombre, p.cobro_id,
                           p.token_repartidor, p.concepto, p.cliente_nombre,
                           p.direccion_entrega, p.referencia, p.cliente_telefono,
                           p.estado_entrega, extract(epoch from p.creado_en),
                           extract(epoch from p.entregado_en),
                           extract(epoch from p.cancelado_en)
                    from pedidos_entrega p
                    join negocios n on n.id = p.negocio_id
                    where p.negocio_id = %s
                    order by p.creado_en desc
                    limit %s
                    """,
                    (negocio_id, limite),
                )
                return [self._de_fila(f) for f in await cur.fetchall()]

        return await self._almacen._correr("listar pedidos entrega", 5, trabajo)

    async def por_id(self, negocio_id: str, pedido_id: str) -> PedidoEntrega | None:
        async def trabajo() -> PedidoEntrega | None:
            async with self._almacen._conexion(5) as conn:
                cur = await conn.execute(
                    """
                    select p.id::text, p.negocio_id::text, n.nombre, p.cobro_id,
                           p.token_repartidor, p.concepto, p.cliente_nombre,
                           p.direccion_entrega, p.referencia, p.cliente_telefono,
                           p.estado_entrega, extract(epoch from p.creado_en),
                           extract(epoch from p.entregado_en),
                           extract(epoch from p.cancelado_en)
                    from pedidos_entrega p
                    join negocios n on n.id = p.negocio_id
                    where p.negocio_id = %s and p.id = %s
                    """,
                    (negocio_id, pedido_id),
                )
                fila = await cur.fetchone()
                return None if fila is None else self._de_fila(fila)

        return await self._almacen._correr("buscar pedido entrega", 5, trabajo)

    async def por_token(self, token: str) -> PedidoEntrega | None:
        async def trabajo() -> PedidoEntrega | None:
            async with self._almacen._conexion(5) as conn:
                cur = await conn.execute(
                    """
                    select p.id::text, p.negocio_id::text, n.nombre, p.cobro_id,
                           p.token_repartidor, p.concepto, p.cliente_nombre,
                           p.direccion_entrega, p.referencia, p.cliente_telefono,
                           p.estado_entrega, extract(epoch from p.creado_en),
                           extract(epoch from p.entregado_en),
                           extract(epoch from p.cancelado_en)
                    from pedidos_entrega p
                    join negocios n on n.id = p.negocio_id
                    where p.token_repartidor = %s
                    """,
                    (token,),
                )
                fila = await cur.fetchone()
                return None if fila is None else self._de_fila(fila)

        return await self._almacen._correr("buscar pedido por token", 5, trabajo)

    async def marcar_entregado(self, pedido_id: str, hora: float) -> PedidoEntrega | None:
        async def trabajo() -> PedidoEntrega | None:
            async with self._almacen._conexion(5) as conn:
                await conn.execute(
                    """
                    update pedidos_entrega
                    set estado_entrega = 'entregado', entregado_en = %s
                    where id = %s and estado_entrega = 'pendiente_entrega'
                    """,
                    (_instante(hora), pedido_id),
                )
                cur = await conn.execute(
                    """
                    select p.id::text, p.negocio_id::text, n.nombre, p.cobro_id,
                           p.token_repartidor, p.concepto, p.cliente_nombre,
                           p.direccion_entrega, p.referencia, p.cliente_telefono,
                           p.estado_entrega, extract(epoch from p.creado_en),
                           extract(epoch from p.entregado_en),
                           extract(epoch from p.cancelado_en)
                    from pedidos_entrega p
                    join negocios n on n.id = p.negocio_id
                    where p.id = %s
                    """,
                    (pedido_id,),
                )
                fila = await cur.fetchone()
                return None if fila is None else self._de_fila(fila)

        return await self._almacen._correr("marcar pedido entregado", 5, trabajo)

    async def marcar_cancelado(self, pedido_id: str, hora: float) -> PedidoEntrega | None:
        async def trabajo() -> PedidoEntrega | None:
            async with self._almacen._conexion(5) as conn:
                await conn.execute(
                    """
                    update pedidos_entrega
                    set estado_entrega = 'cancelado', cancelado_en = %s
                    where id = %s and estado_entrega = 'pendiente_entrega'
                    """,
                    (_instante(hora), pedido_id),
                )
                cur = await conn.execute(
                    """
                    select p.id::text, p.negocio_id::text, n.nombre, p.cobro_id,
                           p.token_repartidor, p.concepto, p.cliente_nombre,
                           p.direccion_entrega, p.referencia, p.cliente_telefono,
                           p.estado_entrega, extract(epoch from p.creado_en),
                           extract(epoch from p.entregado_en),
                           extract(epoch from p.cancelado_en)
                    from pedidos_entrega p
                    join negocios n on n.id = p.negocio_id
                    where p.id = %s
                    """,
                    (pedido_id,),
                )
                fila = await cur.fetchone()
                return None if fila is None else self._de_fila(fila)

        return await self._almacen._correr("marcar pedido cancelado", 5, trabajo)


def _crear_almacen_entregas(almacen: Almacen) -> AlmacenEntregas:
    if getattr(almacen, "configurado", False) and hasattr(almacen, "_conexion"):
        return AlmacenEntregasPostgres(almacen)
    return AlmacenEntregasEnMemoria()


def _evento_sse(nombre: str, datos: dict[str, Any]) -> str:
    return f"event: {nombre}\ndata: {json.dumps(datos, ensure_ascii=False)}\n\n"


def incluir_entregas(
    app: FastAPI,
    config: Configuracion,
    almacen: Almacen,
    cobros: RepositorioCobros,
    difusor: Difusor,
    consulta: ConsultaDeRespaldo,
    reloj: Reloj,
    *,
    autenticar: Callable[[Request], Awaitable[Cuenta]],
) -> AlmacenEntregas:
    """Registra las rutas de pedidos a domicilio del negocio y del repartidor."""
    almacen_entregas = _crear_almacen_entregas(almacen)
    candados: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()
    limite_negocio = LimitePorIp(config.limite_cobros_por_minuto, reloj)
    limite_repartidor_get = LimitePorIp(30, reloj)
    limite_repartidor_post = LimitePorIp(10, reloj)
    limite_canales = LimiteDeCanales(3)
    router = APIRouter()

    def _candado(pedido_id: str) -> asyncio.Lock:
        lock = candados.get(pedido_id)
        if lock is None:
            lock = asyncio.Lock()
            candados[pedido_id] = lock
        return lock

    def _ip(request: Request) -> str:
        return request.client.host if request.client else "desconocida"

    @router.post("/api/entregas", status_code=201)
    async def crear_pedido(entrada: PedidoEntrada, request: Request) -> dict[str, Any]:
        cuenta = await autenticar(request)
        if not limite_negocio.permitir(_ip(request)):
            raise HTTPException(429, MENSAJE_LIMITE)
        if entrada.monto > config.monto_maximo:
            raise HTTPException(
                422, f"El monto máximo permitido es ${_dinero(config.monto_maximo)} MXN"
            )
        duracion = (
            config.expiracion_segundos
            if entrada.duracion_segundos is None
            else entrada.duracion_segundos
        )
        ahora = app.state.reloj.ahora()
        cobro = cobros.nuevo(
            entrada.monto,
            entrada.concepto[:40],
            duracion,
            ahora=ahora,
            negocio_id=cuenta.id,
        )
        try:
            await cobros.guardar_nuevo(cobro)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error, cobro.id)
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None

        try:
            qr = await app.state.pey.crear_qr(
                monto=cobro.monto if cobro.monto is not None else Decimal(0),
                concepto=cobro.concepto,
                expiracion=duracion,
                num_ref=cobro.num_ref,
                metadata={"cobroId": cobro.id},
            )
        except ErrorPey as error:
            try:
                await cobros.descartar(cobro)
            except (ErrorDeAlmacen, ErrorDeDatos) as falla:
                registrar_falla(falla, cobro.id)
            registro.error("pey no creó el cobro de entrega %s", cobro.id)
            if error.tipo == "sin llave":
                raise HTTPException(503, "El servidor no tiene configurada la llave de pey")
            raise HTTPException(502, "No se pudo crear el cobro con pey. Intenta de nuevo.")

        try:
            await cobros.vincular_qr(cobro, qr.id, qr.qr_string, qr.qr_image)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            cobros.olvidar(cobro)
            registrar_falla(error, cobro.id)
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None

        pedido = PedidoEntrega(
            id=str(uuid.uuid4()),
            negocio_id=cuenta.id,
            negocio_nombre=cuenta.nombre,
            cobro_id=cobro.id,
            token_repartidor=secrets.token_urlsafe(24),
            concepto=entrada.concepto,
            cliente_nombre=entrada.cliente_nombre,
            direccion_entrega=entrada.direccion_entrega,
            referencia=entrada.referencia,
            cliente_telefono=entrada.cliente_telefono,
            estado_entrega=PENDIENTE_ENTREGA,
            creado_en=ahora,
        )
        try:
            await almacen_entregas.guardar(pedido)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error, cobro.id)
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None

        registro.info("Pedido entrega creado pedido=%s cobro=%s", pedido.id, cobro.id)
        return pedido.para_negocio(cobro, ahora)

    @router.get("/api/entregas")
    async def listar_pedidos(request: Request) -> dict[str, Any]:
        cuenta = await autenticar(request)
        ahora = app.state.reloj.ahora()
        try:
            pedidos = await almacen_entregas.listar_de_negocio(cuenta.id)
        except ErrorDeAlmacen:
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None
        resultado: list[dict[str, Any]] = []
        for pedido in pedidos:
            cobro = await cobros.obtener(pedido.cobro_id)
            if cobro is not None:
                resultado.append(pedido.para_negocio(cobro, ahora))
        return {"pedidos": resultado}

    @router.post("/api/entregas/{pedido_id}/cancelar")
    async def cancelar_pedido(pedido_id: str, request: Request) -> dict[str, Any]:
        cuenta = await autenticar(request)
        try:
            pedido = await almacen_entregas.por_id(cuenta.id, pedido_id)
        except ErrorDeAlmacen:
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None
        if pedido is None:
            raise HTTPException(404, MENSAJE_NO_DISPONIBLE)

        async with _candado(pedido.id):
            cobro = await cobros.obtener(pedido.cobro_id)
            if cobro is None:
                raise HTTPException(404, MENSAJE_NO_DISPONIBLE)
            ahora = app.state.reloj.ahora()
            if cobro.estado(ahora) == "pagado":
                raise HTTPException(409, MENSAJE_YA_PAGADO)
            if pedido.estado_entrega == ENTREGADO:
                raise HTTPException(409, "Este pedido ya fue entregado.")
            if pedido.estado_entrega == PENDIENTE_ENTREGA:
                if cobro.estado(ahora) == "pendiente":
                    try:
                        await cobros.cancelar(cobro, ahora)
                        difusor.publicar(cobro.id, "cancelado", cobro.publico())
                    except NoSePuedeCancelar:
                        raise HTTPException(409, MENSAJE_YA_PAGADO) from None
                actualizado = await almacen_entregas.marcar_cancelado(pedido.id, ahora)
                if actualizado is not None:
                    pedido = actualizado
        return pedido.para_negocio(cobro, app.state.reloj.ahora())

    @router.get("/api/entregas/repartidor/{token}")
    async def consultar_repartidor(
        token: str, request: Request, response: Response
    ) -> dict[str, Any]:
        response.headers["Cache-Control"] = "no-store"
        if not limite_repartidor_get.permitir(_ip(request)):
            raise HTTPException(429, MENSAJE_LIMITE)
        if _TOKEN_VALIDO.fullmatch(token) is None:
            raise HTTPException(404, MENSAJE_NO_DISPONIBLE)
        try:
            pedido = await almacen_entregas.por_token(token)
        except ErrorDeAlmacen:
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None
        if pedido is None:
            raise HTTPException(404, MENSAJE_NO_DISPONIBLE)
        cobro = await cobros.obtener(pedido.cobro_id)
        if cobro is None:
            raise HTTPException(404, MENSAJE_NO_DISPONIBLE)
        ahora = app.state.reloj.ahora()
        if pedido.estado_entrega == PENDIENTE_ENTREGA and cobro.estado(ahora) == "pendiente":
            await consulta.consultar(cobro, 5)
        return pedido.para_repartidor(cobro, app.state.reloj.ahora())

    @router.post("/api/entregas/repartidor/{token}/entregar")
    async def marcar_entregado(token: str, request: Request, response: Response) -> dict[str, Any]:
        response.headers["Cache-Control"] = "no-store"
        if not limite_repartidor_post.permitir(_ip(request)):
            raise HTTPException(429, MENSAJE_LIMITE)
        if _TOKEN_VALIDO.fullmatch(token) is None:
            raise HTTPException(404, MENSAJE_NO_DISPONIBLE)
        try:
            pedido = await almacen_entregas.por_token(token)
        except ErrorDeAlmacen:
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None
        if pedido is None:
            raise HTTPException(404, MENSAJE_NO_DISPONIBLE)

        async with _candado(pedido.id):
            cobro = await cobros.obtener(pedido.cobro_id)
            if cobro is None:
                raise HTTPException(404, MENSAJE_NO_DISPONIBLE)
            ahora = app.state.reloj.ahora()
            if pedido.estado_entrega == CANCELADO:
                raise HTTPException(409, MENSAJE_YA_CANCELADO)
            if pedido.estado_entrega == ENTREGADO:
                return pedido.para_repartidor(cobro, ahora)
            if cobro.estado(ahora) != "pagado":
                raise HTTPException(409, MENSAJE_SIN_PAGO)
            actualizado = await almacen_entregas.marcar_entregado(pedido.id, ahora)
            if actualizado is not None:
                pedido = actualizado
            difusor.publicar(cobro.id, "entregado", pedido.para_repartidor(cobro, ahora))
        registro.info("Pedido marcado como entregado pedido=%s", pedido.id)
        return pedido.para_repartidor(cobro, app.state.reloj.ahora())

    @router.get("/api/entregas/repartidor/{token}/avisos")
    async def avisos_repartidor(token: str, request: Request) -> StreamingResponse:
        ip = _ip(request)
        if _TOKEN_VALIDO.fullmatch(token) is None:
            raise HTTPException(404, MENSAJE_NO_DISPONIBLE)
        try:
            pedido = await almacen_entregas.por_token(token)
        except ErrorDeAlmacen:
            raise HTTPException(503, MENSAJE_ERROR_ALMACEN) from None
        if pedido is None:
            raise HTTPException(404, MENSAJE_NO_DISPONIBLE)
        cobro = await cobros.obtener(pedido.cobro_id)
        if cobro is None:
            raise HTTPException(404, MENSAJE_NO_DISPONIBLE)
        if not limite_canales.ocupar(ip):
            raise HTTPException(429, MENSAJE_LIMITE)

        async def flujo() -> AsyncIterator[str]:
            cola = difusor.suscribir(cobro.id)
            try:
                yield _evento_sse("estado", pedido.para_repartidor(cobro, app.state.reloj.ahora()))
                if pedido.estado_entrega in (ENTREGADO, CANCELADO):
                    yield _evento_sse("fin", {"motivo": pedido.estado_entrega})
                    return
                while True:
                    if await request.is_disconnected():
                        break
                    try:
                        nombre, _ = await asyncio.wait_for(cola.get(), timeout=15)
                    except TimeoutError:
                        yield ": latido\n\n"
                        continue
                    fresco = await almacen_entregas.por_token(token) or pedido
                    yield _evento_sse(
                        nombre, fresco.para_repartidor(cobro, app.state.reloj.ahora())
                    )
                    if fresco.estado_entrega in (ENTREGADO, CANCELADO):
                        yield _evento_sse("fin", {"motivo": fresco.estado_entrega})
                        break
            finally:
                difusor.desuscribir(cobro.id, cola)
                limite_canales.liberar(ip)

        return StreamingResponse(
            flujo(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    app.include_router(router)
    app.state.entregas = almacen_entregas
    return almacen_entregas
