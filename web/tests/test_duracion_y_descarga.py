"""Duración del QR y descarga de su imagen PNG (spec 004, F3 y F4)."""

from __future__ import annotations

import base64
import json
import urllib.request
from pathlib import Path

import pytest
from conftest import abrir, canales, reloj, sin_dispositivo, tocar
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado

_HORA = 1_700_000_000
_MENSAJE_RECHAZO = "Revisa el monto e intenta de nuevo."
_MENSAJE_502 = "No se pudo crear el cobro con pey. Intenta de nuevo."
_MENSAJE_SIN_QR = "No se pudo mostrar el QR. Intenta de nuevo."
_ETIQUETA_SIN_VENCIMIENTO = "Sin vencimiento"
_AVISO_FIN_ESCUCHA = (
    "Este QR sigue vigente, pero ya terminaron las 24 horas de avisos en vivo en esta pantalla."
)
_OPCIONES_DURACION = (
    (360, "6 min"),
    (600, "10 min"),
    (1800, "30 min"),
    (3600, "1 h"),
    (86400, "24 h"),
    (0, _ETIQUETA_SIN_VENCIMIENTO),
)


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
    """En Corte 2 hay 6 opciones y 10 min viene elegido (spec 004, RF-013, RF-014, RF-015)."""
    abrir(pagina, servidor)
    selector = pagina.locator('[data-prueba="selector-duracion"]')
    expect(selector).to_be_visible(timeout=3_000)
    expect(selector).to_have_attribute("role", "radiogroup")
    expect(selector).to_have_attribute("aria-label", "Duración del QR")
    for segundos, texto in _OPCIONES_DURACION:
        chip = _chip(pagina, segundos)
        expect(chip).to_be_visible()
        expect(chip).to_have_attribute("role", "radio")
        expect(chip).to_have_text(texto)
    expect(_chip(pagina, 600)).to_have_attribute("aria-checked", "true")
    expect(_chip(pagina, 0)).to_have_attribute("aria-checked", "false")


def test_crear_cobro_y_monto_libre_envian_duracion_elegida(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Cobrar manda 30 min y Monto libre manda 6 min (spec 004, RF-016)."""
    abrir(pagina, servidor)
    _elegir(pagina, 1800)
    pagina.locator('[data-prueba="concepto"]').fill("Tacos")
    _cobrar_un_peso(pagina)
    assert sin_dispositivo(_posts(servidor)[-1][2]) == {
        "monto": 1,
        "concepto": "Tacos",
        "duracion_segundos": 1800,
    }
    _nuevo(pagina)
    _elegir(pagina, 360)
    pagina.locator('[data-prueba="concepto"]').fill("Propina")
    tocar(pagina, "monto-libre")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    assert sin_dispositivo(_posts(servidor)[-1][2]) == {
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


_CABECERA_PNG = b"\x89PNG\r\n\x1a\n"
_MENSAJE_DESCARGA = "No se pudo descargar el QR. Intenta de nuevo."
_NOMBRE_TACOS = "pago-facil-25-50-tacos-al-pastor.png"


def _ultimo_id(servidor: ServidorSimulado) -> str:
    ids = list(servidor.cobros)
    assert ids
    return str(ids[-1])


def _esperar_abierto(pagina: Page, id_cobro: str) -> None:
    pagina.wait_for_function(
        """(id) => window.__canales.some(
          (canal) => canal.url.includes(id) && canal.readyState === 1
        )""",
        arg=id_cobro,
        timeout=5_000,
    )


def _esperar_cerrado(pagina: Page, id_cobro: str) -> None:
    pagina.wait_for_function(
        """(id) => {
          const del_cobro = window.__canales.filter((canal) => canal.url.includes(id));
          return del_cobro.length > 0 && del_cobro.every((canal) => canal.readyState === 2);
        }""",
        arg=id_cobro,
        timeout=5_000,
    )


def _canal_abierto(pagina: Page, id_cobro: str) -> None:
    abiertos = [
        canal for canal in canales(pagina) if id_cobro in canal["url"] and canal["estado"] == "OPEN"
    ]
    assert abiertos


def _saltar_reloj(pagina: Page, segundos: int) -> None:
    """Adelanta la hora de pared y corre un tick de la cuenta (spec 004, QP-4)."""
    # fast_forward corre el tick antes de mover Date.now; primero se fija la hora.
    ahora = float(pagina.evaluate("() => Date.now() / 1000"))
    pagina.clock.set_system_time(ahora + segundos)
    pagina.clock.fast_forward(300)


def _cumplir_ventana_de_escucha(pagina: Page) -> None:
    """Cruza las 24 h en el reloj de la página (spec 004, QP-4)."""
    _saltar_reloj(pagina, 86_401)


def _cortar_escucha(servidor: ServidorSimulado, id_cobro: str) -> None:
    servidor.dejar_canal_mudo(id_cobro)
    servidor.cortar_canal(id_cobro)


def _comprobar_qr_vigente_sin_escucha(pagina: Page, id_cobro: str) -> None:
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="vista-pagado"]')).to_be_hidden()
    expect(pagina.locator('[data-prueba="vista-vencido"]')).to_be_hidden()
    aviso = pagina.locator('[data-prueba="aviso-fin-escucha"]')
    expect(aviso).to_be_visible()
    expect(aviso).to_have_text(_AVISO_FIN_ESCUCHA)
    assert aviso.evaluate("nodo => nodo.childElementCount") == 0
    expect(pagina.locator('[data-prueba="cancelar"]')).to_be_hidden()
    expect(pagina.locator('[data-prueba="qr"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="cuenta"]')).to_have_text(_ETIQUETA_SIN_VENCIMIENTO)
    expect(pagina.locator('[data-prueba="descargar-qr"]')).to_be_visible()
    visible = pagina.locator('[data-prueba="nuevo-cobro"]').locator("visible=true")
    expect(visible).to_be_visible()
    _esperar_cerrado(pagina, id_cobro)


def _reabrir_qr(pagina: Page, servidor: ServidorSimulado, id_cobro: str) -> None:
    servidor.agregar_pago(id_cobro, 1)
    expect(pagina.locator('[data-prueba="vista-pagado"]')).to_be_visible()
    pagina.locator('[data-prueba="mostrar-qr"]').click()
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="cuenta"]')).to_have_text(_ETIQUETA_SIN_VENCIMIENTO)


def _preparar_sin_vencimiento(pagina: Page, servidor: ServidorSimulado, *, reabrir: bool) -> str:
    if not pagina.locator('[data-prueba="vista-teclado"]').is_visible():
        _nuevo(pagina)
    _elegir(pagina, 0)
    _cobrar_un_peso(pagina)
    id_cobro = _ultimo_id(servidor)
    _esperar_abierto(pagina, id_cobro)
    if reabrir:
        _reabrir_qr(pagina, servidor, id_cobro)
    return id_cobro


def _cabe_en_ancho(pagina: Page) -> None:
    ancho = pagina.evaluate("() => document.documentElement.scrollWidth")
    visible = pagina.evaluate("() => window.innerWidth")
    assert ancho <= visible


def _teclear_monto(pagina: Page, monto: str) -> None:
    nombres = ["tecla-punto" if caracter == "." else f"tecla-{caracter}" for caracter in monto]
    tocar(pagina, *nombres)


def _cobrar_para_descarga(pagina: Page, servidor: ServidorSimulado) -> str:
    _teclear_monto(pagina, "25.50")
    pagina.locator('[data-prueba="concepto"]').fill("Tacos al pastor")
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    return _ultimo_id(servidor)


def _descargar_png(pagina: Page) -> tuple[str, bytes]:
    with pagina.expect_download() as info:
        pagina.locator('[data-prueba="descargar-qr"]').click()
    descarga = info.value
    ruta = descarga.path()
    assert ruta is not None
    return descarga.suggested_filename, Path(ruta).read_bytes()


def _png_del_servidor(servidor: ServidorSimulado, id_cobro: str) -> bytes:
    imagen = servidor.cobros[id_cobro]["qr_imagen"]
    assert isinstance(imagen, str) and imagen
    return base64.b64decode(imagen)


@pytest.mark.only_browser("chromium")
def test_nombre_archivo_qr_sigue_los_ejemplos_del_contrato(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El PNG se llama con el monto y el concepto ya saneado (spec 004, RF-026)."""
    abrir(pagina, servidor)
    resultado = pagina.evaluate(
        """async () => {
          const { nombre_archivo_qr } = await import("/js/descarga.js");
          const ejemplos = [
            [{ monto: 25.5, concepto: "Tacos al pastor" }, "pago-facil-25-50-tacos-al-pastor.png"],
            [
              { monto: null, concepto: "Propina / Café" },
              "pago-facil-monto-libre-propina-cafe.png",
            ],
            [{ monto: 0.01, concepto: "" }, "pago-facil-0-01.png"],
            [{ monto: null, concepto: "!!!" }, "pago-facil-monto-libre.png"],
          ];
          return {
            ejemplos: ejemplos.map(([cobro, esperado]) => ({
              obtenido: nombre_archivo_qr(cobro),
              esperado,
            })),
            sin_datos: nombre_archivo_qr({}),
            infinito: nombre_archivo_qr({
              monto: Number.POSITIVE_INFINITY,
              concepto: "",
            }),
            corte: nombre_archivo_qr({
              monto: 1,
              concepto: "abcdefghijklmnopqrstuvwxyzabc-xyz",
            }),
          };
        }"""
    )
    for caso in resultado["ejemplos"]:
        assert caso["obtenido"] == caso["esperado"]
    assert resultado["sin_datos"] == "pago-facil-qr.png"
    assert resultado["infinito"] == "pago-facil-qr.png"
    assert resultado["corte"] == "pago-facil-1-00-abcdefghijklmnopqrstuvwxyzabc.png"


def test_descargar_qr_guarda_png_con_nombre_descriptivo_sin_salir_ni_cortar_escucha(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Descargar guarda el PNG, deja el QR y el pago siguiente llega (spec 004, RF-026, CE-006)."""
    abrir(pagina, servidor)
    id_cobro = _cobrar_para_descarga(pagina, servidor)
    _esperar_abierto(pagina, id_cobro)
    boton = pagina.locator('[data-prueba="descargar-qr"]')
    expect(boton).to_be_visible()
    expect(boton).to_have_attribute("type", "button")
    expect(boton).to_have_text("Descargar QR")
    expect(boton).to_have_attribute("aria-label", "Descargar imagen del QR")

    nombre, contenido = _descargar_png(pagina)
    assert nombre == _NOMBRE_TACOS
    assert contenido.startswith(_CABECERA_PNG)
    assert contenido == _png_del_servidor(servidor, id_cobro)
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="mensaje-descarga"]')).to_be_hidden()
    _canal_abierto(pagina, id_cobro)

    servidor.agregar_pago(id_cobro, 25.5)
    expect(pagina.locator('[data-prueba="vista-pagado"]')).to_be_visible()


def test_descargar_qr_disponible_tras_recargar_y_mostrar_qr_otra_vez(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El botón sigue tras recargar y al reabrir el QR, en 320 px (spec 004, RF-025, CE-008)."""
    pagina.set_viewport_size({"width": 320, "height": 640})
    abrir(pagina, servidor)
    id_cobro = _cobrar_para_descarga(pagina, servidor)
    _esperar_abierto(pagina, id_cobro)
    boton = pagina.locator('[data-prueba="descargar-qr"]')
    expect(boton).to_be_visible()
    _cabe_en_ancho(pagina)

    pagina.reload()
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    expect(boton).to_be_visible()
    _cabe_en_ancho(pagina)
    nombre, contenido = _descargar_png(pagina)
    assert nombre == _NOMBRE_TACOS
    assert contenido.startswith(_CABECERA_PNG)
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    _canal_abierto(pagina, id_cobro)

    servidor.agregar_pago(id_cobro, 25.5)
    expect(pagina.locator('[data-prueba="vista-pagado"]')).to_be_visible()
    pagina.locator('[data-prueba="mostrar-qr"]').click()
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    expect(boton).to_be_visible()
    _cabe_en_ancho(pagina)
    nombre, contenido = _descargar_png(pagina)
    assert nombre == _NOMBRE_TACOS
    assert contenido.startswith(_CABECERA_PNG)
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    _canal_abierto(pagina, id_cobro)


def test_error_al_descargar_qr_muestra_mensaje_sin_ocultar_qr(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Si no se puede guardar, el aviso queda y el QR sigue en escucha (spec 004, RF-027)."""
    abrir(pagina, servidor)
    id_cobro = _cobrar_para_descarga(pagina, servidor)
    _esperar_abierto(pagina, id_cobro)
    pagina.evaluate(
        """() => {
          window.__crear_objeto_url = URL.createObjectURL.bind(URL);
          URL.createObjectURL = () => {
            throw new Error("fallo de prueba");
          };
        }"""
    )
    tocar(pagina, "descargar-qr")
    aviso = pagina.locator('[data-prueba="mensaje-descarga"]')
    expect(aviso).to_be_visible()
    expect(aviso).to_have_text(_MENSAJE_DESCARGA)
    assert aviso.evaluate("nodo => nodo.childElementCount") == 0
    expect(pagina.locator('[data-prueba="qr"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    _canal_abierto(pagina, id_cobro)

    pagina.evaluate("() => { URL.createObjectURL = window.__crear_objeto_url; }")
    nombre, contenido = _descargar_png(pagina)
    assert nombre == _NOMBRE_TACOS
    assert contenido.startswith(_CABECERA_PNG)
    expect(aviso).to_be_hidden()
    expect(aviso).to_have_text("")
    _canal_abierto(pagina, id_cobro)

    _nuevo(pagina)
    assert aviso.text_content() == ""

    servidor.responder_crear(cuerpo={"monto": 10, "concepto": "Tacos", "qr_imagen": "!!!"})
    tocar(pagina, "tecla-1", "tecla-0", "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    id_malo = _ultimo_id(servidor)
    _esperar_abierto(pagina, id_malo)
    expect(pagina.locator('[data-prueba="descargar-qr"]')).to_be_visible()
    tocar(pagina, "descargar-qr")
    expect(aviso).to_have_text(_MENSAJE_DESCARGA)
    expect(pagina.locator('[data-prueba="qr"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    _canal_abierto(pagina, id_malo)
    servidor.agregar_pago(id_malo, 10)
    expect(pagina.locator('[data-prueba="vista-pagado"]')).to_be_visible()


def test_selector_incluye_sin_vencimiento_y_crea_cobro_con_etiqueta_sin_vencimiento(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Sin vencimiento se envía como 0 y no vence a 10 min (spec 004, RF-014, RF-016, RF-021)."""
    servidor.fijar_hora(_HORA)
    reloj(pagina, _HORA)
    abrir(pagina, servidor)
    opcion = _chip(pagina, 0)
    expect(opcion).to_be_visible()
    expect(opcion).to_have_text(_ETIQUETA_SIN_VENCIMIENTO)
    _elegir(pagina, 0)
    pagina.locator('[data-prueba="concepto"]').fill("Tacos")
    _cobrar_un_peso(pagina)
    assert sin_dispositivo(_posts(servidor)[-1][2]) == {
        "monto": 1,
        "concepto": "Tacos",
        "duracion_segundos": 0,
    }
    id_cobro = _ultimo_id(servidor)
    cobro = servidor.cobros[id_cobro]
    assert cobro["expira_en"] is None
    assert cobro["fin_ventana"] == int(cobro["creado_en"]) + 86_400
    assert cobro["estado"] == "pendiente"
    expect(pagina.locator('[data-prueba="cuenta"]')).to_have_text(_ETIQUETA_SIN_VENCIMIENTO)
    expect(pagina.locator('[data-prueba="descargar-qr"]')).to_be_visible()
    _saltar_reloj(pagina, 11 * 60)
    expect(pagina.locator('[data-prueba="vista-vencido"]')).to_be_hidden()
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="cuenta"]')).to_have_text(_ETIQUETA_SIN_VENCIMIENTO)
    servidor.fijar_hora(_HORA + 11 * 60)
    assert servidor.cobros[id_cobro]["estado"] == "pendiente"

    _nuevo(pagina)
    _elegir(pagina, 0)
    pagina.locator('[data-prueba="concepto"]').fill("Propina")
    tocar(pagina, "monto-libre")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    assert sin_dispositivo(_posts(servidor)[-1][2]) == {
        "monto": None,
        "concepto": "Propina",
        "duracion_segundos": 0,
    }
    expect(pagina.locator('[data-prueba="cuenta"]')).to_have_text(_ETIQUETA_SIN_VENCIMIENTO)
    expect(pagina.locator('[data-prueba="descargar-qr"]')).to_be_visible()
    _saltar_reloj(pagina, 11 * 60)
    expect(pagina.locator('[data-prueba="vista-vencido"]')).to_be_hidden()
    expect(pagina.locator('[data-prueba="cuenta"]')).to_have_text(_ETIQUETA_SIN_VENCIMIENTO)


def test_sin_vencimiento_al_terminar_24_horas_en_vista_qr_oculta_cancelar_y_muestra_aviso(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """A las 24 h el QR sigue, sin Cancelar y con el aviso (spec 004, RF-023, QP-4)."""
    servidor.fijar_hora(_HORA)
    reloj(pagina, _HORA)
    abrir(pagina, servidor)

    id_cobro = _preparar_sin_vencimiento(pagina, servidor, reabrir=False)
    aviso = pagina.locator('[data-prueba="aviso-fin-escucha"]')
    expect(aviso).to_have_count(1)
    expect(aviso).to_be_hidden()
    servidor.emitir(id_cobro, "fin", dict(servidor.cobros[id_cobro]))
    _comprobar_qr_vigente_sin_escucha(pagina, id_cobro)

    id_cobro = _preparar_sin_vencimiento(pagina, servidor, reabrir=True)
    servidor.emitir(id_cobro, "fin", dict(servidor.cobros[id_cobro]))
    _comprobar_qr_vigente_sin_escucha(pagina, id_cobro)

    id_cobro = _preparar_sin_vencimiento(pagina, servidor, reabrir=False)
    _cortar_escucha(servidor, id_cobro)
    _cumplir_ventana_de_escucha(pagina)
    _comprobar_qr_vigente_sin_escucha(pagina, id_cobro)

    id_cobro = _preparar_sin_vencimiento(pagina, servidor, reabrir=True)
    _cortar_escucha(servidor, id_cobro)
    _cumplir_ventana_de_escucha(pagina)
    _comprobar_qr_vigente_sin_escucha(pagina, id_cobro)


def test_sin_vencimiento_en_pago_recibido_oculta_mostrar_qr_al_cumplir_24_horas(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Dentro de 24 h se reabre el QR; al cumplirlas, ya no (spec 004, RF-022)."""
    servidor.fijar_hora(_HORA)
    reloj(pagina, _HORA)
    abrir(pagina, servidor)

    def cobrar_y_pagar() -> str:
        if not pagina.locator('[data-prueba="vista-teclado"]').is_visible():
            _nuevo(pagina)
        _elegir(pagina, 0)
        _cobrar_un_peso(pagina)
        identificador = _ultimo_id(servidor)
        _esperar_abierto(pagina, identificador)
        servidor.agregar_pago(identificador, 1)
        expect(pagina.locator('[data-prueba="vista-pagado"]')).to_be_visible()
        expect(pagina.locator('[data-prueba="mostrar-qr"]')).to_be_visible()
        nuevo = pagina.locator('[data-prueba="nuevo-cobro"]').locator("visible=true")
        expect(nuevo).to_be_visible()
        return identificador

    id_cobro = cobrar_y_pagar()
    servidor.emitir(id_cobro, "fin", dict(servidor.cobros[id_cobro]))
    expect(pagina.locator('[data-prueba="vista-pagado"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_hidden()
    expect(pagina.locator('[data-prueba="vista-vencido"]')).to_be_hidden()
    expect(pagina.locator('[data-prueba="mostrar-qr"]')).to_be_hidden()
    expect(pagina.locator('[data-prueba="nuevo-cobro"]').locator("visible=true")).to_be_visible()

    id_cobro = cobrar_y_pagar()
    _cortar_escucha(servidor, id_cobro)
    _cumplir_ventana_de_escucha(pagina)
    expect(pagina.locator('[data-prueba="vista-pagado"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="mostrar-qr"]')).to_be_hidden()
    expect(pagina.locator('[data-prueba="nuevo-cobro"]').locator("visible=true")).to_be_visible()


def test_cancelar_qr_sin_vencimiento_pendiente_reinicia_selector_y_acota_escucha_a_20_min(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Cancelar Sin vencimiento vuelve a 10 min y acota el anterior (spec 004, RF-017, RF-044)."""
    servidor.fijar_hora(_HORA)
    reloj(pagina, _HORA)
    abrir(pagina, servidor)
    _elegir(pagina, 0)
    _cobrar_un_peso(pagina)
    id_cobro = _ultimo_id(servidor)
    _esperar_abierto(pagina, id_cobro)
    tocar(pagina, "cancelar")
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(_chip(pagina, 600)).to_have_attribute("aria-checked", "true")
    expect(_chip(pagina, 0)).to_have_attribute("aria-checked", "false")
    guardado = pagina.evaluate("() => JSON.parse(localStorage.getItem('pago_facil_escucha'))")
    assert guardado["topes_anteriores"][id_cobro] == _HORA + 1200
    _esperar_abierto(pagina, id_cobro)
    pagina.clock.fast_forward(20 * 60 * 1_000 + 1_000)
    _esperar_cerrado(pagina, id_cobro)


def test_error_al_crear_cobro_sin_vencimiento_conserva_duracion_cero_seleccionada(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Un 422 o un 502 al crear deja elegida Sin vencimiento (spec 004, RF-018)."""
    abrir(pagina, servidor)
    _elegir(pagina, 0)
    servidor.responder_crear(codigo=422, cuerpo={"detail": _MENSAJE_RECHAZO})
    tocar(pagina, "tecla-1", "cobrar")
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="mensaje"]')).to_have_text(_MENSAJE_RECHAZO)
    expect(_chip(pagina, 0)).to_have_attribute("aria-checked", "true")

    servidor.responder_crear(codigo=502)
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="mensaje"]')).to_have_text(_MENSAJE_502)
    expect(_chip(pagina, 0)).to_have_attribute("aria-checked", "true")


def test_sin_vencimiento_recupera_tras_recarga_y_acota_a_20_min_como_anterior(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Tras recargar sigue Sin vencimiento; como anterior, 20 min (spec 004, RF-024, RF-044)."""
    servidor.fijar_hora(_HORA)
    reloj(pagina, _HORA)
    abrir(pagina, servidor)
    _elegir(pagina, 0)
    _cobrar_un_peso(pagina)
    id_cobro = _ultimo_id(servidor)
    expect(pagina.locator('[data-prueba="cuenta"]')).to_have_text(_ETIQUETA_SIN_VENCIMIENTO)
    pagina.reload()
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="cuenta"]')).to_have_text(_ETIQUETA_SIN_VENCIMIENTO)
    expect(pagina.locator('[data-prueba="descargar-qr"]')).to_be_visible()
    _nuevo(pagina)
    guardado = pagina.evaluate("() => JSON.parse(localStorage.getItem('pago_facil_escucha'))")
    assert guardado["topes_anteriores"][id_cobro] == _HORA + 1200
    _esperar_abierto(pagina, id_cobro)
    pagina.clock.fast_forward(20 * 60 * 1_000 + 1_000)
    _esperar_cerrado(pagina, id_cobro)


def test_selector_con_sin_vencimiento_sin_desplazamiento_horizontal_en_320px(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Seis duraciones y el aviso de 24 h caben en 320 px (spec 004, RF-042, CE-008, RF-048)."""
    abrir(pagina, servidor)
    pagina.set_viewport_size({"width": 320, "height": 640})
    selector = pagina.locator('[data-prueba="selector-duracion"]')
    expect(selector).to_be_visible(timeout=3_000)
    for segundos, texto in _OPCIONES_DURACION:
        chip = _chip(pagina, segundos)
        expect(chip).to_be_visible()
        expect(chip).to_have_text(texto)
    _cabe_en_ancho(pagina)
    _elegir(pagina, 0)
    _cobrar_un_peso(pagina)
    id_cobro = _ultimo_id(servidor)
    _esperar_abierto(pagina, id_cobro)
    servidor.emitir(id_cobro, "fin", dict(servidor.cobros[id_cobro]))
    aviso = pagina.locator('[data-prueba="aviso-fin-escucha"]')
    expect(aviso).to_be_visible()
    expect(aviso).to_have_text(_AVISO_FIN_ESCUCHA)
    _cabe_en_ancho(pagina)
