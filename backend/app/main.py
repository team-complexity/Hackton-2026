"""API de PAGO FÁCIL: crea cobros CoDi con pey y avisa a la web cuando se pagan."""

import asyncio
import hashlib
import hmac
import json
import logging
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, field_validator
from standardwebhooks.webhooks import Webhook, WebhookVerificationError
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.a_distancia import CobrosADistancia, leer_solicitud_al_celular
from app.almacen import (
    Almacen,
    AlmacenEnMemoria,
    Cuenta,
    ErrorDeAlmacen,
    ErrorDeDatos,
    registrar_falla,
)
from app.almacen_postgres import AlmacenPostgres
from app.autenticacion import (
    HASH_CONTRASENA_FALSO,
    contrasena_valida,
    correo_valido,
    hash_contrasena,
    hash_token,
    normalizar_correo,
    nuevo_token_sesion,
    verificar_contrasena,
)
from app.avisos import TopeDeCuerpo, incluir_avisos
from app.canal import flujo_de_avisos
from app.cobros import Cobro, NoSePuedeCancelar, RepositorioCobros
from app.config import RAIZ_BACKEND, Configuracion, obtener_configuracion
from app.cupones import incluir_cupones
from app.entregas import incluir_entregas
from app.eventos import Difusor, LimiteDeCanales, LimitePorIp
from app.historial import incluir_historial
from app.notificaciones import Mensajero, Notificador
from app.origen import OrigenEnPosts
from app.pey import ClientePey, ErrorPey
from app.reloj import Reloj
from app.respaldo import ConsultaDeRespaldo
from app.tareas import (
    EVENTO_ENLACE,
    EVENTO_PUSH_PAGADO,
    EVENTO_QR_PAGADO,
    AvisoDePey,
    LatidoDeConciliacion,
    PagoDeAviso,
    ReintentosDeAvisos,
    correr_tareas,
)
from app.topes import LimiteDiarioPorIp
from app.validacion_cobros import leer_solicitud
from app.whatsapp import (
    RUTA_WEBHOOK,
    ClienteWhatsApp,
    MensajeroWhatsApp,
    WebhookWhatsApp,
    firma_valida,
    proteger_registros_whatsapp,
)

registro = logging.getLogger("pago_facil")
_registro_listo = False

MENSAJE_GUARDAR = "No se pudo guardar el cobro. Intenta de nuevo en un momento."
MENSAJE_CONSULTAR = "No se pudo consultar el cobro. Intenta de nuevo."
MENSAJE_CANCELAR = "No se pudo cancelar el cobro. Intenta de nuevo."
MENSAJE_AVISO_PENDIENTE = "No se pudo registrar el aviso. Se reintentará."
MENSAJE_AVISO_INVALIDO = "Aviso con datos no válidos"
AVISO_SIN_BASE = "Sin DATABASE_URL: los cobros se guardan en memoria"
CACHE_SALUD_SEGUNDOS = 10
NOMBRE_COOKIE_SESION = "pago_facil_sesion"
DURACION_SESION_SEGUNDOS = 14 * 24 * 60 * 60
MENSAJE_SIN_SESION = "Inicia sesión para continuar"


class RegistroEntrada(BaseModel):
    """Datos para crear una cuenta de negocio nueva (issue #24)."""

    model_config = ConfigDict(extra="forbid")

    nombre: str
    correo: str
    contrasena: str

    @field_validator("nombre")
    @classmethod
    def validar_nombre(cls, valor: str) -> str:
        limpio = " ".join(valor.split())
        if not 2 <= len(limpio) <= 80 or any(not caracter.isprintable() for caracter in limpio):
            raise ValueError("nombre")
        return limpio

    @field_validator("correo")
    @classmethod
    def validar_correo(cls, valor: str) -> str:
        limpio = normalizar_correo(valor)
        if not correo_valido(limpio):
            raise ValueError("correo")
        return limpio

    @field_validator("contrasena")
    @classmethod
    def validar_contrasena(cls, valor: str) -> str:
        if not contrasena_valida(valor):
            raise ValueError("contrasena")
        return valor


class InicioSesionEntrada(BaseModel):
    """Credenciales para verificar una cuenta e iniciar sesión (issue #24)."""

    model_config = ConfigDict(extra="forbid")

    correo: str
    contrasena: str

    @field_validator("correo")
    @classmethod
    def validar_correo(cls, valor: str) -> str:
        limpio = normalizar_correo(valor)
        if not correo_valido(limpio):
            raise ValueError("correo")
        return limpio

    @field_validator("contrasena")
    @classmethod
    def validar_contrasena(cls, valor: str) -> str:
        if not contrasena_valida(valor):
            raise ValueError("contrasena")
        return valor


def configurar_registros() -> None:
    """Deja `pago_facil` en INFO con un manejador de consola (spec 001, RF-039)."""
    global _registro_listo
    registro.setLevel(logging.INFO)
    if _registro_listo:
        return
    consola = logging.StreamHandler()
    consola.setLevel(logging.INFO)
    consola.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    registro.addHandler(consola)
    proteger_registros_whatsapp()
    _registro_listo = True
    registro.info("Registros de pago_facil activos")


def _importe_del_aviso(valor: object) -> Decimal | None:
    if isinstance(valor, bool) or valor is None:
        return None
    try:
        monto = Decimal(str(valor))
    except (InvalidOperation, ValueError):
        return None
    if not monto.is_finite():
        return None
    return monto


def _texto_de_pey(valor: object) -> str | None:
    return valor if isinstance(valor, str) and valor.strip() else None


def _pago_del_aviso(datos: object, tipo: str) -> PagoDeAviso:
    if not isinstance(datos, dict):
        raise ValueError(MENSAJE_AVISO_INVALIDO)
    transaccion_id = _texto_de_pey(datos.get("transactionId"))
    monto = _importe_del_aviso(datos.get("amount"))
    if transaccion_id is None or monto is None or monto <= 0:
        raise ValueError(MENSAJE_AVISO_INVALIDO)

    pagado = datos.get("datePaid")
    pagado_en = pagado if type(pagado) is int else None
    if tipo == EVENTO_ENLACE:
        desglose = datos.get("amountBreakdown")
        monto_base = (
            _importe_del_aviso(desglose.get("base")) if isinstance(desglose, dict) else None
        )
        metodo = datos.get("paymentMethod")
        if metodo not in ("CODI", "CARD"):
            raise ValueError(MENSAJE_AVISO_INVALIDO)
        return PagoDeAviso(transaccion_id, monto, pagado_en, monto_base, metodo)
    metodo = "CODI" if tipo == EVENTO_PUSH_PAGADO else None
    return PagoDeAviso(transaccion_id, monto, pagado_en, metodo=metodo)


def _aviso_de_pey(datos: dict) -> AvisoDePey:
    """Valida todos los pagos antes de consultar el almacén (spec 007, RF-006, RF-007)."""
    tipo = _texto_de_pey(datos.get("type")) or ""
    request_id = _texto_de_pey(datos.get("requestId"))
    if tipo == EVENTO_QR_PAGADO:
        pago = _pago_del_aviso(datos, tipo)
        return AvisoDePey(tipo, _texto_de_pey(datos.get("codiQrId")), None, request_id, (pago,))
    if tipo == EVENTO_PUSH_PAGADO:
        pago = _pago_del_aviso(datos, tipo)
        metadata = datos.get("metadata")
        externa = metadata.get("externalMetadata") if isinstance(metadata, dict) else None
        referencia = _texto_de_pey(externa.get("cobro_id")) if isinstance(externa, dict) else None
        return AvisoDePey(tipo, pago.transaccion_id, referencia, request_id, (pago,))
    if tipo == EVENTO_ENLACE and datos.get("status") == "PAID":
        transacciones = datos.get("transactions")
        if not isinstance(transacciones, list) or not transacciones:
            raise ValueError(MENSAJE_AVISO_INVALIDO)
        pagos = tuple(_pago_del_aviso(transaccion, tipo) for transaccion in transacciones)
        return AvisoDePey(
            tipo,
            _texto_de_pey(datos.get("paymentLinkId")),
            _texto_de_pey(datos.get("clientReferenceId")),
            request_id,
            pagos,
        )
    return AvisoDePey(tipo, None, None, request_id, ())


def _elegir_almacen(config: Configuracion, reloj: Reloj, almacen: Almacen | None) -> Almacen:
    """El que se inyecta, PostgreSQL si hay URL, o la memoria con aviso (spec 003, DP-16).

    Elegir no abre el pool: eso queda en el ciclo de vida (QT-8, CE-011).
    """
    if almacen is not None:
        return almacen
    if config.database_url.get_secret_value():
        return AlmacenPostgres(config.database_url, reloj)
    registro.warning(AVISO_SIN_BASE)
    return AlmacenEnMemoria(reloj=reloj)


def crear_app(
    config: Configuracion | None = None,
    cliente_pey: ClientePey | None = None,
    reloj: Reloj | None = None,
    almacen: Almacen | None = None,
    tareas_en_segundo_plano: bool = True,
    cliente_push: httpx.AsyncClient | None = None,
    cliente_whatsapp: httpx.AsyncClient | None = None,
) -> FastAPI:
    """Crea la API con reloj, almacén y la lista de reintentos (spec 003, RF-020, RF-048).

    Si `carpeta_web` tiene valor, entrega esa carpeta en `/` después de las rutas
    del API (spec 003, RF-024, RF-029). El pool solo se abre al arrancar.
    `cliente_push` permite inyectar el transporte de avisos (spec 005, RF-023, TK-7).
    `cliente_whatsapp` permite probar los envíos sin Meta real (spec 007, RF-019).
    """
    config = config or obtener_configuracion()
    configurar_registros()
    reloj_de_la_app = reloj or Reloj()

    cliente_final = cliente_pey or ClientePey(
        config.pey_api_base_url, config.pey_api_key.get_secret_value()
    )
    almacen_de_la_app = _elegir_almacen(config, reloj_de_la_app, almacen)
    cobros = RepositorioCobros(almacen_de_la_app, reloj_de_la_app, config.gracia_segundos)
    difusor = Difusor()
    cliente_meta = ClienteWhatsApp(config, cliente_whatsapp)
    mensajero_whatsapp = MensajeroWhatsApp(
        config, cliente_meta, almacen_de_la_app, difusor, reloj_de_la_app
    )
    a_distancia = CobrosADistancia(
        cobros, cliente_final, reloj_de_la_app, config.origenes_web, mensajero_whatsapp
    )
    webhook_de_meta = WebhookWhatsApp(
        cliente_meta, almacen_de_la_app, cobros, mensajero_whatsapp, reloj_de_la_app
    )
    consulta = ConsultaDeRespaldo(cliente_final, cobros, difusor, reloj_de_la_app)
    reintentos = ReintentosDeAvisos(cobros, consulta)
    latido = LatidoDeConciliacion(cobros, cliente_final, reloj_de_la_app, almacen_de_la_app)
    mensajero = None
    notificador = None
    if config.avisos_activos:
        mensajero = Mensajero(
            config.vapid_llave_privada.get_secret_value(),
            config.vapid_contacto,
            cliente_push,
        )
        notificador = Notificador(almacen_de_la_app, mensajero, reloj_de_la_app)
        cobros.agregar_oyente(notificador.al_pagar)
    cobros.agregar_oyente(mensajero_whatsapp.al_pagar)
    cache_salud: list[tuple[float, str] | None] = [None]

    @asynccontextmanager
    async def ciclo_de_vida(_app: FastAPI) -> AsyncIterator[None]:
        """Abre el almacén, corre reintentos y latido, y al apagar cancela (spec 003, RF-061)."""
        _app.state.pey = cliente_final
        async with AsyncExitStack() as cierre:
            cierre.push_async_callback(cliente_meta.cerrar)
            if mensajero is not None:
                cierre.push_async_callback(mensajero.cerrar)
            cierre.push_async_callback(cliente_final.cerrar)
            cierre.push_async_callback(almacen_de_la_app.cerrar)
            cierre.push_async_callback(mensajero_whatsapp.esperar_envios)
            if notificador is not None:
                cierre.push_async_callback(notificador.apagar)

            await almacen_de_la_app.abrir()
            if notificador is not None:
                await notificador.arrancar()
            tarea: asyncio.Task[None] | None = None
            if tareas_en_segundo_plano:
                tarea = asyncio.create_task(correr_tareas(reintentos, reloj_de_la_app, latido))
            try:
                yield
            finally:
                if tarea is not None:
                    tarea.cancel()
                    try:
                        await tarea
                    except asyncio.CancelledError:
                        pass

    app = FastAPI(title="PAGO FÁCIL", version="0.1.0", lifespan=ciclo_de_vida)

    app.state.reloj = reloj_de_la_app
    app.state.almacen = almacen_de_la_app
    app.state.cobros = cobros
    app.state.reintentos = reintentos
    app.state.latido = latido
    app.state.mensajero = mensajero
    app.state.notificador = notificador
    app.state.mensajero_whatsapp = mensajero_whatsapp
    # Por dentro de los dos: ProxyHeaders ajusta la petición y CORS responde el
    # preflight antes de este rechazo, que no llega a las rutas (spec 001, C-11).
    app.add_middleware(TopeDeCuerpo)
    app.add_middleware(OrigenEnPosts, origenes=config.origenes_web)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.origenes_web,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        allow_credentials=True,
    )
    # La IP del límite es la del cliente, no la del proxy del hosting (RF-034, R-5).
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=config.proxies_confiables)

    limite = LimitePorIp(config.limite_cobros_por_minuto, reloj_de_la_app)
    limite_acceso = LimitePorIp(12, reloj_de_la_app)
    limite_registros = LimiteDiarioPorIp(3, reloj_de_la_app)
    limite_canales = LimiteDeCanales(config.canales_por_ip)
    app.state.limite_canales = limite_canales

    async def cuenta_autenticada(
        request: Request, *, mensaje_vencida: str = "Tu sesión venció. Inicia sesión de nuevo."
    ) -> Cuenta:
        """Devuelve la cuenta de la sesión vigente.

        Lanza 401 si no hay cookie válida (issue #24).
        """
        token = request.cookies.get(NOMBRE_COOKIE_SESION)
        if not token:
            raise HTTPException(401, MENSAJE_SIN_SESION)
        try:
            cuenta = await almacen_de_la_app.cuenta_de_sesion(
                hash_token(token), reloj_de_la_app.ahora()
            )
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error)
            raise HTTPException(503, "No se pudo validar la sesión. Intenta de nuevo.") from None
        if cuenta is None:
            raise HTTPException(401, mensaje_vencida)
        return cuenta

    def limitar_cobros(request: Request) -> None:
        ip = request.client.host if request.client else "desconocida"
        if not limite.permitir(ip):
            raise HTTPException(429, "Demasiados cobros seguidos. Espera un minuto.")

    async def buscar_de_cuenta(cobro_id: str, cuenta: Cuenta, mensaje: str) -> Cobro:
        cobro = await buscar(cobro_id, mensaje)
        if cobro.negocio_id != cuenta.id:
            raise HTTPException(404, "Ese cobro no existe")
        return cobro

    def limitar_accesos(request: Request) -> str:
        ip = request.client.host if request.client else "desconocida"
        if not limite_acceso.permitir(ip):
            raise HTTPException(429, "Demasiados intentos. Espera un minuto e inténtalo otra vez.")
        return ip

    def atributos_cookie(request: Request) -> dict[str, bool | str]:
        origen = request.headers.get("origin")
        origen_url = urlsplit(origen) if origen else None
        mismo_sitio = origen_url is None or (
            origen_url.scheme == request.url.scheme and origen_url.hostname == request.url.hostname
        )
        return {
            "secure": request.url.scheme == "https" or not mismo_sitio,
            "samesite": "lax" if mismo_sitio else "none",
        }

    async def iniciar_sesion(
        cuenta: Cuenta, request: Request, response: JSONResponse | Response
    ) -> None:
        token = nuevo_token_sesion()
        expira_en = reloj_de_la_app.ahora() + DURACION_SESION_SEGUNDOS
        try:
            await almacen_de_la_app.guardar_sesion(hash_token(token), cuenta.id, expira_en)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error)
            raise HTTPException(503, "No se pudo iniciar la sesión. Intenta de nuevo.") from None
        response.set_cookie(
            NOMBRE_COOKIE_SESION,
            token,
            max_age=DURACION_SESION_SEGUNDOS,
            httponly=True,
            **atributos_cookie(request),
            path="/",
        )

    async def buscar(cobro_id: str, mensaje_falla: str) -> Cobro:
        try:
            cobro = await cobros.obtener(cobro_id)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error, cobro_id)
            raise HTTPException(503, mensaje_falla) from None
        if cobro is None:
            raise HTTPException(404, "Ese cobro no existe")
        return cobro

    async def base_de_datos() -> str:
        """«sin configurar», o si responde, guardado 10 s (spec 003, RF-023, DP-31)."""
        if not almacen_de_la_app.configurado:
            return "sin configurar"
        ahora = reloj_de_la_app.ahora()
        guardado = cache_salud[0]
        if guardado is not None and ahora - guardado[0] < CACHE_SALUD_SEGUNDOS:
            return guardado[1]
        try:
            viva = await almacen_de_la_app.responde(espera=2)
        except (ErrorDeAlmacen, ErrorDeDatos):
            viva = False
        valor = "responde" if viva else "no responde"
        cache_salud[0] = (ahora, valor)
        return valor

    @app.get("/salud")
    async def salud() -> dict:
        """Indicadores del servidor sin valores (spec 001, RF-038; spec 007, RF-055)."""
        return {
            "estado": "ok",
            "llave_pey": bool(config.pey_api_key.get_secret_value()),
            "secreto_aviso_pey": bool(config.pey_webhook_secret.get_secret_value()),
            "base_de_datos": await base_de_datos(),
            "whatsapp_configurado": config.whatsapp_configurado,
        }

    @app.exception_handler(RequestValidationError)
    async def errores_de_validacion(
        solicitud: Request, error: RequestValidationError
    ) -> JSONResponse:
        """Texto en español. En avisos el mensaje depende de la ruta (spec 001, RF-004; DP-17)."""
        path = solicitud.url.path
        if path == "/api/avisos/suscripcion":
            detalle = "La suscripción no es válida"
            campo = "cuerpo"
            errores = error.errors()
            if errores:
                loc = errores[0].get("loc") or ()
                if loc:
                    campo = str(loc[-1])
            registro.info("Suscripción rechazada motivo=%s", campo)
        elif path == "/api/avisos/prueba":
            detalle = "La solicitud no es válida"
        elif path.startswith("/api/auth/"):
            detalle = "Los datos de acceso no son válidos."
        elif path.startswith("/api/historial"):
            detalle = "Los filtros del historial no son válidos."
        else:
            detalle = "Los datos del cobro no son válidos."
        return JSONResponse(status_code=422, content={"detail": detalle})

    @app.post(
        "/api/auth/registro",
        status_code=201,
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {"application/json": {"schema": RegistroEntrada.model_json_schema()}},
            }
        },
    )
    async def registrar_cuenta(request: Request) -> JSONResponse:
        """Crea la cuenta gratuita con los dos topes de registro (spec 007, RF-069, RF-070)."""
        ip = limitar_accesos(request)
        async with limite_registros.registrar(ip):
            tipo, _, subtipo = (
                request.headers.get("content-type", "application/json")
                .partition(";")[0]
                .strip()
                .lower()
                .partition("/")
            )
            if tipo != "application" or (subtipo != "json" and not subtipo.endswith("+json")):
                raise HTTPException(422, "Los datos de acceso no son válidos.")
            try:
                datos = RegistroEntrada.model_validate(await request.json())
            except ValueError:
                raise HTTPException(422, "Los datos de acceso no son válidos.") from None
            cuenta = Cuenta(
                id=str(uuid4()),
                nombre=datos.nombre,
                correo=datos.correo,
                contrasena_hash=await asyncio.to_thread(hash_contrasena, datos.contrasena),
            )
            try:
                await almacen_de_la_app.crear_cuenta(cuenta)
            except ErrorDeDatos as error:
                if error.clase == "UniqueViolation":
                    raise HTTPException(409, "Ese correo ya tiene una cuenta") from None
                registrar_falla(error)
                raise HTTPException(503, "No se pudo crear la cuenta. Intenta de nuevo.") from None
            except ErrorDeAlmacen as error:
                registrar_falla(error)
                raise HTTPException(503, "No se pudo crear la cuenta. Intenta de nuevo.") from None
            respuesta = JSONResponse(status_code=201, content=cuenta.publico())
            respuesta.headers["Cache-Control"] = "no-store"
            await iniciar_sesion(cuenta, request, respuesta)
            return respuesta

    @app.post("/api/auth/iniciar-sesion")
    async def iniciar_sesion_cuenta(datos: InicioSesionEntrada, request: Request) -> JSONResponse:
        """Verifica correo y contraseña e inicia una sesión con cookie HttpOnly (issue #24)."""
        limitar_accesos(request)
        try:
            cuenta = await almacen_de_la_app.cuenta_por_correo(datos.correo)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error)
            raise HTTPException(503, "No se pudo validar el acceso. Intenta de nuevo.") from None
        almacenada = HASH_CONTRASENA_FALSO if cuenta is None else cuenta.contrasena_hash
        coincide = await asyncio.to_thread(verificar_contrasena, datos.contrasena, almacenada)
        if cuenta is None or not coincide:
            raise HTTPException(401, "Correo o contraseña incorrectos")
        respuesta = JSONResponse(content=cuenta.publico())
        respuesta.headers["Cache-Control"] = "no-store"
        await iniciar_sesion(cuenta, request, respuesta)
        return respuesta

    @app.get("/api/auth/sesion")
    async def ver_sesion(request: Request, response: Response) -> dict[str, str]:
        """Devuelve nombre y correo de la sesión vigente, o 401 si no hay sesión (issue #24)."""
        cuenta = await cuenta_autenticada(request)
        response.headers["Cache-Control"] = "no-store"
        return cuenta.publico()

    @app.post("/api/auth/cerrar-sesion", status_code=204)
    async def cerrar_sesion(request: Request) -> Response:
        """Revoca la sesión en el almacén y elimina la cookie del cliente (issue #24)."""
        token = request.cookies.get(NOMBRE_COOKIE_SESION)
        if token:
            try:
                await almacen_de_la_app.revocar_sesion(hash_token(token))
            except (ErrorDeAlmacen, ErrorDeDatos) as error:
                registrar_falla(error)
                raise HTTPException(503, "No se pudo cerrar la sesión. Intenta de nuevo.") from None
        respuesta = Response(status_code=204)
        respuesta.headers["Cache-Control"] = "no-store"
        respuesta.delete_cookie(
            NOMBRE_COOKIE_SESION,
            httponly=True,
            **atributos_cookie(request),
            path="/",
        )
        return respuesta

    @app.post("/api/cobros", status_code=201)
    async def crear_cobro(request: Request, response: Response) -> dict:
        """Crea un cobro y su QR en pey (spec 001, RF-001, RF-003, RF-006, RF-009, RF-010).

        La duración sale de la solicitud o del defecto de 10 minutos (spec 004, RF-001, RF-003).
        Si viene un dispositivo válido, se guarda solo su hash (spec 005, RF-018, RF-052).
        """
        cuenta = await cuenta_autenticada(request)
        monto, concepto, duracion, dispositivo = await leer_solicitud(
            request, config.monto_maximo, config.expiracion_segundos
        )
        limitar_cobros(request)

        dispositivo_hash = (
            None if dispositivo is None else hashlib.sha256(dispositivo.encode()).hexdigest()
        )
        cobro = cobros.nuevo(
            monto,
            concepto,
            duracion,
            ahora=app.state.reloj.ahora(),
            dispositivo_hash=dispositivo_hash,
            negocio_id=cuenta.id,
        )
        try:
            await cobros.guardar_nuevo(cobro)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error, cobro.id)
            raise HTTPException(503, MENSAJE_GUARDAR) from None
        try:
            # pey usa amount 0 cuando el cliente escribe la cantidad (RF-003).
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
            registro.error(
                "pey no creó el cobro %s (requestId=%s)",
                cobro.id,
                error.request_id,
            )
            if error.tipo == "sin llave":
                raise HTTPException(503, "El servidor no tiene configurada la llave de pey")
            if error.estado in (401, 403):
                raise HTTPException(502, "pey rechazó la llave del servidor")
            if error.estado == 503:
                raise HTTPException(
                    503, "pey está en mantenimiento. Intenta de nuevo en unos minutos."
                )
            raise HTTPException(502, "No se pudo crear el cobro con pey. Intenta de nuevo.")

        try:
            await cobros.vincular_qr(cobro, qr.id, qr.qr_string, qr.qr_image)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            # El cobro queda en la base sin QR: se suelta de la memoria (RF-013, TK-16).
            cobros.olvidar(cobro)
            registrar_falla(error, cobro.id)
            raise HTTPException(503, MENSAJE_GUARDAR) from None
        if qr.request_id:
            registro.info(
                "QR creado cobro=%s codi_qr_id=%s requestId=%s duracion_segundos=%s",
                cobro.id,
                qr.id,
                qr.request_id,
                cobro.duracion_segundos,
            )
        else:
            registro.info(
                "QR creado cobro=%s codi_qr_id=%s duracion_segundos=%s",
                cobro.id,
                qr.id,
                cobro.duracion_segundos,
            )
        response.headers["Cache-Control"] = "no-store"
        return cobro.publico(incluir_datos_a_distancia=False)

    @app.post("/api/cobros/celular", status_code=201, response_model=None)
    async def crear_cobro_celular(request: Request, response: Response) -> dict | JSONResponse:
        """Crea un cobro al celular (spec 007, RF-001, RF-062, RF-083)."""
        cuenta = await cuenta_autenticada(request, mensaje_vencida=MENSAJE_SIN_SESION)
        datos = await leer_solicitud_al_celular(request, config.monto_maximo, cuenta.nombre)
        limitar_cobros(request)
        resultado = await a_distancia.crear_cobro_al_celular(cuenta, datos)
        if isinstance(resultado, JSONResponse):
            return resultado
        response.headers["Cache-Control"] = "no-store"
        return resultado.publico()

    @app.post("/api/cobros/{cobro_id}/enlace")
    async def crear_enlace_de_cobro(cobro_id: str, request: Request, response: Response) -> dict:
        """Crea o devuelve el enlace de un cobro propio (spec 007, RF-002, RF-073)."""
        cuenta = await cuenta_autenticada(request, mensaje_vencida=MENSAJE_SIN_SESION)
        cobro = await buscar_de_cuenta(cobro_id, cuenta, MENSAJE_CONSULTAR)
        await a_distancia.crear_enlace(cobro, cuenta.nombre)
        response.headers["Cache-Control"] = "no-store"
        return cobro.publico()

    @app.get("/api/cobros/{cobro_id}")
    async def ver_cobro(cobro_id: str, request: Request, response: Response) -> dict:
        cuenta = await cuenta_autenticada(request)
        cobro = await buscar_de_cuenta(cobro_id, cuenta, MENSAJE_CONSULTAR)
        await consulta.consultar(cobro, intervalo_minimo=3)
        response.headers["Cache-Control"] = "no-store"
        return cobro.publico()

    @app.post("/api/cobros/{cobro_id}/cancelar")
    async def cancelar_cobro(cobro_id: str, request: Request, response: Response) -> dict:
        """Cancela un cobro pendiente y avisa por el canal (spec 001, RF-023; spec 003, RF-004)."""
        cuenta = await cuenta_autenticada(request)
        cobro = await buscar_de_cuenta(cobro_id, cuenta, MENSAJE_CANCELAR)
        try:
            await cobros.cancelar(cobro, app.state.reloj.ahora())
        except NoSePuedeCancelar:
            raise HTTPException(
                409, "Solo se puede cancelar un cobro que todavía no se paga ni vence"
            ) from None
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error, cobro_id)
            raise HTTPException(503, MENSAJE_CANCELAR) from None
        registro.info("Cobro cancelado cobro=%s", cobro.id)
        difusor.publicar(cobro.id, "cancelado", cobro.publico())
        response.headers["Cache-Control"] = "no-store"
        return cobro.publico()

    @app.get("/api/cobros/{cobro_id}/eventos")
    async def eventos_cobro(cobro_id: str, request: Request) -> StreamingResponse:
        """Sirve el canal si la IP todavía tiene lugar (spec 001, RF-028, RF-041)."""
        cuenta = await cuenta_autenticada(request)
        cobro = await buscar_de_cuenta(cobro_id, cuenta, MENSAJE_CONSULTAR)
        ip = request.client.host if request.client else "desconocida"
        if not limite_canales.ocupar(ip):
            raise HTTPException(
                429, "Tienes demasiadas pantallas abiertas. Cierra otras e intenta de nuevo."
            )

        async def flujo() -> AsyncIterator[str]:
            try:
                async for trozo in flujo_de_avisos(cobro, difusor, consulta, reloj_de_la_app):
                    yield trozo
            finally:
                limite_canales.liberar(ip)

        return StreamingResponse(
            flujo(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get(RUTA_WEBHOOK)
    async def verificar_webhook_whatsapp(request: Request) -> Response:
        """Devuelve el desafío de Meta al verificar el token (spec 007, RF-011, RF-012)."""
        esperado = config.whatsapp_verify_token.get_secret_value()
        recibido = request.query_params.get("hub.verify_token", "")
        desafio = request.query_params.get("hub.challenge")
        if (
            esperado
            and hmac.compare_digest(recibido.encode(), esperado.encode())
            and request.query_params.get("hub.mode") == "subscribe"
            and desafio is not None
        ):
            return PlainTextResponse(desafio)
        return Response(status_code=403)

    @app.post(RUTA_WEBHOOK)
    async def webhook_whatsapp(request: Request) -> Response:
        """Verifica los bytes originales antes de procesar el aviso (spec 007, RF-013 a RF-018)."""
        secreto = config.whatsapp_app_secret.get_secret_value()
        firma = request.headers.get("X-Hub-Signature-256", "")
        if not secreto or not firma or not firma_valida(await request.body(), firma, secreto):
            return Response(status_code=401)
        try:
            datos = await request.json()
        except (UnicodeDecodeError, json.JSONDecodeError):
            return Response(status_code=200)
        try:
            await webhook_de_meta.procesar(datos)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error)
            return Response(status_code=503)
        return Response(status_code=200)

    @app.post("/webhooks/pey")
    async def webhook_pey(request: Request) -> dict:
        """Recibe un aviso firmado. Si la base falla, el pago válido queda para reintentar.

        (spec 001, RF-011; spec 003, RF-048; spec 007, RF-006, RF-007, RF-075).
        """
        secreto = config.pey_webhook_secret.get_secret_value()
        if not secreto:
            registro.warning("Aviso rechazado")
            raise HTTPException(503, "El aviso de pey todavía no está configurado")
        cuerpo = await request.body()
        try:
            Webhook(secreto).verify(cuerpo, dict(request.headers))
        except WebhookVerificationError:
            registro.warning("Aviso rechazado")
            raise HTTPException(401, "Firma no válida") from None
        except json.JSONDecodeError:
            registro.warning("Aviso rechazado")
            raise HTTPException(400, MENSAJE_AVISO_INVALIDO) from None

        # Antes del webhook-id: si esa revisión falla, un pago válido igual se reintenta (TK-18).
        try:
            datos = json.loads(cuerpo)
            if not isinstance(datos, dict):
                raise ValueError(MENSAJE_AVISO_INVALIDO)
            aviso = _aviso_de_pey(datos)
        except ValueError:
            registro.warning("Aviso rechazado")
            raise HTTPException(400, MENSAJE_AVISO_INVALIDO) from None

        webhook_id = request.headers.get("webhook-id", "")
        try:
            procesado = await reintentos.procesar(webhook_id, aviso)
            return {"recibido": True, "procesado": procesado}
        except ErrorDeAlmacen:
            if aviso.pagos:
                reintentos.agregar_aviso(webhook_id, aviso)
            raise HTTPException(503, MENSAJE_AVISO_PENDIENTE) from None
        except ErrorDeDatos:
            raise HTTPException(400, MENSAJE_AVISO_INVALIDO) from None

    incluir_avisos(
        app,
        config,
        almacen_de_la_app,
        notificador,
        reloj_de_la_app,
        autenticar=cuenta_autenticada,
    )
    incluir_cupones(
        app,
        config,
        almacen_de_la_app,
        cobros,
        reloj_de_la_app,
        autenticar=cuenta_autenticada,
    )
    incluir_entregas(
        app,
        config,
        almacen_de_la_app,
        cobros,
        difusor,
        consulta,
        reloj_de_la_app,
        autenticar=cuenta_autenticada,
    )
    incluir_historial(app, almacen_de_la_app, reloj_de_la_app, autenticar=cuenta_autenticada)

    if config.carpeta_web:
        # Relativa a backend/, no a la carpeta desde la que arrancó uvicorn (DP-21).
        ruta_web = Path(config.carpeta_web)
        if not ruta_web.is_absolute():
            ruta_web = RAIZ_BACKEND / ruta_web
        app.mount("/", StaticFiles(directory=ruta_web, html=True), name="web")

    return app


app = crear_app()
