"""Animación y fuente de sonido en el flujo de pago (spec 005, T043)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from conftest import abrir, sonidos, tocar
from playwright.sync_api import Error, Page, Route, expect
from servidor_simulado import ServidorSimulado

_VISTA = '[data-prueba="vista-pagado"]'
_PALOMITA = '[data-prueba="palomita-pago"]'
_TRAZO = f"{_PALOMITA} path, {_PALOMITA} polyline"
_MANIFIESTO = "/sonidos/sonidos.json"
_BYTES_DE_PRUEBA = b"\x00\xffaudio de prueba\x01"
_NOMBRE_VALIDO = re.compile(r"[a-z0-9_-]{1,40}\.(?:mp3|wav)")


def _primer_toque(pagina: Page) -> None:
    tocar(pagina, "tecla-1")
    assert pagina.evaluate("() => window.__sonidos.some(({ muted }) => muted)")


def _cobrar_y_recibir(pagina: Page, servidor: ServidorSimulado) -> str:
    _primer_toque(pagina)
    return _terminar_cobro(pagina, servidor)


def _terminar_cobro(pagina: Page, servidor: ServidorSimulado) -> str:
    tocar(pagina, "tecla-0", "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    pagina.wait_for_function("() => window.__canales.some((canal) => canal.readyState === 1)")
    id_cobro = next(iter(servidor.cobros))
    servidor.agregar_pago(id_cobro, 10)
    expect(pagina.locator(_VISTA)).to_be_visible()
    assert sonidos(pagina) == 1
    return id_cobro


def _rutas_de_sonido(servidor: ServidorSimulado) -> list[str]:
    return [
        ruta
        for metodo, ruta, _ in servidor.peticiones
        if metodo == "GET" and ruta.startswith("/sonidos/")
    ]


def _audio_reproducido(pagina: Page, *, audible: bool = True) -> dict[str, object]:
    # La CSP permite reproducir blob:, pero connect-src impide leerlo desde la vista.
    marco = pagina.frame(name="lector-de-sonido")
    if marco is None:
        ruta = "**/leer-sonido-de-prueba"
        pagina.route(ruta, lambda peticion: peticion.fulfill(content_type="text/html", body=""))
        pagina.evaluate(
            """() => new Promise((resolver) => {
              const marco = document.createElement("iframe");
              marco.name = "lector-de-sonido";
              marco.hidden = true;
              marco.onload = resolver;
              marco.src = "/leer-sonido-de-prueba";
              document.body.append(marco);
            })"""
        )
        marco = pagina.frame(name="lector-de-sonido")
    assert marco is not None
    return marco.evaluate(
        """async (audible) => {
          const toma = parent.__sonidos.findLast(({ volume, muted }) =>
            audible ? volume > 0 && !muted : muted);
          const { src } = toma;
          const blob = await (await fetch(src)).blob();
          const bytes = Array.from(new Uint8Array(await blob.arrayBuffer()));
          return { src, tipo: blob.type, bytes };
        }""",
        audible,
    )


def _esperar_blobs(pagina: Page, cantidad: int) -> None:
    pagina.wait_for_function(f"() => window.__blobs === {cantidad}", timeout=2000)


def _cambios_de_src(pagina: Page) -> list[int]:
    return pagina.evaluate("() => window.__cambios_de_src")


def _esperar_animaciones(pagina: Page, cantidad: int) -> list[dict[str, object]]:
    pagina.wait_for_function(f"() => window.__animaciones.length >= {cantidad}", timeout=2000)
    return pagina.evaluate("() => window.__animaciones")


def _de_escala(registro: list[dict[str, object]]) -> list[dict[str, object]]:
    return [animacion for animacion in registro if animacion["escalas"]]


def _de_trazo(registro: list[dict[str, object]]) -> list[dict[str, object]]:
    return [animacion for animacion in registro if animacion["en_palomita"] and animacion["trazos"]]


@pytest.fixture
def errores_de_pagina(pagina: Page) -> list[Error]:
    """Registra errores y promesas rechazadas desde la carga (spec 005, T043)."""
    errores: list[Error] = []
    pagina.on("pageerror", lambda error: errores.append(error))
    pagina.add_init_script(
        """window.__fallos_de_carga = [];
        window.addEventListener("unhandledrejection", ({ reason }) => {
          window.__fallos_de_carga.push(String(reason));
        });
        window.addEventListener("securitypolicyviolation", ({ blockedURI }) => {
          window.__fallos_de_carga.push(blockedURI);
        });"""
    )
    return errores


@pytest.fixture
def espias_de_audio(pagina: Page) -> Page:
    """Cuenta los blob: creados y anota cada cambio de src (spec 005, TK-11).

    Cada cambio de src guarda cuántos play() hubo antes. El doble de play() no ve cuándo
    cambia la fuente, y en un navegador real cambiarla con un play() pendiente lo aborta.
    """
    pagina.add_init_script(
        """(() => {
          window.__blobs = 0;
          window.__cambios_de_src = [];
          const crear = URL.createObjectURL;
          URL.createObjectURL = function (objeto) {
            if (objeto instanceof Blob) {
              window.__blobs += 1;
            }
            return crear.call(this, objeto);
          };
          const original = Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype, "src");
          Object.defineProperty(HTMLMediaElement.prototype, "src", {
            ...original,
            set(valor) {
              window.__cambios_de_src.push((window.__sonidos ?? []).length);
              original.set.call(this, valor);
            },
          });
        })();"""
    )
    return pagina


@pytest.fixture
def registro_de_animaciones(pagina: Page) -> Page:
    """Anota cada animación al empezar, aunque ya haya terminado al leerla (spec 005, RF-038)."""
    pagina.add_init_script(
        """window.__animaciones = [];
        document.addEventListener("animationstart", (evento) => {
          if (!["confirmar-pago", "dibujar-palomita"].includes(evento.animationName)) {
            return;
          }
          const animacion = evento.target.getAnimations()
            .find(({ animationName }) => animationName === evento.animationName);
          if (!animacion) {
            return;
          }
          const { delay, duration, iterations } = animacion.effect.getTiming();
          const fotogramas = animacion.effect.getKeyframes();
          const escalas = fotogramas
            .filter(({ transform, scale }) => scale !== undefined || transform?.includes("scale("))
            .map(({ transform, scale }) =>
              scale !== undefined ? parseFloat(scale) : new DOMMatrixReadOnly(transform).a);
          const trazos = fotogramas
            .map((fotograma) => fotograma.strokeDashoffset ?? fotograma["stroke-dashoffset"])
            .filter((valor) => valor !== undefined)
            .map((valor) => parseFloat(valor));
          const guiones = parseFloat(getComputedStyle(evento.target).strokeDasharray);
          window.__animaciones.push({
            termina_en: delay + duration,
            iteraciones: iterations,
            escalas,
            trazos,
            guiones: Number.isNaN(guiones) ? null : guiones,
            en_palomita: evento.target.closest('[data-prueba="palomita-pago"]') !== null,
          });
        }, true);"""
    )
    return pagina


def test_el_sonidos_json_del_repositorio_es_valido() -> None:
    """El manifiesto entregado es JSON con un nombre válido o null (spec 005, RF-037, TK-11)."""
    carpeta = Path(__file__).parents[1] / "sonidos"
    manifiesto = json.loads((carpeta / "sonidos.json").read_text(encoding="utf-8"))
    assert set(manifiesto) == {"pago"}
    nombre = manifiesto["pago"]
    if nombre is not None:
        assert _NOMBRE_VALIDO.fullmatch(nombre)
        assert (carpeta / nombre).is_file()


def test_pago_recibido_tiene_animacion_de_no_mas_de_1_5_segundos(
    registro_de_animaciones: Page, servidor: ServidorSimulado
) -> None:
    """Cada pago inicia la escala y el trazo una sola vez (spec 005, RF-038)."""
    pagina = registro_de_animaciones
    abrir(pagina, servidor)
    _cobrar_y_recibir(pagina, servidor)
    vista = pagina.locator(_VISTA)
    assert vista.evaluate("(vista) => vista.classList.contains('pago-animado')")
    registro = _esperar_animaciones(pagina, 2)
    assert len(registro) == 2
    escala = _de_escala(registro)
    trazo = _de_trazo(registro)
    assert len(escala) == len(trazo) == 1
    # La vista crece desde menos de su tamaño y termina en él: de 1 a 1 no se mueve.
    assert escala[0]["escalas"][0] < 1
    assert escala[0]["escalas"][-1] == 1
    # Con un desplazamiento inicial de al menos un guion, el trazo empieza oculto.
    assert trazo[0]["guiones"] is not None
    assert trazo[0]["trazos"][0] >= trazo[0]["guiones"] > 0
    assert trazo[0]["trazos"][-1] == 0
    for animacion in registro:
        assert animacion["iteraciones"] == 1
        assert 0 < animacion["termina_en"] <= 1500


def test_al_terminar_la_animacion_la_palomita_queda_dibujada(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Al finalizar se conserva el trazo y la vista vuelve a su tamaño (spec 005, RF-038)."""
    abrir(pagina, servidor)
    _cobrar_y_recibir(pagina, servidor)
    vista = pagina.locator(_VISTA)
    vista.evaluate("(vista) => vista.getAnimations({ subtree: true }).forEach((a) => a.finish())")
    trazo = vista.locator(_TRAZO)
    assert trazo.count() == 1
    assert trazo.evaluate("(trazo) => parseFloat(getComputedStyle(trazo).strokeDashoffset)") == 0
    assert vista.evaluate(
        """(vista) => {
          const { transform, scale } = getComputedStyle(vista);
          return (transform === "none" || new DOMMatrixReadOnly(transform).isIdentity)
            && (scale === "none" || scale === "1");
        }"""
    )


def test_con_reducir_movimiento_no_hay_animacion(pagina: Page, servidor: ServidorSimulado) -> None:
    """El fondo usa el tema y la palomita aparece completa sin movimiento (spec 005, RF-039)."""
    pagina.emulate_media(reduced_motion="reduce")
    abrir(pagina, servidor)
    _cobrar_y_recibir(pagina, servidor)
    vista = pagina.locator(_VISTA)
    movimiento = vista.evaluate(
        """(vista) => {
          const propiedades = ["transform", "scale", "translate", "rotate",
            "strokeDashoffset", "stroke-dashoffset"];
          return vista.getAnimations({ subtree: true }).some(({ effect }) =>
            effect.getKeyframes().some((fotograma) =>
              propiedades.some((propiedad) => propiedad in fotograma)));
        }"""
    )
    assert not movimiento
    assert vista.locator(_PALOMITA).is_visible()
    expect(vista.locator(_TRAZO)).to_have_css("stroke-dashoffset", "0px")
    expect(pagina.locator("body")).to_have_css("background-color", "rgb(8, 11, 18)")


def test_un_segundo_pago_vuelve_a_animar(
    registro_de_animaciones: Page, servidor: ServidorSimulado
) -> None:
    """Otro pago del mismo QR reinicia la escala y el trazo (spec 005, RF-038)."""
    pagina = registro_de_animaciones
    abrir(pagina, servidor)
    id_cobro = _cobrar_y_recibir(pagina, servidor)
    _esperar_animaciones(pagina, 2)
    servidor.agregar_pago(id_cobro, 5)
    vista = pagina.locator(_VISTA)
    expect(vista.locator('[data-prueba="pagado-monto"]')).to_have_text("$5.00")
    registro = _esperar_animaciones(pagina, 4)
    assert len(registro) == 4
    assert len(_de_escala(registro)) == len(_de_trazo(registro)) == 2


def test_la_palomita_es_decorativa_y_cabe_a_320_px(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El texto confirma el pago y el SVG no añade foco ni desborda (spec 005, T043)."""
    pagina.set_viewport_size({"width": 320, "height": 740})
    abrir(pagina, servidor)
    _cobrar_y_recibir(pagina, servidor)
    palomita = pagina.locator(f"{_VISTA} svg{_PALOMITA}")
    assert palomita.is_visible()
    expect(palomita).to_have_attribute("aria-hidden", "true")
    expect(palomita).to_have_attribute("focusable", "false")
    expect(pagina.locator('[data-prueba="pagado"]')).to_have_text("Pago recibido")
    assert pagina.evaluate(
        "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )


def test_sin_archivo_de_33_suena_el_de_dos_tonos(pagina: Page, servidor: ServidorSimulado) -> None:
    """Un manifiesto sin audio deja el WAV de dos tonos (spec 005, RF-037, TK-11)."""
    servidor.responder_sonido("sonidos.json", '{"pago": null}')
    abrir(pagina, servidor)
    _cobrar_y_recibir(pagina, servidor)
    assert _audio_reproducido(pagina)["tipo"] == "audio/wav"
    assert _rutas_de_sonido(servidor) == [_MANIFIESTO]


@pytest.mark.parametrize(
    ("nombre", "tipo"),
    [
        pytest.param("pago.mp3", "audio/mpeg", id="mp3"),
        pytest.param("otro_2.wav", "audio/wav", id="wav"),
        pytest.param("x-" + "9" * 38 + ".mp3", "audio/mpeg", id="40-caracteres"),
    ],
)
def test_con_archivo_de_33_suena_ese_archivo(
    espias_de_audio: Page,
    servidor: ServidorSimulado,
    nombre: str,
    tipo: str,
    errores_de_pagina: list[Error],
) -> None:
    """El desbloqueo y el pago usan los bytes servidos como blob (spec 005, RF-036, RF-037)."""
    pagina = espias_de_audio
    servidor.responder_sonido("sonidos.json", json.dumps({"pago": nombre}))
    servidor.responder_sonido(nombre, _BYTES_DE_PRUEBA)
    abrir(pagina, servidor)
    # El primer blob es el WAV de dos tonos; el segundo, el archivo descargado.
    _esperar_blobs(pagina, 2)
    # La fuente no cambia al terminar la descarga, sino al empezar la siguiente reproducción.
    assert _cambios_de_src(pagina) == []
    _primer_toque(pagina)
    assert _audio_reproducido(pagina, audible=False)["bytes"] == list(_BYTES_DE_PRUEBA)
    _terminar_cobro(pagina, servidor)
    audio = _audio_reproducido(pagina)
    assert str(audio["src"]).startswith("blob:")
    assert audio["tipo"] == tipo
    assert audio["bytes"] == list(_BYTES_DE_PRUEBA)
    assert _cambios_de_src(pagina) == [0]
    assert _rutas_de_sonido(servidor) == [_MANIFIESTO, f"/sonidos/{nombre}"]
    assert errores_de_pagina == pagina.evaluate("() => window.__fallos_de_carga") == []


def test_si_el_archivo_de_33_llega_despues_del_primer_toque_suena_ese_archivo(
    espias_de_audio: Page, servidor: ServidorSimulado, errores_de_pagina: list[Error]
) -> None:
    """Una descarga lenta se aplica al sonar el pago, no solo al desbloquear (spec 005, TK-11)."""
    pagina = espias_de_audio
    servidor.responder_sonido("sonidos.json", '{"pago": "pago.mp3"}')
    url = f"{servidor.origen}/sonidos/pago.mp3"
    retenidas: list[Route] = []
    pagina.route(url, lambda ruta: retenidas.append(ruta))
    with pagina.expect_request(url, timeout=2000):
        abrir(pagina, servidor)
    # Sin fulfill la respuesta no llega; al volver el toque, Playwright ya entregó la ruta.
    _primer_toque(pagina)
    assert len(retenidas) == 1
    assert _audio_reproducido(pagina, audible=False)["tipo"] == "audio/wav"

    retenidas[0].fulfill(status=200, content_type="audio/mpeg", body=_BYTES_DE_PRUEBA)
    _esperar_blobs(pagina, 2)
    assert _cambios_de_src(pagina) == []
    _terminar_cobro(pagina, servidor)
    audio = _audio_reproducido(pagina)
    assert str(audio["src"]).startswith("blob:")
    assert audio["tipo"] == "audio/mpeg"
    assert audio["bytes"] == list(_BYTES_DE_PRUEBA)
    # Un desbloqueo y un pago; la fuente cambió justo antes del play() del pago.
    assert pagina.evaluate("() => window.__sonidos.length") == 2
    assert _cambios_de_src(pagina) == [1]
    assert errores_de_pagina == pagina.evaluate("() => window.__fallos_de_carga") == []


@pytest.mark.parametrize("codigo", [201, 404, 500])
def test_si_el_archivo_de_33_no_responde_200_suena_el_de_dos_tonos(
    espias_de_audio: Page, servidor: ServidorSimulado, codigo: int, errores_de_pagina: list[Error]
) -> None:
    """Una respuesta distinta de 200 al descargar el audio conserva el WAV (spec 005, RF-037)."""
    pagina = espias_de_audio
    ruta = "/sonidos/pago.mp3"
    servidor.responder_sonido("sonidos.json", '{"pago": "pago.mp3"}')
    servidor.responder_sonido("pago.mp3", _BYTES_DE_PRUEBA, codigo)
    with pagina.expect_response(f"{servidor.origen}{ruta}", timeout=2000):
        abrir(pagina, servidor)
    _cobrar_y_recibir(pagina, servidor)
    assert _audio_reproducido(pagina)["tipo"] == "audio/wav"
    assert pagina.evaluate("() => window.__blobs") == 1
    assert _rutas_de_sonido(servidor) == [_MANIFIESTO, ruta]
    assert errores_de_pagina == pagina.evaluate("() => window.__fallos_de_carga") == []


@pytest.mark.parametrize(
    ("manifiesto", "codigo"),
    [
        pytest.param("{", 200, id="json-roto"),
        pytest.param('{"pago": "../tests/conftest.py"}', 200, id="ruta-relativa"),
        pytest.param('{"pago": "https://otro.test/x.mp3"}', 200, id="otro-origen"),
        pytest.param('{"pago": "pago.exe"}', 200, id="extension"),
        pytest.param('{"pago": "pago.mp3.exe"}', 200, id="extension-doble"),
        pytest.param('{"pago": "pago.mp3/../../tests/conftest.py"}', 200, id="ruta-tras-extension"),
        pytest.param('{"pago": 5}', 200, id="numero"),
        pytest.param('{"pago": ["pago.mp3"]}', 200, id="lista"),
        pytest.param(json.dumps({"pago": "a" * 41 + ".mp3"}), 200, id="nombre-de-41"),
        pytest.param('{"pago": ".mp3"}', 200, id="nombre-vacio"),
        pytest.param('{"pago": "Pago.mp3"}', 200, id="mayusculas"),
        pytest.param('{"pago": "pagoxmp3"}', 200, id="sin-punto"),
        pytest.param('{"pago": "pago.mp3"}', 201, id="estado-distinto-de-200"),
    ],
)
def test_un_sonidos_json_invalido_suena_el_de_dos_tonos(
    pagina: Page,
    servidor: ServidorSimulado,
    manifiesto: str,
    codigo: int,
    errores_de_pagina: list[Error],
) -> None:
    """Un manifiesto inválido conserva el WAV y no pide otro archivo (spec 005, RF-037, TK-11)."""
    servidor.responder_sonido("sonidos.json", manifiesto, codigo)
    abrir(pagina, servidor)
    _cobrar_y_recibir(pagina, servidor)
    assert _audio_reproducido(pagina)["tipo"] == "audio/wav"
    assert _rutas_de_sonido(servidor) == [_MANIFIESTO]
    assert not any(ruta == "/tests/conftest.py" for _, ruta, _ in servidor.peticiones)
    assert errores_de_pagina == pagina.evaluate("() => window.__fallos_de_carga") == []


@pytest.mark.parametrize("ruta", [_MANIFIESTO, "/sonidos/pago.mp3"])
def test_si_la_red_falla_suena_el_de_dos_tonos(
    pagina: Page, servidor: ServidorSimulado, ruta: str, errores_de_pagina: list[Error]
) -> None:
    """Si falla la red al leer el manifiesto o el audio se conserva el WAV (spec 005, RF-037)."""
    servidor.responder_sonido("sonidos.json", '{"pago": "pago.mp3"}')
    url = f"{servidor.origen}{ruta}"
    pagina.route(url, lambda peticion: peticion.abort())
    with pagina.expect_event(
        "requestfailed", predicate=lambda peticion: peticion.url == url, timeout=2000
    ):
        abrir(pagina, servidor)
    _cobrar_y_recibir(pagina, servidor)
    assert _audio_reproducido(pagina)["tipo"] == "audio/wav"
    assert errores_de_pagina == pagina.evaluate("() => window.__fallos_de_carga") == []
