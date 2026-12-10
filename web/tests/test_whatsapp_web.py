"""Aviso y confirmación por WhatsApp en el cobro al celular (spec 007, T053)."""

from __future__ import annotations

import pytest
from conftest import abrir, reloj, sonidos, tocar
from playwright.sync_api import Locator, Page, expect
from servidor_simulado import ServidorSimulado

_HORA = 1_700_000_000
_RUTA = "/api/cobros/celular"
_ESPERA = '[data-prueba="vista-espera-celular"]'
_PAGADO = '[data-prueba="vista-pagado"]'
_AVISOS = {
    "es": {
        "pendiente": "Aviso por WhatsApp pendiente",
        "enviado": "Aviso enviado por WhatsApp",
        "no_llego": "El aviso de WhatsApp no llegó. Avisa al cliente por otro medio.",
    },
    "en": {
        "pendiente": "WhatsApp notice pending",
        "enviado": "Notice sent via WhatsApp",
        "no_llego": "The WhatsApp notice didn't arrive. Let your customer know another way.",
    },
}
_CONFIRMACIONES = {
    "es": {
        "pendiente": "Confirmación por WhatsApp pendiente",
        "enviado": "Confirmación enviada por WhatsApp",
        "no_llego": "Pagado, sin confirmar al cliente",
    },
    "en": {
        "pendiente": "WhatsApp confirmation pending",
        "enviado": "Confirmation sent via WhatsApp",
        "no_llego": "Paid, not confirmed to the customer",
    },
}


@pytest.fixture(autouse=True)
def _hora_fija(pagina: Page, servidor: ServidorSimulado) -> None:
    reloj(pagina, _HORA)
    servidor.fijar_hora(_HORA)


def _formulario(pagina: Page, servidor: ServidorSimulado) -> Locator:
    abrir(pagina, servidor)
    tocar(pagina, "tecla-1", "tecla-punto", "tecla-5", "enviar-al-celular")
    campo = pagina.get_by_role("textbox", name="Celular", exact=True)
    campo.fill("4321".zfill(10))
    return campo


def _casilla(pagina: Page, nombre: str = "Avisar también por WhatsApp") -> Locator:
    return pagina.get_by_role("checkbox", name=nombre, exact=True)


def _avisos_solicitados(servidor: ServidorSimulado) -> list[object]:
    return [
        cuerpo.get("avisar_whatsapp")
        for metodo, ruta, cuerpo in servidor.peticiones
        if metodo == "POST" and ruta == _RUTA and isinstance(cuerpo, dict)
    ]


def _crear_con_aviso(pagina: Page, servidor: ServidorSimulado, *, aviso: str = "enviado") -> str:
    # Se programa el cobro inicial para probar su vista aunque aún falte la casilla.
    servidor.responder_celular(201, {"whatsapp": {"aviso": aviso, "confirmacion": None}})
    _formulario(pagina, servidor)
    tocar(pagina, "confirmar-celular")
    expect(pagina.locator(_ESPERA)).to_be_visible()
    id_cobro = next(iter(servidor.cobros))
    pagina.wait_for_function(
        "(id) => window.__canales.some((c) => "
        "c.url.endsWith(`/${id}/eventos`) && c.readyState === 1)",
        arg=id_cobro,
    )
    return id_cobro


def test_la_casilla_viene_marcada_junto_a_enviar_al_celular(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Tab pasa del celular a la casilla marcada y luego a Enviar cobro (RF-065, RF-019)."""
    campo = _formulario(pagina, servidor)
    casilla = _casilla(pagina)
    expect(casilla).to_be_checked()
    campo.press("Tab")
    expect(casilla).to_be_focused()
    casilla.press("Tab")
    enviar = pagina.get_by_role("button", name="Enviar cobro", exact=True)
    expect(enviar).to_be_focused()
    enviar.press("Enter")
    expect(pagina.locator(_ESPERA)).to_be_visible()
    (avisar_whatsapp,) = _avisos_solicitados(servidor)
    assert avisar_whatsapp is True
    assert next(iter(servidor.cobros.values()))["whatsapp"] == {
        "aviso": "enviado",
        "confirmacion": None,
    }


def test_desmarcada_manda_avisar_whatsapp_falso(pagina: Page, servidor: ServidorSimulado) -> None:
    """El cobro con la casilla desmarcada conserva solo el push CoDi (RF-066)."""
    _formulario(pagina, servidor)
    casilla = _casilla(pagina)
    expect(casilla).to_be_checked()
    casilla.press("Space")
    expect(casilla).not_to_be_checked()
    tocar(pagina, "confirmar-celular")
    espera = pagina.locator(_ESPERA)
    expect(espera).to_be_visible()
    (avisar_whatsapp,) = _avisos_solicitados(servidor)
    assert avisar_whatsapp is False
    assert next(iter(servidor.cobros.values()))["whatsapp"] is None
    expect(espera).not_to_contain_text("WhatsApp")


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_la_espera_dice_si_el_aviso_se_envio_o_no_llego(
    pagina: Page, servidor: ServidorSimulado, idioma: str
) -> None:
    """El evento actualiza el aviso y una falla deja el cobro en espera (RF-023)."""
    id_cobro = _crear_con_aviso(pagina, servidor, aviso="pendiente")
    tocar(pagina, f"idioma-{idioma}")
    espera = pagina.locator(_ESPERA)
    textos = _AVISOS[idioma]
    expect(espera.get_by_text(textos["pendiente"], exact=True)).to_be_visible()
    servidor.actualizar_whatsapp(id_cobro, aviso="enviado")
    expect(espera.get_by_text(textos["enviado"], exact=True)).to_be_visible()
    servidor.actualizar_whatsapp(id_cobro, aviso="no_llego")
    expect(espera.get_by_text(textos["no_llego"], exact=True)).to_be_visible()
    expect(espera.locator('[data-prueba="cancelar-celular"]')).to_be_visible()
    assert servidor.cobros[id_cobro]["estado"] == "pendiente"


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_un_pagado_sin_confirmacion_dice_pagado_sin_confirmar_al_cliente(
    pagina: Page, servidor: ServidorSimulado, idioma: str
) -> None:
    """Al recuperar el pago, el recibo muestra el fallo guardado por el servidor (RF-025)."""
    id_cobro = _crear_con_aviso(pagina, servidor)
    tocar(pagina, f"idioma-{idioma}")
    servidor.agregar_pago(id_cobro, 1.50, avisar=False)
    servidor.actualizar_whatsapp(id_cobro, confirmacion="no_llego")
    pagina.reload()
    pagado = pagina.locator(_PAGADO)
    expect(pagado).to_be_visible()
    expect(pagado.get_by_text(_CONFIRMACIONES[idioma]["no_llego"], exact=True)).to_be_visible()
    assert sonidos(pagina) == 0


@pytest.mark.parametrize("idioma", ["es", "en"])
@pytest.mark.parametrize("confirmacion", ["enviado", "no_llego"])
def test_la_confirmacion_por_whatsapp_se_actualiza_despues_del_pago(
    pagina: Page, servidor: ServidorSimulado, idioma: str, confirmacion: str
) -> None:
    """Primero llega el pago y luego cambia solo el estado del recibo (RF-025)."""
    id_cobro = _crear_con_aviso(pagina, servidor)
    tocar(pagina, f"idioma-{idioma}")
    servidor.agregar_pago(id_cobro, 1.50)
    pagado = pagina.locator(_PAGADO)
    expect(pagado).to_contain_text("$1.50")
    assert servidor.canales_abiertos(id_cobro) == 1
    textos = _CONFIRMACIONES[idioma]
    pendiente = pagado.get_by_text(textos["pendiente"], exact=True)
    nuevo = pagado.locator('[data-prueba="nuevo-cobro"]')
    nuevo.focus()
    expect(pendiente).to_be_visible()
    servidor.actualizar_whatsapp(id_cobro, confirmacion=confirmacion)
    expect(pagado.get_by_text(textos[confirmacion], exact=True)).to_be_visible()
    expect(pendiente).to_be_hidden()
    expect(nuevo).to_be_focused()
    assert sonidos(pagina) == 1


_COLORES = """nodo => {
    const muestra = document.createElement("span");
    muestra.style.background = "var(--aviso-fondo)";
    muestra.style.color = "var(--aviso-texto)";
    document.body.append(muestra);
    const aviso = getComputedStyle(muestra);
    const propio = getComputedStyle(nodo);
    const resultado = {
        amarillo: propio.backgroundColor === aviso.backgroundColor
            && propio.color === aviso.color,
        fondo: propio.backgroundColor,
    };
    muestra.remove();
    return resultado;
}"""


def _es_amarillo(nodo: Locator) -> bool:
    return nodo.evaluate(_COLORES)["amarillo"]


def test_los_whatsapp_que_no_llegaron_usan_el_aviso_amarillo(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Solo las fallas usan la pieza de aviso del recibo; lo que va bien sigue en gris (F6)."""
    id_cobro = _crear_con_aviso(pagina, servidor, aviso="pendiente")
    aviso = pagina.locator('[data-prueba="aviso-whatsapp"]')
    expect(aviso).to_have_text(_AVISOS["es"]["pendiente"])
    assert not _es_amarillo(aviso)
    servidor.actualizar_whatsapp(id_cobro, aviso="enviado")
    expect(aviso).to_have_text(_AVISOS["es"]["enviado"])
    assert not _es_amarillo(aviso)
    servidor.actualizar_whatsapp(id_cobro, aviso="no_llego")
    expect(aviso).to_have_text(_AVISOS["es"]["no_llego"])
    assert _es_amarillo(aviso)

    servidor.agregar_pago(id_cobro, 1.50)
    confirmacion = pagina.locator('[data-prueba="confirmacion-whatsapp"]')
    expect(confirmacion).to_have_text(_CONFIRMACIONES["es"]["pendiente"])
    assert not _es_amarillo(confirmacion)
    servidor.actualizar_whatsapp(id_cobro, confirmacion="no_llego")
    expect(confirmacion).to_have_text(_CONFIRMACIONES["es"]["no_llego"])
    assert _es_amarillo(confirmacion)


@pytest.mark.parametrize(("ancho", "alto"), [(320, 640), (390, 844)], ids=["320px", "390px"])
def test_el_titulo_del_recibo_con_whatsapp_queda_en_la_zona_oscura(
    pagina: Page, servidor: ServidorSimulado, ancho: int, alto: int
) -> None:
    """La línea de WhatsApp deja el título y el monto sobre la parte oscura (FE-09)."""
    pagina.set_viewport_size({"width": ancho, "height": alto})
    pagina.emulate_media(reduced_motion="reduce")
    id_cobro = _crear_con_aviso(pagina, servidor)
    servidor.agregar_pago(id_cobro, 1.50)
    pagado = pagina.locator(_PAGADO)
    expect(pagado.get_by_text(_CONFIRMACIONES["es"]["pendiente"], exact=True)).to_be_visible()
    # Con font-display: swap, medir antes de que cargue la fuente usa la de respaldo,
    # que en Linux es más ancha y sube el título (falló así en el CI de #198).
    pagina.evaluate("document.fonts.ready.then(() => true)")
    celebracion = pagado.locator(".celebracion")
    fondo = (
        celebracion
        if celebracion.evaluate("nodo => getComputedStyle(nodo).backgroundImage !== 'none'")
        else pagado
    )
    caja_fondo = fondo.bounding_box()
    titulo = pagado.locator('[data-prueba="pagado"]').bounding_box()
    assert caja_fondo is not None and titulo is not None
    assert (titulo["y"] - caja_fondo["y"]) / caja_fondo["height"] >= 0.62


@pytest.mark.parametrize(
    ("detalle", "ingles"),
    [
        (
            "Para avisar por WhatsApp, el concepto no puede llevar direcciones de internet",
            "To notify by WhatsApp, the description can't include web addresses",
        ),
        (
            "El nombre de tu negocio parece una dirección de internet. "
            "Envía sin avisar por WhatsApp",
            "Your business name looks like a web address. Send without the WhatsApp notice",
        ),
    ],
    ids=["concepto", "negocio"],
)
def test_el_mensaje_del_filtro_de_direcciones_se_muestra(
    pagina: Page, servidor: ServidorSimulado, detalle: str, ingles: str
) -> None:
    """El 422 se muestra en los dos idiomas y deja enviar solo por CoDi (T053)."""
    servidor.responder_celular(422, {"detail": detalle})
    campo = _formulario(pagina, servidor)
    tocar(pagina, "confirmar-celular")
    mensaje = pagina.locator("#mensaje-celular")
    expect(mensaje).to_have_text(detalle)
    expect(campo).to_be_focused()
    assert servidor.cobros == {}
    tocar(pagina, "idioma-en")
    expect(mensaje).to_have_text(ingles)
    casilla = _casilla(pagina, "Also notify via WhatsApp")
    expect(casilla).to_be_checked()
    casilla.uncheck()
    tocar(pagina, "confirmar-celular")
    expect(pagina.locator(_ESPERA)).to_be_visible()
    primero, segundo = _avisos_solicitados(servidor)
    assert primero is True and segundo is False
