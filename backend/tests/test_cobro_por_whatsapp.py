"""Cobros por WhatsApp, filtro de direcciones y salud (spec 007, T045)."""

import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from standardwebhooks import webhooks

from app.canal import flujo_de_avisos
from app.config import Configuracion
from app.eventos import Difusor
from app.reloj import RelojFalso
from app.topes import TopesDiarios
from tests.conftest import MetaSimulado, PeySimulado, autenticar_de_prueba, enviar_aviso
from tests.test_cobro_al_celular import DATOS_CELULAR, RUTA_CELULAR

_DATOS = {**DATOS_CELULAR, "avisar_whatsapp": True}


@pytest.fixture
def sesion_meta(cliente_meta: TestClient) -> TestClient:
    """Abre sesión del negocio de prueba (spec 007, RF-019)."""
    autenticar_de_prueba(cliente_meta)
    return cliente_meta


def _crear(cliente: TestClient, **cambios: object) -> dict:
    respuesta = cliente.post(RUTA_CELULAR, json={**_DATOS, **cambios})
    assert respuesta.status_code == 201
    return respuesta.json()


def _enviar_pago(
    cliente: TestClient, id_aviso: str = "aviso-1", *, via_enlace: bool = False
) -> httpx.Response:
    hora = cliente.app.state.reloj.ahora()
    if via_enlace:
        cuerpo = {
            "type": "payment_link.status_updated",
            "paymentLinkId": "enlace-1",
            "status": "PAID",
            "transactions": [
                {
                    "transactionId": "pago-enlace",
                    "paymentMethod": "CARD",
                    "datePaid": int(hora),
                    "amount": 2,
                    "amountBreakdown": {"base": 1.5},
                }
            ],
        }
    else:
        cuerpo = {
            "type": "codi.pn.payment_received",
            "transactionId": "push-1",
            "amount": 1.5,
            "datePaid": int(hora),
        }
    return enviar_aviso(cliente, cuerpo, id_aviso, momento=datetime.fromtimestamp(hora, UTC))


@pytest.fixture
def firma_de_pey(reloj: RelojFalso, monkeypatch: pytest.MonkeyPatch) -> None:
    """La verificación y la firma comparten el reloj controlado (spec 007, RF-007)."""
    fecha = Mock(wraps=datetime)
    fecha.now.side_effect = lambda tz: datetime.fromtimestamp(reloj.ahora(), tz)
    monkeypatch.setattr(webhooks, "datetime", fecha)


def test_con_la_casilla_marcada_salen_push_y_aviso(
    sesion_meta: TestClient, pey: PeySimulado, meta: MetaSimulado
) -> None:
    creado = _crear(sesion_meta)
    assert [solicitud.url.path for solicitud in pey.solicitudes] == ["/codi/pn"]
    assert creado["whatsapp"] == {"aviso": "enviado", "confirmacion": None}
    assert meta.mensajes[0]["template"]["name"] == "aviso_de_cobro"


@pytest.mark.parametrize("datos", [DATOS_CELULAR, {**DATOS_CELULAR, "avisar_whatsapp": False}])
def test_con_la_casilla_desmarcada_solo_sale_el_push(
    sesion_meta: TestClient, pey: PeySimulado, meta: MetaSimulado, datos: dict
) -> None:
    respuesta = sesion_meta.post(RUTA_CELULAR, json=datos)
    assert respuesta.status_code == 201
    assert respuesta.json()["whatsapp"] is None
    assert [solicitud.url.path for solicitud in pey.solicitudes] == ["/codi/pn"]
    assert not meta.mensajes


@pytest.mark.parametrize("estado", [400, 500])
def test_sin_push_no_sale_aviso_hasta_crear_el_enlace(
    sesion_meta: TestClient, pey: PeySimulado, meta: MetaSimulado, estado: int
) -> None:
    pey.respuestas_a_distancia[("POST", "/codi/pn")] = (estado, {})
    respuesta = sesion_meta.post(RUTA_CELULAR, json=_DATOS)
    assert respuesta.status_code == 502
    assert respuesta.json()["puede_usar_enlace"] is (estado == 400)
    assert not meta.mensajes
    if estado == 400:
        assert _crear(sesion_meta, respaldo="enlace")["whatsapp"]["aviso"] == "enviado"
        assert meta.mensajes[0]["template"]["name"] == "enlace_de_pago"


@pytest.mark.parametrize("respaldo", [False, True])
def test_el_enlace_de_un_cobro_con_whatsapp_se_manda_por_whatsapp(
    sesion_meta: TestClient, reloj: RelojFalso, meta: MetaSimulado, respaldo: bool
) -> None:
    sesion_meta.portal.call(
        sesion_meta.app.state.almacen.guardar_contacto, DATOS_CELULAR["celular"], reloj.ahora()
    )
    if respaldo:
        creado = _crear(sesion_meta, respaldo="enlace")
        assert creado["whatsapp"]["aviso"] == "enviado"
        assert len(meta.mensajes) == 1
    else:
        creado = _crear(sesion_meta)
        ruta = f"/api/cobros/{creado['id']}/enlace"
        assert sesion_meta.post(ruta).status_code == 200
        assert sesion_meta.post(ruta).status_code == 200
        assert len(meta.mensajes) == 2
    assert meta.mensajes[-1]["text"]["body"] == (
        "Negocio de prueba te envió un enlace para pagar $1.50 por Pastel: https://pey.prueba/uno"
    )


def test_si_meta_rechaza_el_aviso_el_push_sigue_y_la_web_lo_dice(
    sesion_meta: TestClient, pey: PeySimulado, meta: MetaSimulado, monkeypatch: pytest.MonkeyPatch
) -> None:
    eventos = []
    monkeypatch.setattr(Difusor, "publicar", lambda _, *datos: eventos.append(datos))
    meta.respuesta = httpx.Response(400, json={"error": {"code": 131030}})
    creado = _crear(sesion_meta)
    assert [solicitud.url.path for solicitud in pey.solicitudes] == ["/codi/pn"]
    assert creado["whatsapp"] == {"aviso": "no_llego", "confirmacion": None}
    assert eventos == [(creado["id"], "whatsapp", creado)]


@pytest.mark.parametrize("primero_por_consulta", [False, True])
def test_al_pagar_sale_una_sola_confirmacion(
    sesion_meta: TestClient,
    pey: PeySimulado,
    meta: MetaSimulado,
    reloj: RelojFalso,
    firma_de_pey: None,
    primero_por_consulta: bool,
) -> None:
    creado = _crear(sesion_meta)
    ruta = f"/api/cobros/{creado['id']}"
    assert sesion_meta.post(f"{ruta}/enlace").status_code == 200
    pey.respuestas_a_distancia[("GET", "/transaction/push-1")] = (
        200,
        {"status": "PAID", "amount": 1.5, "datePaid": int(reloj.ahora())},
    )
    pey.respuestas_a_distancia[("GET", "/payment-link/enlace-1")] = (200, {"status": "PENDING"})
    if primero_por_consulta:
        assert sesion_meta.get(ruta).json()["estado"] == "pagado"
    assert _enviar_pago(sesion_meta).status_code == 200
    assert _enviar_pago(sesion_meta, "aviso-duplicado").status_code == 200
    assert sesion_meta.get(ruta).json()["estado"] == "pagado"
    assert _enviar_pago(sesion_meta, "aviso-enlace", via_enlace=True).status_code == 200
    sesion_meta.portal.call(sesion_meta.app.state.mensajero_whatsapp.esperar_envios)
    pagado = sesion_meta.get(ruta).json()
    assert pagado["pagado_dos_veces"] is True
    assert pagado["whatsapp"]["confirmacion"] == "enviado"
    assert [m["template"]["name"] for m in meta.mensajes] == [
        "aviso_de_cobro",
        "enlace_de_pago",
        "pago_confirmado",
    ]


def test_un_pago_tardio_tambien_confirma(
    sesion_meta: TestClient, reloj: RelojFalso, meta: MetaSimulado, firma_de_pey: None
) -> None:
    creado = _crear(sesion_meta, duracion_segundos=360)
    reloj.avanzar(361)
    assert _enviar_pago(sesion_meta).status_code == 200
    sesion_meta.portal.call(sesion_meta.app.state.mensajero_whatsapp.esperar_envios)
    pagado = sesion_meta.get(f"/api/cobros/{creado['id']}").json()
    assert pagado["estado"] == "pagado"
    assert pagado["whatsapp"]["confirmacion"] == "enviado"
    assert meta.mensajes[-1]["template"]["name"] == "pago_confirmado"


def test_si_la_confirmacion_falla_el_cobro_sigue_pagado_y_se_marca(
    sesion_meta: TestClient, meta: MetaSimulado, firma_de_pey: None
) -> None:
    creado = _crear(sesion_meta)
    meta.tiempo_agotado = True
    assert _enviar_pago(sesion_meta).status_code == 200
    sesion_meta.portal.call(sesion_meta.app.state.mensajero_whatsapp.esperar_envios)
    pagado = sesion_meta.get(f"/api/cobros/{creado['id']}").json()
    assert pagado["estado"] == "pagado"
    assert pagado["whatsapp"] == {"aviso": "enviado", "confirmacion": "no_llego"}


@pytest.mark.parametrize("concepto", ["paga en bit.ly/x", "http://x", "www.x", "TACOS.MX"])
def test_con_aviso_por_whatsapp_se_rechaza_un_concepto_con_direccion(
    sesion_meta: TestClient,
    pey: PeySimulado,
    meta: MetaSimulado,
    concepto: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(TopesDiarios, "guardar", _no_debe_alcanzar_los_topes)
    respuesta = sesion_meta.post(RUTA_CELULAR, json={**_DATOS, "concepto": concepto})
    assert respuesta.status_code == 422
    assert respuesta.json()["detail"] == (
        "Para avisar por WhatsApp, el concepto no puede llevar direcciones de internet"
    )
    assert not pey.solicitudes
    assert not meta.mensajes
    assert not sesion_meta.app.state.almacen.datos.cobros


def test_con_aviso_por_whatsapp_se_rechaza_un_negocio_con_direccion(
    cliente_meta: TestClient, pey: PeySimulado, meta: MetaSimulado
) -> None:
    assert (
        cliente_meta.post(
            "/api/auth/registro",
            json={
                "nombre": "Mi negocio www.x",
                "correo": "tienda@example.com",
                "contrasena": "Contrasena-segura-123",
            },
        ).status_code
        == 201
    )
    respuesta = cliente_meta.post(RUTA_CELULAR, json=_DATOS)
    assert respuesta.status_code == 422
    assert respuesta.json()["detail"] == (
        "El nombre de tu negocio parece una dirección de internet. Envía sin avisar por WhatsApp"
    )
    assert not pey.solicitudes
    assert not meta.mensajes
    assert not cliente_meta.app.state.almacen.datos.cobros


def test_sin_aviso_por_whatsapp_el_concepto_con_punto_se_acepta(sesion_meta: TestClient) -> None:
    assert (
        _crear(sesion_meta, avisar_whatsapp=False, concepto="Mi tienda en tacos.mx")["whatsapp"]
        is None
    )


@pytest.mark.parametrize("concepto", ["1.5 kg", "S.A."])
def test_un_concepto_con_kg_o_sa_pasa_el_filtro(sesion_meta: TestClient, concepto: str) -> None:
    assert _crear(sesion_meta, concepto=concepto)["whatsapp"]["aviso"] == "enviado"


@pytest.mark.parametrize(
    "campo",
    [
        None,
        "whatsapp_phone_number_id",
        "whatsapp_token",
        "whatsapp_app_secret",
        "whatsapp_verify_token",
    ],
)
def test_salud_dice_si_whatsapp_esta_configurado_sin_valores(
    abrir_con_meta: Callable[..., TestClient], configuracion_meta: Configuracion, campo: str | None
) -> None:
    config = configuracion_meta
    if campo:
        vacio = "" if campo == "whatsapp_phone_number_id" else SecretStr("")
        config = config.model_copy(update={campo: vacio})
    with abrir_con_meta(config) as cliente:
        salud = cliente.get("/salud")
    assert salud.json()["whatsapp_configurado"] is (campo is None)
    assert all("inventad" not in str(valor) for valor in salud.json().values())


def test_ningun_registro_ni_respuesta_trae_los_secretos_de_meta(
    sesion_meta: TestClient,
    configuracion_meta: Configuracion,
    meta: MetaSimulado,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    secretos = (
        configuracion_meta.whatsapp_token.get_secret_value(),
        configuracion_meta.whatsapp_app_secret.get_secret_value(),
        configuracion_meta.whatsapp_verify_token.get_secret_value(),
        configuracion_meta.whatsapp_phone_number_id,
    )
    meta.respuesta = httpx.Response(
        401, json={"error": {"code": 190, "message": " ".join(secretos)}}
    )
    creado = _crear(sesion_meta)
    salud = sesion_meta.get("/salud")
    logging.getLogger("uvicorn.access").info(
        '%s - "%s %s HTTP/%s" %d',
        "127.0.0.1",
        "GET",
        f"/webhooks/whatsapp?hub.verify_token={secretos[2]}",
        "1.1",
        403,
    )
    comprobados = caplog.text + salud.text + json.dumps(creado)
    assert all(secreto not in comprobados for secreto in secretos)


@pytest.mark.asyncio
async def test_el_canal_entrega_el_evento_whatsapp(reloj: RelojFalso) -> None:
    difusor = Difusor()
    cobro = Mock(id="cobro-prueba", fin_ventana=reloj.ahora() + 30)
    cobro.publico.return_value = {"whatsapp": {"aviso": "no_llego", "confirmacion": None}}
    consulta = Mock(consultar=_consulta_inesperada)
    flujo = flujo_de_avisos(cobro, difusor, consulta, reloj)
    try:
        await anext(flujo)
        await anext(flujo)
        difusor.publicar(cobro.id, "whatsapp", cobro.publico())
        assert await anext(flujo) == f"event: whatsapp\ndata: {json.dumps(cobro.publico())}\n\n"
    finally:
        await flujo.aclose()


async def _consulta_inesperada(*_argumentos: object, **_opciones: object) -> None:
    pytest.fail("El canal debe entregar el evento pendiente antes de consultar")


async def _no_debe_alcanzar_los_topes(*_argumentos: object) -> None:
    pytest.fail("El filtro de direcciones se aplica antes de los topes")
