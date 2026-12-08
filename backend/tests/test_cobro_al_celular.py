"""Creación de cobros al celular con pey simulado (spec 007, T018)."""

import hashlib
import json
import logging
from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from standardwebhooks import webhooks

from app.almacen import AlmacenEnMemoria
from app.reloj import RelojFalso
from tests.conftest import CELULAR_FICTICIO, PeySimulado, enviar_aviso
from tests.test_autenticacion import registrar

RUTA_CELULAR = "/api/cobros/celular"
DATOS_CELULAR = {"monto": 1.5, "concepto": "Pastel", "celular": CELULAR_FICTICIO}


def _guardados(cliente: TestClient) -> dict:
    almacen = cliente.app.state.almacen
    assert isinstance(almacen, AlmacenEnMemoria)
    return almacen.datos.cobros


@pytest.mark.parametrize("duracion", [{}, {"duracion_segundos": None}, {"duracion_segundos": 1800}])
def test_un_cobro_al_celular_pide_el_push_a_pey_con_la_duracion_elegida(
    cliente: TestClient, pey: PeySimulado, duracion: dict
) -> None:
    celular_con_separadores = (
        f"{CELULAR_FICTICIO[:2]} {CELULAR_FICTICIO[2:6]}-{CELULAR_FICTICIO[6:]}"
    )
    creado = cliente.post(
        RUTA_CELULAR, json={**DATOS_CELULAR, **duracion, "celular": celular_con_separadores}
    )
    assert creado.status_code == 201
    assert creado.headers["cache-control"] == "no-store"
    cobro = creado.json()
    esperada = duracion.get("duracion_segundos") or 600
    assert cobro["duracion_segundos"] == esperada
    assert cobro["canal"] == "celular"
    assert cobro["estado"] == "pendiente"
    assert cobro["qr"] is cobro["qr_imagen"] is cobro["enlace_url"] is None
    assert cobro["celular_ultimos4"] == CELULAR_FICTICIO[-4:]
    (solicitud,) = pey.solicitudes
    assert (solicitud.method, solicitud.url.path) == ("POST", "/codi/pn")
    assert json.loads(solicitud.content) == {
        "amount": 1.5,
        "phoneNumber": CELULAR_FICTICIO,
        "concept": "Pastel",
        "expiration": esperada,
        "numRef": _guardados(cliente)[cobro["id"]]["num_ref"],
        "metadata": {"cobro_id": cobro["id"]},
    }
    assert _guardados(cliente)[cobro["id"]]["pn_transaccion_id"] == "push-1"


@pytest.mark.parametrize(
    "monto",
    [{}, {"monto": None}, {"monto": 0}, {"monto": 101}, {"monto": 0.001}, {"monto": "1.5"}],
    ids=["ausente", "nulo", "cero", "sobre-el-maximo", "tres-decimales", "texto"],
)
def test_un_cobro_al_celular_sin_monto_se_rechaza(
    cliente: TestClient, pey: PeySimulado, monto: dict
) -> None:
    respuesta = cliente.post(RUTA_CELULAR, json={"celular": CELULAR_FICTICIO, **monto})
    assert respuesta.status_code == 422
    assert respuesta.json() == {"detail": "Escribe el monto que vas a cobrar"}
    assert pey.solicitudes == []
    assert _guardados(cliente) == {}


@pytest.mark.parametrize(
    "celular",
    ["+52 " + CELULAR_FICTICIO, CELULAR_FICTICIO[1:], "0" + CELULAR_FICTICIO, 123, "０" * 10],
    ids=["prefijo", "corto", "largo", "numero", "unicode"],
)
def test_un_celular_que_no_tiene_10_digitos_se_rechaza_sin_llamar_a_pey(
    cliente: TestClient, pey: PeySimulado, celular: object
) -> None:
    respuesta = cliente.post(RUTA_CELULAR, json={**DATOS_CELULAR, "celular": celular})
    assert respuesta.status_code == 422
    assert respuesta.json() == {"detail": "Escribe los 10 dígitos del celular, sin +52"}
    assert pey.solicitudes == []
    assert _guardados(cliente) == {}


@pytest.mark.parametrize("duracion", [0, 359, 86_401, "600", True])
def test_una_duracion_de_cero_o_fuera_de_rango_se_rechaza(
    cliente: TestClient, pey: PeySimulado, duracion: object
) -> None:
    respuesta = cliente.post(RUTA_CELULAR, json={**DATOS_CELULAR, "duracion_segundos": duracion})
    assert respuesta.status_code == 422
    assert respuesta.json() == {"detail": "Elige una duración entre 6 minutos y 24 horas"}
    assert pey.solicitudes == []
    assert _guardados(cliente) == {}


@pytest.mark.parametrize(
    ("campo", "valor", "mensaje"),
    [
        ("concepto", "a" * 41, "El concepto puede tener máximo 40 letras"),
        ("concepto", "inválido\n", "El concepto tiene caracteres no válidos"),
        ("dispositivo", "mal", "No se pudo identificar este dispositivo. Recarga la página."),
    ],
)
def test_el_concepto_y_el_dispositivo_siguen_las_reglas_del_cobro_qr(
    cliente: TestClient, pey: PeySimulado, campo: str, valor: str, mensaje: str
) -> None:
    respuesta = cliente.post(RUTA_CELULAR, json={**DATOS_CELULAR, campo: valor})
    assert respuesta.status_code == 422
    assert respuesta.json() == {"detail": mensaje}
    assert pey.solicitudes == []
    assert _guardados(cliente) == {}


def test_sin_sesion_responde_401(cliente_sin_sesion: TestClient, pey: PeySimulado) -> None:
    respuesta = cliente_sin_sesion.post(RUTA_CELULAR, content=b"{")
    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": "Inicia sesión para continuar"}
    assert pey.solicitudes == []


def test_con_origin_ajeno_responde_403(cliente: TestClient, pey: PeySimulado) -> None:
    respuesta = cliente.post(RUTA_CELULAR, content=b"{", headers={"Origin": "https://otro.ejemplo"})
    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": "Origen no permitido"}
    assert pey.solicitudes == []


def test_el_dispositivo_se_guarda_con_hash(cliente: TestClient) -> None:
    dispositivo = "a" * 43
    creado = cliente.post(RUTA_CELULAR, json={**DATOS_CELULAR, "dispositivo": dispositivo})
    assert creado.status_code == 201
    assert dispositivo not in creado.text
    assert (
        _guardados(cliente)[creado.json()["id"]]["dispositivo_hash"]
        == hashlib.sha256(dispositivo.encode()).hexdigest()
    )


@pytest.mark.parametrize("estado", [400, 404, 422])
def test_si_pey_rechaza_el_push_no_queda_cobro_y_se_ofrece_el_enlace(
    cliente: TestClient, pey: PeySimulado, estado: int
) -> None:
    pey.respuestas_a_distancia[("POST", "/codi/pn")] = (estado, {})
    respuesta = cliente.post(RUTA_CELULAR, json=DATOS_CELULAR)
    assert respuesta.status_code == 502
    assert respuesta.json() == {
        "detail": "No se pudo enviar el cobro a ese celular.",
        "puede_usar_enlace": True,
    }
    assert _guardados(cliente) == {}


@pytest.mark.parametrize("falla", ["tiempo_agotado", "sin_conexion", "500"])
def test_si_pey_no_contesta_el_push_el_cobro_queda_cancelado_sin_enlace(
    cliente: TestClient, pey: PeySimulado, reloj: RelojFalso, falla: str
) -> None:
    if falla == "500":
        pey.respuestas_a_distancia[("POST", "/codi/pn")] = (500, {})
    else:
        setattr(pey, falla, True)
    respuesta = cliente.post(RUTA_CELULAR, json=DATOS_CELULAR)
    assert respuesta.status_code == 502
    assert respuesta.json() == {
        "detail": "No se pudo confirmar el envío con pey. Intenta de nuevo.",
        "puede_usar_enlace": False,
    }
    (cobro,) = _guardados(cliente).values()
    assert cobro["cancelado_en"] == int(reloj.ahora())
    assert cobro["enlace_url"] is cobro["pn_transaccion_id"] is None


def test_un_429_de_pey_dice_que_pey_esta_ocupado(cliente: TestClient, pey: PeySimulado) -> None:
    pey.respuestas_a_distancia[("POST", "/codi/pn")] = (429, {})
    respuesta = cliente.post(RUTA_CELULAR, json=DATOS_CELULAR)
    assert respuesta.status_code == 502
    assert respuesta.json() == {
        "detail": "pey está ocupado. Intenta de nuevo en un minuto.",
        "puede_usar_enlace": False,
    }
    assert _guardados(cliente) == {}


def test_pey_en_mantenimiento_responde_503(cliente: TestClient, pey: PeySimulado) -> None:
    pey.respuestas_a_distancia[("POST", "/codi/pn")] = (503, {})
    respuesta = cliente.post(RUTA_CELULAR, json=DATOS_CELULAR)
    assert respuesta.status_code == 503
    assert respuesta.json() == {
        "detail": "pey está en mantenimiento. Intenta de nuevo en unos minutos."
    }


@pytest.mark.parametrize("estado", [401, 403])
def test_la_llave_rechazada_responde_502_sin_enlace(
    cliente: TestClient, pey: PeySimulado, estado: int
) -> None:
    """La llave rechazada descarta el cobro y no ofrece el enlace, que fallaría igual."""
    pey.respuestas_a_distancia[("POST", "/codi/pn")] = (estado, {})
    respuesta = cliente.post(RUTA_CELULAR, json=DATOS_CELULAR)
    assert respuesta.status_code == 502
    assert respuesta.json() == {
        "detail": "pey rechazó la llave del servidor",
        "puede_usar_enlace": False,
    }
    assert _guardados(cliente) == {}


def test_el_respaldo_con_enlace_crea_el_cobro_sin_push(
    cliente_https: TestClient, pey: PeySimulado
) -> None:
    creado = cliente_https.post(RUTA_CELULAR, json={**DATOS_CELULAR, "respaldo": "enlace"})
    assert creado.status_code == 201
    assert creado.json()["enlace_url"] == "https://pey.prueba/uno"
    assert [(peticion.method, peticion.url.path) for peticion in pey.solicitudes] == [
        ("POST", "/payment-link/create")
    ]


def test_otra_cuenta_no_ve_el_cobro_al_celular(cliente: TestClient) -> None:
    creado = cliente.post(RUTA_CELULAR, json=DATOS_CELULAR)
    assert creado.status_code == 201
    registrar(cliente, "otra@example.com", "Otro negocio")
    ajeno = cliente.get(f"/api/cobros/{creado.json()['id']}")
    assert ajeno.status_code == 404


def test_ninguna_respuesta_trae_el_celular_completo(cliente: TestClient, reloj: RelojFalso) -> None:
    creado = cliente.post(RUTA_CELULAR, json=DATOS_CELULAR)
    assert creado.status_code == 201
    ruta = f"/api/cobros/{creado.json()['id']}"
    consulta = cliente.get(ruta)
    cancelado = cliente.post(f"{ruta}/cancelar")
    reloj.avanzar(1201)
    eventos = cliente.get(f"{ruta}/eventos")
    for respuesta in (creado, consulta, cancelado, eventos):
        assert respuesta.is_success
        assert CELULAR_FICTICIO not in respuesta.text
        assert f'"celular_ultimos4":"{CELULAR_FICTICIO[-4:]}"' in respuesta.text.replace(" ", "")
    assert "event: fin" in eventos.text


def test_los_registros_no_traen_el_celular_completo(
    cliente: TestClient, pey: PeySimulado, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="pago_facil")
    creado = cliente.post(RUTA_CELULAR, json=DATOS_CELULAR)
    assert creado.status_code == 201
    pey.respuestas_a_distancia[("POST", "/codi/pn")] = (400, {})
    assert cliente.post(RUTA_CELULAR, json=DATOS_CELULAR).status_code == 502
    registros = [
        r.getMessage() for r in caplog.records if f"requestId={pey.request_id}" in r.message
    ]
    assert len(registros) == 2
    assert all(CELULAR_FICTICIO[-4:] in mensaje for mensaje in registros)
    assert creado.json()["id"] in registros[0]
    assert CELULAR_FICTICIO not in caplog.text


def test_cancelar_un_cobro_al_celular_sigue_registrando_pagos(
    cliente: TestClient, reloj: RelojFalso, monkeypatch: pytest.MonkeyPatch
) -> None:
    creado = cliente.post(RUTA_CELULAR, json=DATOS_CELULAR)
    assert creado.status_code == 201
    cobro_id = creado.json()["id"]
    ruta = f"/api/cobros/{cobro_id}"
    cancelado = cliente.post(f"{ruta}/cancelar")
    assert cancelado.json()["estado"] == "cancelado"
    reloj.avanzar(1)
    ahora = datetime.fromtimestamp(reloj.ahora(), UTC)
    fecha = Mock(wraps=datetime)
    fecha.now.return_value = ahora
    monkeypatch.setattr(webhooks, "datetime", fecha)
    aviso = enviar_aviso(
        cliente,
        {
            "type": "codi.pn.payment_received",
            "transactionId": "push-1",
            "metadata": {"externalMetadata": {"cobro_id": cobro_id}},
            "amount": 1.5,
            "datePaid": int(reloj.ahora()),
        },
        momento=ahora,
    )
    assert aviso.json() == {"recibido": True, "procesado": True}
    pagado = cliente.get(ruta).json()
    assert pagado["estado"] == "pagado"
    assert pagado["numero_de_pagos"] == 1


def test_el_cobro_al_celular_comparte_el_limite_por_minuto_con_qr(
    cliente: TestClient, pey: PeySimulado
) -> None:
    for _ in range(5):
        assert cliente.post("/api/cobros", json={"monto": 1}).status_code == 201
    respuesta = cliente.post(RUTA_CELULAR, json=DATOS_CELULAR)
    assert respuesta.status_code == 429
    assert respuesta.json() == {"detail": "Demasiados cobros seguidos. Espera un minuto."}
    assert len(pey.solicitudes) == 5
