"""Avisos firmados del push y del enlace, con reloj falso (spec 007, RF-006, RF-007)."""

import logging
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient
from standardwebhooks import webhooks

from app.almacen import AlmacenEnMemoria, ErrorDeAlmacen
from app.cobros import Cobro
from app.reloj import RelojFalso
from tests.conftest import CELULAR_FICTICIO, PeySimulado, autenticar_de_prueba, enviar_aviso
from tests.test_avisos_api import (
    _app_con_avisos,
    _configuracion_avisos,
    _cuerpo,
    _descifrar,
    _hash,
    _Servicio,
)

_PUSH = "codi.pn.payment_received"
_ENLACE = "payment_link.status_updated"
_ID_PUSH = "01M3QR5E7XHXMNZDEPFH3JAWS0"
_ID_ENLACE = "enlace-de-prueba"


@pytest.fixture(autouse=True)
def reloj_de_firma(reloj: RelojFalso, monkeypatch: pytest.MonkeyPatch) -> None:
    """Hace que la verificación de tiempo y la firma usen el mismo reloj (spec 007, RF-007)."""
    fecha = Mock(wraps=datetime)
    fecha.now.side_effect = lambda tz: datetime.fromtimestamp(reloj.ahora(), tz)
    monkeypatch.setattr(webhooks, "datetime", fecha)


def _enviar(cliente: TestClient, datos: dict, id_aviso: str = "aviso-1") -> httpx.Response:
    momento = datetime.fromtimestamp(cliente.app.state.reloj.ahora(), UTC)
    return enviar_aviso(cliente, datos, id_aviso, momento=momento)


def _guardar(
    cliente: TestClient,
    *,
    push: bool = True,
    enlace: bool = False,
    dispositivo_hash: str | None = None,
) -> Cobro:
    reloj = cliente.app.state.reloj
    repo = cliente.app.state.cobros
    cobro = repo.nuevo(
        Decimal(100), "Pastel", 600, reloj.ahora(), dispositivo_hash=dispositivo_hash
    )
    cobro.canal = "celular"
    cobro.celular = CELULAR_FICTICIO
    if push:
        cobro.pn_transaccion_id = _ID_PUSH
    if enlace:
        cobro.enlace_id = _ID_ENLACE
    assert cliente.portal is not None
    cliente.portal.call(repo.guardar_nuevo, cobro)
    return cobro


def _push(instante: int, cobro_id: str | None = None) -> dict:
    return {
        "type": _PUSH,
        "transactionId": _ID_PUSH,
        "amount": 100,
        "datePaid": instante,
        "requestId": "solicitud-push",
        "metadata": {"externalMetadata": {"cobro_id": cobro_id}},
    }


def _transaccion_enlace(
    instante: int, transaccion_id: str = "pago-enlace", metodo: str = "CARD"
) -> dict:
    return {
        "transactionId": transaccion_id,
        "paymentMethod": metodo,
        "datePaid": instante,
        "amount": 103.50 if metodo == "CARD" else 100,
        "amountBreakdown": {"base": 100, "tip": 0, "fee": 3.50 if metodo == "CARD" else 0},
    }


def _enlace(*transacciones: dict, estado: str = "PAID") -> dict:
    return {
        "type": _ENLACE,
        "paymentLinkId": _ID_ENLACE,
        "status": estado,
        "transactions": list(transacciones),
        "requestId": "solicitud-enlace",
    }


def test_el_aviso_de_un_push_pagado_registra_el_pago_una_vez(cliente: TestClient) -> None:
    """Un nuevo webhook-id con la misma transacción conserva un solo pago (spec 007, RF-006)."""
    cobro = _guardar(cliente)
    aviso = _push(cobro.creado_en + 1)
    assert _enviar(cliente, aviso).json() == {"recibido": True, "procesado": True}
    assert _enviar(cliente, aviso, "aviso-2").json() == {"recibido": True, "procesado": False}
    (pago,) = cobro.pagos
    assert (pago.transaccion_id, pago.metodo, pago.fuente) == (_ID_PUSH, "CODI", "aviso")


def test_un_aviso_de_push_que_llega_antes_que_la_respuesta_encuentra_el_cobro(
    cliente: TestClient,
) -> None:
    """Usa el ejemplo público de pey y añade la referencia propia (spec 007, RF-006, QP-2)."""
    cobro = _guardar(cliente, push=False)
    # https://docs.pey.mx/en/docs/webhooks/codi/pn/#example
    aviso = {
        "amount": 100,
        "apiKeyId": "01M3QMMR6X9CBVDY1SF3G8QWNW",
        "bankAccountId": "01JBAVWE4NS5TGXHWGMX3KH23Q",
        "concept": "(dev) Order 45",
        "datePaid": 1790724758,
        "metadata": {
            "clabe": "0" * 18,
            "bankCode": 40012,
            "accountType": 40,
            "description": "(dev) Order 45",
            "trackingKey": "0192191042",
            "externalMetadata": {
                "orderId": "12345",
                "customerEmail": "customer@example.com",
                "cobro_id": cobro.id,
            },
        },
        "numRef": "4567",
        "transactionId": _ID_PUSH,
        "type": _PUSH,
    }
    assert _enviar(cliente, aviso).json()["procesado"] is True
    assert cobro.pagos[0].transaccion_id == _ID_PUSH


def test_el_pago_de_un_push_dudoso_entra_como_pago_tardio(cliente: TestClient) -> None:
    """El push dudoso queda cancelado y luego se paga por referencia (spec 007, RF-079, QP-1)."""
    cobro = _guardar(cliente, push=False)
    cobro.cancelado_en = cobro.creado_en + 1
    hora_pago = cobro.creado_en + 2
    assert cobro.estado(hora_pago) == "cancelado"
    assert _enviar(cliente, _push(hora_pago, cobro.id)).json()["procesado"] is True
    assert cobro.pagos[0].pagado_en == hora_pago
    assert cobro.pagos[0].pagado_en > cobro.cancelado_en
    assert cobro.estado(hora_pago) == "pagado"


def test_el_enlace_pagado_registra_cada_transaccion_con_metodo_monto_base_y_hora(
    cliente: TestClient,
) -> None:
    """Cada transacción conserva identificador, monto, base, método y hora (spec 007, RF-060)."""
    cobro = _guardar(cliente, push=False, enlace=True)
    primera = cobro.creado_en + 1
    aviso = _enlace(
        _transaccion_enlace(primera),
        _transaccion_enlace(primera + 1, "pago-codi", "CODI"),
    )
    assert _enviar(cliente, aviso).json()["procesado"] is True
    assert [
        (pago.transaccion_id, pago.metodo, pago.monto_recibido, pago.monto_base, pago.pagado_en)
        for pago in cobro.pagos
    ] == [
        ("pago-enlace", "CARD", Decimal("103.50"), Decimal(100), primera),
        ("pago-codi", "CODI", Decimal(100), Decimal(100), primera + 1),
    ]


def test_el_aviso_del_enlace_temprano_busca_la_referencia_del_cobro(cliente: TestClient) -> None:
    """El enlace pagado puede avisar antes de quedar vinculado (spec 007, RF-006)."""
    cobro = _guardar(cliente, push=False)
    aviso = _enlace(_transaccion_enlace(cobro.creado_en + 1))
    aviso["clientReferenceId"] = cobro.id
    assert _enviar(cliente, aviso).json()["procesado"] is True
    assert cobro.numero_de_pagos == 1


@pytest.mark.parametrize("estado", ["PROCESSING", "PARTIAL"])
def test_el_aviso_del_enlace_en_proceso_o_parcial_no_cambia_el_cobro(
    cliente: TestClient, estado: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Responde 200, marca visto y conserva pendiente (spec 007, RF-054, RF-075)."""
    caplog.set_level(logging.INFO, logger="pago_facil")
    cobro = _guardar(cliente, enlace=True)
    aviso = _enlace(_transaccion_enlace(cobro.creado_en + 1), estado=estado)
    respuesta = _enviar(cliente, aviso)
    assert respuesta.status_code == 200
    assert respuesta.json()["procesado"] is False
    assert cobro.pagos == []
    assert cliente.portal is not None
    assert cliente.portal.call(cliente.app.state.almacen.aviso_visto, "aviso-1")
    assert _ENLACE in caplog.text


@pytest.mark.parametrize("cancelado", [False, True], ids=["vencido", "cancelado"])
def test_un_pago_del_enlace_despues_de_vencer_se_registra_como_tardio(
    cliente: TestClient, reloj: RelojFalso, cancelado: bool
) -> None:
    """Registra y avisa el pago luego del vencimiento o la cancelación (spec 007, RF-074)."""
    cobro = _guardar(cliente, enlace=True)
    if cancelado:
        cobro.cancelado_en = cobro.creado_en
        reloj.avanzar(1)
    else:
        reloj.avanzar(601)
    instante = int(reloj.ahora())
    assert cobro.estado(instante) == ("cancelado" if cancelado else "vencido")
    assert _enviar(cliente, _enlace(_transaccion_enlace(instante))).json()["procesado"] is True
    assert cobro.pagos[0].pagado_en == instante
    assert cobro.estado(instante) == "pagado"


def test_pagar_push_y_enlace_marca_pagado_dos_veces(cliente: TestClient) -> None:
    """El cobro al celular muestra sus dos pagos diferentes (spec 007, RF-061)."""
    cobro = _guardar(cliente, enlace=True)
    assert _enviar(cliente, _push(cobro.creado_en + 1)).json()["procesado"] is True
    aviso = _enlace(_transaccion_enlace(cobro.creado_en + 2))
    assert _enviar(cliente, aviso, "aviso-2").json()["procesado"] is True
    assert cobro.publico()["pagado_dos_veces"] is True


def test_el_pago_con_comision_se_compara_con_el_monto_base(cliente: TestClient) -> None:
    """La comisión de 3.50 no se suma a la base comparada (spec 007, RF-076)."""
    cobro = _guardar(cliente, enlace=True)
    aviso = _enlace(_transaccion_enlace(cobro.creado_en + 1))
    assert _enviar(cliente, aviso).json()["procesado"] is True
    assert cobro.pagos[0].monto_distinto is False


@pytest.mark.parametrize("tipo", [_PUSH, _ENLACE])
def test_un_aviso_de_cobro_desconocido_responde_200_y_se_marca_visto(
    cliente: TestClient, tipo: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Conserva el comportamiento para avisos que no encuentran cobro (spec 007, DP-14)."""
    aviso = _push(1000, "desconocido") if tipo == _PUSH else _enlace(_transaccion_enlace(1000))
    respuesta = _enviar(cliente, aviso)
    assert respuesta.status_code == 200
    assert respuesta.json()["procesado"] is False
    assert cliente.portal is not None
    assert cliente.portal.call(cliente.app.state.almacen.aviso_visto, "aviso-1")
    assert any(tipo in r.getMessage() and r.levelno == logging.WARNING for r in caplog.records)


@pytest.mark.parametrize("tipo", [_PUSH, _ENLACE])
def test_un_aviso_de_pago_sin_transaction_id_se_rechaza_con_400(
    cliente: TestClient, tipo: str
) -> None:
    """Valida cada pago antes de marcar el aviso como visto (spec 007, RF-007)."""
    cobro = _guardar(cliente, enlace=True)
    transaccion = _push(1000) if tipo == _PUSH else _transaccion_enlace(1000)
    del transaccion["transactionId"]
    aviso = transaccion if tipo == _PUSH else _enlace(_transaccion_enlace(999), transaccion)
    assert _enviar(cliente, aviso).status_code == 400
    assert cobro.pagos == []
    assert cliente.portal is not None
    assert not cliente.portal.call(cliente.app.state.almacen.aviso_visto, "aviso-1")


@pytest.mark.parametrize("monto", [None, -1, "NaN"])
def test_un_aviso_de_push_con_monto_invalido_responde_400(
    cliente: TestClient,
    monto: object,
) -> None:
    """El aviso solo registra un monto finito y positivo (spec 007, RF-007)."""
    aviso = _push(1000)
    aviso["amount"] = monto
    assert _enviar(cliente, aviso).status_code == 400


@pytest.mark.parametrize("monto", [None, -1, "NaN"])
def test_un_aviso_del_enlace_con_monto_invalido_responde_400(
    cliente: TestClient,
    monto: object,
) -> None:
    """Una transacción ilegible rechaza el aviso completo sin marcarlo (spec 007, RF-007)."""
    cobro = _guardar(cliente, push=False, enlace=True)
    invalida = _transaccion_enlace(cobro.creado_en + 2, "invalida")
    invalida["amount"] = monto
    aviso = _enlace(_transaccion_enlace(cobro.creado_en + 1), invalida)
    assert _enviar(cliente, aviso).status_code == 400
    assert cobro.pagos == []
    assert cliente.portal is not None
    assert not cliente.portal.call(cliente.app.state.almacen.aviso_visto, "aviso-1")


@pytest.mark.parametrize("destino", ["qr", "otro_push"])
def test_la_referencia_del_push_solo_encuentra_un_cobro_al_celular_sin_push(
    cliente: TestClient, destino: str, caplog: pytest.LogCaptureFixture
) -> None:
    """La metadata no lleva el pago a un QR ni a otro push (spec 007, DP-14, webhook §3)."""
    if destino == "qr":
        repo = cliente.app.state.cobros
        cobro = repo.nuevo(Decimal(100), "Pastel", 600, cliente.app.state.reloj.ahora())
        assert cliente.portal is not None
        cliente.portal.call(repo.guardar_nuevo, cobro)
    else:
        cobro = _guardar(cliente)
    aviso = _push(cobro.creado_en + 1, cobro.id)
    aviso["transactionId"] = "push-de-otro-cobro"
    respuesta = _enviar(cliente, aviso)
    assert respuesta.status_code == 200
    assert respuesta.json()["procesado"] is False
    assert cobro.pagos == []
    assert cliente.portal is not None
    assert cliente.portal.call(cliente.app.state.almacen.aviso_visto, "aviso-1")
    assert any(_PUSH in r.getMessage() and r.levelno == logging.WARNING for r in caplog.records)


@pytest.mark.parametrize("tipo", [_PUSH, _ENLACE])
def test_una_referencia_que_no_coincide_advierte_y_registra_en_el_cobro_de_pey(
    cliente: TestClient, tipo: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Manda el id de pey; la referencia distinta solo deja advertencia (spec 007, webhook §3)."""
    caplog.set_level(logging.INFO, logger="pago_facil")
    cobro = _guardar(cliente, push=tipo == _PUSH, enlace=tipo == _ENLACE)
    if tipo == _PUSH:
        aviso = _push(cobro.creado_en + 1, "referencia-ajena")
    else:
        aviso = _enlace(_transaccion_enlace(cobro.creado_en + 1))
        aviso["clientReferenceId"] = "referencia-ajena"
    assert _enviar(cliente, aviso).json()["procesado"] is True
    assert cobro.numero_de_pagos == 1
    assert any(
        r.levelno == logging.WARNING and tipo in r.getMessage() and cobro.id in r.getMessage()
        for r in caplog.records
    )
    assert CELULAR_FICTICIO not in caplog.text


def test_un_aviso_de_push_con_la_base_caida_se_reintenta(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El pago queda en cola y se registra al recuperar la base (spec 007, RF-006)."""
    cobro = _guardar(cliente)
    almacen = cliente.app.state.almacen
    aviso_visto = almacen.aviso_visto

    async def falla(_webhook_id: str) -> bool:
        raise ErrorDeAlmacen("consultar aviso", "OperationalError")

    with monkeypatch.context() as temporal:
        temporal.setattr(almacen, "aviso_visto", falla)
        assert _enviar(cliente, _push(cobro.creado_en + 1)).status_code == 503
    reintentos = cliente.app.state.reintentos
    assert "aviso-1" in reintentos.avisos
    assert cliente.portal is not None
    assert not cliente.portal.call(aviso_visto, "aviso-1")
    cliente.portal.call(reintentos.una_vez)
    assert cobro.pagos[0].transaccion_id == _ID_PUSH
    assert cliente.portal.call(aviso_visto, "aviso-1")
    assert reintentos.avisos == {}


def test_un_aviso_de_enlace_se_reintenta_si_falla_el_segundo_pago(
    cliente: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Un fallo intermedio conserva ambos pagos sin duplicar el primero (spec 007, RF-006)."""
    cobro = _guardar(cliente, enlace=True)
    almacen = cliente.app.state.almacen
    registrar_pago = almacen.registrar_pago

    async def falla(cobro_id: str, **datos: object) -> bool:
        if datos["transaccion_id"] == "segundo":
            raise ErrorDeAlmacen("registrar pago", "OperationalError")
        return await registrar_pago(cobro_id, **datos)

    aviso = _enlace(
        _transaccion_enlace(cobro.creado_en + 1),
        _transaccion_enlace(cobro.creado_en + 2, "segundo", "CODI"),
    )
    with monkeypatch.context() as temporal:
        temporal.setattr(almacen, "registrar_pago", falla)
        assert _enviar(cliente, aviso).status_code == 503
    assert cliente.portal is not None
    assert not cliente.portal.call(almacen.aviso_visto, "aviso-1")
    cliente.portal.call(cliente.app.state.reintentos.una_vez)
    assert [pago.transaccion_id for pago in cobro.pagos] == ["pago-enlace", "segundo"]
    assert cliente.portal.call(almacen.aviso_visto, "aviso-1")


def test_el_pago_de_un_push_avisa_al_dispositivo_del_dueno(
    pey: PeySimulado,
    reloj: RelojFalso,
) -> None:
    """El webhook llega al notificador y al transporte cifrado de la spec 005 (spec 007, RF-006)."""
    servicio = _Servicio()
    http = httpx.AsyncClient(transport=httpx.MockTransport(servicio))
    app = _app_con_avisos(_configuracion_avisos(), pey, reloj, AlmacenEnMemoria(reloj=reloj), http)
    with TestClient(app) as cliente:
        autenticar_de_prueba(cliente)
        suscripcion = _cuerpo()
        assert cliente.post("/api/avisos/suscripcion", json=suscripcion).status_code == 200
        cobro = _guardar(cliente, dispositivo_hash=_hash(suscripcion["dispositivo"]))
        assert _enviar(cliente, _push(cobro.creado_en + 1)).json()["procesado"] is True
        assert cliente.portal is not None
        cliente.portal.call(app.state.notificador.esperar_envios)
    (peticion,) = servicio.peticiones
    mensaje = _descifrar(peticion)
    assert mensaje["tipo"] == "pago"
    assert mensaje["cobro_id"] == cobro.id


def test_los_registros_del_aviso_no_traen_el_celular_completo(
    cliente: TestClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Registra identificadores de seguimiento y omite datos de metadata (spec 007, RF-054)."""
    caplog.set_level(logging.INFO, logger="pago_facil")
    cobro = _guardar(cliente)
    aviso = _push(cobro.creado_en + 1)
    aviso["metadata"]["phoneNumber"] = CELULAR_FICTICIO
    assert _enviar(cliente, aviso).json()["procesado"] is True
    assert CELULAR_FICTICIO not in caplog.text
    assert any(
        all(valor in r.getMessage() for valor in (_PUSH, cobro.id, _ID_PUSH, "solicitud-push"))
        for r in caplog.records
    )
