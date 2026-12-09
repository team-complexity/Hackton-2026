"""Cerrar sesión vive lejos de lo que se toca al cobrar (docs/frontend/REGLAS.md, FE-30)."""

from __future__ import annotations

from conftest import abrir, tocar
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado


def test_en_el_celular_cerrar_sesion_esta_dentro_de_mas(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    salir = pagina.locator('[data-prueba="cerrar-sesion"]')

    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(salir).to_be_hidden()
    expect(pagina.locator('.barra-superior [data-prueba="cerrar-sesion"]')).to_have_count(0)

    tocar(pagina, "panel-mas")
    expect(salir).to_be_visible()
    expect(salir).to_have_text("Cerrar sesión")


def test_en_escritorio_cerrar_sesion_queda_al_pie_y_separado(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    pagina.set_viewport_size({"width": 1440, "height": 900})
    abrir(pagina, servidor)
    salir = pagina.locator('[data-prueba="cerrar-sesion"]')
    expect(salir).to_be_visible()

    caja = salir.bounding_box()
    ultimo = pagina.locator('[data-prueba="demo-chatbot"]').bounding_box()
    assert caja is not None and ultimo is not None
    assert caja["y"] + caja["height"] >= 900 - 48
    assert caja["y"] - (ultimo["y"] + ultimo["height"]) >= 48
