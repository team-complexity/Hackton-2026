"""Enlaces de respaldo con pey simulado (spec 007, T020)."""

import asyncio
import json
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient

from app.cobros import Cobro
from app.pey import EnlacePey
from tests.conftest import CELULAR_FICTICIO, PeySimulado
from tests.test_autenticacion import registrar
from tests.test_cobro_al_celular import DATOS_CELULAR, RUTA_CELULAR


def _guardar_cobro(cliente: TestClient) -> Cobro:
    cuenta_id = cliente.get("/api/auth/sesion").json()["id"]
    repo = cliente.app.state.cobros
    cobro = repo.nuevo(
        Decimal("1.5"),
        "Pastel",
        600,
        cliente.app.state.reloj.ahora(),
        negocio_id=cuenta_id,
        canal="celular",
        celular=CELULAR_FICTICIO,
    )
    assert cliente.portal is not None
    cliente.portal.call(repo.guardar_nuevo, cobro)
    return cobro


def _ruta(cobro: Cobro) -> str:
    return f"/api/cobros/{cobro.id}/enlace"


def test_el_enlace_se_crea_sin_propina_por_el_mismo_monto(
    cliente_https: TestClient, pey: PeySimulado
) -> None:
    cobro = _guardar_cobro(cliente_https)
    enlace = cliente_https.post(_ruta(cobro))
    assert enlace.status_code == 200
    assert enlace.headers["cache-control"] == "no-store"
    assert enlace.json()["enlace_url"] == "https://pey.prueba/uno"
    assert enlace.json()["celular_ultimos4"] == CELULAR_FICTICIO[-4:]
    assert CELULAR_FICTICIO not in enlace.text
    (solicitud,) = pey.solicitudes
    assert (solicitud.method, solicitud.url.path) == ("POST", "/payment-link/create")
    assert json.loads(solicitud.content) == {
        "amount": 1.5,
        "hasTip": False,
        "isMultiplePayments": False,
        "clientReferenceId": cobro.id,
        "metadata": {"cobro_id": cobro.id, "concepto": "Pastel"},
        "successUrl": "https://negocio.prueba/pago-listo.html",
        "backUrl": "https://negocio.prueba/pago-sin-completar.html",
    }


def test_pedir_el_enlace_dos_veces_devuelve_el_mismo(
    cliente_https: TestClient, pey: PeySimulado
) -> None:
    cobro = _guardar_cobro(cliente_https)
    primero = cliente_https.post(_ruta(cobro))
    segundo = cliente_https.post(_ruta(cobro))
    assert primero.status_code == segundo.status_code == 200
    assert primero.json()["enlace_url"] == segundo.json()["enlace_url"]
    assert len(pey.solicitudes) == 1


def test_pedir_el_enlace_al_mismo_tiempo_llama_una_vez_a_pey(
    cliente_https: TestClient, pey: PeySimulado, monkeypatch: pytest.MonkeyPatch
) -> None:
    cobro = _guardar_cobro(cliente_https)
    cliente_pey = cliente_https.app.state.pey
    crear_original = cliente_pey.crear_enlace

    async def crear_lento(cobro: Cobro, origenes: list[str]) -> EnlacePey:
        await asyncio.sleep(0)
        return await crear_original(cobro, origenes)

    async def pedir_dos_enlaces() -> list[httpx.Response]:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=cliente_https.app),
            base_url=str(cliente_https.base_url),
            cookies=cliente_https.cookies,
        ) as cliente:
            return await asyncio.gather(cliente.post(_ruta(cobro)), cliente.post(_ruta(cobro)))

    monkeypatch.setattr(cliente_pey, "crear_enlace", crear_lento)
    assert cliente_https.portal is not None
    primero, segundo = cliente_https.portal.call(pedir_dos_enlaces)
    assert primero.status_code == segundo.status_code == 200
    assert primero.json()["enlace_url"] == segundo.json()["enlace_url"]
    assert len(pey.solicitudes) == 1


@pytest.mark.parametrize("estado", ["vencido", "cancelado", "pagado"])
@pytest.mark.parametrize("con_enlace", [False, True])
def test_no_se_crea_enlace_de_un_cobro_vencido(
    cliente_https: TestClient, pey: PeySimulado, estado: str, con_enlace: bool
) -> None:
    cobro = _guardar_cobro(cliente_https)
    assert cliente_https.portal is not None
    repo = cliente_https.app.state.cobros
    reloj = cliente_https.app.state.reloj
    if con_enlace:
        cliente_https.portal.call(repo.vincular_enlace, cobro, "primero", "https://pey.prueba/uno")
    if estado == "vencido":
        reloj.avanzar(cobro.duracion_segundos)
    elif estado == "cancelado":
        cliente_https.portal.call(repo.cancelar, cobro, reloj.ahora())
    else:
        cliente_https.portal.call(
            repo.registrar_pago, cobro, "pago-1", Decimal("1.5"), None, int(reloj.ahora()), "aviso"
        )
    respuesta = cliente_https.post(_ruta(cobro))
    assert respuesta.status_code == 409
    assert respuesta.json() == {"detail": "Este cobro ya no está en espera. Crea uno nuevo."}
    assert pey.solicitudes == []


def test_un_cobro_con_qr_no_lleva_enlace(cliente_https: TestClient, pey: PeySimulado) -> None:
    creado = cliente_https.post("/api/cobros", json={"monto": 1.5})
    assert creado.status_code == 201
    respuesta = cliente_https.post(f"/api/cobros/{creado.json()['id']}/enlace")
    assert respuesta.status_code == 409
    assert respuesta.json() == {"detail": "Este cobro es con QR; no lleva enlace"}
    assert len(pey.solicitudes) == 1


def test_el_enlace_de_otra_cuenta_responde_404(cliente_https: TestClient, pey: PeySimulado) -> None:
    cobro = _guardar_cobro(cliente_https)
    registrar(cliente_https, "otra@example.com", "Otro negocio")
    respuesta = cliente_https.post(_ruta(cobro))
    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": "Ese cobro no existe"}
    assert pey.solicitudes == []


def test_el_enlace_sin_sesion_responde_401(cliente_https: TestClient, pey: PeySimulado) -> None:
    cobro = _guardar_cobro(cliente_https)
    cliente_https.cookies.clear()
    respuesta = cliente_https.post(_ruta(cobro))
    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": "Inicia sesión para continuar"}
    assert pey.solicitudes == []


def test_sin_origen_https_el_enlace_responde_503(cliente: TestClient, pey: PeySimulado) -> None:
    respuesta = cliente.post(_ruta(_guardar_cobro(cliente)))
    assert respuesta.status_code == 503
    assert respuesta.json() == {
        "detail": "El enlace necesita la dirección pública con HTTPS del servidor"
    }
    assert pey.solicitudes == []


def test_si_pey_rechaza_el_enlace_responde_502(cliente_https: TestClient, pey: PeySimulado) -> None:
    cobro = _guardar_cobro(cliente_https)
    pey.respuestas_a_distancia[("POST", "/payment-link/create")] = (400, {})
    respuesta = cliente_https.post(_ruta(cobro))
    assert respuesta.status_code == 502
    assert respuesta.json() == {"detail": "No se pudo crear el enlace con pey. Intenta de nuevo."}
    assert cobro.enlace_url is None


def test_si_falla_el_respaldo_al_crear_el_cobro_se_descarta(
    cliente_https: TestClient, pey: PeySimulado
) -> None:
    pey.sin_conexion = True
    respuesta = cliente_https.post(RUTA_CELULAR, json={**DATOS_CELULAR, "respaldo": "enlace"})
    assert respuesta.status_code == 502
    assert cliente_https.app.state.almacen.datos.cobros == {}
