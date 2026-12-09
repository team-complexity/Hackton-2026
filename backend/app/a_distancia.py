"""Creación de cobros al celular, sus enlaces y sus avisos (spec 007, F2 y F5)."""

import asyncio
import hashlib
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from weakref import WeakValueDictionary

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from app.almacen import Cuenta, ErrorDeAlmacen, ErrorDeDatos, registrar_falla
from app.cobros import PENDIENTE, Cobro, RepositorioCobros
from app.pey import ClientePey, ErrorPey
from app.reloj import Reloj
from app.topes import TopesDiarios
from app.validacion_cobros import (
    leer_json_cobro,
    validar_concepto,
    validar_dispositivo,
    validar_duracion,
    validar_monto,
)
from app.whatsapp import MensajeroWhatsApp

_MONTO = "Escribe el monto que vas a cobrar"
_CELULAR = "Escribe los 10 dígitos del celular, sin +52"
_DURACION = "Elige una duración entre 6 minutos y 24 horas"
_GUARDAR = "No se pudo guardar el cobro. Intenta de nuevo en un momento."
_MANTENIMIENTO = "pey está en mantenimiento. Intenta de nuevo en unos minutos."
_LLAVE_AUSENTE = "El servidor no tiene configurada la llave de pey"
_LLAVE_RECHAZADA = "pey rechazó la llave del servidor"
_DIRECCION = re.compile(r"https?://|www\.|\b[a-z0-9-]+\.[a-z]{2,}\b", re.IGNORECASE)
registro = logging.getLogger("pago_facil")


@dataclass(frozen=True)
class SolicitudCelular:
    """Datos validados para un cobro de monto fijo (spec 007, RF-003, RF-004, RF-058)."""

    monto: Decimal
    concepto: str
    celular: str
    duracion: int
    dispositivo_hash: str | None
    con_enlace: bool
    avisar_whatsapp: bool


async def leer_solicitud_al_celular(
    request: Request, maximo: Decimal, nombre_negocio: str
) -> SolicitudCelular:
    """Valida monto, duración y textos que se enviarán (spec 007, RF-003, RF-019, DP-16)."""
    try:
        cuerpo = await leer_json_cobro(request, _MONTO)
    except UnicodeDecodeError:
        raise HTTPException(422, _MONTO) from None

    valor = cuerpo.get("monto")
    if not isinstance(valor, (int, Decimal)):
        raise HTTPException(422, _MONTO)
    try:
        monto = validar_monto(valor, maximo)
    except HTTPException:
        raise HTTPException(422, _MONTO) from None
    if monto is None:
        raise HTTPException(422, _MONTO)
    concepto = validar_concepto(cuerpo.get("concepto"))

    celular = cuerpo.get("celular")
    if not isinstance(celular, str):
        raise HTTPException(422, _CELULAR)
    celular = "".join(celular.split()).replace("-", "")
    if re.fullmatch(r"[0-9]{10}", celular) is None:
        raise HTTPException(422, _CELULAR)

    try:
        duracion = validar_duracion(cuerpo.get("duracion_segundos"), por_defecto=600)
    except HTTPException:
        raise HTTPException(422, _DURACION) from None
    dispositivo = validar_dispositivo(cuerpo.get("dispositivo"))
    dispositivo_hash = (
        None if dispositivo is None else hashlib.sha256(dispositivo.encode()).hexdigest()
    )
    respaldo = cuerpo.get("respaldo")
    avisar_whatsapp = cuerpo.get("avisar_whatsapp", False)
    if respaldo not in (None, "enlace") or not isinstance(avisar_whatsapp, bool):
        raise HTTPException(422, "Los datos del cobro no son válidos.")
    if avisar_whatsapp:
        if _DIRECCION.search(concepto):
            raise HTTPException(
                422, "Para avisar por WhatsApp, el concepto no puede llevar direcciones de internet"
            )
        if _DIRECCION.search(nombre_negocio):
            raise HTTPException(
                422,
                "El nombre de tu negocio parece una dirección de internet. "
                "Envía sin avisar por WhatsApp",
            )
    return SolicitudCelular(
        monto, concepto, celular, duracion, dispositivo_hash, respaldo == "enlace", avisar_whatsapp
    )


def _registrar_llamada(nivel: int, mensaje: str, cobro: Cobro, solicitud_pey: str | None) -> None:
    registro.log(
        nivel,
        "%s cobro=%s requestId=%s celular_ultimos4=%s",
        mensaje,
        cobro.id,
        solicitud_pey,
        cobro.celular[-4:] if cobro.celular else None,
    )


class CobrosADistancia:
    """Coordina los topes, pey y el almacén de cobros al celular (spec 007, RF-001, RF-002)."""

    def __init__(
        self,
        cobros: RepositorioCobros,
        pey: ClientePey,
        reloj: Reloj,
        origenes_web: Sequence[str],
        mensajero: MensajeroWhatsApp,
    ) -> None:
        self._cobros = cobros
        self._pey = pey
        self._reloj = reloj
        self._origenes_web = origenes_web
        self._mensajero = mensajero
        self._topes = TopesDiarios(cobros, reloj)
        self._candados_enlace: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

    async def crear_cobro_al_celular(
        self, cuenta: Cuenta, datos: SolicitudCelular
    ) -> Cobro | JSONResponse:
        """Guarda antes de pedir el push o el enlace (spec 007, RF-001, RF-008, RF-062, RF-064)."""

        def preparar(ahora: float) -> Cobro:
            return self._cobros.nuevo(
                datos.monto,
                datos.concepto,
                datos.duracion,
                ahora,
                dispositivo_hash=datos.dispositivo_hash,
                negocio_id=cuenta.id,
                canal="celular",
                celular=datos.celular,
                avisar_whatsapp=datos.avisar_whatsapp,
            )

        cobro = await self._topes.guardar(cuenta, datos.celular, preparar)
        try:
            if datos.con_enlace:
                try:
                    await self._pedir_enlace(cobro)
                except HTTPException:
                    await self._cobros.descartar(cobro)
                    raise
            else:
                try:
                    push = await self._pey.crear_push(cobro)
                except ErrorPey as error:
                    return await self._resolver_push_fallido(cobro, error)
                _registrar_llamada(logging.INFO, "Push creado", cobro, push.request_id)
                await self._cobros.vincular_push(cobro, push.transaccion_id)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error, cobro.id)
            raise HTTPException(503, _GUARDAR) from None
        await self._mensajero.avisar(cobro, cuenta.nombre, con_enlace=datos.con_enlace)
        return cobro

    async def crear_enlace(self, cobro: Cobro, nombre_negocio: str) -> Cobro:
        """Devuelve el único enlace de un cobro en espera (spec 007, RF-002, RF-059, RF-073)."""
        if cobro.canal != "celular":
            raise HTTPException(409, "Este cobro es con QR; no lleva enlace")
        async with self._candados_enlace.setdefault(cobro.id, asyncio.Lock()):
            if cobro.estado(self._reloj.ahora()) != PENDIENTE:
                raise HTTPException(409, "Este cobro ya no está en espera. Crea uno nuevo.")
            if cobro.enlace_url is None:
                try:
                    await self._pedir_enlace(cobro)
                except (ErrorDeAlmacen, ErrorDeDatos) as error:
                    registrar_falla(error, cobro.id)
                    raise HTTPException(503, _GUARDAR) from None
                await self._mensajero.avisar(cobro, nombre_negocio, con_enlace=True)
        return cobro

    async def _pedir_enlace(self, cobro: Cobro) -> None:
        try:
            enlace = await self._pey.crear_enlace(cobro, self._origenes_web)
        except ErrorPey as error:
            _registrar_llamada(logging.WARNING, "pey no creó el enlace", cobro, error.request_id)
            if error.tipo == "sin origen HTTPS":
                raise HTTPException(503, error.mensaje) from None
            if error.tipo == "sin llave":
                raise HTTPException(503, _LLAVE_AUSENTE) from None
            if error.estado == 503:
                raise HTTPException(503, _MANTENIMIENTO) from None
            raise HTTPException(
                502, "No se pudo crear el enlace con pey. Intenta de nuevo."
            ) from None

        _registrar_llamada(logging.INFO, "Enlace creado", cobro, enlace.request_id)
        await self._cobros.vincular_enlace(cobro, enlace.id, enlace.url)

    async def _resolver_push_fallido(self, cobro: Cobro, error: ErrorPey) -> JSONResponse:
        _registrar_llamada(logging.WARNING, "pey no confirmó el push", cobro, error.request_id)
        rechazo = 400 <= error.estado < 500
        if rechazo or error.tipo == "sin llave" or error.estado == 503:
            await self._cobros.descartar(cobro)
        else:
            await self._cobros.cancelar_dudoso(cobro, self._reloj.ahora())

        if error.tipo == "sin llave":
            raise HTTPException(503, _LLAVE_AUSENTE) from None
        if error.estado == 503:
            raise HTTPException(503, _MANTENIMIENTO) from None
        if error.estado in (401, 403):
            detalle = _LLAVE_RECHAZADA
        elif error.estado == 429:
            detalle = "pey está ocupado. Intenta de nuevo en un minuto."
        elif rechazo:
            detalle = "No se pudo enviar el cobro a ese celular."
        else:
            detalle = "No se pudo confirmar el envío con pey. Intenta de nuevo."
        # Con la llave rechazada o pey ocupado, el enlace fallaría igual (contrato §5).
        puede_usar_enlace = rechazo and error.estado not in (401, 403, 429)
        return JSONResponse(
            status_code=502, content={"detail": detalle, "puede_usar_enlace": puede_usar_enlace}
        )
