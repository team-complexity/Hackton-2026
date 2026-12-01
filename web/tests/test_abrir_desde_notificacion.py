"""Abrir el pago indicado y respetar el silencio de los pagos notificados (spec 005, F4)."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from conftest import abrir, reloj, sonidos, tocar, vibraciones
from playwright.sync_api import Page, Route, expect
from servidor_simulado import ServidorSimulado

_HORA = 1_794_700_000
_TECLADO = '[data-prueba="vista-teclado"]'
_PAGADO = '[data-prueba="vista-pagado"]'
_MONTO = '[data-prueba="pagado-monto"]'
_AVISO = '[data-prueba="aviso-anterior"]'
_CONCEPTO = '[data-prueba="concepto"]'


def _iniciar(pagina: Page, servidor: ServidorSimulado) -> None:
    servidor.fijar_hora(_HORA)
    reloj(pagina, _HORA)
    abrir(pagina, servidor)


def _cobrar(pagina: Page, servidor: ServidorSimulado) -> str:
    pagina.locator(_CONCEPTO).fill("Tacos")
    tocar(pagina, "tecla-2", "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    cobro = next(reversed(servidor.cobros))
    pagina.wait_for_function(
        """id => window.__canales.some(
          canal => canal.url.endsWith('/' + id + '/eventos') && canal.readyState === 1)""",
        arg=cobro,
    )
    return cobro


def _mensaje(pagina: Page, tipo: str, id_cobro: str, numero: int = 1) -> None:
    pagina.evaluate(
        "(datos) => window.__mensaje_del_trabajador(datos)",
        {"tipo": tipo, "cobro_id": id_cobro, "numero": numero},
    )


def _pedidos(servidor: ServidorSimulado, ruta: str) -> list[object]:
    return [
        cuerpo
        for metodo, camino, cuerpo in servidor.peticiones
        if (metodo, camino) == ("GET", ruta)
    ]


def _abrir_url(pagina: Page, servidor: ServidorSimulado, id_cobro: str, numero: int = 1) -> None:
    pagina.goto(f"{servidor.origen}/?cobro={id_cobro}&pago={numero}")
    expect(pagina).to_have_url(f"{servidor.origen}/", timeout=2_000)


@pytest.mark.parametrize(
    ("numero", "monto_esperado"), [(1, "$2.00"), (2, "$5.00")], ids=["pago-1", "pago-2"]
)
def test_tocar_la_notificacion_del_cobro_en_pantalla_abre_pago_recibido(
    pagina: Page, servidor: ServidorSimulado, numero: int, monto_esperado: str
) -> None:
    """La URL abre el número de pago indicado de ese cobro (RF-033)."""
    _iniciar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor)
    servidor.agregar_pago(id_cobro, 2, avisar=False)
    servidor.agregar_pago(id_cobro, 5, monto_distinto=True, avisar=False)
    _abrir_url(pagina, servidor, id_cobro, numero)
    expect(pagina.locator(_PAGADO)).to_be_visible()
    expect(pagina.locator(_MONTO)).to_have_text(monto_esperado)
    assert _pedidos(servidor, f"/api/cobros/{id_cobro}")
    assert sonidos(pagina) == 0
    assert vibraciones(pagina) == []


@pytest.mark.parametrize(
    ("numero", "monto_esperado"), [(1, "$2.00"), (2, "$5.00")], ids=["pago-1", "pago-2"]
)
def test_tocar_la_notificacion_de_un_cobro_anterior_muestra_su_aviso(
    pagina: Page, servidor: ServidorSimulado, numero: int, monto_esperado: str
) -> None:
    """El mensaje abre el pago indicado y conserva lo escrito (RF-033, spec 002 RF-045)."""
    _iniciar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor)
    pagina.locator('[data-prueba="nuevo-cobro"]:visible').click()
    tocar(pagina, "tecla-8")
    pagina.locator(_CONCEPTO).fill("Por cobrar")
    servidor.agregar_pago(id_cobro, 2, avisar=False)
    servidor.agregar_pago(id_cobro, 5, monto_distinto=True, avisar=False)
    _mensaje(pagina, "abrir_pago", id_cobro, numero)
    expect(pagina.locator(_AVISO)).to_have_text(
        f"Pago de un cobro anterior: {monto_esperado} Tacos"
    )
    expect(pagina.locator(_TECLADO)).to_be_visible()
    expect(pagina.locator(_CONCEPTO)).to_have_value("Por cobrar")
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$8")
    assert _pedidos(servidor, f"/api/cobros/{id_cobro}")
    assert sonidos(pagina) == 0
    assert vibraciones(pagina) == []


def test_tocar_la_notificacion_de_un_cobro_fuera_de_escucha_muestra_su_aviso(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Muestra monto y concepto del pago pedido sin reabrir el canal (RF-034, spec 002 RF-080)."""
    _iniciar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor)
    pagina.locator('[data-prueba="nuevo-cobro"]:visible').click()
    pedidos_antes = len(_pedidos(servidor, f"/api/cobros/{id_cobro}/eventos"))
    servidor.fijar_hora(_HORA + 2_000)
    pagina.clock.fast_forward(2_000_000)
    servidor.agregar_pago(id_cobro, 2, avisar=False)
    servidor.agregar_pago(id_cobro, 5, monto_distinto=True, avisar=False)
    _abrir_url(pagina, servidor, id_cobro)
    expect(pagina.locator(_TECLADO)).to_be_visible()
    expect(pagina.locator(_AVISO)).to_have_text("Pago de un cobro anterior: $2.00 Tacos")
    assert len(_pedidos(servidor, f"/api/cobros/{id_cobro}/eventos")) == pedidos_antes
    assert pagina.evaluate("window.__canales.length") == 0
    assert sonidos(pagina) == 0
    assert vibraciones(pagina) == []


def test_un_cobro_que_no_existe_solo_limpia_la_url(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El 404 limpia la URL y deja la vista inicial visible (contrato web, §4)."""
    _iniciar(pagina, servidor)
    _abrir_url(pagina, servidor, "no-existe")
    assert _pedidos(servidor, "/api/cobros/no-existe") == [None]
    expect(pagina.locator(_TECLADO)).to_be_visible()
    expect(pagina.locator(_PAGADO)).to_be_hidden()
    expect(pagina.locator(_AVISO)).to_have_count(0)


def test_un_cobro_recordado_que_no_existe_solo_limpia_la_url(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El 404 de la notificación es silencioso también al recuperar (contrato web, §4)."""
    _iniciar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor)
    servidor.olvidar(id_cobro)
    _abrir_url(pagina, servidor, id_cobro)
    assert _pedidos(servidor, f"/api/cobros/{id_cobro}") == [None]
    expect(pagina.locator(_TECLADO)).to_be_visible()
    expect(pagina.locator('[data-prueba="vista-error"]')).to_be_hidden()
    expect(pagina.locator(_AVISO)).to_have_count(0)


def test_la_apertura_unifica_la_consulta_y_el_aviso_de_un_anterior_recordado(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Recuperar la escucha y abrir la notificación no duplica la consulta ni el aviso."""
    _iniciar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor)
    pagina.locator('[data-prueba="nuevo-cobro"]:visible').click()
    servidor.agregar_pago(id_cobro, 2, avisar=False)
    _abrir_url(pagina, servidor, id_cobro)
    expect(pagina.locator(_TECLADO)).to_be_visible()
    expect(pagina.locator(_AVISO)).to_have_text(["Pago de un cobro anterior: $2.00 Tacos"])
    assert _pedidos(servidor, f"/api/cobros/{id_cobro}") == [None]
    assert sonidos(pagina) == 0


def _esperar(condicion: Callable[[], bool], pagina: Page) -> None:
    for _ in range(100):
        if condicion():
            return
        pagina.wait_for_timeout(20)
    raise AssertionError("La condición no se cumplió en 2 s")


@pytest.mark.parametrize("en_pantalla", [False, True], ids=["anterior", "en-pantalla"])
def test_al_abrir_desde_la_notificacion_los_otros_cobros_esperan_al_pago_tocado(
    pagina: Page, servidor: ServidorSimulado, en_pantalla: bool
) -> None:
    """El pago tocado no hace fila con los cobros recordados en el servidor (CE-003, TK-13)."""
    _iniciar(pagina, servidor)
    otros: list[str] = []
    for _ in range(2):
        otros.append(_cobrar(pagina, servidor))
        pagina.locator('[data-prueba="nuevo-cobro"]:visible').click()
    tocado = _cobrar(pagina, servidor)
    if not en_pantalla:
        pagina.locator('[data-prueba="nuevo-cobro"]:visible').click()
    servidor.agregar_pago(tocado, 2, avisar=False)
    retenidas: list[Route] = []
    pagina.route(f"**/api/cobros/{tocado}", lambda ruta: retenidas.append(ruta))
    servidor.peticiones.clear()

    pagina.goto(f"{servidor.origen}/?cobro={tocado}&pago=1")
    _esperar(lambda: len(retenidas) == 1, pagina)
    pagina.wait_for_timeout(300)
    for otro in otros:
        assert _pedidos(servidor, f"/api/cobros/{otro}") == []

    retenidas[0].continue_()
    if en_pantalla:
        expect(pagina.locator(_MONTO)).to_have_text("$2.00", timeout=2_000)
    else:
        expect(pagina.locator(_AVISO)).to_have_text(
            ["Pago de un cobro anterior: $2.00 Tacos"], timeout=2_000
        )
    for otro in otros:
        _esperar(lambda otro=otro: _pedidos(servidor, f"/api/cobros/{otro}") == [None], pagina)
    expect(pagina).to_have_url(f"{servidor.origen}/")
    assert len(retenidas) == 1
    assert sonidos(pagina) == 0


def test_si_falla_la_consulta_del_pago_tocado_igual_se_recuperan_los_demas(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Un fallo de red en el pago tocado no deja sin escucha a los cobros recordados (TK-13)."""
    _iniciar(pagina, servidor)
    otro = _cobrar(pagina, servidor)
    pagina.locator('[data-prueba="nuevo-cobro"]:visible').click()
    tocado = _cobrar(pagina, servidor)
    pagina.locator('[data-prueba="nuevo-cobro"]:visible').click()
    pagina.route(f"**/api/cobros/{tocado}", lambda ruta: ruta.abort())
    servidor.peticiones.clear()

    pagina.goto(f"{servidor.origen}/?cobro={tocado}&pago=1")
    _esperar(lambda: _pedidos(servidor, f"/api/cobros/{otro}") == [None], pagina)
    expect(pagina).to_have_url(f"{servidor.origen}/", timeout=2_000)


def test_el_mensaje_abrir_pago_hace_lo_mismo_con_la_pagina_abierta(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Si ya hay una página, se consulta el pago exacto sin reproducir sonido (RF-033)."""
    _iniciar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor)
    pagina.evaluate('history.replaceState(null, "", "/?prueba=1")')
    servidor.agregar_pago(id_cobro, 2, avisar=False)
    servidor.agregar_pago(id_cobro, 5, monto_distinto=True, avisar=False)
    _mensaje(pagina, "abrir_pago", id_cobro)
    expect(pagina.locator(_PAGADO)).to_be_visible(timeout=2_000)
    expect(pagina.locator(_MONTO)).to_have_text("$2.00")
    expect(pagina).to_have_url(f"{servidor.origen}/")
    assert _pedidos(servidor, f"/api/cobros/{id_cobro}")
    assert sonidos(pagina) == 0
    assert vibraciones(pagina) == []


def _retener_consulta(pagina: Page, id_cobro: str) -> None:
    pagina.evaluate(
        """ruta_del_cobro => {
          const pedir = window.fetch.bind(window);
          window.__consultas_retenidas = [];
          window.fetch = (ruta, opciones) => {
            if (new URL(ruta, location.href).pathname !== ruta_del_cobro) {
              return pedir(ruta, opciones);
            }
            return new Promise((resolver, rechazar) => {
              window.__consultas_retenidas.push(
                () => pedir(ruta, opciones).then(resolver, rechazar)
              );
            });
          };
        }""",
        f"/api/cobros/{id_cobro}",
    )


@pytest.mark.parametrize("anterior", [False, True], ids=["en-pantalla", "anterior"])
def test_abrir_pago_comparte_una_consulta_en_curso(
    pagina: Page, servidor: ServidorSimulado, anterior: bool
) -> None:
    """Tocar el aviso comparte la consulta y muestra el pago una vez, en silencio (RF-079)."""
    _iniciar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor)
    if anterior:
        pagina.locator('[data-prueba="nuevo-cobro"]:visible').click()
    servidor.agregar_pago(id_cobro, 2, avisar=False)
    _retener_consulta(pagina, id_cobro)
    pagina.clock.run_for(8_000)
    assert pagina.evaluate("window.__consultas_retenidas.length") == 1
    _mensaje(pagina, "abrir_pago", id_cobro)
    assert pagina.evaluate("window.__consultas_retenidas.length") == 1
    pagina.evaluate("void window.__consultas_retenidas[0]()")
    if anterior:
        expect(pagina.locator(_AVISO)).to_have_text(["Pago de un cobro anterior: $2.00 Tacos"])
        pagina.locator(_AVISO).click()
        expect(pagina.locator(_AVISO)).to_be_hidden()
        _mensaje(pagina, "abrir_pago", id_cobro)
        assert pagina.evaluate("window.__consultas_retenidas.length") == 2
        pagina.evaluate("void window.__consultas_retenidas[1]()")
        expect(pagina.locator(_AVISO)).to_be_visible()
        expect(pagina.locator(_AVISO)).to_have_count(1)
    else:
        expect(pagina.locator(_MONTO)).to_have_text("$2.00")
    assert sonidos(pagina) == 0
    assert vibraciones(pagina) == []


def test_la_url_solo_se_usa_para_un_numero_entero(pagina: Page, servidor: ServidorSimulado) -> None:
    """Una URL sin número entero no pide un cobro ni dibuja un pago (T040)."""
    _iniciar(pagina, servidor)
    pagina.goto(f"{servidor.origen}/?cobro=no-existe&pago=1.5")
    expect(pagina.locator(_TECLADO)).to_be_visible()
    assert _pedidos(servidor, "/api/cobros/no-existe") == []
    expect(pagina.locator(_PAGADO)).to_be_hidden()


@pytest.mark.parametrize("origen", ["canal", "consulta"])
def test_un_pago_notificado_igual_se_muestra_al_llegar_por_el_canal(
    pagina: Page, servidor: ServidorSimulado, origen: str
) -> None:
    """Notificado preserva el aviso visual y silencia solo el pago que indicó (QT-1, RF-035)."""
    _iniciar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor)
    _mensaje(pagina, "notificado", id_cobro)
    expect(pagina.locator(_PAGADO)).to_be_hidden()
    assert _pedidos(servidor, f"/api/cobros/{id_cobro}") == []
    servidor.agregar_pago(id_cobro, 2, avisar=origen == "canal")
    if origen == "consulta":
        pagina.clock.run_for(8_000)
    expect(pagina.locator(_PAGADO)).to_be_visible(timeout=3_000)
    expect(pagina.locator(_MONTO)).to_have_text("$2.00")
    assert sonidos(pagina) == 0
    assert vibraciones(pagina) == []

    servidor.agregar_pago(id_cobro, 5, monto_distinto=True)
    expect(pagina.locator(_MONTO)).to_have_text("$5.00")
    pagina.wait_for_function("window.__sonidos.some(audio => audio.volume > 0 && !audio.muted)")
    assert sonidos(pagina) == 1


def test_un_pago_ya_notificado_no_vuelve_a_sonar(pagina: Page, servidor: ServidorSimulado) -> None:
    """La marca vale solo para el par del mismo cobro y pago, incluso en cobros anteriores."""
    _iniciar(pagina, servidor)
    anterior = _cobrar(pagina, servidor)
    pagina.locator('[data-prueba="nuevo-cobro"]:visible').click()
    actual = _cobrar(pagina, servidor)
    _mensaje(pagina, "notificado", anterior)

    servidor.agregar_pago(anterior, 5)
    expect(pagina.locator(_AVISO)).to_have_text("Pago de un cobro anterior: $5.00 Tacos")
    assert sonidos(pagina) == 0
    assert vibraciones(pagina) == []

    servidor.agregar_pago(actual, 2)
    expect(pagina.locator(_MONTO)).to_have_text("$2.00")
    pagina.wait_for_function("window.__sonidos.some(audio => audio.volume > 0 && !audio.muted)")
    assert sonidos(pagina) == 1
