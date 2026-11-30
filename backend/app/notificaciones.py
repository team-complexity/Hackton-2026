"""Texto, cifrado y envío de los avisos de pago (spec 005, RF-015, RF-017 a RF-026)."""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from decimal import Decimal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import httpx
from py_vapid import Vapid
from pywebpush import WebPusher

from app.almacen import (
    Almacen,
    ErrorDeAlmacen,
    ErrorDeDatos,
    NotificacionPendiente,
    Suscripcion,
)
from app.cobros import Cobro, Pago
from app.reloj import Reloj

registro = logging.getLogger("pago_facil")

_ZONA = ZoneInfo("America/Mexico_City")
_MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
_MARCAS_SEGUNDOS = (0, 5, 20, 60)
_INTENTOS_MAXIMOS = 4
_HORAS_DEL_JWT = 12 * 3600

Espera = Callable[[float], Awaitable[None]]


def _dinero(monto: Decimal) -> str:
    """Monto con separador de miles y dos decimales (spec 005, R-8)."""
    return f"${monto:,.2f}"


def _fecha(pagado_en: int) -> str:
    """Día, mes de la tabla y hora de México, sin usar el locale (spec 005, R-8)."""
    momento = datetime.fromtimestamp(pagado_en, UTC).astimezone(_ZONA)
    return f"{momento.day} {_MESES[momento.month - 1]} · {momento:%H:%M}"


def texto_de_pago(cobro: Cobro, pago: Pago) -> tuple[str, str]:
    """Título y cuerpo del aviso. No usa datos de quien paga (spec 005, RF-026, RF-028 a RF-030)."""
    partes = [f"Recibiste {_dinero(pago.monto_recibido)}"]
    if cobro.concepto:
        partes.append(cobro.concepto)
    partes.append(_fecha(pago.pagado_en))
    cuerpo = " · ".join(partes)
    if pago.monto_distinto and cobro.monto is not None:
        cuerpo = f"{cuerpo} · Pediste {_dinero(cobro.monto)}"
    return "PAGO FÁCIL", cuerpo


def mensaje_de_pago(cobro: Cobro, pago: Pago) -> dict:
    """Mensaje de pago, sin el transactionId (spec 005, RF-017, QP-1)."""
    titulo, cuerpo = texto_de_pago(cobro, pago)
    return {
        "tipo": "pago",
        "titulo": titulo,
        "cuerpo": cuerpo,
        "cobro_id": cobro.id,
        "numero": pago.numero,
    }


def mensaje_de_prueba() -> dict:
    """Aviso de prueba, sin monto ni cobro (spec 005, RF-015)."""
    return {
        "tipo": "prueba",
        "titulo": "PAGO FÁCIL",
        "cuerpo": "Aviso de prueba: así te avisaremos cuando te paguen",
    }


def _audiencia(endpoint: str) -> str:
    """Origen del endpoint: esquema, anfitrión y puerto si viene escrito."""
    partes = urlsplit(endpoint)
    if partes.port:
        return f"{partes.scheme}://{partes.hostname}:{partes.port}"
    return f"{partes.scheme}://{partes.hostname}"


def _info(suscripcion: Suscripcion) -> dict:
    return {
        "endpoint": suscripcion.endpoint,
        "keys": {"p256dh": suscripcion.p256dh, "auth": suscripcion.auth},
    }


class Mensajero:
    """Cifra y manda un aviso, sin registrar el endpoint ni la respuesta (spec 005, RF-023)."""

    def __init__(
        self,
        llave_privada: str,
        contacto: str,
        cliente: httpx.AsyncClient | None = None,
    ) -> None:
        self._llave_privada = llave_privada
        self._contacto = contacto
        self.cliente = cliente or httpx.AsyncClient(timeout=10)

    async def cerrar(self) -> None:
        """Cierra el cliente HTTP del envío."""
        await self.cliente.aclose()

    async def enviar(self, suscripcion: Suscripcion, mensaje: dict, ahora: float) -> str:
        """Devuelve mandada, vencida, temporal o rechazada (spec 005, RF-023, RF-024)."""
        cuerpo = json.dumps(mensaje, ensure_ascii=False).encode()
        cifrado = WebPusher(_info(suscripcion)).encode(cuerpo, "aes128gcm")["body"]
        vapid = Vapid.from_raw(self._llave_privada.encode("ascii"))
        firmado = vapid.sign(
            {
                "aud": _audiencia(suscripcion.endpoint),
                "exp": int(ahora) + _HORAS_DEL_JWT,
                "sub": self._contacto,
            }
        )
        try:
            respuesta = await self.cliente.post(
                suscripcion.endpoint,
                content=cifrado,
                headers={
                    "Content-Encoding": "aes128gcm",
                    "TTL": "86400",
                    "Urgency": "high",
                    "Authorization": firmado["Authorization"],
                },
            )
        except httpx.TransportError:
            return "temporal"
        return _clase(respuesta.status_code)


def _clase(estado: int) -> str:
    if estado in (200, 201):
        return "mandada"
    if estado in (404, 410):
        return "vencida"
    if estado == 429 or 500 <= estado <= 599:
        return "temporal"
    return "rechazada"


class Notificador:
    """Oyente de pagos: una notificación por pago, con reintentos (spec 005, RF-017 a RF-025)."""

    def __init__(
        self,
        almacen: Almacen,
        mensajero: Mensajero,
        reloj: Reloj,
        esperar: Espera | None = None,
    ) -> None:
        self._almacen = almacen
        self._mensajero = mensajero
        self._reloj = reloj
        self._esperar = esperar or reloj.dormir
        self._tareas: set[asyncio.Task[None]] = set()

    async def al_pagar(self, cobro: Cobro, pago: Pago) -> None:
        """Reserva y, si toca, programa el envío sin esperarlo (spec 005, DP-1, DP-2, DP-16)."""
        inicio = self._reloj.ahora()
        suscripcion = None
        if cobro.dispositivo_hash:
            suscripcion = await self._almacen.dispositivo_vigente(cobro.dispositivo_hash)
        if suscripcion is None:
            registro.info("Pago sin dispositivo suscrito cobro=%s", cobro.id)
            return
        con_constancia = True
        try:
            reservada = await self._almacen.reservar_notificacion(
                pago.transaccion_id,
                cobro.id,
                cobro.dispositivo_hash,
                inicio,
            )
        except (ErrorDeAlmacen, ErrorDeDatos):
            registro.error("Notificación sin constancia cobro=%s", cobro.id)
            con_constancia = False
            reservada = True
        if not reservada:
            return
        self._programar(
            cobro.id,
            pago.transaccion_id,
            mensaje_de_pago(cobro, pago),
            suscripcion,
            inicio,
            0,
            con_constancia,
        )

    def programar_prueba(self, suscripcion: Suscripcion) -> None:
        """Programa un aviso de prueba sin constancia ni reintentos (spec 005, RF-014, TK-6)."""
        self._guardar_tarea(asyncio.create_task(self._enviar_prueba(suscripcion)))

    async def arrancar(self) -> None:
        """Retoma las pendientes de menos de 24 h (spec 005, DP-16, TK-4)."""
        try:
            pendientes = await self._almacen.notificaciones_pendientes(self._reloj.ahora())
        except (ErrorDeAlmacen, ErrorDeDatos):
            registro.error("No se pudieron retomar las notificaciones")
            return
        for pendiente in pendientes:
            try:
                await self._retomar(pendiente)
            except (ErrorDeAlmacen, ErrorDeDatos):
                registro.error(
                    "No se pudieron retomar las notificaciones cobro=%s", pendiente.cobro_id
                )

    async def apagar(self) -> None:
        """Cancela los envíos en curso y los deja pendientes (spec 005, DP-16)."""
        tareas = list(self._tareas)
        for tarea in tareas:
            tarea.cancel()
        if tareas:
            await asyncio.gather(*tareas, return_exceptions=True)

    async def esperar_envios(self) -> None:
        """Espera las tareas de esta corrida, para las pruebas (spec 005, QT-2)."""
        while self._tareas:
            await asyncio.gather(*list(self._tareas), return_exceptions=True)

    def _programar(
        self,
        cobro_id: str,
        transaccion_id: str,
        mensaje: dict,
        suscripcion: Suscripcion,
        inicio: float,
        hechos: int,
        con_constancia: bool,
    ) -> None:
        tarea = asyncio.create_task(
            self._ciclo(
                cobro_id,
                transaccion_id,
                mensaje,
                suscripcion,
                inicio,
                hechos,
                con_constancia,
            )
        )
        self._guardar_tarea(tarea)

    def _guardar_tarea(self, tarea: asyncio.Task[None]) -> None:
        self._tareas.add(tarea)
        tarea.add_done_callback(self._tareas.discard)

    async def _enviar_prueba(self, suscripcion: Suscripcion) -> None:
        ahora = self._reloj.ahora()
        try:
            clase = await self._mensajero.enviar(suscripcion, mensaje_de_prueba(), ahora)
            registro.info("Aviso de prueba resultado=%s", clase)
            if clase == "vencida":
                await self._almacen.retirar_dispositivo(suscripcion.dispositivo_hash, ahora)
        except Exception:
            # La excepción de envío puede contener el endpoint.
            registro.error("No se pudo completar el aviso de prueba")

    async def _retomar(self, pendiente: NotificacionPendiente) -> None:
        cobro = await self._almacen.cargar_por_id(pendiente.cobro_id)
        if cobro is None:
            return
        pago = next(
            (item for item in cobro.pagos if item.transaccion_id == pendiente.transaccion_id),
            None,
        )
        suscripcion = await self._almacen.dispositivo_vigente(pendiente.dispositivo_hash)
        if pago is None or suscripcion is None:
            return
        self._programar(
            cobro.id,
            pago.transaccion_id,
            mensaje_de_pago(cobro, pago),
            suscripcion,
            self._reloj.ahora(),
            pendiente.intentos,
            True,
        )

    async def _ciclo(
        self,
        cobro_id: str,
        transaccion_id: str,
        mensaje: dict,
        suscripcion: Suscripcion,
        inicio: float,
        hechos: int,
        con_constancia: bool,
    ) -> None:
        marcas = _MARCAS_SEGUNDOS[: _INTENTOS_MAXIMOS - hechos]
        comienzo = self._reloj.ahora()
        for indice, marca in enumerate(marcas):
            falta = (comienzo + marca) - self._reloj.ahora()
            if falta > 0:
                await self._esperar(falta)
            clase = await self._mensajero.enviar(suscripcion, mensaje, self._reloj.ahora())
            intentos = hechos + indice + 1
            registro.info(
                "Notificación cobro=%s resultado=%s intentos=%s tras=%s",
                cobro_id,
                clase,
                intentos,
                int(self._reloj.ahora() - inicio),
            )
            if clase == "vencida":
                try:
                    await self._almacen.retirar_dispositivo(
                        suscripcion.dispositivo_hash, self._reloj.ahora()
                    )
                except (ErrorDeAlmacen, ErrorDeDatos):
                    registro.error("No se pudo retirar la suscripción cobro=%s", cobro_id)
                await self._marcar(
                    cobro_id, transaccion_id, "vencida", intentos, "vencida", con_constancia
                )
                return
            if clase == "mandada":
                await self._marcar(
                    cobro_id, transaccion_id, "mandada", intentos, None, con_constancia
                )
                return
            if clase == "rechazada":
                await self._marcar(
                    cobro_id, transaccion_id, "fallida", intentos, "rechazada", con_constancia
                )
                return
            ultimo = indice == len(marcas) - 1
            estado = "fallida" if ultimo else "pendiente"
            await self._marcar(
                cobro_id, transaccion_id, estado, intentos, "temporal", con_constancia
            )

    async def _marcar(
        self,
        cobro_id: str,
        transaccion_id: str,
        estado: str,
        intentos: int,
        clase_error: str | None,
        con_constancia: bool,
    ) -> None:
        if not con_constancia:
            return
        try:
            await self._almacen.marcar_notificacion(
                transaccion_id,
                estado,
                intentos,
                clase_error,
                self._reloj.ahora(),
            )
        except (ErrorDeAlmacen, ErrorDeDatos):
            registro.error("No se pudo marcar la notificación cobro=%s", cobro_id)
