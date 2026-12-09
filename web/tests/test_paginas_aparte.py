"""El texto de las páginas aparte va en la parte oscura del degradado (FE-09)."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page
from servidor_simulado import ServidorSimulado

# Desde esta fracción del alto, --cielo ya es lo bastante oscuro para texto blanco.
_ZONA_OSCURA = 0.62


@pytest.mark.only_browser("chromium")
@pytest.mark.parametrize(
    "nombre", ["pago-listo.html", "pago-sin-completar.html", "sin_conexion.html"]
)
@pytest.mark.parametrize("alto", [720, 900])
def test_en_escritorio_el_titulo_no_cae_sobre_la_parte_clara(
    pagina: Page, servidor: ServidorSimulado, nombre: str, alto: int
) -> None:
    pagina.set_viewport_size({"width": 1440, "height": alto})
    pagina.goto(f"{servidor.origen}/{nombre}")
    caja = pagina.locator("h1").bounding_box()
    assert caja is not None
    assert caja["y"] / alto >= _ZONA_OSCURA
