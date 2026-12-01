"""Rutas para activar avisos y pedir uno de prueba (spec 005, RF-008, RF-012 a RF-016)."""

import hashlib
import logging
import re
from collections.abc import Awaitable, Callable
from urllib.parse import urlsplit

from fastapi import APIRouter, FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, field_validator
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.almacen import Almacen, Cuenta, ErrorDeAlmacen, ErrorDeDatos
from app.config import Configuracion
from app.eventos import LimitePorIp
from app.notificaciones import Notificador
from app.reloj import Reloj

registro = logging.getLogger("pago_facil")

_TOPE_BYTES = 4096
_DISPOSITIVO = re.compile(r"^[A-Za-z0-9_-]{43}$")
_P256 = re.compile(r"^[A-Za-z0-9_-]{87}$")
_AUTH = re.compile(r"^[A-Za-z0-9_-]{22}$")
MENSAJE_SUSCRIPCION = "La suscripción no es válida"
MENSAJE_PRUEBA = "La solicitud no es válida"
MENSAJE_SIN_LLAVES = "Los avisos de pago no están configurados en el servidor"
MENSAJE_ACTIVAR = "No se pudieron activar los avisos. Intenta de nuevo."
MENSAJE_LIMITE = "Demasiados intentos. Espera un minuto."
MENSAJE_PRUEBA_LIMITE = "Espera un minuto para volver a probar"
MENSAJE_SIN_AVISO = "Activa los avisos de pago antes de probar"
MENSAJE_FALLA_PRUEBA = "No se pudo mandar el aviso de prueba. Intenta de nuevo."


def anfitrion_permitido(endpoint: str) -> bool:
    """https, sin userinfo ni puerto, y anfitrión de un servicio conocido (spec 005, DP-5)."""
    if len(endpoint) > 2048:
        return False
    partes = urlsplit(endpoint)
    if partes.scheme != "https" or partes.hostname is None:
        return False
    if partes.username is not None or partes.password is not None or partes.port is not None:
        return False
    host = partes.hostname
    return (
        host == "fcm.googleapis.com"
        or host == "updates.push.services.mozilla.com"
        or host.endswith(".push.apple.com")
        or host.endswith(".notify.windows.com")
    )


class _Llaves(BaseModel):
    model_config = ConfigDict(extra="ignore")
    p256dh: str
    auth: str

    @field_validator("p256dh")
    @classmethod
    def _p256dh(cls, valor: str) -> str:
        if _P256.fullmatch(valor) is None:
            raise ValueError("p256dh")
        return valor

    @field_validator("auth")
    @classmethod
    def _auth(cls, valor: str) -> str:
        if _AUTH.fullmatch(valor) is None:
            raise ValueError("auth")
        return valor


class _DatosSuscripcion(BaseModel):
    model_config = ConfigDict(extra="ignore")
    endpoint: str
    keys: _Llaves

    @field_validator("endpoint")
    @classmethod
    def _endpoint(cls, valor: str) -> str:
        if not anfitrion_permitido(valor):
            raise ValueError("endpoint")
        return valor


class SuscripcionEntrada(BaseModel):
    """Alta o confirmación de avisos (spec 005, RF-012, RF-048, DP-17)."""

    model_config = ConfigDict(extra="ignore")
    dispositivo: str
    suscripcion: _DatosSuscripcion

    @field_validator("dispositivo")
    @classmethod
    def _dispositivo(cls, valor: str) -> str:
        if _DISPOSITIVO.fullmatch(valor) is None:
            raise ValueError("dispositivo")
        return valor


class PruebaEntrada(BaseModel):
    """Petición del aviso de prueba (spec 005, RF-013, DP-17)."""

    model_config = ConfigDict(extra="ignore")
    dispositivo: str

    @field_validator("dispositivo")
    @classmethod
    def _dispositivo(cls, valor: str) -> str:
        if _DISPOSITIVO.fullmatch(valor) is None:
            raise ValueError("dispositivo")
        return valor


def _rechazo(detalle: str) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": detalle})


class TopeDeCuerpo:
    """Rechaza los POST de avisos de más de 4 KB (spec 005, DP-17)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        if path not in ("/api/avisos/suscripcion", "/api/avisos/prueba"):
            await self.app(scope, receive, send)
            return
        detalle = MENSAJE_SUSCRIPCION if path.endswith("suscripcion") else MENSAJE_PRUEBA
        anunciado = Headers(scope=scope).get("content-length")
        if anunciado is not None:
            try:
                if int(anunciado) > _TOPE_BYTES:
                    await _rechazo(detalle)(scope, receive, send)
                    return
            except ValueError:
                pass
        cuerpo = bytearray()
        while True:
            mensaje = await receive()
            if mensaje["type"] == "http.disconnect":
                return
            if mensaje["type"] != "http.request":
                continue
            cuerpo += mensaje.get("body", b"")
            if len(cuerpo) > _TOPE_BYTES:
                await _rechazo(detalle)(scope, receive, send)
                return
            if not mensaje.get("more_body", False):
                break
        entregado = False

        async def recibir() -> dict:
            nonlocal entregado
            if entregado:
                return {"type": "http.request", "body": b"", "more_body": False}
            entregado = True
            return {"type": "http.request", "body": bytes(cuerpo), "more_body": False}

        await self.app(scope, recibir, send)


def _ip(request: Request) -> str:
    return request.client.host if request.client else "desconocida"


def _huella(dispositivo: str) -> str:
    return hashlib.sha256(dispositivo.encode()).hexdigest()


def incluir_avisos(
    app: FastAPI,
    config: Configuracion,
    almacen: Almacen,
    notificador: Notificador | None,
    reloj: Reloj,
    autenticar: Callable[[Request], Awaitable[Cuenta]] | None = None,
) -> None:
    """Agrega las tres rutas. Sin llaves responden 503 (spec 005, RF-047, RF-048)."""
    limite_suscripcion = LimitePorIp(10, reloj)
    limite_prueba_ip = LimitePorIp(10, reloj)
    limite_prueba_dispositivo = LimitePorIp(3, reloj)
    router = APIRouter()

    @router.get("/api/avisos/llave")
    async def llave() -> dict:
        """La llave pública, nunca la privada ni el contacto (spec 005, RF-047)."""
        if not config.avisos_activos:
            raise HTTPException(503, MENSAJE_SIN_LLAVES)
        return {"llave_publica": config.vapid_llave_publica}

    @router.post("/api/avisos/suscripcion")
    async def suscripcion(entrada: SuscripcionEntrada, request: Request) -> dict:
        """Guarda o confirma la suscripción del dispositivo (spec 005, RF-012, RF-049)."""
        if autenticar is not None:
            await autenticar(request)
        if not config.avisos_activos:
            raise HTTPException(503, MENSAJE_ACTIVAR)
        if not limite_suscripcion.permitir(_ip(request)):
            raise HTTPException(429, MENSAJE_LIMITE)
        huella = _huella(entrada.dispositivo)
        try:
            await almacen.guardar_dispositivo(
                huella,
                entrada.suscripcion.endpoint,
                entrada.suscripcion.keys.p256dh,
                entrada.suscripcion.keys.auth,
                reloj.ahora(),
            )
        except (ErrorDeAlmacen, ErrorDeDatos):
            registro.error("Suscripción rechazada motivo=almacen")
            raise HTTPException(503, MENSAJE_ACTIVAR) from None
        registro.info("Suscripción registrada")
        return {"activo": True}

    @router.post("/api/avisos/prueba", status_code=202)
    async def prueba(entrada: PruebaEntrada, request: Request) -> dict:
        """Programa un aviso de prueba solo para ese dispositivo (spec 005, RF-013 a RF-016)."""
        if autenticar is not None:
            await autenticar(request)
        if not config.avisos_activos or notificador is None:
            raise HTTPException(503, MENSAJE_SIN_LLAVES)
        if not limite_prueba_ip.permitir(_ip(request)):
            raise HTTPException(429, MENSAJE_PRUEBA_LIMITE)
        huella = _huella(entrada.dispositivo)
        if not limite_prueba_dispositivo.permitir(huella):
            raise HTTPException(429, MENSAJE_PRUEBA_LIMITE)
        try:
            suscripcion = await almacen.dispositivo_vigente(huella)
        except (ErrorDeAlmacen, ErrorDeDatos):
            registro.error("No se pudo consultar la suscripción para el aviso de prueba")
            raise HTTPException(503, MENSAJE_FALLA_PRUEBA) from None
        if suscripcion is None:
            raise HTTPException(404, MENSAJE_SIN_AVISO)
        notificador.programar_prueba(suscripcion)
        return {"enviado": True}

    app.include_router(router)
