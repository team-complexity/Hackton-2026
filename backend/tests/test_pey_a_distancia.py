"""Creación y consulta de cobros a distancia con MockTransport (spec 007, RF-001, RF-007)."""

import json
from collections.abc import AsyncIterator
from decimal import Decimal

import httpx
import pytest
import pytest_asyncio

from app.almacen import AlmacenEnMemoria
from app.cobros import Cobro, RepositorioCobros
from app.pey import (
    ESPERA_CONSULTA_SEGUNDOS,
    ESPERA_CREAR_SEGUNDOS,
    ClientePey,
    ErrorPey,
    PagoPey,
)
from app.reloj import RelojFalso
from tests.conftest import BASE_PEY_DE_PRUEBA, CELULAR_FICTICIO, PeySimulado


@pytest_asyncio.fixture
async def cliente_pey(pey: PeySimulado) -> AsyncIterator[ClientePey]:
    """Usa el transporte simulado para cada solicitud (spec 007, RF-007)."""
    http = httpx.AsyncClient(transport=httpx.MockTransport(pey))
    cliente = ClientePey(BASE_PEY_DE_PRUEBA, "llave-falsa", http)
    try:
        yield cliente
    finally:
        await cliente.cerrar()


@pytest.fixture
def cobro_para_pey(reloj: RelojFalso) -> Cobro:
    """Arma un cobro fijo con datos ficticios (spec 007, RF-001, RF-002)."""
    repositorio = RepositorioCobros(AlmacenEnMemoria(reloj=reloj), reloj)
    cobro = repositorio.nuevo(Decimal("100"), "Pastel", 1800, reloj.ahora())
    cobro.canal = "celular"
    cobro.celular = CELULAR_FICTICIO
    return cobro


@pytest.mark.asyncio
async def test_crear_push_manda_monto_celular_concepto_duracion_numref_y_metadata(
    cliente_pey: ClientePey, cobro_para_pey: Cobro, pey: PeySimulado
) -> None:
    """Envía el contrato de push y conserva la transacción (spec 007, RF-001, RF-054)."""
    push = await cliente_pey.crear_push(cobro_para_pey)
    (solicitud,) = pey.solicitudes
    assert (solicitud.method, solicitud.url.path) == ("POST", "/codi/pn")
    assert json.loads(solicitud.content) == {
        "amount": 100,
        "phoneNumber": CELULAR_FICTICIO,
        "concept": "Pastel",
        "expiration": 1800,
        "numRef": cobro_para_pey.num_ref,
        "metadata": {"cobro_id": cobro_para_pey.id},
    }
    assert solicitud.extensions["timeout"]["read"] == ESPERA_CREAR_SEGUNDOS
    assert (push.transaccion_id, push.request_id) == ("push-1", pey.request_id)


@pytest.mark.parametrize("estado", [400, 429, 503])
@pytest.mark.asyncio
async def test_un_400_del_push_es_rechazo_seguro(
    cliente_pey: ClientePey, cobro_para_pey: Cobro, pey: PeySimulado, estado: int
) -> None:
    """Distingue los rechazos y conserva el requestId de pey (spec 007, RF-008)."""
    pey.respuestas_a_distancia["POST", "/codi/pn"] = (estado, {})
    with pytest.raises(ErrorPey) as error:
        await cliente_pey.crear_push(cobro_para_pey)
    assert error.value.estado == estado
    assert error.value.request_id == pey.request_id


@pytest.mark.parametrize("falla", ["tiempo_agotado", "sin_conexion", "500"])
@pytest.mark.asyncio
async def test_tiempo_agotado_o_500_del_push_es_respuesta_dudosa(
    cliente_pey: ClientePey, cobro_para_pey: Cobro, pey: PeySimulado, falla: str
) -> None:
    """Un push sin respuesta o con 500 pudo haberse enviado (spec 007, RF-008, QP-1)."""
    if falla == "500":
        pey.respuestas_a_distancia["POST", "/codi/pn"] = (500, {})
    else:
        setattr(pey, falla, True)
    with pytest.raises(ErrorPey) as error:
        await cliente_pey.crear_push(cobro_para_pey)
    assert error.value.estado == (500 if falla == "500" else 0)
    if falla != "500":
        assert error.value.tipo == "sin conexión"


@pytest.mark.asyncio
async def test_crear_enlace_va_sin_propina_un_solo_pago_y_con_paginas_de_regreso(
    cliente_pey: ClientePey, cobro_para_pey: Cobro, pey: PeySimulado
) -> None:
    """Adjunta el concepto como metadata y usa el primer origen (spec 007, RF-002, RF-059)."""
    enlace = await cliente_pey.crear_enlace(
        cobro_para_pey, ["https://demo.example", "https://otro.example"]
    )
    (solicitud,) = pey.solicitudes
    assert (solicitud.method, solicitud.url.path) == ("POST", "/payment-link/create")
    assert json.loads(solicitud.content) == {
        "amount": 100,
        "hasTip": False,
        "isMultiplePayments": False,
        "clientReferenceId": cobro_para_pey.id,
        "metadata": {"cobro_id": cobro_para_pey.id, "concepto": "Pastel"},
        "successUrl": "https://demo.example/pago-listo.html",
        "backUrl": "https://demo.example/pago-sin-completar.html",
    }
    assert solicitud.extensions["timeout"]["read"] == ESPERA_CREAR_SEGUNDOS
    assert (enlace.id, enlace.url, enlace.request_id) == (
        "enlace-1",
        "https://pey.prueba/uno",
        pey.request_id,
    )


@pytest.mark.asyncio
async def test_el_enlace_exige_https_en_el_primer_origen(
    cliente_pey: ClientePey, cobro_para_pey: Cobro, pey: PeySimulado
) -> None:
    """Sin un primer origen HTTPS no pide un enlace a pey (spec 007, RF-002, R-9)."""
    with pytest.raises(ErrorPey) as error:
        await cliente_pey.crear_enlace(cobro_para_pey, ["http://local", "https://demo.example"])
    assert error.value.estado == 503
    assert pey.solicitudes == []


@pytest.mark.asyncio
async def test_pagos_del_cobro_al_celular_consulta_la_transaccion_y_el_enlace(
    cliente_pey: ClientePey, cobro_para_pey: Cobro, pey: PeySimulado
) -> None:
    """Combina los pagos confirmados con método, base y hora (spec 007, RF-007, RF-060)."""
    cobro_para_pey.pn_transaccion_id = "push-1"
    cobro_para_pey.enlace_id = "enlace-1"
    push = {
        "status": "PAID",
        "id": "push-1",
        "amount": 100,
        "datePaid": 1001,
        "amountBreakdown": {"base": 100},
        "paymentMethod": "CODI",
    }
    enlace = {
        "status": "PAID",
        "transactions": [
            {
                "transactionId": "tarjeta-1",
                "amount": 103.50,
                "datePaid": 1002,
                "amountBreakdown": {"base": 100, "fee": 3.50},
                "paymentMethod": "CARD",
            }
        ],
    }
    pey.respuestas_a_distancia["GET", "/transaction/push-1"] = (200, push)
    pey.respuestas_a_distancia["GET", "/payment-link/enlace-1"] = (200, enlace)
    resultado = await cliente_pey.pagos_del_cobro(cobro_para_pey, set())

    assert resultado.pagos == [
        PagoPey("push-1", Decimal(100), Decimal(100), 1001, metodo="CODI"),
        PagoPey("tarjeta-1", Decimal("103.50"), Decimal(100), 1002, metodo="CARD"),
    ]
    assert [s.url.path for s in pey.solicitudes] == [
        "/transaction/push-1",
        "/payment-link/enlace-1",
    ]
    assert all(s.extensions["timeout"]["read"] == ESPERA_CONSULTA_SEGUNDOS for s in pey.solicitudes)
    assert [
        p.id for p in (await cliente_pey.pagos_del_cobro(cobro_para_pey, {"push-1"})).pagos
    ] == ["tarjeta-1"]
    push["status"] = enlace["status"] = "PENDING"
    assert (await cliente_pey.pagos_del_cobro(cobro_para_pey, set())).pagos == []


@pytest.mark.asyncio
async def test_pagos_del_cobro_con_qr_conserva_la_consulta_existente(
    cliente_pey: ClientePey, cobro_para_pey: Cobro, pey: PeySimulado
) -> None:
    """Con QR se conserva el recurso y la paginación de la spec 001 (spec 007, RF-007)."""
    cobro_para_pey.canal = "qr"
    cobro_para_pey.codi_qr_id = "qr-1"
    pey.transacciones = [{"id": "pago-qr", "status": "PAID", "amount": 100}]
    resultado = await cliente_pey.pagos_del_cobro(cobro_para_pey, set())
    assert [pago.id for pago in resultado.pagos] == ["pago-qr"]
    assert [s.url.path for s in pey.solicitudes] == ["/transaction/codi/qr/qr-1"]
