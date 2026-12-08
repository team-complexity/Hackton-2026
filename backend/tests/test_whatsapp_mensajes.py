"""Cliente y mensajero de WhatsApp con transporte simulado (spec 007, T044)."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

import httpx
import pytest
import pytest_asyncio
from pydantic import SecretStr

from app.almacen import AlmacenEnMemoria
from app.cobros import Cobro, Pago, RepositorioCobros
from app.config import Configuracion
from app.eventos import Difusor
from app.reloj import RelojFalso
from tests.conftest import CELULAR_FICTICIO, MetaSimulado

if TYPE_CHECKING:
    from app.whatsapp import MensajeroWhatsApp


@dataclass
class Entorno:
    """Piezas de la prueba del mensajero sin servidor ni red (spec 007, T044)."""

    mensajero: "MensajeroWhatsApp"
    almacen: AlmacenEnMemoria
    cobro: Cobro


@pytest_asyncio.fixture
async def entorno(
    configuracion_meta: Configuracion,
    meta: MetaSimulado,
    reloj: RelojFalso,
    request: pytest.FixtureRequest,
) -> AsyncIterator[Entorno]:
    """Prepara el mensajero y guarda el cobro para probar sus escrituras (spec 007, T044)."""
    from app.whatsapp import ClienteWhatsApp, MensajeroWhatsApp

    config = configuracion_meta
    if getattr(request, "param", False):
        config = config.model_copy(update={"whatsapp_token": SecretStr("")})
    almacen = AlmacenEnMemoria(reloj=reloj)
    cobro = RepositorioCobros(almacen, reloj).nuevo(
        Decimal("1.50"),
        "Pastel",
        600,
        reloj.ahora(),
        canal="celular",
        celular=CELULAR_FICTICIO,
        avisar_whatsapp=True,
    )
    await almacen.guardar_cobro(cobro)
    async with httpx.AsyncClient(transport=httpx.MockTransport(meta)) as http:
        cliente = ClienteWhatsApp(config, http)
        mensajero = MensajeroWhatsApp(config, cliente, almacen, Difusor(), reloj)
        yield Entorno(mensajero, almacen, cobro)


def _plantilla(nombre: str, *parametros: str) -> dict:
    return {
        "name": nombre,
        "language": {"code": "es_MX"},
        "components": [
            {"type": "body", "parameters": [{"type": "text", "text": p} for p in parametros]}
        ],
    }


@pytest.mark.asyncio
async def test_dentro_de_24_horas_el_aviso_es_texto_libre(
    entorno: Entorno, meta: MetaSimulado, reloj: RelojFalso
) -> None:
    await entorno.almacen.guardar_contacto(CELULAR_FICTICIO, reloj.ahora() - 86_399)
    await entorno.mensajero.avisar(entorno.cobro, "Pastelería")
    (mensaje,) = meta.mensajes
    assert mensaje["type"] == "text"
    assert mensaje["text"]["body"] == (
        "Pastelería te envió un cobro de $1.50 por Pastel. Acéptalo en la app de tu banco, en CoDi."
    )
    assert entorno.cobro.whatsapp_aviso == "enviado"
    assert (await entorno.almacen.cargar_por_whatsapp_id("wamid.1")).id == entorno.cobro.id


@pytest.mark.asyncio
@pytest.mark.parametrize("desde", [86_400, 90_000, None])
async def test_fuera_de_24_horas_el_aviso_usa_la_plantilla(
    entorno: Entorno, meta: MetaSimulado, reloj: RelojFalso, desde: int | None
) -> None:
    if desde is not None:
        await entorno.almacen.guardar_contacto(CELULAR_FICTICIO, reloj.ahora() - desde)
    await entorno.mensajero.avisar(entorno.cobro, "Pastelería")
    (mensaje,) = meta.mensajes
    assert mensaje["type"] == "template"
    assert mensaje["template"] == _plantilla("aviso_de_cobro", "Pastelería", "$1.50", "Pastel")


@pytest.mark.asyncio
async def test_el_mensaje_dice_el_negocio(
    entorno: Entorno, meta: MetaSimulado, configuracion_meta: Configuracion
) -> None:
    await entorno.mensajero.avisar(entorno.cobro, "Pastelería     El Sol")
    (solicitud,) = meta.solicitudes
    token = configuracion_meta.whatsapp_token.get_secret_value()
    assert solicitud.headers["authorization"] == f"Bearer {token}"
    assert solicitud.url.path == "/v23.0/numero-id-inventado/messages"
    assert meta.mensajes == [
        {
            "messaging_product": "whatsapp",
            "to": f"52{CELULAR_FICTICIO}",
            "type": "template",
            "template": _plantilla("aviso_de_cobro", "Pastelería El Sol", "$1.50", "Pastel"),
        }
    ]


@pytest.mark.asyncio
async def test_fuera_de_24_horas_el_enlace_usa_la_plantilla_enlace_de_pago(
    entorno: Entorno, meta: MetaSimulado
) -> None:
    entorno.cobro.enlace_url = "https://pey.prueba/uno"
    await entorno.mensajero.avisar(entorno.cobro, "Pastelería", con_enlace=True)
    (mensaje,) = meta.mensajes
    assert mensaje["type"] == "template"
    assert mensaje["template"] == _plantilla(
        "enlace_de_pago", "Pastelería", "$1.50", "Pastel", "https://pey.prueba/uno"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("libre", [True, False])
async def test_la_confirmacion_lleva_la_palomita(
    entorno: Entorno, meta: MetaSimulado, reloj: RelojFalso, libre: bool
) -> None:
    if libre:
        await entorno.almacen.guardar_contacto(CELULAR_FICTICIO, reloj.ahora())
    pago = Pago("pago-1", 1, Decimal("1.50"), None, int(reloj.ahora()), "aviso", Decimal("1.50"))
    await entorno.mensajero.confirmar(entorno.cobro, pago, "Pastelería")
    (mensaje,) = meta.mensajes
    if libre:
        assert mensaje["text"]["body"] == "✅ Recibimos tu pago de $1.50 en Pastelería. ¡Gracias!"
    else:
        assert mensaje["template"] == _plantilla("pago_confirmado", "$1.50", "Pastelería")
    assert entorno.cobro.whatsapp_confirmacion == "enviado"


@pytest.mark.asyncio
@pytest.mark.parametrize("falla", ["rechazo", "tiempo agotado", "sin id"])
async def test_si_meta_rechaza_el_mensaje_queda_no_llego(
    entorno: Entorno, meta: MetaSimulado, falla: str
) -> None:
    if falla == "tiempo agotado":
        meta.tiempo_agotado = True
    elif falla == "rechazo":
        meta.respuesta = httpx.Response(400, json={"error": {"code": 132001}})
    else:
        meta.respuesta = httpx.Response(200, json={"messages": []})
    await entorno.mensajero.avisar(entorno.cobro, "Pastelería")
    assert entorno.cobro.whatsapp_aviso == "no_llego"
    assert entorno.cobro.whatsapp_aviso_id is None


@pytest.mark.asyncio
@pytest.mark.parametrize("entorno", [True], indirect=True)
async def test_whatsapp_sin_configurar_deja_no_llego_sin_llamar_a_meta(
    entorno: Entorno, meta: MetaSimulado
) -> None:
    await entorno.mensajero.avisar(entorno.cobro, "Pastelería")
    assert entorno.cobro.whatsapp_aviso == "no_llego"
    assert not meta.solicitudes


@pytest.mark.asyncio
async def test_un_token_vencido_de_meta_se_registra_sin_el_token(
    entorno: Entorno,
    meta: MetaSimulado,
    configuracion_meta: Configuracion,
    caplog: pytest.LogCaptureFixture,
) -> None:
    token = configuracion_meta.whatsapp_token.get_secret_value()
    meta.respuesta = httpx.Response(401, json={"error": {"code": 190, "message": token}})
    await entorno.mensajero.avisar(entorno.cobro, "Pastelería")
    assert entorno.cobro.whatsapp_aviso == "no_llego"
    assert any(
        registro.levelname == "ERROR" and "190" in registro.message for registro in caplog.records
    )
    assert token not in caplog.text
    assert CELULAR_FICTICIO not in caplog.text
