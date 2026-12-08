"""WhatsApp Cloud API y webhook firmado de Meta (spec 007, F5)."""

import asyncio
import hashlib
import hmac
import logging
import re
from collections.abc import Iterator
from contextvars import ContextVar
from dataclasses import dataclass, field
from types import EllipsisType
from typing import Literal
from weakref import WeakValueDictionary

import httpx

from app.almacen import Almacen, ErrorDeAlmacen, ErrorDeDatos, registrar_falla
from app.cobros import Cobro, Pago, RepositorioCobros
from app.config import Configuracion
from app.eventos import Difusor, LimitePorIp
from app.reloj import Reloj

registro = logging.getLogger("pago_facil")
RUTA_WEBHOOK = "/webhooks/whatsapp"
# Con los 10 s de pey, el cobro con aviso contesta antes de los 15 s de la web (TK-16).
ESPERA_META_SEGUNDOS = 3.0
_en_meta = ContextVar("en_whatsapp_cloud_api", default=False)


def _ocultar_consulta_del_webhook(registro_http: logging.LogRecord) -> bool:
    argumentos = registro_http.args
    if isinstance(argumentos, tuple) and len(argumentos) == 5:
        origen, metodo, ruta, version, estado = argumentos
        if isinstance(ruta, str):
            camino = ruta.partition("?")[0]
            if camino.rstrip("/") == RUTA_WEBHOOK:
                registro_http.args = (origen, metodo, camino, version, estado)
    return True


def proteger_registros_whatsapp() -> None:
    """Oculta la consulta de verificación y la URL de salida a Meta (spec 007, RF-053)."""
    logging.getLogger("uvicorn.access").addFilter(_ocultar_consulta_del_webhook)
    logging.getLogger("httpx").addFilter(_fuera_de_meta)


def _fuera_de_meta(_registro_http: logging.LogRecord) -> bool:
    return not _en_meta.get()


def firma_valida(cuerpo: bytes, encabezado: str, secreto: str) -> bool:
    """Compara la firma de Meta sobre los bytes originales (spec 007, RF-013)."""
    if not secreto or not encabezado:
        return False
    digest = hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(encabezado.encode(), f"sha256={digest}".encode())


def normalizar_wa_id(wa_id: object) -> str | None:
    """Recupera los diez dígitos de un identificador mexicano (spec 007, RF-016, R-7)."""
    if not isinstance(wa_id, str):
        return None
    encontrado = re.fullmatch(r"521?([0-9]{10})", wa_id)
    return encontrado[1] if encontrado else None


class ErrorWhatsApp(Exception):
    """Falla de envío que conserva solo el código de Meta (spec 007, RF-023, RF-053)."""

    def __init__(self, codigo: int | None = None) -> None:
        self.codigo = codigo
        super().__init__("No se pudo mandar el mensaje por WhatsApp")


class ClienteWhatsApp:
    """Manda texto o plantillas por WhatsApp Cloud API (spec 007, RF-019 a RF-025, RF-053)."""

    def __init__(
        self,
        config: Configuracion,
        cliente: httpx.AsyncClient | None = None,
        espera_segundos: float = ESPERA_META_SEGUNDOS,
    ) -> None:
        self._config = config
        self._cliente = cliente
        self._espera = espera_segundos

    async def cerrar(self) -> None:
        """Suelta el cliente de WhatsApp al apagar el servidor (spec 007, F5)."""
        if self._cliente is not None:
            await self._cliente.aclose()

    async def mandar_texto(self, celular: str, texto: str) -> str:
        """Manda texto libre y devuelve el identificador de Meta (spec 007, RF-015, RF-021)."""
        return await self._mandar(celular, "text", {"body": texto})

    async def mandar_plantilla(self, celular: str, nombre: str, parametros: tuple[str, ...]) -> str:
        """Envía los parámetros de la plantilla en su orden (spec 007, RF-022, R-6, TK-3)."""
        argumentos = [{"type": "text", "text": " ".join(p.split())} for p in parametros]
        return await self._mandar(
            celular,
            "template",
            {
                "name": nombre,
                "language": {"code": self._config.whatsapp_idioma},
                "components": [{"type": "body", "parameters": argumentos}],
            },
        )

    async def _mandar(self, celular: str, tipo: str, contenido: dict) -> str:
        if not self._config.whatsapp_configurado:
            raise ErrorWhatsApp()
        if self._cliente is None:
            self._cliente = httpx.AsyncClient()
        base = self._config.whatsapp_api_base_url.rstrip("/")
        url = f"{base}/{self._config.whatsapp_phone_number_id}/messages"
        token = self._config.whatsapp_token.get_secret_value()
        marca = _en_meta.set(True)
        try:
            # El tiempo de httpx cuenta por fase; este límite cubre la llamada completa.
            async with asyncio.timeout(self._espera):
                respuesta = await self._cliente.post(
                    url,
                    headers={"Authorization": f"Bearer {token}"},
                    json={
                        "messaging_product": "whatsapp",
                        "to": f"52{celular}",
                        "type": tipo,
                        tipo: contenido,
                    },
                    timeout=self._espera,
                    follow_redirects=False,
                )
                datos = respuesta.json()
        except (TimeoutError, httpx.HTTPError, httpx.InvalidURL, ValueError):
            raise ErrorWhatsApp() from None
        finally:
            _en_meta.reset(marca)

        if isinstance(datos, dict):
            error = datos.get("error")
            if isinstance(error, dict) and type(error.get("code")) is int:
                raise ErrorWhatsApp(error["code"])
            mensajes = datos.get("messages")
            if respuesta.status_code == 200 and isinstance(mensajes, list) and mensajes:
                primero = mensajes[0]
                wamid = primero.get("id") if isinstance(primero, dict) else None
                if isinstance(wamid, str) and wamid:
                    return wamid
        raise ErrorWhatsApp()


_RESPUESTA_FIJA = (
    "Hola. Este número envía los cobros de los negocios que usan PAGO FÁCIL. "
    "Si tienes una duda sobre un cobro, escríbele directo al negocio."
)
_Campo = Literal["aviso", "confirmacion"]


def _registrar_fallo(codigo: int | None, celular: str, cobro_id: str | None = None) -> None:
    nivel = logging.ERROR if codigo == 190 else logging.WARNING
    detalle = (
        "Configuración de WhatsApp rechazada" if codigo == 190 else "Mensaje de WhatsApp fallido"
    )
    registro.log(
        nivel, "%s cobro=%s codigo=%s celular_ultimos4=%s", detalle, cobro_id, codigo, celular[-4:]
    )


def _objetos_de(datos: object, campo: str) -> Iterator[dict]:
    if isinstance(datos, dict):
        lista = datos.get(campo)
        if isinstance(lista, list):
            yield from (elemento for elemento in lista if isinstance(elemento, dict))


@dataclass(frozen=True)
class MensajeEntrante:
    """Campos interpretados de un mensaje firmado (spec 007, RF-014, RF-016, RF-018)."""

    wamid: str
    celular: str
    momento: int
    texto: str = field(repr=False)


def interpretar_mensaje(datos: dict) -> MensajeEntrante | None:
    """Interpreta el remitente y recorta el texto en memoria (spec 007, RF-016, RF-018)."""
    wamid = datos.get("id")
    celular = normalizar_wa_id(datos.get("from"))
    if celular is None:
        registro.warning("Remitente de WhatsApp con formato inválido")
        return None
    segundos = datos.get("timestamp")
    if not isinstance(wamid, str) or not wamid or not isinstance(segundos, str):
        return None
    # El límite superior permite convertir segundos Unix a fecha en ambos almacenes.
    if re.fullmatch(r"[0-9]{1,12}", segundos) is None or int(segundos) > 253402300799:
        return None
    texto = datos.get("text")
    cuerpo = texto.get("body") if isinstance(texto, dict) else None
    return MensajeEntrante(
        wamid, celular, int(segundos), cuerpo[:1000] if isinstance(cuerpo, str) else ""
    )


class MensajeroWhatsApp:
    """Guarda el estado de los mensajes y lo publica en el canal (spec 007, RF-023, RF-025)."""

    def __init__(
        self,
        config: Configuracion,
        cliente: ClienteWhatsApp,
        almacen: Almacen,
        difusor: Difusor,
        reloj: Reloj,
    ) -> None:
        self._config = config
        self._cliente = cliente
        self._almacen = almacen
        self._difusor = difusor
        self._reloj = reloj
        self._candados: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()
        self._envios: set[asyncio.Task[None]] = set()

    async def avisar(self, cobro: Cobro, negocio: str, *, con_enlace: bool = False) -> None:
        """Avisa del push aceptado o del enlace guardado (spec 007, RF-019, RF-027, RF-063)."""
        if not cobro.avisar_whatsapp or cobro.celular is None or cobro.monto is None:
            return
        monto = f"${cobro.monto:.2f}"
        concepto = cobro.concepto
        if con_enlace:
            enlace = cobro.enlace_url
            if enlace is None:
                return
            texto = f"{negocio} te envió un enlace para pagar {monto} por {concepto}: {enlace}"
            plantilla = self._config.whatsapp_plantilla_enlace
            parametros = (negocio, monto, concepto, enlace)
        else:
            texto = (
                f"{negocio} te envió un cobro de {monto} por {concepto}. "
                "Acéptalo en la app de tu banco, en CoDi."
            )
            plantilla = self._config.whatsapp_plantilla_aviso
            parametros = (negocio, monto, concepto)
        await self._enviar(cobro, cobro.celular, "aviso", texto, plantilla, parametros)

    async def al_pagar(self, cobro: Cobro, pago: Pago) -> None:
        """Programa la confirmación del primer pago (spec 007, RF-024 a RF-026, DP-8)."""
        if not cobro.avisar_whatsapp or pago.numero != 1 or cobro.negocio_id is None:
            return
        # El aviso de pago a la web no espera a la red de Meta.
        envio = asyncio.create_task(self._confirmar_al_cliente(cobro, pago, cobro.negocio_id))
        self._envios.add(envio)
        envio.add_done_callback(self._envios.discard)

    async def esperar_envios(self) -> None:
        """Completa los envíos en curso antes de cerrar sus clientes (spec 007, RF-024)."""
        if self._envios:
            await asyncio.gather(*self._envios)

    async def _confirmar_al_cliente(self, cobro: Cobro, pago: Pago, negocio_id: str) -> None:
        try:
            cuenta = await self._almacen.cuenta_por_id(negocio_id)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error, cobro.id)
            cuenta = None
        if cuenta is None:
            await self._guardar_resultado(cobro, "confirmacion", None)
            return
        await self.confirmar(cobro, pago, cuenta.nombre)

    async def confirmar(self, cobro: Cobro, pago: Pago, negocio: str) -> None:
        """Envía la confirmación con el importe recibido (spec 007, RF-024, RF-025)."""
        if cobro.celular is None:
            return
        monto = f"${pago.monto_recibido:.2f}"
        await self._enviar(
            cobro,
            cobro.celular,
            "confirmacion",
            f"✅ Recibimos tu pago de {monto} en {negocio}. ¡Gracias!",
            self._config.whatsapp_plantilla_confirmacion,
            (monto, negocio),
        )

    async def _enviar(
        self,
        cobro: Cobro,
        celular: str,
        campo: _Campo,
        texto: str,
        plantilla: str,
        parametros: tuple[str, ...],
    ) -> None:
        wamid = None
        if self._config.whatsapp_configurado:
            try:
                ultimo = await self._almacen.ultimo_mensaje(celular)
                if ultimo is not None and self._reloj.ahora() - ultimo < 86_400:
                    wamid = await self._cliente.mandar_texto(celular, texto)
                else:
                    wamid = await self._cliente.mandar_plantilla(celular, plantilla, parametros)
            except ErrorWhatsApp as error:
                _registrar_fallo(error.codigo, celular, cobro.id)
            except (ErrorDeAlmacen, ErrorDeDatos) as error:
                registrar_falla(error, cobro.id)
        await self._guardar_resultado(cobro, campo, wamid)

    async def _guardar_resultado(self, cobro: Cobro, campo: _Campo, wamid: str | None) -> None:
        estado = "enviado" if wamid is not None else "no_llego"
        async with self._candados.setdefault(cobro.id, asyncio.Lock()):
            try:
                await self._guardar_estado(cobro, campo, estado, wamid)
            except (ErrorDeAlmacen, ErrorDeDatos) as error:
                registrar_falla(error, cobro.id)

    async def registrar_fallo(self, cobro: Cobro, wamid: str, codigo: int | None) -> None:
        """Marca el fallo si el id sigue vinculado al cobro (spec 007, RF-023, RF-025)."""
        async with self._candados.setdefault(cobro.id, asyncio.Lock()):
            if wamid == cobro.whatsapp_aviso_id and cobro.whatsapp_aviso == "enviado":
                await self._guardar_estado(cobro, "aviso", "no_llego")
            elif (
                wamid == cobro.whatsapp_confirmacion_id and cobro.whatsapp_confirmacion == "enviado"
            ):
                await self._guardar_estado(cobro, "confirmacion", "no_llego")
            else:
                return
            _registrar_fallo(codigo, cobro.celular or "", cobro.id)

    async def _guardar_estado(
        self,
        cobro: Cobro,
        campo: _Campo,
        estado: str,
        wamid: str | None | EllipsisType = ...,
    ) -> None:
        if campo == "aviso":
            anterior = cobro.whatsapp_aviso
            await self._almacen.guardar_estado_whatsapp(cobro, aviso=estado, aviso_id=wamid)
            cobro.whatsapp_aviso = estado
            if wamid is not ...:
                cobro.whatsapp_aviso_id = wamid
        else:
            anterior = cobro.whatsapp_confirmacion
            await self._almacen.guardar_estado_whatsapp(
                cobro, confirmacion=estado, confirmacion_id=wamid
            )
            cobro.whatsapp_confirmacion = estado
            if wamid is not ...:
                cobro.whatsapp_confirmacion_id = wamid
        if estado != anterior:
            self._difusor.publicar(cobro.id, "whatsapp", cobro.publico())


class WebhookWhatsApp:
    """Procesa mensajes y estados de paquetes ya firmados (spec 007, RF-014 a RF-018)."""

    def __init__(
        self,
        cliente: ClienteWhatsApp,
        almacen: Almacen,
        cobros: RepositorioCobros,
        mensajero: MensajeroWhatsApp,
        reloj: Reloj,
    ) -> None:
        self._cliente = cliente
        self._almacen = almacen
        self._cobros = cobros
        self._mensajero = mensajero
        self._limite = LimitePorIp(20, reloj)

    async def procesar(self, datos: object) -> None:
        """Contesta mensajes nuevos y aplica fallos de entrega (spec 007, RF-014, RF-023)."""
        for entrada in _objetos_de(datos, "entry"):
            for cambio in _objetos_de(entrada, "changes"):
                valor = cambio.get("value")
                for mensaje in _objetos_de(valor, "messages"):
                    await self._responder(mensaje)
                for estado in _objetos_de(valor, "statuses"):
                    await self._aplicar_estado(estado)

    async def _responder(self, datos: dict) -> None:
        wamid = datos.get("id")
        if isinstance(wamid, str) and wamid and await self._almacen.aviso_visto(wamid):
            return
        mensaje = interpretar_mensaje(datos)
        if mensaje is None:
            return
        await self._almacen.guardar_contacto(mensaje.celular, mensaje.momento)
        # El INSERT decide quién contesta si llegan dos reenvíos a la vez.
        if not await self._almacen.guardar_aviso(mensaje.wamid, "whatsapp.mensaje"):
            return
        if not self._limite.permitir(mensaje.celular):
            return
        try:
            await self._cliente.mandar_texto(mensaje.celular, _RESPUESTA_FIJA)
        except ErrorWhatsApp as error:
            _registrar_fallo(error.codigo, mensaje.celular)

    async def _aplicar_estado(self, estado: dict) -> None:
        wamid = estado.get("id")
        if estado.get("status") != "failed" or not isinstance(wamid, str) or not wamid:
            return
        encontrado = await self._almacen.cargar_por_whatsapp_id(wamid)
        if encontrado is None:
            return
        cobro = await self._cobros.obtener(encontrado.id)
        if cobro is not None:
            codigo = next(
                (
                    error["code"]
                    for error in _objetos_de(estado, "errors")
                    if type(error.get("code")) is int
                ),
                None,
            )
            await self._mensajero.registrar_fallo(cobro, wamid, codigo)
