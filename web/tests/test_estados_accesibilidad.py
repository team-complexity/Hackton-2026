"""Anuncios, conexión y foco accesible en los estados de cobro (#41, #42)."""

from __future__ import annotations

import pytest
from conftest import abrir, reloj, tocar
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado

_HORA = 1_700_000_000


def _preparar(pagina: Page, servidor: ServidorSimulado) -> None:
    reloj(pagina, _HORA)
    servidor.fijar_hora(_HORA)
    abrir(pagina, servidor)


def _cobrar(pagina: Page, servidor: ServidorSimulado) -> str:
    tocar(pagina, "tecla-2", "tecla-5", "tecla-punto", "tecla-5", "tecla-0")
    pagina.locator('[data-prueba="concepto"]').fill("Prueba accesible")
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    return str(list(servidor.cobros)[-1])


def _esperar_abierto(pagina: Page) -> None:
    pagina.wait_for_function(
        "() => window.__canales.some((canal) => canal.readyState === 1)",
        timeout=5_000,
    )


def _vista_en_foco(pagina: Page) -> str | None:
    return pagina.evaluate("document.activeElement?.getAttribute('data-prueba')")


@pytest.mark.only_browser("chromium")
def test_vistas_de_cobro_anuncian_y_reciben_foco_al_cambiar(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    _preparar(pagina, servidor)

    expect(pagina.get_by_role("region", name="Cobrar")).to_be_visible()
    expect(pagina.get_by_role("heading", name="Cobrar", level=2)).to_be_attached()
    assert _vista_en_foco(pagina) == "vista-teclado"
    expect(pagina.locator('[data-prueba="generando"]')).to_have_attribute("role", "status")
    expect(pagina.locator('[data-prueba="error"]')).to_have_attribute("role", "alert")

    id_cobro = _cobrar(pagina, servidor)
    expect(pagina.get_by_role("region", name="Código QR para cobrar")).to_be_visible()
    assert _vista_en_foco(pagina) == "vista-qr"
    _esperar_abierto(pagina)
    servidor.agregar_pago(id_cobro, 25.5)
    expect(pagina.get_by_role("region", name="Pago recibido")).to_be_visible()
    expect(pagina.locator('[data-prueba="anuncio-pago"]')).to_contain_text("$25.50")
    assert _vista_en_foco(pagina) == "vista-pagado"

    pagina.locator('[data-prueba="vista-pagado"] [data-prueba="nuevo-cobro"]').click()
    id_vencido = _cobrar(pagina, servidor)
    _esperar_abierto(pagina)
    servidor.emitir(id_vencido, "vencido", dict(servidor.cobros[id_vencido]))
    expect(pagina.get_by_role("region", name="QR vencido")).to_be_visible()
    assert _vista_en_foco(pagina) == "vista-vencido"


@pytest.mark.only_browser("chromium")
def test_aviso_offline_y_online_es_visible_en_movimiento_reducido_y_movil(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    pagina.emulate_media(reduced_motion="reduce")
    pagina.set_viewport_size({"width": 320, "height": 740})
    abrir(pagina, servidor)

    pagina.context.set_offline(True)
    aviso = pagina.get_by_role("status", name="Estado de conexión")
    expect(aviso).to_have_text(
        "Sin conexión. La página intentará reconectarse cuando vuelva internet."
    )
    assert pagina.evaluate("document.documentElement.scrollWidth <= 320")

    pagina.context.set_offline(False)
    expect(aviso).to_be_hidden()

    _cobrar(pagina, servidor)
    _esperar_abierto(pagina)
    pagina.context.set_offline(True)
    expect(aviso).to_be_visible()
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    pagina.context.set_offline(False)
    expect(aviso).to_be_hidden()

    contrastes = pagina.evaluate(
        """() => {
          const canales = (color) => {
            if (color.startsWith("#")) {
              const hexadecimal = color.slice(1);
              const completo = hexadecimal.length === 3
                ? [...hexadecimal].map((digito) => digito + digito).join("")
                : hexadecimal;
              return [0, 2, 4].map((indice) => parseInt(completo.slice(indice, indice + 2), 16));
            }
            return color.match(/\\d+(?:\\.\\d+)?/g).slice(0, 3).map(Number);
          };
          const luminancia = (color) => {
            const [r, g, b] = canales(color).map((valor) => {
              const canal = valor / 255;
              return canal <= 0.04045 ? canal / 12.92 : ((canal + 0.055) / 1.055) ** 2.4;
            });
            return 0.2126 * r + 0.7152 * g + 0.0722 * b;
          };
          const ratio = (frente, fondo) => {
            const a = luminancia(frente);
            const b = luminancia(fondo);
            return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
          };
          const tema = getComputedStyle(document.documentElement);
          const aviso = getComputedStyle(document.querySelector(".aviso-conexion"));
          const colorTexto = tema.getPropertyValue("--color-texto").trim();
          const colorFondo = tema.getPropertyValue("--color-fondo").trim();
          const colorSecundario = tema.getPropertyValue("--color-muted").trim();
          const superficie = tema.getPropertyValue("--color-superficie").trim();
          return {
            texto: ratio(colorTexto, colorFondo),
            secundario: ratio(colorSecundario, superficie),
            aviso: ratio(aviso.color, aviso.backgroundColor),
          };
        }"""
    )
    assert contrastes["texto"] >= 4.5
    assert contrastes["secundario"] >= 4.5
    assert contrastes["aviso"] >= 4.5


@pytest.mark.only_browser("chromium")
def test_generando_y_fallo_de_red_anuncian_y_conservan_el_cobro(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    _preparar(pagina, servidor)
    servidor.responder_crear(sin_respuesta=True)
    tocar(pagina, "tecla-2", "tecla-5", "tecla-punto", "tecla-5", "tecla-0")
    pagina.locator('[data-prueba="concepto"]').fill("Cobro temporal")
    tocar(pagina, "cobrar")

    expect(pagina.get_by_role("region", name="Generando QR")).to_be_visible()
    assert _vista_en_foco(pagina) == "vista-generando"
    expect(pagina.locator('[data-prueba="generando"]')).to_have_attribute("aria-live", "polite")
    pagina.clock.fast_forward(15_000)
    expect(pagina.get_by_role("region", name="Cobrar")).to_be_visible()
    expect(pagina.locator('[data-prueba="mensaje"]')).to_contain_text("Revisa tu internet")
    expect(pagina.locator('[data-prueba="concepto"]')).to_have_value("Cobro temporal")
    assert _vista_en_foco(pagina) == "vista-teclado"


@pytest.mark.only_browser("chromium")
def test_reintentar_cobro_no_pierde_avisos_de_cobros_anteriores(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    _preparar(pagina, servidor)
    id_anterior = _cobrar(pagina, servidor)
    _esperar_abierto(pagina)
    pagina.locator('[data-prueba="vista-qr"] [data-prueba="nuevo-cobro"]').click()
    id_actual = _cobrar(pagina, servidor)
    _esperar_abierto(pagina)
    servidor.olvidar(id_actual)
    servidor.cortar_canal(id_actual, rechazar_con=404)
    expect(pagina.locator('[data-prueba="reconectando"]')).to_be_visible()
    pagina.clock.run_for(3_000)
    expect(pagina.locator('[data-prueba="vista-error"]')).to_be_visible()

    with pagina.expect_response(
        lambda respuesta: (
            respuesta.url == f"{servidor.origen}/api/cobros/{id_actual}"
            and respuesta.request.method == "GET"
        )
    ) as respuesta_reintento:
        pagina.locator('[data-prueba="reintentar"]').click()
    assert respuesta_reintento.value.status == 404
    expect(pagina.locator('[data-prueba="vista-error"]')).to_be_visible()

    servidor.agregar_pago(id_anterior, 25.5)
    expect(pagina.locator('[data-prueba="aviso-anterior"]')).to_contain_text("$25.50")


@pytest.mark.only_browser("chromium")
def test_pago_recibido_respeta_movimiento_reducido(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    pagina.emulate_media(reduced_motion="reduce")
    _preparar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor)
    _esperar_abierto(pagina)
    servidor.agregar_pago(id_cobro, 25.5)
    expect(pagina.locator('[data-prueba="vista-pagado"]')).to_be_visible()

    assert (
        pagina.locator('[data-prueba="vista-pagado"]').evaluate(
            "elemento => getComputedStyle(elemento).animationName"
        )
        == "none"
    )


@pytest.mark.only_browser("chromium")
def test_foco_de_teclado_muestra_un_indicador_visible(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    pagina.keyboard.press("Tab")

    resultado = pagina.evaluate(
        """() => {
          const elemento = document.activeElement;
          const estilo = getComputedStyle(elemento);
          return {
            visible: elemento.matches(":focus-visible"),
            ancho: estilo.outlineWidth,
            estilo: estilo.outlineStyle,
          };
        }"""
    )
    assert resultado == {"visible": True, "ancho": "3px", "estilo": "solid"}


@pytest.mark.only_browser("chromium")
def test_doble_toque_en_el_teclado_no_hace_zoom_y_el_pellizco_sigue(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """#161: `touch-action: manipulation` en los botones; el viewport permite zoom al 200 %."""
    _preparar(pagina, servidor)

    resultado = pagina.evaluate(
        """() => {
          const tecla = document.querySelector('[data-prueba="tecla-7"]');
          const boton_sesion = document.getElementById("cerrar-sesion");
          const viewport = document.querySelector('meta[name="viewport"]');
          return {
            tecla: getComputedStyle(tecla).touchAction,
            sesion: getComputedStyle(boton_sesion).touchAction,
            contenido: viewport?.getAttribute("content") ?? "",
          };
        }"""
    )
    # manipulation conserva el pellizco pero apaga el zoom por doble toque (#161, #42).
    assert resultado["tecla"] == "manipulation"
    assert resultado["sesion"] == "manipulation"
    assert "user-scalable=no" not in resultado["contenido"]
    assert "maximum-scale" not in resultado["contenido"]

    # Y en la práctica: tocar el 7 dos veces seguidas escribe 77 sin zoom.
    tocar(pagina, "tecla-7", "tecla-7")
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$77")
