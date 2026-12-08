"""Pey simulado, reloj falso y firmas de prueba (spec 001, principio V).

Ninguna prueba usa estas piezas para salir a api.pey.mx: el cliente HTTP
lleva un transporte simulado y una base que no es la de pey.
"""

import base64
import json
from collections.abc import Callable, Iterator
from datetime import UTC, datetime

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from standardwebhooks.webhooks import Webhook

from app.almacen import AlmacenEnMemoria
from app.config import Configuracion
from app.main import crear_app
from app.pey import ClientePey
from app.reloj import RelojFalso
from tests.postgres_desechable import base_desechable

CELULAR_FICTICIO = "0" * 6 + "4321"
CODI_QR_ID = "ab12cd34ef"
LLAVE_FALSA = "llave-falsa-NO-DEBE-SALIR"
SECRETO_FALSO = "whsec_" + base64.b64encode(b"secreto-falso-NO-DEBE-SALIR").decode()
BASE_PEY_DE_PRUEBA = "https://pey.prueba"


class PeySimulado:
    """Transporte simulado de pey sobre httpx.MockTransport (spec 001, principio V)."""

    def __init__(self) -> None:
        self.solicitudes: list[httpx.Request] = []
        self.estado_crear = 201
        self.estado_consulta = 200
        self.id_qr = CODI_QR_ID
        self.qr_string = '{"IDC":"x"}'
        self.qr_imagen = "aW1n"
        self.transacciones: list[dict] = []
        # Cada página es el JSON de GET /transaction/codi/qr/{id}: items y nextToken.
        self.paginas: list[dict] | None = None
        self.request_id = "r1"
        self.respuestas_a_distancia: dict[tuple[str, str], tuple[int, dict]] = {}
        self.sin_conexion = False
        self.tiempo_agotado = False
        # Se llama al responder POST /codi/qr; sirve para simular que pey tarda (C-2).
        self.al_crear: Callable[[], None] | None = None
        # El almacén rechaza un codi_qr_id repetido. Varias pruebas de la 001 crean
        # más de un cobro sin cambiar id_qr: el primero usa ese id y los siguientes, otro.
        self._base_entregada: str | None = None
        self._repeticiones = 0
        # Consulta de un QR concreto. Vacío: todos siguen la respuesta global.
        self._por_qr: dict[str, tuple[list[dict] | None, int | None, bool]] = {}

    def para_el_qr(
        self,
        codi_qr_id: str,
        *,
        transacciones: list[dict] | None = None,
        estado: int | None = None,
        sin_conexion: bool = False,
    ) -> None:
        """La consulta de este QR responde esto; los demás no cambian (spec 003, T068).

        ``estado`` es un 4xx o un 5xx. ``sin_conexion`` es una falla pasajera sin respuesta.
        """
        self._por_qr[codi_qr_id] = (transacciones, estado, sin_conexion)

    def __call__(self, solicitud: httpx.Request) -> httpx.Response:
        self.solicitudes.append(solicitud)
        if self.sin_conexion:
            raise httpx.ConnectError("sin conexión")
        if self.tiempo_agotado:
            raise httpx.ReadTimeout("tiempo agotado")
        if solicitud.method == "POST" and solicitud.url.path == "/codi/qr":
            return self._respuesta_crear()
        if solicitud.method == "GET" and solicitud.url.path.startswith("/transaction/codi/qr/"):
            return self._respuesta_consulta(solicitud)
        ruta = solicitud.url.path
        respuesta = self.respuestas_a_distancia.get((solicitud.method, ruta))
        if respuesta is not None:
            estado, cuerpo = respuesta
            if estado >= 400:
                return self._error(estado)
            return httpx.Response(estado, json=cuerpo)
        if solicitud.method == "POST" and ruta == "/codi/pn":
            return httpx.Response(
                200, json={"transactionId": "push-1", "requestId": self.request_id}
            )
        if solicitud.method == "POST" and ruta == "/payment-link/create":
            return httpx.Response(
                200,
                json={
                    "id": "enlace-1",
                    "url": "https://pey.prueba/uno",
                    "requestId": self.request_id,
                },
            )
        return self._error(404)

    def _respuesta_crear(self) -> httpx.Response:
        if self.al_crear is not None:
            self.al_crear()
        if self.estado_crear != 201:
            return self._error(self.estado_crear)
        identificador = self.id_qr
        if identificador == self._base_entregada:
            self._repeticiones += 1
            identificador = f"{self.id_qr}-{self._repeticiones}"
        else:
            self._base_entregada = self.id_qr
            self._repeticiones = 0
        return httpx.Response(
            201,
            json={
                "id": identificador,
                "qrString": self.qr_string,
                "qrImage": self.qr_imagen,
                "requestId": self.request_id,
            },
        )

    def _respuesta_consulta(self, solicitud: httpx.Request) -> httpx.Response:
        codi_qr_id = solicitud.url.path.rsplit("/", 1)[-1]
        propio = self._por_qr.get(codi_qr_id)
        if propio is not None:
            transacciones, estado, sin_conexion = propio
            if sin_conexion:
                raise httpx.ConnectError("sin conexión")
            if estado is not None and estado != 200:
                return self._error(estado)
            return httpx.Response(
                200,
                json={
                    "items": transacciones if transacciones is not None else [],
                    "nextToken": None,
                    "requestId": self.request_id,
                },
            )
        if self.estado_consulta != 200:
            return self._error(self.estado_consulta)
        return httpx.Response(200, json=self._pagina(solicitud))

    def _pagina(self, solicitud: httpx.Request) -> dict:
        if not self.paginas:
            return {"items": self.transacciones, "nextToken": None, "requestId": self.request_id}
        token = solicitud.url.params.get("nextToken")
        if token is None:
            return self.paginas[0]
        for indice, pagina in enumerate(self.paginas[:-1]):
            if pagina.get("nextToken") == token:
                return self.paginas[indice + 1]
        return {"items": [], "nextToken": None}

    def _error(self, estado: int) -> httpx.Response:
        return httpx.Response(
            estado,
            json={
                "error": {
                    "message": "fallo",
                    "type": "X",
                    "requestId": self.request_id,
                }
            },
        )


def firmar_aviso(cuerpo: str, secreto: str, webhook_id: str, momento: datetime) -> dict[str, str]:
    """Firma el cuerpo como texto (spec 001, principio V, RF-011).

    `momento` puede ser una hora vieja para probar un aviso fuera de tiempo.
    """
    return {
        "webhook-id": webhook_id,
        "webhook-timestamp": str(int(momento.timestamp())),
        "webhook-signature": Webhook(secreto).sign(webhook_id, momento, cuerpo),
    }


def pago(transaccion_id: str = "01TX") -> dict:
    """Cuerpo mínimo de un aviso de pago, el mismo del prototipo."""
    return {
        "type": "codi.qr.payment_received",
        "amount": 0.01,
        "codiQrId": CODI_QR_ID,
        "concept": "Tacos",
        "datePaid": 1790724818,
        "numRef": "1",
        "transactionId": transaccion_id,
    }


def enviar_aviso(
    cliente: TestClient,
    datos: dict,
    webhook_id: str = "msg_1",
    secreto: str = SECRETO_FALSO,
    momento: datetime | None = None,
) -> httpx.Response:
    """Manda un aviso firmado. Si no hay momento, usa la hora actual."""
    cuerpo = json.dumps(datos)
    ahora = momento or datetime.now(UTC)
    cabeceras = firmar_aviso(cuerpo, secreto, webhook_id, ahora)
    cabeceras["content-type"] = "application/json"
    return cliente.post("/webhooks/pey", content=cuerpo, headers=cabeceras)


@pytest.fixture
def reloj() -> RelojFalso:
    """Reloj que no avanza solo (spec 001, principio V)."""
    return RelojFalso(inicio=1_794_700_000)


@pytest.fixture
def pey() -> PeySimulado:
    """pey simulado. No abre conexión con api.pey.mx."""
    return PeySimulado()


@pytest.fixture
def configuracion() -> Configuracion:
    """Llave y secreto falsos. El límite de 5 conserva la prueba repartida del prototipo."""
    return Configuracion(
        _env_file=None,
        pey_api_key=LLAVE_FALSA,
        pey_webhook_secret=SECRETO_FALSO,
        limite_cobros_por_minuto=5,
    )


@pytest.fixture
def app(configuracion: Configuracion, pey: PeySimulado, reloj: RelojFalso) -> FastAPI:
    """App de prueba con el transporte simulado y el reloj falso."""
    http = httpx.AsyncClient(transport=httpx.MockTransport(pey))
    cliente_pey = ClientePey(
        BASE_PEY_DE_PRUEBA,
        configuracion.pey_api_key.get_secret_value(),
        http,
    )
    return crear_app(
        configuracion,
        cliente_pey,
        reloj,
        almacen=AlmacenEnMemoria(reloj=reloj),
        tareas_en_segundo_plano=False,
    )


@pytest.fixture
def cliente_sin_sesion(app: FastAPI):
    """Cliente HTTP anónimo para probar las rutas de acceso."""
    with TestClient(app) as cliente_http:
        yield cliente_http


def autenticar_de_prueba(cliente_http: TestClient) -> None:
    """Registra una cuenta o la reutiliza tras reiniciar una app sobre el mismo almacén."""
    respuesta = cliente_http.post(
        "/api/auth/registro",
        json={
            "nombre": "Negocio de prueba",
            "correo": "negocio-prueba@example.com",
            "contrasena": "Contrasena-segura-123",
        },
    )
    if respuesta.status_code == 409:
        respuesta = cliente_http.post(
            "/api/auth/iniciar-sesion",
            json={"correo": "negocio-prueba@example.com", "contrasena": "Contrasena-segura-123"},
        )
    assert respuesta.status_code in (200, 201)


@pytest.fixture
def cliente(cliente_sin_sesion: TestClient):
    """Cliente HTTP que ya tiene una cuenta de prueba autenticada."""
    autenticar_de_prueba(cliente_sin_sesion)
    yield cliente_sin_sesion


@pytest.fixture
def base_vacia() -> Iterator[str]:
    """Base vacía que se borra al terminar (spec 003, R-10, CE-011).

    Sin ``PRUEBAS_DATABASE_URL`` la prueba se salta. No imprime la URL.
    """
    yield from base_desechable()


@pytest.fixture
def cliente_https(
    configuracion: Configuracion, pey: PeySimulado, reloj: RelojFalso
) -> Iterator[TestClient]:
    """Cliente autenticado con un origen público HTTPS de prueba (spec 007, RF-077)."""
    config = configuracion.model_copy(update={"web_origin": "https://negocio.prueba"})
    http = httpx.AsyncClient(transport=httpx.MockTransport(pey))
    cliente_pey = ClientePey(BASE_PEY_DE_PRUEBA, LLAVE_FALSA, http)
    app = crear_app(
        config,
        cliente_pey,
        reloj,
        almacen=AlmacenEnMemoria(reloj=reloj),
        tareas_en_segundo_plano=False,
    )
    with TestClient(app) as cliente_http:
        autenticar_de_prueba(cliente_http)
        yield cliente_http


class MetaSimulado:
    """Registra los mensajes salientes y responde por MockTransport (spec 007, F5)."""

    def __init__(self) -> None:
        self.solicitudes: list[httpx.Request] = []
        self.mensajes: list[dict] = []
        self.respuesta: httpx.Response | None = None
        self.tiempo_agotado = False

    def __call__(self, solicitud: httpx.Request) -> httpx.Response:
        assert solicitud.url.host == "meta.prueba"
        self.solicitudes.append(solicitud)
        self.mensajes.append(json.loads(solicitud.content))
        if self.tiempo_agotado:
            raise httpx.ReadTimeout("Tiempo agotado de prueba")
        if self.respuesta is not None:
            return self.respuesta
        return httpx.Response(200, json={"messages": [{"id": f"wamid.{len(self.mensajes)}"}]})


@pytest.fixture
def meta() -> MetaSimulado:
    """Entrega un transporte nuevo de Meta para esta prueba (spec 007, F5)."""
    return MetaSimulado()


@pytest.fixture
def configuracion_meta(configuracion: Configuracion) -> Configuracion:
    """Inventa los cuatro valores de Meta sin usar el entorno local (spec 007, RF-053)."""
    from pydantic import SecretStr

    return configuracion.model_copy(
        update={
            "whatsapp_token": SecretStr("token-de-meta-inventado"),
            "whatsapp_app_secret": SecretStr("secreto-de-app-inventado"),
            "whatsapp_verify_token": SecretStr("verificacion-de-meta-inventada"),
            "whatsapp_phone_number_id": "numero-id-inventado",
            "whatsapp_api_base_url": "https://meta.prueba/v23.0",
            "web_origin": "https://web.prueba",
        },
    )


@pytest.fixture
def abrir_con_meta(
    configuracion_meta: Configuracion,
    meta: MetaSimulado,
    pey: PeySimulado,
    reloj: RelojFalso,
) -> Callable[..., TestClient]:
    """Crea una app con los dos transportes simulados (spec 007, F5)."""

    def abrir(config: Configuracion = configuracion_meta) -> TestClient:
        cliente_pey = ClientePey(
            BASE_PEY_DE_PRUEBA, LLAVE_FALSA, httpx.AsyncClient(transport=httpx.MockTransport(pey))
        )
        return TestClient(
            crear_app(
                config,
                cliente_pey,
                reloj,
                AlmacenEnMemoria(reloj=reloj),
                tareas_en_segundo_plano=False,
                cliente_whatsapp=httpx.AsyncClient(transport=httpx.MockTransport(meta)),
            )
        )

    return abrir


@pytest.fixture
def cliente_meta(abrir_con_meta: Callable[..., TestClient]) -> Iterator[TestClient]:
    """Cliente de las rutas de WhatsApp con un almacén en memoria (spec 007, F5)."""
    with abrir_con_meta() as cliente_http:
        yield cliente_http
