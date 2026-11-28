"""Duración del QR en la pantalla: selector, cuenta y tope de anteriores (spec 004, F3)."""

from __future__ import annotations

import json
import urllib.request

import pytest
from conftest import abrir, canales, reloj, tocar
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado

_HORA = 1_700_000_000
_MENSAJE_RECHAZO = "Revisa el monto e intenta de nuevo."
_MENSAJE_502 = "No se pudo crear el cobro con pey. Intenta de nuevo."
_MENSAJE_SIN_QR = "No se pudo mostrar el QR. Intenta de nuevo."


def _posts(servidor: ServidorSimulado) -> list[tuple[str, str, object]]:
    return [item for item in servidor.peticiones if item[0] == "POST" and item[1] == "/api/cobros"]


def _segundos(texto: str) -> int:
    partes = [int(pieza) for pieza in texto.split(":")]
    if len(partes) == 3:
        horas, minutos, resto = partes
        return horas * 3600 + minutos * 60 + resto
    minutos, resto = partes
    return minutos * 60 + resto


def _cerca(texto: str, esperado: int) -> None:
    assert abs(_segundos(texto) - esperado) < 2


def _chip(pagina: Page, segundos: int):
    return pagina.locator(f'[data-prueba="duracion-{segundos}"]')


def _elegir(pagina: Page, segundos: int) -> None:
    expect(pagina.locator('[data-prueba="selector-duracion"]')).to_be_visible(timeout=3_000)
    _chip(pagina, segundos).click()


def _cobrar_un_peso(pagina: Page) -> None:
    tocar(pagina, "tecla-1")
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()


def _nuevo(pagina: Page) -> None:
    pagina.locator('[data-prueba="nuevo-cobro"]').locator("visible=true").click()
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()


def _crear_en_servidor(servidor: ServidorSimulado, duracion: int) -> str:
    datos = {"monto": 1, "concepto": "Tacos", "duracion_segundos": duracion}
    cuerpo = json.dumps(datos).encode()
    peticion = urllib.request.Request(
        f"{servidor.origen}/api/cobros",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(peticion) as respuesta:
        datos = json.load(respuesta)
    if not isinstance(datos, dict):
        raise AssertionError("el simulado no devolvió un cobro")
    return str(datos["id"])


def test_selector_de_duracion_muestra_atajos_c1_con_diez_minutos_por_defecto(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El selector de Corte 1 ofrece 5 atajos y 10 min viene elegido (spec 004, RF-013, RF-015)."""
    abrir(pagina, servidor)
    selector = pagina.locator('[data-prueba="selector-duracion"]')
    expect(selector).to_be_visible(timeout=3_000)
    expect(selector).to_have_attribute("role", "radiogroup")
    expect(selector).to_have_attribute("aria-label", "Duración del QR")
    for segundos, texto in (
        (360, "6 min"),
        (600, "10 min"),
        (1800, "30 min"),
        (3600, "1 h"),
        (86400, "24 h"),
    ):
        chip = _chip(pagina, segundos)
        expect(chip).to_be_visible()
        expect(chip).to_have_attribute("role", "radio")
        expect(chip).to_have_text(texto)
    expect(_chip(pagina, 600)).to_have_attribute("aria-checked", "true")
    expect(pagina.locator('[data-prueba="duracion-0"]')).to_have_count(0)


def test_crear_cobro_y_monto_libre_envian_duracion_elegida(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Cobrar manda 30 min y Monto libre manda 6 min (spec 004, RF-016)."""
    abrir(pagina, servidor)
    _elegir(pagina, 1800)
    pagina.locator('[data-prueba="concepto"]').fill("Tacos")
    _cobrar_un_peso(pagina)
    assert _posts(servidor)[-1][2] == {
        "monto": 1,
        "concepto": "Tacos",
        "duracion_segundos": 1800,
    }
    _nuevo(pagina)
    _elegir(pagina, 360)
    pagina.locator('[data-prueba="concepto"]').fill("Propina")
    tocar(pagina, "monto-libre")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    assert _posts(servidor)[-1][2] == {
        "monto": None,
        "concepto": "Propina",
        "duracion_segundos": 360,
    }


def test_duracion_se_reinicia_a_diez_minutos_en_nuevo_cobro_cancelacion_y_recarga_pero_se_conserva_en_error(  # noqa: E501
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """10 min vuelve al limpiar; un error deja la duración elegida (spec 004, RF-017, RF-018)."""
    abrir(pagina, servidor)
    _elegir(pagina, 1800)
    pagina.reload()
    expect(_chip(pagina, 600)).to_have_attribute("aria-checked", "true")

    servidor.responder_crear(codigo=422, cuerpo={"detail": _MENSAJE_RECHAZO})
    _elegir(pagina, 1800)
    tocar(pagina, "tecla-1", "cobrar")
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="mensaje"]')).to_have_text(_MENSAJE_RECHAZO)
    expect(_chip(pagina, 1800)).to_have_attribute("aria-checked", "true")

    servidor.responder_crear(codigo=502)
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="mensaje"]')).to_have_text(_MENSAJE_502)
    expect(_chip(pagina, 1800)).to_have_attribute("aria-checked", "true")

    servidor.responder_crear(cuerpo={"monto": 1, "concepto": "", "qr_imagen": None})
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="mensaje"]')).to_have_text(_MENSAJE_SIN_QR)
    expect(_chip(pagina, 1800)).to_have_attribute("aria-checked", "true")

    servidor.responder_crear()
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    _nuevo(pagina)
    expect(_chip(pagina, 600)).to_have_attribute("aria-checked", "true")

    _elegir(pagina, 3600)
    _cobrar_un_peso(pagina)
    tocar(pagina, "cancelar")
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(_chip(pagina, 600)).to_have_attribute("aria-checked", "true")


@pytest.mark.parametrize("desfase", [300, -300])
def test_cuenta_regresiva_muestra_h_mm_ss_desde_una_hora_y_m_ss_debajo_con_reloj_desfasado_cinco_minutos(  # noqa: E501
    pagina: Page, servidor: ServidorSimulado, desfase: int
) -> None:
    """Desde 1 h la cuenta es H:MM:SS y el desfase de 5 min no la mueve (spec 004, CE-005)."""
    servidor.fijar_hora(_HORA)
    reloj(pagina, _HORA + desfase)
    abrir(pagina, servidor)
    formatos = pagina.evaluate(
        """async () => {
          const { formato } = await import("/js/cuenta.js");
          return {
            dia: formato(86400),
            hora: formato(3600),
            casi: formato(3599),
            seis: formato(360),
          };
        }"""
    )
    assert formatos == {"dia": "24:00:00", "hora": "1:00:00", "casi": "59:59", "seis": "6:00"}
    _elegir(pagina, 86400)
    _cobrar_un_peso(pagina)
    _cerca(pagina.locator('[data-prueba="cuenta"]').inner_text(), 86_400)


@pytest.mark.only_browser("chromium")
def test_helpers_de_cuenta_para_finitos_y_sin_vencimiento(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Sin vencimiento no tiene restante; la ventana decide si se reabre (spec 004, RF-022)."""
    abrir(pagina, servidor)
    resultado = pagina.evaluate(
        """async () => {
          const cuenta = await import("/js/cuenta.js");
          const finito = { expira_en: 1000, fin_ventana: 1600, duracion_segundos: 600 };
          const sin_hora = { expira_en: null, fin_ventana: 87400, duracion_segundos: 0 };
          return {
            finito: cuenta.es_sin_vencimiento(finito),
            nulo: cuenta.es_sin_vencimiento(sin_hora),
            cero: cuenta.es_sin_vencimiento({
              expira_en: 5000,
              fin_ventana: 9000,
              duracion_segundos: 0,
            }),
            restante_finito: cuenta.restante(finito, 0, 900),
            restante_sin: cuenta.restante(sin_hora, 0, 900),
            ventana_finita: cuenta.restante_ventana(finito, 0, 900),
            ventana_sin: cuenta.restante_ventana(sin_hora, 0, 1000),
            reabre_dentro: cuenta.puede_reabrir_qr(finito, 0, 900),
            reabre_fuera: cuenta.puede_reabrir_qr(finito, 0, 1000),
            reabre_sin_dentro: cuenta.puede_reabrir_qr(sin_hora, 0, 1000),
            reabre_sin_fuera: cuenta.puede_reabrir_qr(sin_hora, 0, 87400),
          };
        }"""
    )
    assert resultado["finito"] is False
    assert resultado["nulo"] is True
    assert resultado["cero"] is True
    assert resultado["restante_finito"] == 100
    assert resultado["restante_sin"] is None
    assert resultado["ventana_finita"] == 700
    assert resultado["ventana_sin"] == 86400
    assert resultado["reabre_dentro"] is True
    assert resultado["reabre_fuera"] is False
    assert resultado["reabre_sin_dentro"] is True
    assert resultado["reabre_sin_fuera"] is False


def test_recarga_recupera_cobro_con_duracion_elegida_y_tiempo_restante_real(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Tras recargar, 30 min en pantalla y 1 h anterior conservan su tiempo (spec 004, RF-024)."""
    servidor.fijar_hora(_HORA)
    reloj(pagina, _HORA)
    abrir(pagina, servidor)
    _elegir(pagina, 3600)
    _cobrar_un_peso(pagina)
    una_hora = str(list(servidor.cobros)[-1])
    _nuevo(pagina)
    _elegir(pagina, 1800)
    _cobrar_un_peso(pagina)
    pagina.reload()
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    _cerca(pagina.locator('[data-prueba="cuenta"]').inner_text(), 1800)
    pagina.wait_for_function(
        """(id) => window.__canales.some(
          (canal) => canal.url.includes(id) && canal.readyState === 1
        )""",
        arg=una_hora,
    )
    pagina.clock.run_for(21 * 60 * 1000)
    expect(pagina.locator('[data-prueba="vista-vencido"]')).to_be_hidden()
    _cerca(pagina.locator('[data-prueba="cuenta"]').inner_text(), 1800 - 21 * 60)
    assert any(una_hora in canal["url"] and canal["estado"] == "OPEN" for canal in canales(pagina))


def test_cobro_anterior_de_24_horas_acota_escucha_a_20_minutos_incluso_tras_recargar_y_en_recuperacion_diferida(  # noqa: E501
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Un anterior de 24 h se escucha 20 min; uno corto no guarda tope (spec 004, RF-044)."""
    servidor.fijar_hora(_HORA)
    reloj(pagina, _HORA)
    abrir(pagina, servidor)
    _elegir(pagina, 600)
    _cobrar_un_peso(pagina)
    _nuevo(pagina)
    guardado = pagina.evaluate("() => JSON.parse(localStorage.getItem('pago_facil_escucha'))")
    assert "topes_anteriores" not in guardado

    _elegir(pagina, 86400)
    _cobrar_un_peso(pagina)
    expect(pagina.locator('[data-prueba="cuenta"]')).to_have_text("24:00:00")
    identificador = str(list(servidor.cobros)[-1])
    _nuevo(pagina)
    guardado = pagina.evaluate("() => JSON.parse(localStorage.getItem('pago_facil_escucha'))")
    assert guardado["topes_anteriores"][identificador] == _HORA + 1200
    pagina.wait_for_function(
        """(id) => window.__canales.some(
          (canal) => canal.url.includes(id) && canal.readyState === 1
        )""",
        arg=identificador,
    )
    pagina.clock.run_for(20 * 60 * 1000)
    pagina.wait_for_function(
        """(id) => window.__canales.filter((canal) => canal.url.includes(id)).every(
          (canal) => canal.readyState === 2
        )""",
        arg=identificador,
        timeout=5_000,
    )

    pagina.reload()
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    assert not [canal for canal in canales(pagina) if identificador in canal["url"]]

    otro = _crear_en_servidor(servidor, 86400)
    pagina.evaluate(
        """async (id) => {
          const { Escuchas } = await import("/js/escucha.js");
          const grupo = new Escuchas({
            recuperado() {},
            pagado() {},
            anterior() {},
            cancelado() {},
            reconectando() {},
            vencido() {},
            error() {},
            fin() {},
            sonido() {},
          });
          grupo.recuperar({ en_pantalla: id, anteriores: [] });
          grupo.pasar_a_anterior();
          window.__grupo_duracion = grupo;
        }""",
        otro,
    )
    pagina.wait_for_function(
        """(id) => {
          const crudo = localStorage.getItem("pago_facil_escucha");
          if (!crudo) return false;
          const datos = JSON.parse(crudo);
          return Boolean(datos.topes_anteriores && datos.topes_anteriores[id]);
        }""",
        arg=otro,
        timeout=5_000,
    )


def test_selector_y_cuenta_sin_desplazamiento_horizontal_en_320px(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Selector y cuenta caben en 320 px sin scroll horizontal (spec 004, RF-042, CE-008)."""
    abrir(pagina, servidor)
    pagina.set_viewport_size({"width": 320, "height": 640})
    expect(pagina.locator('[data-prueba="selector-duracion"]')).to_be_visible(timeout=3_000)

    def cabe() -> None:
        ancho = pagina.evaluate("() => document.documentElement.scrollWidth")
        visible = pagina.evaluate("() => window.innerWidth")
        assert ancho <= visible

    cabe()
    _elegir(pagina, 86400)
    _cobrar_un_peso(pagina)
    cabe()
