"""Flujo de cobro al celular contra el servidor simulado (spec 007, T030)."""

from __future__ import annotations

import pytest
from conftest import abrir, canales, sonidos, tocar
from playwright.sync_api import Locator, Page, expect
from servidor_simulado import ServidorSimulado

_CELULAR = "0000004321"
_RUTA = "/api/cobros/celular"
_DETALLE_CELULAR = "Escribe los 10 dígitos del celular, sin +52"
_DETALLE_DUDOSO = "No se pudo confirmar el envío con pey. Intenta de nuevo."
_DETALLE_RECHAZO = "No se pudo enviar el cobro a ese celular."
_DETALLE_ENLACE = "No se pudo crear el enlace con pey. Intenta de nuevo."


def _boton(pagina: Page) -> Locator:
    boton = pagina.get_by_role("button", name="Enviar al celular", exact=True)
    expect(boton).to_be_visible()
    return boton


def _formulario(pagina: Page, celular: str = _CELULAR) -> Locator:
    _boton(pagina)
    tocar(pagina, "tecla-1", "tecla-punto", "tecla-5", "duracion-1800")
    pagina.get_by_role("textbox", name="Concepto", exact=True).fill("Pastel")
    _boton(pagina).click()
    campo = pagina.get_by_role("textbox", name="Celular", exact=True)
    expect(campo).to_be_focused()
    campo.fill(celular)
    return campo


def _espera(pagina: Page) -> Locator:
    return pagina.get_by_role("region", name="Cobro en espera")


def _mensaje_formulario(pagina: Page) -> Locator:
    return pagina.get_by_role("region", name="Enviar al celular").get_by_role("status")


def _enviar(pagina: Page) -> None:
    pagina.get_by_role("button", name="Enviar cobro", exact=True).click()


def _crear(pagina: Page, servidor: ServidorSimulado) -> str:
    _formulario(pagina)
    _enviar(pagina)
    expect(_espera(pagina)).to_be_visible()
    return next(reversed(servidor.cobros))


def _escuchando(pagina: Page, servidor: ServidorSimulado, id_cobro: str) -> None:
    esperados = [{"url": f"{servidor.origen}/api/cobros/{id_cobro}/eventos", "estado": "OPEN"}]
    pagina.wait_for_function("() => window.__canales.some((c) => c.readyState === 1)")
    assert canales(pagina) == esperados


def _pedir_enlace(pagina: Page) -> None:
    _espera(pagina).get_by_role("button", name="Crear enlace de pago").click()


def _pagado(pagina: Page) -> Locator:
    return pagina.get_by_role("region", name="Pago recibido")


def test_enviar_al_celular_esta_junto_a_cobrar(pagina: Page, servidor: ServidorSimulado) -> None:
    """Las dos acciones salen en la misma pantalla y usan el mismo monto (RF-057)."""
    abrir(pagina, servidor)
    enviar = _boton(pagina)
    cobrar = pagina.get_by_role("region", name="Cobrar", exact=True).get_by_role(
        "button", name="Cobrar", exact=True
    )
    assert enviar.evaluate(
        '(boton) => boton.previousElementSibling?.getAttribute("data-prueba") === "cobrar"'
    )
    expect(cobrar).to_be_disabled()
    tocar(pagina, "tecla-1")
    expect(cobrar).to_be_enabled()
    expect(enviar).to_be_enabled()


@pytest.mark.parametrize("cero", [False, True], ids=["vacio", "cero"])
def test_enviar_al_celular_se_desactiva_con_monto_vacio(
    pagina: Page, servidor: ServidorSimulado, cero: bool
) -> None:
    """El cobro al celular requiere monto fijo (RF-067)."""
    abrir(pagina, servidor)
    boton = _boton(pagina)
    if cero:
        tocar(pagina, "tecla-0")
    expect(boton).to_be_disabled()


def test_sin_vencimiento_desactiva_enviar_al_celular(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Sin vencimiento se explica por qué la acción queda desactivada (RF-081)."""
    abrir(pagina, servidor)
    boton = _boton(pagina)
    tocar(pagina, "tecla-1", "duracion-0")
    expect(boton).to_be_disabled()
    expect(boton).to_have_accessible_description("Elige una duración")
    expect(pagina.get_by_text("Elige una duración", exact=True)).to_be_visible()
    tocar(pagina, "duracion-600")
    expect(boton).to_be_enabled()
    expect(pagina.get_by_text("Elige una duración", exact=True)).to_be_hidden()


@pytest.mark.parametrize("celular", ["4321", _CELULAR + "0", "+52 " + _CELULAR])
def test_un_celular_mal_escrito_muestra_como_escribirlo(
    pagina: Page, servidor: ServidorSimulado, celular: str
) -> None:
    """El 422 deja corregir el celular y anuncia el mensaje del servidor (RF-004)."""
    abrir(pagina, servidor)
    campo = _formulario(pagina, celular)
    _enviar(pagina)
    expect(_mensaje_formulario(pagina)).to_have_text(_DETALLE_CELULAR)
    expect(campo).to_be_focused()
    assert servidor.cobros == {}
    expect(pagina.get_by_role("button", name="Crear enlace de pago")).to_be_hidden()


def test_la_vista_de_espera_muestra_monto_y_ultimos_4(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """La espera reemplaza el QR y borra el teléfono incluso si se recarga (RF-009, RF-010)."""
    abrir(pagina, servidor)
    campo = _formulario(pagina, "000-000 4321")
    campo.press("Enter")
    expect(_espera(pagina)).to_be_focused()
    expect(_espera(pagina)).to_contain_text("$1.50")
    expect(_espera(pagina)).to_contain_text("Pastel")
    expect(_espera(pagina)).to_contain_text("4321")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_hidden()
    expect(pagina.locator('input[type="tel"]')).to_have_value("")
    cobro = next(iter(servidor.cobros.values()))
    assert cobro["duracion_segundos"] == 1800
    assert cobro["qr_imagen"] is None
    assert _CELULAR not in pagina.content()
    assert _CELULAR not in pagina.evaluate("() => JSON.stringify(localStorage)")
    pagina.reload()
    expect(_espera(pagina)).to_contain_text("4321")
    expect(pagina.locator('input[type="tel"]')).to_have_value("")


def test_el_cobro_al_celular_manda_el_dispositivo(pagina: Page, servidor: ServidorSimulado) -> None:
    """El cobro al celular lleva el mismo identificador que el QR (QP-3)."""
    abrir(pagina, servidor)
    _crear(pagina, servidor)
    dispositivo = pagina.evaluate('() => localStorage.getItem("pago_facil_dispositivo")')
    peticiones = [cuerpo for metodo, ruta, cuerpo in servidor.peticiones if ruta == _RUTA]
    assert len(peticiones) == 1 and isinstance(peticiones[0], dict)
    assert dispositivo and peticiones[0]["dispositivo"] == dispositivo
    assert peticiones[0]["avisar_whatsapp"] is True


def test_pedir_el_enlace_muestra_la_direccion_para_copiar_y_compartir(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El enlace de un cobro vigente se puede copiar o compartir (RF-002)."""
    pagina.add_init_script(
        """Object.defineProperty(navigator, "clipboard", {
          value: { writeText: async (texto) => { window.__copiado = texto; } }
        });
        Object.defineProperty(navigator, "share", {
          value: async ({url}) => { window.__compartido = url; }
        });"""
    )
    abrir(pagina, servidor)
    id_cobro = _crear(pagina, servidor)
    servidor.responder_enlace(502)
    _pedir_enlace(pagina)
    expect(_espera(pagina)).to_contain_text(_DETALLE_ENLACE)
    _pedir_enlace(pagina)
    url = f"https://pago.example.com/{id_cobro}"
    campo = _espera(pagina).get_by_role("textbox", name="Enlace de pago")
    expect(campo).to_have_value(url)
    expect(campo).to_be_focused()
    _espera(pagina).get_by_role("button", name="Copiar enlace").click()
    expect(_espera(pagina)).to_contain_text("Enlace copiado.")
    assert pagina.evaluate("() => window.__copiado") == url
    _espera(pagina).get_by_role("button", name="Compartir enlace").click()
    assert pagina.evaluate("() => window.__compartido") == url
    assert ("POST", f"/api/cobros/{id_cobro}/enlace", None) in servidor.peticiones


def test_si_pey_rechaza_el_push_se_ofrece_crear_el_enlace(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Un rechazo permite volver a pedir el mismo cobro con respaldo (RF-062, DP-13)."""
    servidor.responder_celular(502, {"detail": _DETALLE_RECHAZO, "puede_usar_enlace": True})
    abrir(pagina, servidor)
    _formulario(pagina)
    _enviar(pagina)
    expect(_mensaje_formulario(pagina)).to_have_text(_DETALLE_RECHAZO)
    assert servidor.cobros == {}
    pagina.get_by_role("button", name="Crear enlace de pago").click()
    expect(_espera(pagina).get_by_role("textbox", name="Enlace de pago")).to_be_visible()
    primero, segundo = [cuerpo for metodo, ruta, cuerpo in servidor.peticiones if ruta == _RUTA]
    assert segundo == {**primero, "respaldo": "enlace"}
    assert "respaldo" not in primero
    assert len(servidor.cobros) == 1


@pytest.mark.parametrize(
    ("detalle", "permiso"),
    [
        (_DETALLE_DUDOSO, False),
        ("pey rechazó la llave del servidor", False),
        ("pey está ocupado. Intenta de nuevo en un minuto.", False),
        (_DETALLE_DUDOSO, "true"),
    ],
    ids=["dudoso", "llave", "ocupado", "permiso-no-booleano"],
)
def test_si_la_respuesta_es_dudosa_solo_dice_intenta_de_nuevo(
    pagina: Page, servidor: ServidorSimulado, detalle: str, permiso: bool | str
) -> None:
    """Solo el booleano true permite ofrecer respaldo (RF-062, TK-7)."""
    servidor.responder_celular(502, {"detail": detalle, "puede_usar_enlace": permiso})
    abrir(pagina, servidor)
    _formulario(pagina)
    _enviar(pagina)
    expect(_mensaje_formulario(pagina)).to_have_text(detalle)
    expect(pagina.get_by_role("button", name="Crear enlace de pago")).to_be_hidden()
    assert sum(ruta == _RUTA for _, ruta, _ in servidor.peticiones) == 1


@pytest.mark.parametrize(
    "detalle",
    [
        "Llegaste a 5 cobros al celular hoy, el tope de la cuenta gratuita. "
        "Puedes seguir cobrando con QR.",
        "Ese celular ya recibió 3 cobros hoy. Prueba mañana o cobra con QR.",
        "Demasiados cobros seguidos. Espera un minuto.",
    ],
    ids=["cuenta", "celular", "minuto"],
)
def test_los_topes_se_muestran_con_el_mensaje_del_servidor(
    pagina: Page, servidor: ServidorSimulado, detalle: str
) -> None:
    """La web pasa el mensaje del 429 tal como llega (RF-056, RF-068)."""
    servidor.responder_celular(429, {"detail": detalle})
    abrir(pagina, servidor)
    _formulario(pagina)
    _enviar(pagina)
    expect(_mensaje_formulario(pagina)).to_have_text(detalle)
    assert servidor.cobros == {}


def test_un_cobro_al_celular_vencido_muestra_vencido(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El vencimiento y Nuevo cobro reutilizan el recorrido del QR (RF-078)."""
    abrir(pagina, servidor)
    id_cobro = _crear(pagina, servidor)
    _escuchando(pagina, servidor, id_cobro)
    servidor.fijar_hora(int(servidor.cobros[id_cobro]["expira_en"]))
    servidor.emitir(id_cobro, "vencido", servidor.cobros[id_cobro])
    vencido = pagina.get_by_role("region", name="Cobro vencido")
    expect(vencido).to_be_focused()
    expect(vencido).to_contain_text("$1.50")
    vencido.get_by_role("button", name="Nuevo cobro").click()
    expect(_boton(pagina)).to_be_disabled()


def test_cancelar_un_cobro_al_celular_devuelve_al_teclado_y_avisa_del_pago(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Cancelar vuelve al teclado y conserva la escucha del cobro anterior (RF-079)."""
    abrir(pagina, servidor)
    id_cobro = _crear(pagina, servidor)
    _escuchando(pagina, servidor, id_cobro)
    _espera(pagina).get_by_role("button", name="Cancelar cobro").click()
    expect(_boton(pagina)).to_be_disabled()
    assert servidor.cobros[id_cobro]["estado"] == "cancelado"
    assert ("POST", f"/api/cobros/{id_cobro}/cancelar", None) in servidor.peticiones
    servidor.agregar_pago(id_cobro, 1.50)
    expect(pagina.locator('[data-prueba="aviso-anterior"]')).to_contain_text("al celular")
    assert sonidos(pagina) == 1


def test_el_pago_de_un_cobro_al_celular_reacciona_como_el_qr(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El canal existente presenta el pago y dispara una sola vez el sonido (Historia 1)."""
    abrir(pagina, servidor)
    id_cobro = _crear(pagina, servidor)
    _escuchando(pagina, servidor, id_cobro)
    servidor.agregar_pago(id_cobro, 1.50)
    expect(_pagado(pagina)).to_be_focused()
    expect(_pagado(pagina)).to_contain_text("$1.50")
    expect(_pagado(pagina)).to_contain_text("al celular")
    expect(_pagado(pagina)).to_have_class("pago-animado")
    expect(pagina.get_by_role("button", name="Mostrar QR otra vez")).to_be_hidden()
    assert sonidos(pagina) == 1


def test_un_pago_con_tarjeta_muestra_el_metodo(pagina: Page, servidor: ServidorSimulado) -> None:
    """El pago del enlace identifica la tarjeta en la vista verde (RF-060)."""
    abrir(pagina, servidor)
    id_cobro = _crear(pagina, servidor)
    _escuchando(pagina, servidor, id_cobro)
    _pedir_enlace(pagina)
    expect(_espera(pagina).get_by_role("textbox", name="Enlace de pago")).to_be_visible()
    servidor.agregar_pago(id_cobro, 1.50, metodo="CARD")
    expect(_pagado(pagina)).to_contain_text("Tarjeta")


@pytest.mark.parametrize("anterior", [False, True], ids=["en-pantalla", "anterior"])
def test_pagado_dos_veces_se_marca(
    pagina: Page, servidor: ServidorSimulado, anterior: bool
) -> None:
    """Se marca el doble pago donde se recibe su aviso (RF-061)."""
    abrir(pagina, servidor)
    id_cobro = _crear(pagina, servidor)
    _escuchando(pagina, servidor, id_cobro)
    _pedir_enlace(pagina)
    expect(_espera(pagina).get_by_role("textbox", name="Enlace de pago")).to_be_visible()
    servidor.agregar_pago(id_cobro, 1.50)
    vista = _pagado(pagina)
    expect(vista).to_contain_text("CoDi")
    expect(vista.get_by_text("Pagado dos veces")).to_be_hidden()
    if anterior:
        vista.get_by_role("button", name="Nuevo cobro").click()
        vista = pagina.locator('[data-prueba="aviso-anterior"]')
    servidor.agregar_pago(id_cobro, 1.50, metodo="CARD")
    expect(vista).to_contain_text("Pagado dos veces")
    expect(vista).to_contain_text("Tarjeta")


def test_cobros_anteriores_marca_al_celular(pagina: Page, servidor: ServidorSimulado) -> None:
    """El aviso de un cobro anterior al celular conserva lo tecleado y su privacidad (RF-080)."""
    abrir(pagina, servidor)
    id_cobro = _crear(pagina, servidor)
    _escuchando(pagina, servidor, id_cobro)
    _espera(pagina).get_by_role("button", name="Nuevo cobro").click()
    tocar(pagina, "tecla-9")
    servidor.agregar_pago(id_cobro, 1.50)
    aviso = pagina.locator('[data-prueba="aviso-anterior"]')
    expect(aviso).to_contain_text("al celular")
    expect(aviso).to_contain_text("$1.50 Pastel")
    expect(aviso).not_to_contain_text("4321")
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$9")
    assert _CELULAR not in pagina.evaluate("() => JSON.stringify(localStorage)")


@pytest.mark.parametrize("zoom", [1, 2], ids=["320px", "zoom-200"])
def test_la_pantalla_de_cobro_cabe_en_320_px_con_el_boton_nuevo(
    pagina: Page, servidor: ServidorSimulado, zoom: int
) -> None:
    """El teclado, el formulario y el enlace caben con 320 px de ancho efectivo."""
    ancho = 320 * zoom
    pagina.set_viewport_size({"width": ancho, "height": 700})
    abrir(pagina, servidor)
    _boton(pagina)
    # El zoom CSS no cambia las media queries. Se amplía el área de cobro, sin el panel.
    pagina.locator("#vistas").evaluate("(vistas, zoom) => { vistas.style.zoom = zoom; }", zoom)
    assert pagina.evaluate("() => document.documentElement.scrollWidth") <= ancho
    _formulario(pagina)
    assert pagina.evaluate("() => document.documentElement.scrollWidth") <= ancho
    _enviar(pagina)
    _pedir_enlace(pagina)
    expect(_espera(pagina).get_by_role("textbox", name="Enlace de pago")).to_be_visible()
    assert pagina.evaluate("() => document.documentElement.scrollWidth") <= ancho


def test_el_cliente_http_crea_el_cobro_y_su_enlace(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El módulo HTTP consume los dos contratos y devuelve el objeto ampliado (T031)."""
    abrir(pagina, servidor)
    resultado = pagina.evaluate(
        """async (celular) => {
          const { crear_cobro_al_celular, crear_enlace } = await import("/js/servidor.js");
          const { cobro } = await crear_cobro_al_celular({ monto: 1.5, celular });
          return await crear_enlace(cobro.id);
        }""",
        _CELULAR,
    )
    assert resultado["cobro"]["celular_ultimos4"] == "4321"
    assert resultado["cobro"]["enlace_url"]


@pytest.mark.parametrize("permiso", [True, False], ids=["permite", "deniega"])
def test_el_cliente_http_devuelve_el_detalle_y_el_permiso_del_servidor(
    pagina: Page, servidor: ServidorSimulado, permiso: bool
) -> None:
    """El cliente HTTP entrega el detalle y el booleano al formulario (T031)."""
    detalle = _DETALLE_RECHAZO if permiso else _DETALLE_DUDOSO
    servidor.responder_celular(502, {"detail": detalle, "puede_usar_enlace": permiso})
    abrir(pagina, servidor)
    resultado = pagina.evaluate(
        """async (celular) => {
          const { crear_cobro_al_celular } = await import("/js/servidor.js");
          return await crear_cobro_al_celular({ monto: 1.5, celular });
        }""",
        _CELULAR,
    )
    assert resultado == {"mensaje": detalle, "puede_usar_enlace": permiso}
