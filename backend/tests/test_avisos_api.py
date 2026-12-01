"""Rutas de avisos: llave, suscripción y aviso de prueba (spec 005, RF-008, RF-012 a RF-016)."""

import asyncio
import base64
import hashlib
import json
import os
from collections.abc import Iterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock

import http_ece
import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.types import Message, Receive, Scope, Send

from app.almacen import AlmacenEnMemoria, ErrorDeAlmacen, ErrorDeDatos
from app.avisos import TopeDeCuerpo
from app.config import Configuracion
from app.main import crear_app
from app.pey import ClientePey
from app.reloj import RelojFalso
from tests.conftest import (
    BASE_PEY_DE_PRUEBA,
    LLAVE_FALSA,
    SECRETO_FALSO,
    PeySimulado,
    autenticar_de_prueba,
    enviar_aviso,
    pago,
)

DISPOSITIVO = "q3Zr0x1Yw9b8n7m6l5k4j3h2g1f0e9d8c7b6a5Z4Y3X"
ENDPOINT = "https://fcm.googleapis.com/fcm/send/ejemplo-ficticio"
MENSAJE_SUSCRIPCION = "La suscripción no es válida"
MENSAJE_PRUEBA = "La solicitud no es válida"
MENSAJE_SIN_LLAVES = "Los avisos de pago no están configurados en el servidor"
MENSAJE_ACTIVAR = "No se pudieron activar los avisos. Intenta de nuevo."
MENSAJE_LIMITE = "Demasiados intentos. Espera un minuto."
MENSAJE_PRUEBA_LIMITE = "Espera un minuto para volver a probar"
MENSAJE_SIN_AVISO = "Activa los avisos de pago antes de probar"
ORIGEN_AJENO = "https://otro.ejemplo"


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


_CLAVE_NAVEGADOR = ec.generate_private_key(ec.SECP256R1())
P256 = _b64(
    _CLAVE_NAVEGADOR.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
)
AUTH = _b64(os.urandom(16))


def _par_vapid() -> tuple[str, str]:
    clave = ec.generate_private_key(ec.SECP256R1())
    privada = clave.private_numbers().private_value.to_bytes(32, "big")
    publica = clave.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    return _b64(privada), _b64(publica)


def _cuerpo(dispositivo: str = DISPOSITIVO, endpoint: str = ENDPOINT) -> dict:
    return {
        "dispositivo": dispositivo,
        "expirationTime": None,
        "suscripcion": {
            "endpoint": endpoint,
            "expirationTime": 123,
            "keys": {"p256dh": P256, "auth": AUTH},
        },
    }


def _dispositivo(numero: int) -> str:
    crudo = f"disp-{numero:02d}".encode().ljust(32, b"x")
    return _b64(crudo)


def _hash(dispositivo: str) -> str:
    return hashlib.sha256(dispositivo.encode()).hexdigest()


def _descifrar(peticion: httpx.Request) -> dict:
    auth = base64.urlsafe_b64decode(AUTH + "==")
    claro = http_ece.decrypt(
        peticion.content, private_key=_CLAVE_NAVEGADOR, auth_secret=auth, version="aes128gcm"
    )
    return json.loads(claro)


class _Servicio:
    def __init__(self) -> None:
        self.peticiones: list[httpx.Request] = []
        self.estado = 201

    def __call__(self, solicitud: httpx.Request) -> httpx.Response:
        self.peticiones.append(solicitud)
        return httpx.Response(self.estado)


@pytest.fixture
def pey() -> PeySimulado:
    return PeySimulado()


def _configuracion_avisos() -> Configuracion:
    """Configuración con llaves VAPID de la prueba (spec 005, RF-047)."""
    _privada, publica = _par_vapid()
    return Configuracion(
        _env_file=None,
        pey_api_key=LLAVE_FALSA,
        pey_webhook_secret=SECRETO_FALSO,
        vapid_llave_privada=_privada,
        vapid_llave_publica=publica,
        vapid_contacto="mailto:prueba@ejemplo.test",
        limite_cobros_por_minuto=30,
    )


def _app_con_avisos(
    config: Configuracion,
    pey: PeySimulado,
    reloj: RelojFalso,
    almacen: AlmacenEnMemoria,
    cliente_push: httpx.AsyncClient,
) -> FastAPI:
    http = httpx.AsyncClient(transport=httpx.MockTransport(pey))
    cliente_pey = ClientePey(BASE_PEY_DE_PRUEBA, LLAVE_FALSA, http)
    aplicacion = crear_app(
        config,
        cliente_pey,
        reloj,
        almacen=almacen,
        tareas_en_segundo_plano=False,
        cliente_push=cliente_push,
    )
    assert aplicacion.state.mensajero.cliente is cliente_push
    return aplicacion


@pytest.fixture
def servicio_push() -> _Servicio:
    """Servicio de notificaciones simulado (spec 005, QT-2)."""
    return _Servicio()


@pytest.fixture
def cliente_avisos(
    pey: PeySimulado, reloj: RelojFalso, servicio_push: _Servicio
) -> Iterator[TestClient]:
    """Cliente de pruebas con pey y el servicio de notificaciones simulados (spec 005, QT-2)."""
    config = _configuracion_avisos()
    cliente_push = httpx.AsyncClient(transport=httpx.MockTransport(servicio_push))
    aplicacion = _app_con_avisos(
        config,
        pey,
        reloj,
        AlmacenEnMemoria(reloj=reloj),
        cliente_push,
    )
    with TestClient(aplicacion) as cliente:
        autenticar_de_prueba(cliente)
        cliente.publica = config.vapid_llave_publica
        yield cliente


def test_la_llave_publica_se_entrega_sin_la_privada_ni_el_contacto(cliente_avisos) -> None:
    """Con llaves, la ruta devuelve solo la pública de 87 caracteres (spec 005, RF-047)."""
    respuesta = cliente_avisos.get("/api/avisos/llave")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"llave_publica": cliente_avisos.publica}
    assert len(respuesta.json()["llave_publica"]) == 87
    assert "mailto:" not in respuesta.text
    assert "vapid_llave_privada" not in respuesta.text


def test_si_la_base_no_responde_al_arrancar_el_servidor_arranca(
    pey: PeySimulado,
    reloj: RelojFalso,
    servicio_push: _Servicio,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """La falla al retomar avisos permite servir salud (spec 005, DP-16, TK-4)."""
    almacen = AlmacenEnMemoria(reloj=reloj)
    monkeypatch.setattr(
        almacen,
        "notificaciones_pendientes",
        AsyncMock(side_effect=ErrorDeAlmacen("retomar las notificaciones", "SinConexion")),
    )
    cliente_push = httpx.AsyncClient(transport=httpx.MockTransport(servicio_push))
    aplicacion = _app_con_avisos(_configuracion_avisos(), pey, reloj, almacen, cliente_push)
    with TestClient(aplicacion) as cliente:
        respuesta = cliente.get("/salud")

    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "ok"
    assert "No se pudieron retomar las notificaciones" in caplog.text


def test_con_llaves_la_app_engancha_el_notificador(
    pey: PeySimulado, reloj: RelojFalso, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El ciclo de vida conecta el webhook al envío cifrado (spec 005, RF-017, DP-16)."""
    momento = datetime.fromtimestamp(reloj.ahora(), UTC)
    fecha_de_firma = Mock(wraps=datetime)
    fecha_de_firma.now.return_value = momento
    monkeypatch.setattr("standardwebhooks.webhooks.datetime", fecha_de_firma)
    almacen = AlmacenEnMemoria(reloj=reloj)
    consultar_pendientes = AsyncMock(wraps=almacen.notificaciones_pendientes)
    monkeypatch.setattr(almacen, "notificaciones_pendientes", consultar_pendientes)
    servicio = _Servicio()
    cliente_push = httpx.AsyncClient(transport=httpx.MockTransport(servicio))
    aplicacion = _app_con_avisos(_configuracion_avisos(), pey, reloj, almacen, cliente_push)

    with TestClient(aplicacion) as cliente:
        autenticar_de_prueba(cliente)
        assert cliente.post("/api/avisos/suscripcion", json=_cuerpo()).status_code == 200
        cobro = cliente.post("/api/cobros", json={"monto": 1, "dispositivo": DISPOSITIVO})
        assert cobro.status_code == 201
        respuesta = enviar_aviso(cliente, pago(), momento=momento)
        assert respuesta.status_code == 200
        assert respuesta.json()["procesado"] is True
        cliente.portal.call(aplicacion.state.notificador.esperar_envios)

    consultar_pendientes.assert_awaited_once_with(reloj.ahora())
    assert cliente_push.is_closed
    (peticion,) = servicio.peticiones
    assert peticion.headers["content-encoding"] == "aes128gcm"
    assert b'"tipo"' not in peticion.content
    mensaje = _descifrar(peticion)
    assert mensaje["tipo"] == "pago"
    assert mensaje["cobro_id"] == cobro.json()["id"]
    assert mensaje["numero"] == 1


def test_sin_llaves_la_llave_responde_503(cliente) -> None:
    """Sin las tres variables, la llave responde 503 (spec 005, RF-047)."""
    respuesta = cliente.get("/api/avisos/llave")
    assert respuesta.status_code == 503
    assert respuesta.json() == {"detail": MENSAJE_SIN_LLAVES}


def test_un_contacto_invalido_apaga_la_llave(pey, reloj) -> None:
    """Un contacto sin mailto: ni https: responde 503 (spec 005, QP-8)."""
    _privada, publica = _par_vapid()
    config = Configuracion(
        _env_file=None,
        pey_api_key=LLAVE_FALSA,
        pey_webhook_secret=SECRETO_FALSO,
        vapid_llave_privada=_privada,
        vapid_llave_publica=publica,
        vapid_contacto="hugo@ejemplo.test",
    )
    http = httpx.AsyncClient(transport=httpx.MockTransport(pey))
    cliente_pey = ClientePey(BASE_PEY_DE_PRUEBA, "llave", http)
    aplicacion = crear_app(
        config,
        cliente_pey,
        reloj,
        almacen=AlmacenEnMemoria(reloj=reloj),
        tareas_en_segundo_plano=False,
    )
    with TestClient(aplicacion) as cliente:
        respuesta = cliente.get("/api/avisos/llave")
    assert respuesta.status_code == 503
    assert respuesta.json() == {"detail": MENSAJE_SIN_LLAVES}


def test_una_suscripcion_valida_queda_activa(cliente_avisos) -> None:
    """Una suscripción válida responde activo y no devuelve el hash (spec 005, RF-012)."""
    respuesta = cliente_avisos.post("/api/avisos/suscripcion", json=_cuerpo())
    assert respuesta.status_code == 200
    assert respuesta.json() == {"activo": True}
    assert DISPOSITIVO not in respuesta.text
    assert _hash(DISPOSITIVO) not in respuesta.text


def test_confirmar_una_suscripcion_la_actualiza_sin_duplicar(cliente_avisos, reloj) -> None:
    """La segunda alta no duplica y una retirada vuelve a quedar vigente (RF-012)."""
    assert cliente_avisos.post("/api/avisos/suscripcion", json=_cuerpo()).status_code == 200
    alta = cliente_avisos.app.state.almacen.datos.dispositivos[_hash(DISPOSITIVO)]
    creado = alta["creado_en"]
    confirmado = alta["confirmado_en"]
    reloj.avanzar(5)
    otro = _cuerpo()
    otro["suscripcion"]["endpoint"] = ENDPOINT + "/nueva"
    assert cliente_avisos.post("/api/avisos/suscripcion", json=otro).status_code == 200
    assert len(cliente_avisos.app.state.almacen.datos.dispositivos) == 1
    confirmada = cliente_avisos.app.state.almacen.datos.dispositivos[_hash(DISPOSITIVO)]
    assert confirmada["creado_en"] == creado
    assert confirmada["confirmado_en"] != confirmado
    cliente_avisos.app.state.almacen.datos.dispositivos[_hash(DISPOSITIVO)]["retirado_en"] = 1
    assert cliente_avisos.post("/api/avisos/suscripcion", json=_cuerpo()).status_code == 200
    vigente = cliente_avisos.portal.call(
        cliente_avisos.app.state.almacen.dispositivo_vigente, _hash(DISPOSITIVO)
    )
    assert vigente is not None


def test_suscripcion_con_endpoint_fuera_de_la_lista_se_rechaza(cliente_avisos) -> None:
    """Solo los anfitriones de los servicios, sin userinfo ni puerto (spec 005, DP-5)."""
    rechazados = [
        "http://fcm.googleapis.com/fcm/send/x",
        "https://ejemplo.test/fcm/send/x",
        "https://fcm.googleapis.com.ejemplo.test/fcm/send/x",
        "https://fcm.googleapis.com@ejemplo.test/fcm/send/x",
        "https://fcm.googleapis.com:8443/fcm/send/x",
        "https://fcm.googleapis.com/" + ("a" * 2100),
    ]
    for endpoint in rechazados:
        respuesta = cliente_avisos.post("/api/avisos/suscripcion", json=_cuerpo(endpoint=endpoint))
        assert respuesta.status_code == 422, endpoint
        assert respuesta.json() == {"detail": MENSAJE_SUSCRIPCION}, endpoint
    aceptados = [
        "https://fcm.googleapis.com/fcm/send/a",
        "https://web.push.apple.com/a",
        "https://updates.push.services.mozilla.com/a",
        "https://wns2-xx.notify.windows.com/a",
    ]
    for endpoint in aceptados:
        cuerpo = _cuerpo(dispositivo=_dispositivo(abs(hash(endpoint)) % 50), endpoint=endpoint)
        respuesta = cliente_avisos.post("/api/avisos/suscripcion", json=cuerpo)
        assert respuesta.status_code == 200, endpoint


def test_suscripcion_con_llaves_mal_formadas_se_rechaza(cliente_avisos) -> None:
    """p256dh de 87 y auth de 22, solo base64url (spec 005, RF-048)."""
    for campo, valor in (("p256dh", "B" * 86), ("p256dh", "B" * 86 + "+"), ("auth", "c" * 21)):
        cuerpo = _cuerpo()
        cuerpo["suscripcion"]["keys"][campo] = valor
        respuesta = cliente_avisos.post("/api/avisos/suscripcion", json=cuerpo)
        assert respuesta.status_code == 422
        assert respuesta.json() == {"detail": MENSAJE_SUSCRIPCION}


def test_una_suscripcion_de_mas_de_4_kb_se_rechaza(cliente_avisos) -> None:
    """Un cuerpo de más de 4 KB es 422 (spec 005, DP-17)."""
    cuerpo = _cuerpo()
    cuerpo["relleno"] = "a" * 5000
    respuesta = cliente_avisos.post("/api/avisos/suscripcion", json=cuerpo)
    assert respuesta.status_code == 422
    assert respuesta.json() == {"detail": MENSAJE_SUSCRIPCION}


def test_una_suscripcion_que_no_es_json_se_rechaza(cliente_avisos) -> None:
    """Un cuerpo que no es JSON es 422 (spec 005, DP-17)."""
    respuesta = cliente_avisos.post(
        "/api/avisos/suscripcion",
        content=b"no-es-json",
        headers={"content-type": "application/json"},
    )
    assert respuesta.status_code == 422
    assert respuesta.json() == {"detail": MENSAJE_SUSCRIPCION}


def test_la_undecima_suscripcion_por_ip_se_rechaza(cliente_avisos) -> None:
    """La suscripción 11 en un minuto es 429 (spec 005, RF-049)."""
    for numero in range(10):
        respuesta = cliente_avisos.post(
            "/api/avisos/suscripcion", json=_cuerpo(dispositivo=_dispositivo(numero))
        )
        assert respuesta.status_code == 200
    respuesta = cliente_avisos.post(
        "/api/avisos/suscripcion", json=_cuerpo(dispositivo=_dispositivo(10))
    )
    assert respuesta.status_code == 429
    assert respuesta.json() == {"detail": MENSAJE_LIMITE}


def test_suscripcion_de_otro_origen_se_rechaza_y_sin_origen_sigue(cliente_avisos) -> None:
    """Origin ajeno es 403; sin Origin la suscripción sigue (spec 005, DP-15)."""
    ajeno = cliente_avisos.post(
        "/api/avisos/suscripcion",
        json=_cuerpo(),
        headers={"Origin": ORIGEN_AJENO},
    )
    assert ajeno.status_code == 403
    assert ajeno.json() == {"detail": "Origen no permitido"}
    assert cliente_avisos.post("/api/avisos/suscripcion", json=_cuerpo()).status_code == 200


def test_sin_llaves_la_suscripcion_responde_503(cliente) -> None:
    """Sin llaves no se guarda la suscripción (spec 005, RF-047)."""
    respuesta = cliente.post("/api/avisos/suscripcion", json=_cuerpo())
    assert respuesta.status_code == 503
    assert respuesta.json() == {"detail": MENSAJE_ACTIVAR}


def test_probar_aviso_manda_solo_al_dispositivo_sin_monto(
    cliente_avisos: TestClient, servicio_push: _Servicio
) -> None:
    """El aviso de prueba no es un pago y no deja fila (spec 005, RF-015)."""
    assert cliente_avisos.post("/api/avisos/suscripcion", json=_cuerpo()).status_code == 200
    respuesta = cliente_avisos.post("/api/avisos/prueba", json={"dispositivo": DISPOSITIVO})
    assert respuesta.status_code == 202
    assert respuesta.json() == {"enviado": True}
    cliente_avisos.portal.call(cliente_avisos.app.state.notificador.esperar_envios)
    assert len(servicio_push.peticiones) == 1
    assert cliente_avisos.app.state.almacen.datos.notificaciones == {}


def test_probar_aviso_responde_sin_esperar_el_envio(
    pey: PeySimulado, reloj: RelojFalso, servicio_push: _Servicio
) -> None:
    """La ruta responde 202 mientras el servicio sigue ocupado (spec 005, RF-014, TK-6)."""
    soltar = asyncio.Event()
    iniciado = asyncio.Event()

    async def responder(solicitud: httpx.Request) -> httpx.Response:
        iniciado.set()
        await soltar.wait()
        return servicio_push(solicitud)

    cliente_push = httpx.AsyncClient(transport=httpx.MockTransport(responder))
    aplicacion = _app_con_avisos(
        _configuracion_avisos(), pey, reloj, AlmacenEnMemoria(reloj=reloj), cliente_push
    )

    async def comprobar_respuesta() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=aplicacion),
            base_url="http://testserver",
            cookies={"pago_facil_sesion": cliente.cookies.get("pago_facil_sesion")},
        ) as http:
            solicitud = asyncio.create_task(
                http.post("/api/avisos/prueba", json={"dispositivo": DISPOSITIVO})
            )
            try:
                for _ in range(10):
                    if iniciado.is_set() and solicitud.done():
                        break
                    await asyncio.sleep(0)
                assert iniciado.is_set()
                assert solicitud.done(), "El aviso de prueba dejó esperando la respuesta"
                assert solicitud.result().status_code == 202
                assert servicio_push.peticiones == []
            finally:
                soltar.set()
                await solicitud

    with TestClient(aplicacion) as cliente:
        autenticar_de_prueba(cliente)
        assert cliente.post("/api/avisos/suscripcion", json=_cuerpo()).status_code == 200
        cliente.portal.call(comprobar_respuesta)
        cliente.portal.call(aplicacion.state.notificador.esperar_envios)

    (peticion,) = servicio_push.peticiones
    assert _descifrar(peticion)["tipo"] == "prueba"


@pytest.mark.parametrize("error", [ErrorDeAlmacen, ErrorDeDatos])
def test_probar_aviso_con_la_base_caida_responde_503(
    cliente_avisos: TestClient,
    servicio_push: _Servicio,
    monkeypatch: pytest.MonkeyPatch,
    error: type[ErrorDeAlmacen] | type[ErrorDeDatos],
) -> None:
    """La falla de consulta devuelve el mensaje de la ruta (spec 005, RF-014, TK-6)."""
    monkeypatch.setattr(
        cliente_avisos.app.state.almacen,
        "dispositivo_vigente",
        AsyncMock(side_effect=error("consultar un dispositivo", "Prueba")),
    )
    respuesta = cliente_avisos.post("/api/avisos/prueba", json={"dispositivo": DISPOSITIVO})

    assert respuesta.status_code == 503
    assert respuesta.json() == {"detail": "No se pudo mandar el aviso de prueba. Intenta de nuevo."}
    cliente_avisos.portal.call(cliente_avisos.app.state.notificador.esperar_envios)
    assert servicio_push.peticiones == []


def test_probar_sin_suscripcion_responde_404(cliente_avisos) -> None:
    """Sin suscripción vigente no se dice si el dispositivo existió (spec 005, RF-016)."""
    respuesta = cliente_avisos.post("/api/avisos/prueba", json={"dispositivo": DISPOSITIVO})
    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": MENSAJE_SIN_AVISO}


def test_el_cuarto_aviso_de_prueba_en_un_minuto_se_rechaza(cliente_avisos) -> None:
    """El cuarto aviso de prueba del mismo dispositivo es 429 (spec 005, RF-014)."""
    assert cliente_avisos.post("/api/avisos/suscripcion", json=_cuerpo()).status_code == 200
    for _ in range(3):
        assert (
            cliente_avisos.post("/api/avisos/prueba", json={"dispositivo": DISPOSITIVO}).status_code
            == 202
        )
    respuesta = cliente_avisos.post("/api/avisos/prueba", json={"dispositivo": DISPOSITIVO})
    assert respuesta.status_code == 429
    assert respuesta.json() == {"detail": MENSAJE_PRUEBA_LIMITE}


def test_el_undecimo_aviso_de_prueba_por_ip_se_rechaza(cliente_avisos, reloj) -> None:
    """El aviso 11 de la misma IP, con dispositivos distintos, es 429 (spec 005, RF-054)."""

    async def suscribir(numero: int) -> None:
        dispositivo = _dispositivo(numero)
        await cliente_avisos.app.state.almacen.guardar_dispositivo(
            _hash(dispositivo),
            f"https://fcm.googleapis.com/fcm/send/{numero}",
            P256,
            AUTH,
            reloj.ahora(),
        )

    for numero in range(11):
        cliente_avisos.portal.call(suscribir, numero)
    for numero in range(10):
        respuesta = cliente_avisos.post(
            "/api/avisos/prueba", json={"dispositivo": _dispositivo(numero)}
        )
        assert respuesta.status_code == 202
    respuesta = cliente_avisos.post("/api/avisos/prueba", json={"dispositivo": _dispositivo(10)})
    assert respuesta.status_code == 429
    assert respuesta.json() == {"detail": MENSAJE_PRUEBA_LIMITE}


def test_prueba_mal_formada_o_grande_se_rechaza(cliente_avisos) -> None:
    """Dispositivo mal formado, cuerpo enorme o que no es JSON: 422 (spec 005, DP-17)."""
    respuesta = cliente_avisos.post("/api/avisos/prueba", json={"dispositivo": "corto"})
    assert respuesta.status_code == 422
    assert respuesta.json() == {"detail": MENSAJE_PRUEBA}
    enorme = json.dumps({"dispositivo": DISPOSITIVO, "relleno": "a" * 5000}).encode()
    assert len(enorme) > 4096
    respuesta = cliente_avisos.post(
        "/api/avisos/prueba", content=enorme, headers={"content-type": "application/json"}
    )
    assert respuesta.status_code == 422
    assert respuesta.json() == {"detail": MENSAJE_PRUEBA}
    respuesta = cliente_avisos.post(
        "/api/avisos/prueba",
        content=b"no-es-json",
        headers={"content-type": "application/json"},
    )
    assert respuesta.status_code == 422
    assert respuesta.json() == {"detail": MENSAJE_PRUEBA}


def test_sin_llaves_la_prueba_responde_503(cliente) -> None:
    """Sin llaves el aviso de prueba no se manda (spec 005, RF-047)."""
    respuesta = cliente.post("/api/avisos/prueba", json={"dispositivo": DISPOSITIVO})
    assert respuesta.status_code == 503
    assert respuesta.json() == {"detail": MENSAJE_SIN_LLAVES}


def test_prueba_de_otro_origen_se_rechaza(cliente_avisos) -> None:
    """Origin ajeno no pide el aviso de prueba (spec 005, DP-15)."""
    respuesta = cliente_avisos.post(
        "/api/avisos/prueba",
        json={"dispositivo": DISPOSITIVO},
        headers={"Origin": ORIGEN_AJENO},
    )
    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": "Origen no permitido"}


def test_un_aviso_de_prueba_con_410_retira_la_suscripcion(
    cliente_avisos: TestClient, servicio_push: _Servicio
) -> None:
    """Un 410 del aviso de prueba retira la suscripción y no reintenta (spec 005, QP-7)."""
    servicio_push.estado = 410
    assert cliente_avisos.post("/api/avisos/suscripcion", json=_cuerpo()).status_code == 200
    respuesta = cliente_avisos.post("/api/avisos/prueba", json={"dispositivo": DISPOSITIVO})
    assert respuesta.status_code == 202
    cliente_avisos.portal.call(cliente_avisos.app.state.notificador.esperar_envios)
    assert len(servicio_push.peticiones) == 1
    vigente = cliente_avisos.portal.call(
        cliente_avisos.app.state.almacen.dispositivo_vigente, _hash(DISPOSITIVO)
    )
    assert vigente is None
    assert cliente_avisos.app.state.almacen.datos.notificaciones == {}


def test_si_falla_retirar_una_suscripcion_en_la_prueba_el_error_se_registra(
    cliente_avisos: TestClient,
    servicio_push: _Servicio,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """El fallo del retiro de fondo se registra sin repetir el aviso (spec 005, QP-7, TK-6)."""
    servicio_push.estado = 410
    monkeypatch.setattr(
        cliente_avisos.app.state.almacen,
        "retirar_dispositivo",
        AsyncMock(side_effect=ErrorDeAlmacen("retirar un dispositivo", "Prueba")),
    )
    assert cliente_avisos.post("/api/avisos/suscripcion", json=_cuerpo()).status_code == 200

    respuesta = cliente_avisos.post("/api/avisos/prueba", json={"dispositivo": DISPOSITIVO})
    assert respuesta.status_code == 202
    cliente_avisos.portal.call(cliente_avisos.app.state.notificador.esperar_envios)

    assert "No se pudo completar el aviso de prueba" in caplog.text
    assert ENDPOINT not in caplog.text
    assert _hash(DISPOSITIVO) not in caplog.text
    assert len(servicio_push.peticiones) == 1
    assert cliente_avisos.app.state.almacen.datos.notificaciones == {}


def test_crear_cobro_invalido_sigue_con_su_mensaje(cliente_avisos) -> None:
    """El 422 de un cobro no cambia de texto (spec 005, DP-17)."""
    respuesta = cliente_avisos.post("/api/cobros", json={"monto": "abc"})
    assert respuesta.status_code == 422
    assert respuesta.json() == {"detail": "Escribe un monto mayor a $0 con máximo 2 decimales"}


def test_ninguna_ruta_de_la_web_dispara_una_notificacion_de_pago(
    cliente_avisos: TestClient, servicio_push: _Servicio
) -> None:
    """Crear, ver, cancelar, el canal y la prueba no mandan un mensaje de pago (RF-021)."""
    cobro = cliente_avisos.post(
        "/api/cobros", json={"monto": 1, "concepto": "Tacos", "dispositivo": DISPOSITIVO}
    ).json()
    assert cliente_avisos.get(f"/api/cobros/{cobro['id']}").status_code == 200
    assert cliente_avisos.post(f"/api/cobros/{cobro['id']}/cancelar").status_code == 200
    assert cliente_avisos.get(f"/api/cobros/{cobro['id']}/eventos").status_code == 200
    assert cliente_avisos.post("/api/avisos/suscripcion", json=_cuerpo()).status_code == 200
    assert (
        cliente_avisos.post("/api/avisos/prueba", json={"dispositivo": DISPOSITIVO}).status_code
        == 202
    )
    cliente_avisos.portal.call(cliente_avisos.app.state.notificador.esperar_envios)
    assert [_descifrar(peticion)["tipo"] for peticion in servicio_push.peticiones] == ["prueba"]


@pytest.mark.asyncio
async def test_un_cliente_que_se_desconecta_no_deja_el_tope_en_un_bucle() -> None:
    """La desconexión durante la lectura termina sin llegar a la ruta (spec 005, DP-17)."""
    lecturas = 0

    async def recibir() -> Message:
        nonlocal lecturas
        lecturas += 1
        assert lecturas <= 3, "El tope siguió leyendo después de la desconexión"
        if lecturas == 1:
            return {"type": "http.request", "body": b"{", "more_body": True}
        return {"type": "http.disconnect"}

    async def ruta(_scope: Scope, _receive: Receive, _send: Send) -> None:
        pytest.fail("La ruta recibió una petición incompleta")

    async def responder(_mensaje: Message) -> None:
        pytest.fail("El tope respondió después de la desconexión")

    alcance: Scope = {"type": "http", "method": "POST", "path": "/api/avisos/prueba", "headers": []}
    await TopeDeCuerpo(ruta)(alcance, recibir, responder)
    assert lecturas == 2
