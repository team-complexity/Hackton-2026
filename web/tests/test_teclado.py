"""Teclado del monto y pintura de Teclado y Generando QR (spec 002, T010)."""

from __future__ import annotations

import time

import pytest
from conftest import abrir, sin_dispositivo, tocar
from playwright.sync_api import Page, Route, expect
from servidor_simulado import ServidorSimulado

_ESTADO = {
    "vista": "generando",
    "monto": "",
    "concepto": "",
    "mensaje": "",
    "en_pantalla": None,
    "accion_en_curso": None,
    "sonido_desbloqueado": False,
    "qr_reabierto": False,
}


@pytest.mark.only_browser("chromium")
def test_el_teclado_escribe_el_monto_con_dos_decimales_como_maximo(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Ignora el tercer decimal, el segundo punto y borrar quita uno (spec 002, RF-003, RF-004)."""
    abrir(pagina, servidor)
    resultado = pagina.evaluate(
        """async () => {
          const { aplicar_tecla } = await import("/js/teclado.js");
          return {
            tercer_decimal: aplicar_tecla("25.50", "1"),
            segundo_punto: aplicar_tecla("25.5", "punto"),
            borrar: aplicar_tecla("25.5", "borrar"),
            borrar_vacio: aplicar_tecla("", "borrar"),
          };
        }"""
    )
    assert resultado == {
        "tercer_decimal": "25.50",
        "segundo_punto": "25.5",
        "borrar": "25.",
        "borrar_vacio": "",
    }


@pytest.mark.only_browser("chromium")
def test_el_cero_inicial_se_reemplaza_y_el_punto_inicial_escribe_cero_punto(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El 0 inicial se reemplaza y el punto inicial escribe 0. (spec 002, RF-066, RF-067)."""
    abrir(pagina, servidor)
    resultado = pagina.evaluate(
        """async () => {
          const { aplicar_tecla } = await import("/js/teclado.js");
          return {
            reemplaza: aplicar_tecla("0", "7"),
            cero: aplicar_tecla("0", "0"),
            punto_vacio: aplicar_tecla("", "punto"),
            punto_cero: aplicar_tecla("0", "punto"),
          };
        }"""
    )
    assert resultado == {
        "reemplaza": "7",
        "cero": "0",
        "punto_vacio": "0.",
        "punto_cero": "0.",
    }


@pytest.mark.only_browser("chromium")
def test_no_se_aceptan_mas_de_5_digitos_enteros(pagina: Page, servidor: ServidorSimulado) -> None:
    """El sexto dígito entero se ignora; el punto después de cinco sí entra (spec 002, RF-068)."""
    abrir(pagina, servidor)
    resultado = pagina.evaluate(
        """async () => {
          const { aplicar_tecla } = await import("/js/teclado.js");
          return {
            sexto: aplicar_tecla("12345", "6"),
            punto: aplicar_tecla("12345", "punto"),
          };
        }"""
    )
    assert resultado == {"sexto": "12345", "punto": "12345."}


@pytest.mark.only_browser("chromium")
def test_cobrar_y_monto_libre_se_activan_segun_el_monto(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Cobrar exige un monto mayor a 0; Monto libre es lo contrario (spec 002, RF-006, RF-065)."""
    abrir(pagina, servidor)
    resultado = pagina.evaluate(
        """async () => {
          const { cobrar_activo, monto_libre_activo } = await import("/js/teclado.js");
          const textos = ["", "0", "0.", "0.00", "0.01", "25."];
          return textos.map((texto) => ({
            texto,
            cobrar: cobrar_activo(texto),
            libre: monto_libre_activo(texto),
          }));
        }"""
    )
    esperados = {
        "": False,
        "0": False,
        "0.": False,
        "0.00": False,
        "0.01": True,
        "25.": True,
    }
    assert [fila["texto"] for fila in resultado] == list(esperados)
    for fila in resultado:
        assert fila["cobrar"] is esperados[fila["texto"]]
        assert fila["libre"] is not fila["cobrar"]


def test_la_vista_teclado_muestra_las_teclas_el_monto_y_el_concepto(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Al abrir: teclado, $ y Cobrar apagado (spec 002, RF-001, RF-002, RF-005, RF-006)."""
    abrir(pagina, servidor)
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    for digito in range(10):
        expect(pagina.locator(f'[data-prueba="tecla-{digito}"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="tecla-punto"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="tecla-borrar"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$")
    expect(pagina.locator('[data-prueba="concepto"]')).to_have_attribute("maxlength", "40")
    expect(pagina.locator('[data-prueba="cobrar"]')).to_be_disabled()


def test_la_vista_generando_qr_muestra_su_texto(pagina: Page, servidor: ServidorSimulado) -> None:
    """mostrar_generando deja Generando QR y oculta el teclado (spec 002, RF-010)."""
    abrir(pagina, servidor)
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    pagina.evaluate(
        """async (estado) => {
          const { mostrar_generando } = await import("/js/vistas.js");
          mostrar_generando(estado);
        }""",
        _ESTADO,
    )
    expect(pagina.locator('[data-prueba="vista-generando"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="generando"]')).to_have_text("Generando QR…")
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_hidden()


def test_teclado_y_generando_caben_en_320_px(pagina: Page, servidor: ServidorSimulado) -> None:
    """Teclado y Generando QR caben en 320 px y la marca se ve (spec 002, RF-060, RF-061)."""
    abrir(pagina, servidor)
    alto = 640 if pagina.viewport_size is None else pagina.viewport_size["height"]
    pagina.set_viewport_size({"width": 320, "height": alto})

    def cabe() -> None:
        expect(pagina.locator('[data-prueba="marca"]')).to_be_visible()
        ancho = pagina.evaluate("() => document.documentElement.scrollWidth")
        assert ancho <= 320

    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    cabe()
    pagina.evaluate(
        """async (estado) => {
          const { mostrar_generando } = await import("/js/vistas.js");
          mostrar_generando(estado);
        }""",
        _ESTADO,
    )
    expect(pagina.locator('[data-prueba="vista-generando"]')).to_be_visible()
    cabe()


def _teclear(pagina: Page, monto: str) -> None:
    nombres = ["tecla-punto" if caracter == "." else f"tecla-{caracter}" for caracter in monto]
    tocar(pagina, *nombres)


def test_teclear_25_50_muestra_el_monto_en_grande(pagina: Page, servidor: ServidorSimulado) -> None:
    """2, 5, punto, 5 y 0 dejan $25.50 (spec 002, RF-001, RF-002)."""
    abrir(pagina, servidor)
    _teclear(pagina, "25.50")
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$25.50")


def test_el_teclado_en_pantalla_ignora_el_tercer_decimal_y_borra(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El tercer decimal no entra y borrar quita un carácter (spec 002, RF-003, RF-004)."""
    abrir(pagina, servidor)
    _teclear(pagina, "25.50")
    tocar(pagina, "tecla-1")
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$25.50")
    pagina.reload()
    _teclear(pagina, "25.5")
    tocar(pagina, "tecla-borrar")
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$25.")


def test_el_teclado_en_pantalla_reemplaza_el_cero_y_escribe_cero_punto(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """0 y 7 queda en $7; el punto inicial escribe $0. (spec 002, RF-066, RF-067)."""
    abrir(pagina, servidor)
    _teclear(pagina, "07")
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$7")
    pagina.reload()
    tocar(pagina, "tecla-punto")
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$0.")


def test_el_teclado_en_pantalla_no_acepta_un_sexto_digito_entero(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El sexto dígito entero se ignora (spec 002, RF-068)."""
    abrir(pagina, servidor)
    _teclear(pagina, "123456")
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$12345")


def test_el_concepto_acepta_como_maximo_40_caracteres(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El teclado del celular no deja pasar de 40 caracteres (spec 002, RF-005)."""
    abrir(pagina, servidor)
    pagina.locator('[data-prueba="concepto"]').press_sequentially("a" * 45, delay=0)
    expect(pagina.locator('[data-prueba="concepto"]')).to_have_value("a" * 40)


def test_cobrar_esta_desactivado_sin_monto(pagina: Page, servidor: ServidorSimulado) -> None:
    """Cobrar sigue apagado en $ y en $0., y se prende en $0.01 (spec 002, RF-006)."""
    abrir(pagina, servidor)
    monto = pagina.locator('[data-prueba="monto"]')
    cobrar = pagina.locator('[data-prueba="cobrar"]')
    expect(monto).to_have_text("$")
    expect(cobrar).to_be_disabled()
    _teclear(pagina, "0.")
    expect(monto).to_have_text("$0.")
    expect(cobrar).to_be_disabled()
    _teclear(pagina, "01")
    expect(monto).to_have_text("$0.01")
    expect(cobrar).to_be_enabled()


# expresion, texto, monto, incompleta, desbordado, cobrar, libre, centavos
_CASOS = [
    ("", "", None, False, False, False, True, None),
    ("0", "$0.00", 0, False, False, False, True, "0"),
    ("0.", "$0.00", 0, False, False, False, True, "0"),
    ("0.0", "$0.00", 0, False, False, False, True, "0"),
    ("0.00", "$0.00", 0, False, False, False, True, "0"),
    ("25.50", "$25.50", 25.5, False, False, True, False, "2550"),
    ("15 + 22.50 + 8", "$45.50", 45.5, False, False, True, False, "4550"),
    ("3 × 25 + 20", "$95.00", 95, False, False, True, False, "9500"),
    ("20 + 3 × 25", "$95.00", 95, False, False, True, False, "9500"),
    ("1.25 × 1.25", "$1.56", 1.56, False, False, True, False, "156"),
    ("1.25 × 1.30", "$1.63", 1.63, False, False, True, False, "163"),
    ("0.1 + 0.2", "$0.30", 0.3, False, False, True, False, "30"),
    ("25 + ", "$25.00", None, True, False, False, False, "2500"),
    ("3 × 25 + ", "$75.00", None, True, False, False, False, "7500"),
    ("25 + 0.", "$25.00", 25, False, False, True, False, "2500"),
    ("25 + 10.", "$35.00", 35, False, False, True, False, "3500"),
    ("0 × 25", "$0.00", 0, False, False, False, False, "0"),
    ("0 × 25 + 10", "$10.00", 10, False, False, True, False, "1000"),
    (
        "99999 × 99",
        "El total es demasiado grande",
        None,
        False,
        True,
        False,
        False,
        None,
    ),
]
_MENSAJE_RECHAZO = "Revisa el monto e intenta de nuevo."
_MENSAJE_SIN_CONEXION = "No hay conexión con el servidor. Revisa tu internet e intenta de nuevo."


def _posts(servidor: ServidorSimulado) -> list[tuple[str, str, object]]:
    return [item for item in servidor.peticiones if item[0] == "POST" and item[1] == "/api/cobros"]


def _esperar_posts(servidor: ServidorSimulado, cantidad: int) -> None:
    limite = time.monotonic() + 5
    while time.monotonic() < limite and len(_posts(servidor)) < cantidad:
        time.sleep(0.05)


def _abortar(ruta: Route) -> None:
    ruta.abort()


def _visible(pagina: Page, nombre: str):
    return pagina.locator(f'[data-prueba="{nombre}"]').locator("visible=true")


def _noventa_y_cinco(pagina: Page) -> None:
    expect(pagina.locator('[data-prueba="tecla-por"]')).to_be_visible(timeout=3_000)
    tocar(pagina, "tecla-3", "tecla-por", "tecla-2", "tecla-5", "tecla-mas", "tecla-2", "tecla-0")


@pytest.mark.only_browser("chromium")
def test_evaluar_expresion_cubre_sumas_productos_y_el_tope(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """La tabla de la calculadora sale exacta, sin notación científica (spec 004, RF-029)."""
    abrir(pagina, servidor)
    filas = pagina.evaluate(
        """async (expresiones) => {
          const modulo = await import("/js/teclado.js");
          return expresiones.map((expresion) => {
            const resultado = modulo.evaluar_expresion(expresion);
            const texto = String(resultado.texto_total);
            const centavos = resultado.total_centavos;
            return {
              tiene_operadores: resultado.tiene_operadores,
              incompleta: resultado.incompleta,
              desbordado: resultado.desbordado,
              centavos: centavos === null ? null : centavos.toString(),
              texto,
              monto: resultado.monto_envio,
              cobrar: modulo.cobrar_activo(expresion),
              libre: modulo.monto_libre_activo(expresion),
              cientifica: /e[+-]/i.test(texto),
            };
          });
        }""",
        [caso[0] for caso in _CASOS],
    )
    for caso, fila in zip(_CASOS, filas, strict=True):
        expresion, texto, monto, incompleta, desbordado, cobrar, libre, centavos = caso
        assert fila["texto"] == texto, expresion
        assert fila["monto"] == monto, expresion
        assert fila["incompleta"] is incompleta, expresion
        assert fila["desbordado"] is desbordado, expresion
        assert fila["cobrar"] is cobrar, expresion
        assert fila["libre"] is libre, expresion
        assert fila["centavos"] == centavos, expresion
        assert fila["cientifica"] is False, expresion
        con_operador = " + " in expresion or " × " in expresion
        assert fila["tiene_operadores"] is con_operador, expresion


@pytest.mark.only_browser("chromium")
def test_aplicar_tecla_arma_operadores_borra_y_respeta_el_tope(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """+, ×, ⌫ y C arman la expresión y se detienen en 20 operandos (spec 004, RF-030, RF-046)."""
    abrir(pagina, servidor)
    diecinueve = " + ".join(["1"] * 19)
    veinte = " + ".join(["1"] * 20)
    resultado = pagina.evaluate(
        """async ({ diecinueve, veinte }) => {
          const { aplicar_tecla } = await import("/js/teclado.js");
          return {
            mas_vacio: aplicar_tecla("", "mas"),
            por_vacio: aplicar_tecla("", "por"),
            punto_final: aplicar_tecla("25.", "mas"),
            punto_tras_operador: aplicar_tecla("25 + ", "punto"),
            reemplaza_cero: aplicar_tecla("25 + 0", "7"),
            cambia_operador: aplicar_tecla("25 + ", "por"),
            borra_operador: aplicar_tecla("25 + ", "borrar"),
            borra_digito: aplicar_tecla("3 × 25 + 20", "borrar"),
            limpia: aplicar_tecla("3 × 25 + 20", "limpiar"),
            sigue_en_19: aplicar_tecla(diecinueve, "mas"),
            tope_mas: aplicar_tecla(veinte, "mas"),
            tope_por: aplicar_tecla(veinte, "por"),
          };
        }""",
        {"diecinueve": diecinueve, "veinte": veinte},
    )
    assert resultado["mas_vacio"] == ""
    assert resultado["por_vacio"] == ""
    assert resultado["punto_final"] == "25 + "
    assert resultado["punto_tras_operador"] == "25 + 0."
    assert resultado["reemplaza_cero"] == "25 + 7"
    assert resultado["cambia_operador"] == "25 × "
    assert resultado["borra_operador"] == "25"
    assert resultado["borra_digito"] == "3 × 25 + 2"
    assert resultado["limpia"] == ""
    assert resultado["sigue_en_19"] == f"{diecinueve} + "
    assert resultado["tope_mas"] == veinte
    assert resultado["tope_por"] == veinte


def test_la_expresion_esta_oculta_sin_operadores_y_visible_al_operar(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Sin + ni × la expresión se oculta; con ellos se ve el total (spec 004, RF-031, RF-032)."""
    abrir(pagina, servidor)
    expresion = pagina.locator('[data-prueba="expresion"]')
    expect(expresion).to_have_count(1)
    _teclear(pagina, "25.50")
    expect(expresion).to_be_hidden()
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$25.50")
    pagina.reload()
    _noventa_y_cinco(pagina)
    expect(expresion).to_be_visible()
    expect(expresion).to_have_text("3 × 25 + 20")
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$95.00")
    expect(pagina.locator('[data-prueba="cobrar"]')).to_be_enabled()
    expect(pagina.locator('[data-prueba="monto-libre"]')).to_be_disabled()


def test_las_teclas_de_la_calculadora_tienen_nombre_accesible(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """+, ×, ⌫ y C se nombran en español y ⌫ conserva su data-prueba (spec 004, RF-048, QP-5)."""
    abrir(pagina, servidor)
    mas = pagina.locator('[data-prueba="tecla-mas"]')
    por = pagina.locator('[data-prueba="tecla-por"]')
    expect(mas).to_have_attribute("aria-label", "Sumar")
    expect(por).to_have_attribute("aria-label", "Multiplicar")
    borrar = pagina.locator('[data-prueba="tecla-borrar"]')
    expect(borrar).to_have_text("⌫")
    expect(borrar).to_have_attribute("aria-label", "Borrar último carácter")
    expect(pagina.locator('[data-prueba="tecla-limpiar"]')).to_have_attribute(
        "aria-label", "Limpiar todo"
    )


def test_cobrar_envia_el_total_calculado_y_conserva_el_concepto(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Cobrar manda solo el total y deja el concepto aparte (spec 004, RF-039)."""
    abrir(pagina, servidor)
    _noventa_y_cinco(pagina)
    pagina.locator('[data-prueba="concepto"]').fill("Nota aparte")
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    assert sin_dispositivo(_posts(servidor)[-1][2]) == {
        "monto": 95,
        "concepto": "Nota aparte",
        "duracion_segundos": 600,
    }


def test_un_doble_toque_a_cobrar_crea_un_solo_cobro(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El segundo toque a Cobrar no pide otro cobro (spec 004, RF-037)."""
    abrir(pagina, servidor)
    _noventa_y_cinco(pagina)
    servidor.responder_crear(demora=2)
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-generando"]')).to_be_visible()
    pagina.locator('[data-prueba="cobrar"]').evaluate("nodo => nodo.click()")
    _esperar_posts(servidor, 1)
    assert len(_posts(servidor)) == 1
    time.sleep(0.3)
    assert len(_posts(servidor)) == 1


def test_un_error_al_crear_conserva_la_expresion_en_el_teclado(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Un 422 o la red cortada dejan 60 + 50 en el teclado (spec 004, RF-040)."""
    servidor.responder_crear(codigo=422, cuerpo={"detail": _MENSAJE_RECHAZO})
    abrir(pagina, servidor)
    expect(pagina.locator('[data-prueba="tecla-mas"]')).to_be_visible(timeout=3_000)
    tocar(pagina, "tecla-6", "tecla-0", "tecla-mas", "tecla-5", "tecla-0")
    pagina.locator('[data-prueba="concepto"]').fill("Tacos")
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="mensaje"]')).to_have_text(_MENSAJE_RECHAZO)
    expect(pagina.locator('[data-prueba="expresion"]')).to_have_text("60 + 50")
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$110.00")
    expect(pagina.locator('[data-prueba="concepto"]')).to_have_value("Tacos")

    pagina.route("**/api/cobros", _abortar)
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="mensaje"]')).to_have_text(_MENSAJE_SIN_CONEXION)
    expect(pagina.locator('[data-prueba="expresion"]')).to_have_text("60 + 50")
    expect(pagina.locator('[data-prueba="concepto"]')).to_have_value("Tacos")


def test_nuevo_cobro_y_cancelar_limpian_la_expresion_y_el_concepto(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Nuevo cobro y cancelar confirmado vacían expresión y concepto (spec 004, RF-041)."""
    abrir(pagina, servidor)
    _noventa_y_cinco(pagina)
    pagina.locator('[data-prueba="concepto"]').fill("Tacos")
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    _visible(pagina, "nuevo-cobro").click()
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$")
    expect(pagina.locator('[data-prueba="concepto"]')).to_have_value("")
    expect(pagina.locator('[data-prueba="expresion"]')).to_be_hidden()

    _noventa_y_cinco(pagina)
    pagina.locator('[data-prueba="concepto"]').fill("Tacos")
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    tocar(pagina, "cancelar")
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$")
    expect(pagina.locator('[data-prueba="concepto"]')).to_have_value("")
    expect(pagina.locator('[data-prueba="expresion"]')).to_be_hidden()


def test_seis_importes_no_desplazan_la_pantalla_en_320_px(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Seis importes de 5 dígitos no generan scroll horizontal (spec 004, RF-042, CE-008)."""
    abrir(pagina, servidor)
    pagina.set_viewport_size({"width": 320, "height": 640})
    expect(pagina.locator('[data-prueba="tecla-mas"]')).to_be_visible(timeout=3_000)
    for indice, digitos in enumerate(("12345", "23456", "34567", "45678", "56789", "67890")):
        if indice:
            tocar(pagina, "tecla-mas")
        _teclear(pagina, digitos)
    ancho = pagina.evaluate("() => document.documentElement.scrollWidth")
    alto_visible = pagina.evaluate("() => window.innerWidth")
    assert ancho <= alto_visible
