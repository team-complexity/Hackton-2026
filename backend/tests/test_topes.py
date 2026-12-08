"""Topes diarios del cobro a distancia (spec 007, T019, CE-011)."""

import asyncio
import json
from dataclasses import replace
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi.testclient import TestClient

from app.almacen import AlmacenEnMemoria
from app.config import Configuracion
from app.main import crear_app
from app.pey import ClientePey
from app.reloj import RelojFalso
from tests.conftest import (
    BASE_PEY_DE_PRUEBA,
    CELULAR_FICTICIO,
    LLAVE_FALSA,
    PeySimulado,
    autenticar_de_prueba,
)
from tests.test_autenticacion import registrar
from tests.test_cobro_al_celular import DATOS_CELULAR, RUTA_CELULAR

TOPE_CUENTA = (
    "Llegaste a 5 cobros al celular hoy, el tope de la cuenta gratuita. "
    "Puedes seguir cobrando con QR."
)
TOPE_CELULAR = "Ese celular ya recibió 3 cobros hoy. Prueba mañana o cobra con QR."


def _simular_varios_push(pey: PeySimulado, indice: int) -> None:
    pey.respuestas_a_distancia[("POST", "/codi/pn")] = (
        200,
        {"transactionId": f"push-{indice}"},
    )


def _enviar(
    cliente: TestClient, pey: PeySimulado, indice: int, celular: str | None = None, **campos: str
) -> httpx.Response:
    _simular_varios_push(pey, indice)
    return cliente.post(
        RUTA_CELULAR, json={**DATOS_CELULAR, "celular": celular or f"000000{indice:04d}", **campos}
    )


def test_el_sexto_cobro_del_dia_de_una_cuenta_gratuita_se_rechaza(
    cliente_https: TestClient, pey: PeySimulado, reloj: RelojFalso
) -> None:
    for indice in range(5):
        assert _enviar(cliente_https, pey, indice).status_code == 201
    reloj.avanzar(61)
    sexto = _enviar(cliente_https, pey, 5, respaldo="enlace")
    assert sexto.status_code == 429
    assert sexto.json() == {"detail": TOPE_CUENTA}
    assert len(pey.solicitudes) == 5
    assert cliente_https.post("/api/cobros", json={"monto": 1}).status_code == 201


def test_una_cuenta_premium_pasa_del_quinto(
    cliente: TestClient, pey: PeySimulado, reloj: RelojFalso
) -> None:
    almacen = cliente.app.state.almacen
    cuenta_id = cliente.get("/api/auth/sesion").json()["id"]
    almacen.datos.cuentas[cuenta_id] = replace(almacen.datos.cuentas[cuenta_id], plan="premium")
    for indice in range(5):
        assert _enviar(cliente, pey, indice).status_code == 201
    reloj.avanzar(61)
    for indice in range(5, 8):
        assert _enviar(cliente, pey, indice, CELULAR_FICTICIO).status_code == 201
    bloqueado = _enviar(cliente, pey, 8, CELULAR_FICTICIO)
    assert bloqueado.status_code == 429
    assert bloqueado.json() == {"detail": TOPE_CELULAR}
    assert len(pey.solicitudes) == 8


def test_el_cuarto_cobro_del_dia_al_mismo_celular_se_rechaza_aunque_sea_otra_cuenta(
    cliente: TestClient, pey: PeySimulado
) -> None:
    for indice in range(3):
        assert _enviar(cliente, pey, indice, CELULAR_FICTICIO).status_code == 201
    registrar(cliente, "otra@example.com", "Otro negocio")
    cuarta = _enviar(cliente, pey, 3, CELULAR_FICTICIO)
    assert cuarta.status_code == 429
    assert cuarta.json() == {"detail": TOPE_CELULAR}
    assert len(pey.solicitudes) == 3


def test_el_tope_se_reinicia_a_medianoche_de_la_ciudad_de_mexico(
    cliente_sin_sesion: TestClient, pey: PeySimulado, reloj: RelojFalso
) -> None:
    zona = ZoneInfo("America/Mexico_City")
    antes = datetime(2027, 1, 1, 17, 59, tzinfo=zona).timestamp()
    reloj.avanzar(antes - reloj.ahora())
    cliente = cliente_sin_sesion
    autenticar_de_prueba(cliente)
    for indice in range(3):
        assert _enviar(cliente, pey, indice, CELULAR_FICTICIO).status_code == 201
    reloj.avanzar(6 * 3600)
    assert _enviar(cliente, pey, 3, CELULAR_FICTICIO).json() == {"detail": TOPE_CELULAR}
    reloj.avanzar(60)
    assert _enviar(cliente, pey, 4, CELULAR_FICTICIO).status_code == 201


def test_un_push_rechazado_no_cuenta_y_uno_dudoso_si(cliente: TestClient, pey: PeySimulado) -> None:
    for indice in range(2):
        assert _enviar(cliente, pey, indice, CELULAR_FICTICIO).status_code == 201
    pey.respuestas_a_distancia[("POST", "/codi/pn")] = (400, {})
    rechazo = cliente.post(RUTA_CELULAR, json=DATOS_CELULAR)
    assert rechazo.status_code == 502
    assert rechazo.json()["puede_usar_enlace"]
    pey.tiempo_agotado = True
    dudoso = cliente.post(RUTA_CELULAR, json=DATOS_CELULAR)
    assert dudoso.status_code == 502
    assert not dudoso.json()["puede_usar_enlace"]
    pey.tiempo_agotado = False
    assert cliente.post(RUTA_CELULAR, json=DATOS_CELULAR).json() == {"detail": TOPE_CELULAR}
    assert len(pey.solicitudes) == 4


@pytest.mark.asyncio
async def test_dos_peticiones_simultaneas_al_quinto_cobro_dejan_solo_cinco(
    configuracion: Configuracion,
    pey: PeySimulado,
    reloj: RelojFalso,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    almacen = AlmacenEnMemoria(reloj=reloj)
    contar_original = almacen.contar_al_celular_desde

    async def contar(negocio_id: str, desde: float, espera: float = 5) -> int:
        numero = await contar_original(negocio_id, desde, espera)
        await asyncio.sleep(0)
        return numero

    async def pey_lento(solicitud: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0)
        cobro_id = json.loads(solicitud.content)["metadata"]["cobro_id"]
        pey.respuestas_a_distancia[("POST", "/codi/pn")] = (200, {"transactionId": cobro_id})
        return pey(solicitud)

    monkeypatch.setattr(almacen, "contar_al_celular_desde", contar)
    http = httpx.AsyncClient(transport=httpx.MockTransport(pey_lento))
    cliente_pey = ClientePey(BASE_PEY_DE_PRUEBA, LLAVE_FALSA, http)
    config = configuracion.model_copy(update={"limite_cobros_por_minuto": 10})
    app = crear_app(config, cliente_pey, reloj, almacen=almacen, tareas_en_segundo_plano=False)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as cliente,
    ):
        registro = await cliente.post(
            "/api/auth/registro",
            json={
                "nombre": "Tienda Ana",
                "correo": "ana@example.com",
                "contrasena": "Segura-123456!",
            },
        )
        assert registro.status_code == 201
        for indice in range(4):
            datos = {**DATOS_CELULAR, "celular": f"000000{indice:04d}"}
            assert (await cliente.post(RUTA_CELULAR, json=datos)).status_code == 201
        respuestas = await asyncio.gather(
            cliente.post(RUTA_CELULAR, json={**DATOS_CELULAR, "celular": "0" * 9 + "4"}),
            cliente.post(RUTA_CELULAR, json={**DATOS_CELULAR, "celular": "0" * 9 + "5"}),
        )
    assert sorted(respuesta.status_code for respuesta in respuestas) == [201, 429]
    assert len(almacen.datos.cobros) == len(pey.solicitudes) == 5
