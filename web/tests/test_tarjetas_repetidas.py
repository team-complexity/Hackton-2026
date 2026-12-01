"""Al abrir la web solo salen los pagos que no se vieron (spec 002, RF-075; spec 005, TK-15)."""

from __future__ import annotations

from conftest import abrir, reloj, sonidos, tocar
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado

_HORA = 1_794_700_000
_AVISO = '[data-prueba="aviso-anterior"]'


def _preparar(pagina: Page, servidor: ServidorSimulado) -> None:
    servidor.fijar_hora(_HORA)
    reloj(pagina, _HORA)
    abrir(pagina, servidor)


def _cobrar(pagina: Page, servidor: ServidorSimulado, concepto: str) -> str:
    pagina.locator('[data-prueba="concepto"]').fill(concepto)
    tocar(pagina, "tecla-3", "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    id_cobro = next(reversed(servidor.cobros))
    _esperar_canal(pagina, id_cobro)
    return id_cobro


def _nuevo(pagina: Page) -> None:
    pagina.locator('[data-prueba="nuevo-cobro"]:visible').click()
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()


def _esperar_canal(pagina: Page, id_cobro: str) -> None:
    pagina.wait_for_function(
        """id => window.__canales.some(
          canal => canal.url.endsWith('/' + id + '/eventos') && canal.readyState === 1)""",
        arg=id_cobro,
        timeout=10_000,
    )


def _recargar(pagina: Page, ids: list[str]) -> None:
    pagina.reload()
    for id_cobro in ids:
        _esperar_canal(pagina, id_cobro)


def test_un_pago_visto_en_pantalla_no_vuelve_a_salir_al_abrir(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El pago que ya se vio como Pago recibido no se repite como tarjeta (RF-075)."""
    _preparar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor, "Agua")
    servidor.agregar_pago(id_cobro, 3)
    expect(pagina.locator('[data-prueba="vista-pagado"]')).to_be_visible()
    _nuevo(pagina)
    _recargar(pagina, [id_cobro])
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator(_AVISO)).to_have_count(0)


def test_un_pago_visto_en_su_tarjeta_no_vuelve_a_salir_al_abrir(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """La tarjeta de un cobro anterior que ya salió no se repite al abrir (RF-075)."""
    _preparar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor, "Agua")
    _nuevo(pagina)
    servidor.agregar_pago(id_cobro, 3)
    expect(pagina.locator(_AVISO)).to_have_text(["Pago de un cobro anterior: $3.00 Agua"])
    _recargar(pagina, [id_cobro])
    expect(pagina.locator(_AVISO)).to_have_count(0)


def test_lo_pagado_con_la_web_cerrada_sale_una_sola_vez(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Solo sale el pago nuevo, y en la siguiente apertura ya no sale (RF-075)."""
    _preparar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor, "Agua")
    _nuevo(pagina)
    servidor.agregar_pago(id_cobro, 3)
    expect(pagina.locator(_AVISO)).to_have_count(1)
    servidor.agregar_pago(id_cobro, 7, avisar=False)
    _recargar(pagina, [id_cobro])
    expect(pagina.locator(_AVISO)).to_have_text(["Pago de un cobro anterior: $7.00 Agua"])
    assert sonidos(pagina) == 0
    _recargar(pagina, [id_cobro])
    expect(pagina.locator(_AVISO)).to_have_count(0)


def test_cada_cobro_lleva_su_propia_marca(pagina: Page, servidor: ServidorSimulado) -> None:
    """Lo visto de un cobro no esconde los pagos sin ver de otro (RF-075)."""
    _preparar(pagina, servidor)
    visto = _cobrar(pagina, servidor, "Agua")
    _nuevo(pagina)
    sin_ver = _cobrar(pagina, servidor, "Pan")
    _nuevo(pagina)
    servidor.agregar_pago(visto, 3)
    expect(pagina.locator(_AVISO)).to_have_count(1)
    servidor.agregar_pago(sin_ver, 5, avisar=False)
    _recargar(pagina, [visto, sin_ver])
    expect(pagina.locator(_AVISO)).to_have_text(["Pago de un cobro anterior: $5.00 Pan"])


def test_una_marca_guardada_sin_forma_valida_se_ignora(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Con la marca dañada se vuelve a mostrar todo, sin errores (spec 002, RF-077)."""
    _preparar(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor, "Agua")
    _nuevo(pagina)
    servidor.agregar_pago(id_cobro, 3)
    expect(pagina.locator(_AVISO)).to_have_count(1)
    errores: list[str] = []
    pagina.on("pageerror", lambda error: errores.append(str(error)))
    danos = (
        f'{{"{id_cobro}": 1, "no valido!": 1}}',
        f'{{"{id_cobro}": 1.5}}',
        f'{{"{id_cobro}": "1"}}',
        f'{{"{id_cobro}": 1, "__proto__": 1}}',
        "[1, 2]",
        "no es json",
    )
    for dano in danos:
        pagina.evaluate("dano => localStorage.setItem('pago_facil_avisados', dano)", dano)
        _recargar(pagina, [id_cobro])
        expect(pagina.locator(_AVISO)).to_have_text(["Pago de un cobro anterior: $3.00 Agua"])
    assert errores == []
