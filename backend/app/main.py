"""API de PAGO FÁCIL: crea cobros CoDi con pey y avisa a la web cuando se pagan."""

import asyncio
import hashlib
import json
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, field_validator
from standardwebhooks.webhooks import Webhook, WebhookVerificationError
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.almacen import (
    Almacen,
    AlmacenEnMemoria,
    Cuenta,
    CuentaBancaria,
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
from app.eventos import Difusor, LimiteDeCanales, LimitePorIp
from app.notificaciones import Mensajero, Notificador
from app.origen import OrigenEnPosts
from app.pey import ClientePey, ErrorPey
from app.reloj import Reloj
from app.respaldo import ConsultaDeRespaldo
from app.tareas import EVENTO_QR_PAGADO, LatidoDeConciliacion, ReintentosDeAvisos, correr_tareas

registro = logging.getLogger("pago_facil")
_registro_listo = False

MENSAJE_MONTO = "Escribe un monto mayor a $0 con máximo 2 decimales"
MENSAJE_CONCEPTO_LARGO = "El concepto puede tener máximo 40 letras"
MENSAJE_CONCEPTO_RARO = "El concepto tiene caracteres no válidos"
MENSAJE_GUARDAR = "No se pudo guardar el cobro. Intenta de nuevo en un momento."
MENSAJE_CONSULTAR = "No se pudo consultar el cobro. Intenta de nuevo."
MENSAJE_CANCELAR = "No se pudo cancelar el cobro. Intenta de nuevo."
MENSAJE_AVISO_PENDIENTE = "No se pudo registrar el aviso. Se reintentará."
MENSAJE_AVISO_INVALIDO = "Aviso con datos no válidos"
MENSAJE_DURACION = "Elige una duración entre 6 minutos y 24 horas, o sin vencimiento"
MENSAJE_DISPOSITIVO = "No se pudo identificar este dispositivo. Recarga la página."
_DISPOSITIVO = re.compile(r"^[A-Za-z0-9_-]{43}$")
AVISO_SIN_BASE = "Sin DATABASE_URL: los cobros se guardan en memoria"
DURACION_MINIMA_SEGUNDOS = 360
DURACION_MAXIMA_SEGUNDOS = 86_400
CACHE_SALUD_SEGUNDOS = 10
NOMBRE_COOKIE_SESION = "pago_facil_sesion"
DURACION_SESION_SEGUNDOS = 14 * 24 * 60 * 60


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


class CuentaBancariaEntrada(BaseModel):
    """Datos transitorios para registrar una cuenta propia en pey (spec 010)."""

    model_config = ConfigDict(extra="forbid")

    alias: str
    banco: str
    nombre_titular: str
    clabe: str
    tipo_titular: str

    @field_validator("alias", "banco")
    @classmethod
    def validar_texto_corto(cls, valor: str) -> str:
        limpio = " ".join(valor.split())
        if not 1 <= len(limpio) <= 80 or any(not caracter.isprintable() for caracter in limpio):
            raise ValueError("texto")
        return limpio

    @field_validator("nombre_titular")
    @classmethod
    def validar_nombre_titular(cls, valor: str) -> str:
        limpio = " ".join(valor.split())
        if not 1 <= len(limpio) <= 255 or any(not caracter.isprintable() for caracter in limpio):
            raise ValueError("nombre_titular")
        return limpio

    @field_validator("clabe")
    @classmethod
    def validar_clabe(cls, valor: str) -> str:
        if not re.fullmatch(r"[0-9]{18}", valor):
            raise ValueError("clabe")
        suma = sum(int(digito) * (3, 7, 1)[indice % 3] for indice, digito in enumerate(valor[:17]))
        if (10 - suma % 10) % 10 != int(valor[-1]):
            raise ValueError("clabe")
        return valor

    @field_validator("tipo_titular")
    @classmethod
    def validar_tipo_titular(cls, valor: str) -> str:
        if valor not in {"BUSINESS", "PERSON"}:
            raise ValueError("tipo_titular")
        return valor


def validar_monto(valor: object, maximo: Decimal) -> Decimal | None:
    """Monto fijo, o None si el cobro es de monto libre (spec 001, RF-002, RF-003, RF-004).

    None, ausente y 0 dejan que el cliente escriba la cantidad. Negativo, texto
    y más de 2 decimales se rechazan.
    """
    if isinstance(valor, bool):
        raise HTTPException(422, MENSAJE_MONTO)
    if valor is None:
        return None
    if isinstance(valor, str):
        try:
            monto = Decimal(valor)
        except InvalidOperation:
            raise HTTPException(422, MENSAJE_MONTO) from None
    elif isinstance(valor, Decimal):
        monto = valor
    elif isinstance(valor, int):
        monto = Decimal(valor)
    elif isinstance(valor, float):
        monto = Decimal(str(valor))
    else:
        raise HTTPException(422, MENSAJE_MONTO)
    exponente = monto.as_tuple().exponent
    if isinstance(exponente, str) or exponente < -2 or not monto.is_finite():
        raise HTTPException(422, MENSAJE_MONTO)
    if monto == 0:
        return None
    if monto > maximo:
        raise HTTPException(422, f"El monto máximo de la demo es ${maximo}")
    if monto < 0:
        raise HTTPException(422, MENSAJE_MONTO)
    return monto


def validar_concepto(valor: object) -> str:
    """Limpia el concepto o usa Cobro. Rechaza lo no imprimible y lo de más de 40."""
    if valor is None:
        return "Cobro"
    if not isinstance(valor, str) or any(not caracter.isprintable() for caracter in valor):
        raise HTTPException(422, MENSAJE_CONCEPTO_RARO)
    limpio = " ".join(valor.split())
    if not limpio:
        return "Cobro"
    if len(limpio) > 40:
        raise HTTPException(422, MENSAJE_CONCEPTO_LARGO)
    return limpio


def validar_duracion(
    valor: object,
    *,
    permitir_sin_vencimiento: bool = False,
    por_defecto: int,
) -> int:
    """Duración del QR en segundos, o ``por_defecto`` si falta (spec 004, RF-001, RF-006, RF-008).

    ``por_defecto`` es ``config.expiracion_segundos``. Con
    ``permitir_sin_vencimiento`` el 0 es un cobro que no vence. Lo demás
    fuera de 360..86400, y lo que no es entero, se rechaza.
    """
    if valor is None:
        return por_defecto
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise HTTPException(422, MENSAJE_DURACION)
    if valor == 0 and permitir_sin_vencimiento:
        return 0
    if valor < DURACION_MINIMA_SEGUNDOS or valor > DURACION_MAXIMA_SEGUNDOS:
        raise HTTPException(422, MENSAJE_DURACION)
    return valor


def validar_dispositivo(valor: object) -> str | None:
    """El identificador, o None si no vino. Si vino mal, 422 (spec 005, RF-051)."""
    if valor is None:
        return None
    if not isinstance(valor, str) or _DISPOSITIVO.fullmatch(valor) is None:
        raise HTTPException(422, MENSAJE_DISPOSITIVO)
    return valor


def validar_id_cuenta_bancaria(valor: object) -> str | None:
    """ID de pey opcional en clientes antiguos; los nuevos deben seleccionar uno."""
    if valor is None:
        return None
    if not isinstance(valor, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,64}", valor) is None:
        raise HTTPException(422, "Elige una cuenta bancaria válida.")
    return valor


async def leer_solicitud(
    request: Request, monto_maximo: Decimal, expiracion_por_defecto: int
) -> tuple[Decimal | None, str, int, str | None, str | None]:
    """Lee el JSON y valida monto, concepto, duración y dispositivo antes del límite por IP.

    (spec 001, RF-004, RF-034; spec 004, RF-001, RF-002, RF-006, RF-008; spec 005, RF-051).
    """
    try:
        bruto = await request.body()
        cuerpo = json.loads(bruto or b"{}", parse_float=Decimal)
    except json.JSONDecodeError:
        raise HTTPException(422, MENSAJE_MONTO) from None
    if not isinstance(cuerpo, dict):
        raise HTTPException(422, MENSAJE_MONTO)
    monto = validar_monto(cuerpo.get("monto"), monto_maximo)
    concepto = validar_concepto(cuerpo.get("concepto"))
    duracion = validar_duracion(
        cuerpo.get("duracion_segundos"),
        permitir_sin_vencimiento=True,
        por_defecto=expiracion_por_defecto,
    )
    dispositivo = validar_dispositivo(cuerpo.get("dispositivo"))
    cuenta_bancaria_id = validar_id_cuenta_bancaria(cuerpo.get("cuenta_bancaria_id"))
    return monto, concepto, duracion, dispositivo, cuenta_bancaria_id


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
    _registro_listo = True
    registro.info("Registros de pago_facil activos")


def _monto_del_aviso(datos: dict) -> Decimal | None:
    """Amount finito, o None si falta o no se puede leer (spec 003, DP-34)."""
    if "amount" not in datos:
        return None
    valor = datos["amount"]
    if isinstance(valor, bool) or valor is None:
        return None
    try:
        monto = Decimal(str(valor))
    except (InvalidOperation, ValueError):
        return None
    if not monto.is_finite():
        return None
    return monto


def _pago_para_reintento(
    datos: dict, monto: Decimal | None
) -> tuple[str, str, Decimal, int | None] | None:
    """Datos del pago válido para reintentar, sin metadata (spec 003, RF-014, RF-009)."""
    if datos.get("type") != EVENTO_QR_PAGADO or monto is None or monto <= 0:
        return None
    codi_qr_id = datos.get("codiQrId")
    transaccion_id = datos.get("transactionId")
    if not codi_qr_id or not transaccion_id:
        return None
    pagado = datos.get("datePaid")
    pagado_en = pagado if isinstance(pagado, int) and not isinstance(pagado, bool) else None
    return str(codi_qr_id), str(transaccion_id), monto, pagado_en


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
) -> FastAPI:
    """Crea la API con reloj, almacén y la lista de reintentos (spec 003, RF-020, RF-048).

    Si `carpeta_web` tiene valor, entrega esa carpeta en `/` después de las rutas
    del API (spec 003, RF-024, RF-029). El pool solo se abre al arrancar.
    `cliente_push` permite inyectar el transporte de avisos (spec 005, RF-023, TK-7).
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
    cache_salud: list[tuple[float, str] | None] = [None]

    @asynccontextmanager
    async def ciclo_de_vida(_app: FastAPI) -> AsyncIterator[None]:
        """Abre el almacén, corre reintentos y latido, y al apagar cancela (spec 003, RF-061)."""
        _app.state.pey = cliente_final
        tarea: asyncio.Task[None] | None = None
        try:
            await almacen_de_la_app.abrir()
            if notificador is not None:
                await notificador.arrancar()
            if tareas_en_segundo_plano:
                tarea = asyncio.create_task(correr_tareas(reintentos, reloj_de_la_app, latido))
            yield
        finally:
            try:
                if tarea is not None:
                    tarea.cancel()
                    try:
                        await tarea
                    except asyncio.CancelledError:
                        pass
            finally:
                try:
                    if notificador is not None:
                        await notificador.apagar()
                finally:
                    try:
                        await almacen_de_la_app.cerrar()
                    finally:
                        try:
                            await cliente_final.cerrar()
                        finally:
                            if mensajero is not None:
                                await mensajero.cerrar()

    app = FastAPI(title="PAGO FÁCIL", version="0.1.0", lifespan=ciclo_de_vida)

    app.state.reloj = reloj_de_la_app
    app.state.almacen = almacen_de_la_app
    app.state.cobros = cobros
    app.state.reintentos = reintentos
    app.state.latido = latido
    app.state.mensajero = mensajero
    app.state.notificador = notificador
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
    limite_canales = LimiteDeCanales(config.canales_por_ip)
    app.state.limite_canales = limite_canales

    async def cuenta_autenticada(request: Request) -> Cuenta:
        """Devuelve la cuenta de la sesión vigente.

        Lanza 401 si no hay cookie válida (issue #24).
        """
        token = request.cookies.get(NOMBRE_COOKIE_SESION)
        if not token:
            raise HTTPException(401, "Inicia sesión para continuar")
        try:
            cuenta = await almacen_de_la_app.cuenta_de_sesion(
                hash_token(token), reloj_de_la_app.ahora()
            )
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error)
            raise HTTPException(503, "No se pudo validar la sesión. Intenta de nuevo.") from None
        if cuenta is None:
            raise HTTPException(401, "Tu sesión venció. Inicia sesión de nuevo.")
        return cuenta

    async def buscar_de_cuenta(cobro_id: str, cuenta: Cuenta, mensaje: str) -> Cobro:
        cobro = await buscar(cobro_id, mensaje)
        if cobro.negocio_id != cuenta.id:
            raise HTTPException(404, "Ese cobro no existe")
        return cobro

    def limitar_accesos(request: Request) -> None:
        ip = request.client.host if request.client else "desconocida"
        if not limite_acceso.permitir(ip):
            raise HTTPException(429, "Demasiados intentos. Espera un minuto e inténtalo otra vez.")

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
        """Credenciales y si la base responde, sin valores (spec 001, RF-038; spec 003, RF-023)."""
        return {
            "estado": "ok",
            "llave_pey": bool(config.pey_api_key.get_secret_value()),
            "secreto_aviso_pey": bool(config.pey_webhook_secret.get_secret_value()),
            "base_de_datos": await base_de_datos(),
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
        elif path == "/api/cuentas":
            detalle = "Los datos de la cuenta bancaria no son válidos."
        else:
            detalle = "Los datos del cobro no son válidos."
        return JSONResponse(status_code=422, content={"detail": detalle})

    @app.post("/api/auth/registro", status_code=201)
    async def registrar_cuenta(datos: RegistroEntrada, request: Request) -> JSONResponse:
        """Crea una cuenta de negocio e inicia sesión inmediatamente (issue #24)."""
        limitar_accesos(request)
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

    @app.post("/api/cuentas", status_code=201)
    async def registrar_cuenta_bancaria(
        datos: CuentaBancariaEntrada, request: Request
    ) -> JSONResponse:
        """Registra una cuenta de recepción; la CLABE no se persiste ni se registra (spec 010)."""
        negocio = await cuenta_autenticada(request)
        limitar_accesos(request)
        try:
            cuenta_pey = await cliente_final.registrar_cuenta_bancaria(
                datos.alias,
                datos.nombre_titular,
                datos.clabe,
                datos.tipo_titular,
            )
        except ErrorPey as error:
            registro.warning(
                "pey no registró la cuenta bancaria (estado=%s, requestId=%s)",
                error.estado,
                error.request_id,
            )
            if error.tipo == "sin llave":
                raise HTTPException(
                    503, "El servidor no tiene configurada la llave de pey"
                ) from None
            if error.estado in (401, 403):
                raise HTTPException(502, "pey rechazó la llave del servidor") from None
            if error.estado == 400:
                raise HTTPException(422, "pey no aceptó los datos de la cuenta.") from None
            if error.estado == 429:
                raise HTTPException(
                    429, "pey recibió demasiados intentos. Espera un minuto."
                ) from None
            if error.estado == 503:
                raise HTTPException(503, "pey está en mantenimiento. Intenta de nuevo.") from None
            raise HTTPException(
                502, "No se pudo registrar la cuenta con pey. Intenta de nuevo."
            ) from None

        cuenta = CuentaBancaria(
            id=cuenta_pey.id,
            negocio_id=negocio.id,
            alias=datos.alias,
            banco=datos.banco,
            ultimos4=datos.clabe[-4:],
            estado=cuenta_pey.codi_status,
        )
        try:
            await almacen_de_la_app.guardar_cuenta_bancaria(cuenta)
        except ErrorDeDatos as error:
            if error.clase == "UniqueViolation":
                raise HTTPException(409, "Esa cuenta ya está registrada.") from None
            registrar_falla(error)
            raise HTTPException(503, "No se pudo guardar la cuenta. Intenta de nuevo.") from None
        except ErrorDeAlmacen as error:
            registrar_falla(error)
            raise HTTPException(503, "No se pudo guardar la cuenta. Intenta de nuevo.") from None

        respuesta = JSONResponse(status_code=201, content=cuenta.publico())
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta

    @app.get("/api/cuentas")
    async def listar_cuentas_bancarias(request: Request, response: Response) -> dict:
        """Lista solo cuentas propias y refresca el estado en pey, sin exponer CLABE (spec 010)."""
        negocio = await cuenta_autenticada(request)
        limitar_accesos(request)
        try:
            cuentas = await almacen_de_la_app.cuentas_bancarias_de_negocio(negocio.id)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            registrar_falla(error)
            raise HTTPException(
                503, "No se pudieron consultar tus cuentas. Intenta de nuevo."
            ) from None

        resultado: list[dict[str, str]] = []
        for cuenta in cuentas:
            estado = cuenta.estado
            try:
                actualizada = await cliente_final.consultar_cuenta_bancaria(cuenta.id)
            except ErrorPey as error:
                estado = "ERROR" if error.estado == 404 else "SIN_VERIFICAR"
            else:
                estado = (
                    actualizada.codi_status
                    if actualizada.clabe is not None and actualizada.clabe.endswith(cuenta.ultimos4)
                    else "ERROR"
                )
            if estado in {"PENDING", "PROCESSING", "ACTIVE", "ERROR"}:
                try:
                    await almacen_de_la_app.actualizar_estado_cuenta_bancaria(
                        negocio.id, cuenta.id, estado
                    )
                except (ErrorDeAlmacen, ErrorDeDatos) as error:
                    registrar_falla(error)
                    raise HTTPException(
                        503, "No se pudieron actualizar tus cuentas. Intenta de nuevo."
                    ) from None
            resultado.append(
                CuentaBancaria(
                    id=cuenta.id,
                    negocio_id=cuenta.negocio_id,
                    alias=cuenta.alias,
                    banco=cuenta.banco,
                    ultimos4=cuenta.ultimos4,
                    estado=estado,
                ).publico()
            )
        response.headers["Cache-Control"] = "no-store"
        return {"cuentas": resultado}

    @app.post("/api/cobros", status_code=201)
    async def crear_cobro(request: Request, response: Response) -> dict:
        """Crea un cobro y su QR en pey (spec 001, RF-001, RF-003, RF-006, RF-009, RF-010).

        La duración sale de la solicitud o del defecto de 10 minutos (spec 004, RF-001, RF-003).
        Si viene un dispositivo válido, se guarda solo su hash (spec 005, RF-018, RF-052).
        """
        cuenta = await cuenta_autenticada(request)
        monto, concepto, duracion, dispositivo, cuenta_bancaria_id = await leer_solicitud(
            request, config.monto_maximo, config.expiracion_segundos
        )
        cuenta_bancaria = None
        if cuenta_bancaria_id is None:
            try:
                cuentas_guardadas = await almacen_de_la_app.cuentas_bancarias_de_negocio(cuenta.id)
            except (ErrorDeAlmacen, ErrorDeDatos) as error:
                registrar_falla(error)
                raise HTTPException(503, "No se pudo validar la cuenta bancaria.") from None
            if cuentas_guardadas:
                raise HTTPException(422, "Elige una cuenta bancaria activa para recibir el pago.")
        else:
            try:
                cuenta_bancaria = await almacen_de_la_app.cuenta_bancaria_de_negocio(
                    cuenta.id, cuenta_bancaria_id
                )
            except (ErrorDeAlmacen, ErrorDeDatos) as error:
                registrar_falla(error)
                raise HTTPException(503, "No se pudo validar la cuenta bancaria.") from None
            if cuenta_bancaria is None:
                raise HTTPException(404, "Esa cuenta bancaria no existe")
        ip = request.client.host if request.client else "desconocida"
        if not limite.permitir(ip):
            raise HTTPException(429, "Demasiados cobros seguidos. Espera un minuto.")

        if cuenta_bancaria is not None:
            try:
                estado_pey = await cliente_final.consultar_cuenta_bancaria(cuenta_bancaria.id)
            except ErrorPey as error:
                registro.warning(
                    "no se pudo verificar la cuenta bancaria (estado=%s, requestId=%s)",
                    error.estado,
                    error.request_id,
                )
                if error.estado == 404:
                    try:
                        await almacen_de_la_app.actualizar_estado_cuenta_bancaria(
                            cuenta.id, cuenta_bancaria.id, "ERROR"
                        )
                    except (ErrorDeAlmacen, ErrorDeDatos) as falla:
                        registrar_falla(falla)
                        raise HTTPException(
                            503, "No se pudo verificar la cuenta bancaria."
                        ) from None
                    raise HTTPException(409, "La cuenta bancaria ya no está disponible.") from None
                raise HTTPException(503, "No se pudo verificar la cuenta bancaria.") from None
            estado = (
                estado_pey.codi_status
                if estado_pey.clabe is not None
                and estado_pey.clabe.endswith(cuenta_bancaria.ultimos4)
                else "ERROR"
            )
            try:
                await almacen_de_la_app.actualizar_estado_cuenta_bancaria(
                    cuenta.id, cuenta_bancaria.id, estado
                )
            except (ErrorDeAlmacen, ErrorDeDatos) as error:
                registrar_falla(error)
                raise HTTPException(503, "No se pudo verificar la cuenta bancaria.") from None
            if estado != "ACTIVE":
                raise HTTPException(409, "La cuenta bancaria todavía no está activa.")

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
                bank_account_id=None if cuenta_bancaria is None else cuenta_bancaria.id,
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

    @app.post("/webhooks/pey")
    async def webhook_pey(request: Request) -> dict:
        """Recibe un aviso firmado. Si la base falla, el pago válido queda para reintentar.

        (spec 001, RF-011; spec 003, RF-014, RF-048, DP-34).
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
        except ValueError:
            registro.warning("Aviso rechazado")
            raise HTTPException(400, MENSAJE_AVISO_INVALIDO) from None
        if not isinstance(datos, dict):
            registro.warning("Aviso rechazado")
            raise HTTPException(400, MENSAJE_AVISO_INVALIDO)
        tipo = str(datos.get("type") or "")
        monto = _monto_del_aviso(datos)
        # Solo el evento de pago exige un amount válido; los demás se ignoran como en la 001.
        if tipo == EVENTO_QR_PAGADO and (monto is None or monto <= 0):
            registro.warning("Aviso rechazado")
            raise HTTPException(400, MENSAJE_AVISO_INVALIDO)

        webhook_id = request.headers.get("webhook-id", "")
        para_reintento = _pago_para_reintento(datos, monto)
        cobro: Cobro | None = None
        try:
            if await cobros.aviso_ya_visto(webhook_id):
                return {"recibido": True, "procesado": False}
            if tipo != EVENTO_QR_PAGADO:
                registro.info("Aviso ignorado")
                await cobros.marcar_aviso(webhook_id, tipo)
                return {"recibido": True, "procesado": False}
            codi_qr_id = str(datos.get("codiQrId", ""))
            transaccion_id = datos.get("transactionId")
            cobro = await cobros.por_codi_qr(codi_qr_id)
            if cobro is None or not transaccion_id:
                registro.warning("Aviso ignorado codi_qr_id=%s", codi_qr_id)
                await cobros.marcar_aviso(webhook_id, tipo)
                return {"recibido": True, "procesado": False}
            pago = await consulta.registrar_y_avisar(
                cobro,
                str(transaccion_id),
                monto,
                None,
                datos.get("datePaid"),
                "aviso",
                webhook_id=webhook_id,
                tipo_aviso=tipo,
            )
            return {"recibido": True, "procesado": pago is not None}
        except ErrorDeAlmacen as error:
            registrar_falla(error, None if cobro is None else cobro.id)
            if para_reintento is not None:
                codi_qr_id, transaccion_id, monto_recibido, pagado_en = para_reintento
                reintentos.agregar(
                    webhook_id,
                    codi_qr_id=codi_qr_id,
                    transaccion_id=transaccion_id,
                    monto_recibido=monto_recibido,
                    pagado_en=pagado_en,
                )
            raise HTTPException(503, MENSAJE_AVISO_PENDIENTE) from None
        except ErrorDeDatos as error:
            registrar_falla(error, None if cobro is None else cobro.id)
            raise HTTPException(400, MENSAJE_AVISO_INVALIDO) from None

    incluir_avisos(
        app,
        config,
        almacen_de_la_app,
        notificador,
        reloj_de_la_app,
        autenticar=cuenta_autenticada,
    )

    if config.carpeta_web:
        # Relativa a backend/, no a la carpeta desde la que arrancó uvicorn (DP-21).
        ruta_web = Path(config.carpeta_web)
        if not ruta_web.is_absolute():
            ruta_web = RAIZ_BACKEND / ruta_web
        app.mount("/", StaticFiles(directory=ruta_web, html=True), name="web")

    return app


app = crear_app()
