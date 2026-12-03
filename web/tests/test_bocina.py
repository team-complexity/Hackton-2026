"""Bocina de cobro: el monto dicho en voz alta después del sonido (spec 005, F7, T053)."""

from __future__ import annotations

import pytest
from conftest import (
    abrir,
    anuncios,
    cambiar_voces,
    con_voces,
    reloj,
    sonidos,
    terminar_anuncio,
    tocar,
)
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado

_HORA = 1_794_700_000
_CONTROL = "Anunciar pagos en voz alta"
_PAGADO = '[data-prueba="vista-pagado"]'
_MONTO = '[data-prueba="pagado-monto"]'
_ACTIVAR_SONIDO = '[data-prueba="activar-sonido"]'


def _cobrar(pagina: Page, servidor: ServidorSimulado, monto: str = "150") -> str:
    tocar(pagina, *(f"tecla-{cifra}" for cifra in monto))
    pagina.locator('[data-prueba="concepto"]').fill("Tacos")
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    id_cobro = str(next(reversed(servidor.cobros)))
    _esperar_canal(pagina, id_cobro)
    return id_cobro


def _esperar_canal(pagina: Page, id_cobro: str) -> None:
    pagina.wait_for_function(
        """id => window.__canales.some(
          canal => canal.url.endsWith('/' + id + '/eventos') && canal.readyState === 1)""",
        arg=id_cobro,
        timeout=10_000,
    )


def _textos(pagina: Page) -> list[str]:
    return [str(anuncio["texto"]) for anuncio in anuncios(pagina) if anuncio["texto"] != ""]


def _esperar_textos(pagina: Page, cuantos: int) -> None:
    pagina.wait_for_function(
        "n => window.__anuncios.filter(anuncio => anuncio.texto !== '').length >= n",
        arg=cuantos,
        timeout=5_000,
    )


def _anunciar(pagina: Page, *centavos: int) -> None:
    pagina.evaluate(
        """async (montos) => {
          const { anunciar } = await import("/js/bocina.js");
          for (const monto of montos) {
            anunciar(monto);
          }
        }""",
        list(centavos),
    )


@pytest.mark.only_browser("chromium")
@pytest.mark.parametrize(
    "centavos, texto",
    [
        (1, "un centavo"),
        (100, "un peso"),
        (101, "un peso con un centavo"),
        (1600, "dieciséis pesos"),
        (2100, "veintiún pesos"),
        (2101, "veintiún pesos con un centavo"),
        (2600, "veintiséis pesos"),
        (10000, "cien pesos"),
        (10100, "ciento un pesos"),
        (15000, "ciento cincuenta pesos"),
        (15050, "ciento cincuenta pesos con cincuenta centavos"),
        (100000, "mil pesos"),
        (125050, "mil doscientos cincuenta pesos con cincuenta centavos"),
        (50000000, "quinientos mil pesos"),
        (
            99999999,
            "novecientos noventa y nueve mil novecientos noventa y nueve pesos"
            " con noventa y nueve centavos",
        ),
        (100000000, "un millón de pesos"),
        (250000000, "dos millones quinientos mil pesos"),
        (
            99999999999,
            "novecientos noventa y nueve millones novecientos noventa y nueve mil"
            " novecientos noventa y nueve pesos con noventa y nueve centavos",
        ),
    ],
)
def test_monto_hablado_en_espanol_de_mexico(
    pagina: Page, servidor: ServidorSimulado, centavos: int, texto: str
) -> None:
    """Pesos y centavos, sin centavos cuando son cero (RF-042, CE-014)."""
    abrir(pagina, servidor)
    hablado = pagina.evaluate(
        """async (centavos) => {
          const { monto_hablado } = await import("/js/bocina.js");
          return monto_hablado(centavos);
        }""",
        centavos,
    )
    assert hablado == texto


def test_la_bocina_viene_encendida(pagina: Page, servidor: ServidorSimulado) -> None:
    """Sin tocar el control, un pago con sonido dice el monto tras el sonido (RF-041, RF-045)."""
    reloj(pagina, _HORA)
    servidor.fijar_hora(_HORA)
    con_voces(pagina, "es-MX")
    abrir(pagina, servidor)
    assert pagina.evaluate("localStorage.getItem('pago_facil_bocina')") is None
    id_cobro = _cobrar(pagina, servidor)
    servidor.agregar_pago(id_cobro, 150)
    expect(pagina.locator(_PAGADO)).to_be_visible()
    _esperar_textos(pagina, 1)
    dichos = [anuncio for anuncio in anuncios(pagina) if anuncio["texto"] != ""]
    assert dichos == [
        {"texto": "Recibiste ciento cincuenta pesos", "idioma": "es-MX", "sonidos_antes": 1}
    ]


def test_el_control_de_la_bocina_se_recuerda(pagina: Page, servidor: ServidorSimulado) -> None:
    """El interruptor guarda "si" o "no"; apagada, el pago solo suena (RF-044, RF-055)."""
    reloj(pagina, _HORA)
    servidor.fijar_hora(_HORA)
    con_voces(pagina, "es-MX")
    pagina.set_viewport_size({"width": 320, "height": 700})
    abrir(pagina, servidor)
    pagina.locator("details").filter(has_text="Avisos").locator("summary").click()
    control = pagina.get_by_label(_CONTROL, exact=True)
    expect(control).to_be_visible()
    expect(control).to_be_checked()
    assert pagina.evaluate("document.documentElement.scrollWidth <= 320")
    control.uncheck()
    assert pagina.evaluate("localStorage.getItem('pago_facil_bocina')") == "no"
    control.check()
    assert pagina.evaluate("localStorage.getItem('pago_facil_bocina')") == "si"
    control.uncheck()

    pagina.reload()
    pagina.locator("details").filter(has_text="Avisos").locator("summary").click()
    expect(pagina.get_by_label(_CONTROL, exact=True)).not_to_be_checked()
    id_cobro = _cobrar(pagina, servidor)
    servidor.agregar_pago(id_cobro, 150)
    expect(pagina.locator(_PAGADO)).to_be_visible()
    pagina.wait_for_function(
        "() => window.__sonidos.some(audio => audio.volume > 0 && !audio.muted)"
    )
    assert sonidos(pagina) == 1
    assert _textos(pagina) == []


def test_se_prefiere_la_voz_de_mexico(pagina: Page, servidor: ServidorSimulado) -> None:
    """Con es-ES y es-MX habla es-MX; solo con es-ES, usa esa (RF-041)."""
    con_voces(pagina, "en-US", "es-ES", "es-MX")
    abrir(pagina, servidor)
    _anunciar(pagina, 15000)
    assert anuncios(pagina) == [
        {"texto": "Recibiste ciento cincuenta pesos", "idioma": "es-MX", "sonidos_antes": 0}
    ]

    pagina.add_init_script('window.__voces = [{ name: "Voz es-ES", lang: "es-ES" }];')
    pagina.reload()
    _anunciar(pagina, 100)
    assert anuncios(pagina) == [
        {"texto": "Recibiste un peso", "idioma": "es-ES", "sonidos_antes": 0}
    ]


def test_sin_voz_en_espanol_no_se_habla(pagina: Page, servidor: ServidorSimulado) -> None:
    """Sin voz es-* no hay speak; sin speechSynthesis tampoco hay error (RF-043)."""
    errores: list[str] = []
    pagina.on("pageerror", lambda error: errores.append(str(error)))
    con_voces(pagina, "en-US")
    abrir(pagina, servidor)
    _anunciar(pagina, 15000)
    assert anuncios(pagina) == []

    pagina.add_init_script("window.__sin_voz = true;")
    pagina.reload()
    _anunciar(pagina, 15000)
    assert anuncios(pagina) == []
    assert errores == []


def test_las_voces_que_llegan_tarde_si_hablan(pagina: Page, servidor: ServidorSimulado) -> None:
    """Sin voces todavía, los anuncios esperan a que lleguen y salen en orden (RF-041, RF-046,
    TK-17)."""
    abrir(pagina, servidor)
    _anunciar(pagina, 15000, 100)
    assert anuncios(pagina) == []
    cambiar_voces(pagina, "en-US", "es-MX")
    _esperar_textos(pagina, 1)
    assert anuncios(pagina) == [
        {"texto": "Recibiste ciento cincuenta pesos", "idioma": "es-MX", "sonidos_antes": 0}
    ]
    terminar_anuncio(pagina)
    _esperar_textos(pagina, 2)
    assert _textos(pagina) == ["Recibiste ciento cincuenta pesos", "Recibiste un peso"]


def test_la_voz_se_recuerda_si_la_lista_se_vacia(pagina: Page, servidor: ServidorSimulado) -> None:
    """La voz en español que el dispositivo ya entregó sirve aunque la lista vuelva vacía
    (RF-041, TK-17)."""
    abrir(pagina, servidor)
    cambiar_voces(pagina, "es-MX")
    cambiar_voces(pagina)
    _anunciar(pagina, 15000)
    assert anuncios(pagina) == [
        {"texto": "Recibiste ciento cincuenta pesos", "idioma": "es-MX", "sonidos_antes": 0}
    ]


def test_sin_voces_tras_la_espera_no_se_habla(pagina: Page, servidor: ServidorSimulado) -> None:
    """Si en 2 s no llega una voz en español, o llegan voces sin español, solo queda el sonido
    (RF-043, TK-17)."""
    reloj(pagina, _HORA)
    abrir(pagina, servidor)
    _anunciar(pagina, 15000)
    cambiar_voces(pagina)
    pagina.clock.run_for(2_000)
    cambiar_voces(pagina, "es-MX")
    assert anuncios(pagina) == []

    pagina.reload()
    _anunciar(pagina, 100)
    cambiar_voces(pagina, "en-US")
    pagina.clock.run_for(2_000)
    cambiar_voces(pagina, "es-MX")
    assert anuncios(pagina) == []


def test_los_anuncios_van_en_cola(pagina: Page, servidor: ServidorSimulado) -> None:
    """El segundo anuncio espera el fin del primero, en orden de llegada (RF-046)."""
    con_voces(pagina, "es-MX")
    abrir(pagina, servidor)
    _anunciar(pagina, 15000, 100)
    assert _textos(pagina) == ["Recibiste ciento cincuenta pesos"]
    terminar_anuncio(pagina)
    _esperar_textos(pagina, 2)
    assert _textos(pagina) == ["Recibiste ciento cincuenta pesos", "Recibiste un peso"]
    terminar_anuncio(pagina)
    _anunciar(pagina, 1)
    _esperar_textos(pagina, 3)
    assert _textos(pagina)[-1] == "Recibiste un centavo"


@pytest.mark.parametrize("motivo", ["bloqueado", "recuperado", "notificado"])
def test_un_pago_mostrado_sin_sonido_no_se_anuncia(
    pagina: Page, servidor: ServidorSimulado, motivo: str
) -> None:
    """Lo bloqueado, recuperado o notificado no se dice, ni tras el toque (RF-050)."""
    reloj(pagina, _HORA)
    servidor.fijar_hora(_HORA)
    con_voces(pagina, "es-MX")
    if motivo == "bloqueado":
        pagina.add_init_script("window.__rechazar_sonido = true;")
    abrir(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor)

    if motivo == "bloqueado":
        servidor.agregar_pago(id_cobro, 150)
        expect(pagina.locator(_ACTIVAR_SONIDO)).to_be_visible(timeout=3_000)
        pagina.evaluate("() => { window.__rechazar_sonido = false; }")
        pagina.locator(_ACTIVAR_SONIDO).click()
        expect(pagina.locator(_ACTIVAR_SONIDO)).to_be_hidden()
        assert sonidos(pagina) == 2
    elif motivo == "recuperado":
        servidor.agregar_pago(id_cobro, 150, avisar=False)
        pagina.reload()
        expect(pagina.locator(_PAGADO)).to_be_visible()
        _esperar_canal(pagina, id_cobro)
        pagina.locator(_ACTIVAR_SONIDO).click()
        expect(pagina.locator(_ACTIVAR_SONIDO)).to_be_hidden()
    else:
        pagina.evaluate(
            "(datos) => window.__mensaje_del_trabajador(datos)",
            {"tipo": "notificado", "cobro_id": id_cobro, "numero": 1},
        )
        servidor.agregar_pago(id_cobro, 150)
        expect(pagina.locator(_PAGADO)).to_be_visible()
        assert sonidos(pagina) == 0

    servidor.agregar_pago(id_cobro, 1)
    expect(pagina.locator(_MONTO)).to_have_text("$1.00")
    _esperar_textos(pagina, 1)
    assert _textos(pagina) == ["Recibiste un peso"]


def test_el_primer_toque_desbloquea_la_voz(pagina: Page, servidor: ServidorSimulado) -> None:
    """El toque que desbloquea el sonido dice un enunciado vacío, una sola vez (RF-050; R-9)."""
    reloj(pagina, _HORA)
    servidor.fijar_hora(_HORA)
    con_voces(pagina, "es-MX")
    abrir(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor)
    pagina.wait_for_function("() => window.__anuncios.length >= 1", timeout=3_000)
    assert [anuncio["texto"] for anuncio in anuncios(pagina)] == [""]
    pagina.locator('[data-prueba="nuevo-cobro"]:visible').click()
    _cobrar(pagina, servidor, monto="20")
    assert [anuncio["texto"] for anuncio in anuncios(pagina)] == [""]

    pagina.reload()
    _esperar_canal(pagina, id_cobro)
    assert anuncios(pagina) == []
    pagina.locator(_ACTIVAR_SONIDO).click()
    pagina.wait_for_function("() => window.__anuncios.length >= 1", timeout=3_000)
    assert [anuncio["texto"] for anuncio in anuncios(pagina)] == [""]
