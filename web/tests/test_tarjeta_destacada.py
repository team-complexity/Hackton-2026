"""La tarjeta destacada nunca se usa en campos de formulario (docs/frontend/COMPONENTES.md)."""

from __future__ import annotations

import pytest
from conftest import abrir
from playwright.sync_api import Page
from servidor_simulado import ServidorSimulado

_CAMPOS = "input, select, textarea, .importe, [data-prueba='monto']"


@pytest.mark.only_browser("chromium")
def test_el_importe_de_cobrar_no_es_tarjeta_destacada(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    pagina.locator('#navegacion-panel [data-prueba="demo-ir-cobro"]').click()
    en_campos = pagina.evaluate(
        """(campos) => [...document.querySelectorAll('.destacada')].filter(
            (nodo) => nodo.matches(campos) || nodo.querySelector(campos)
        ).length""",
        _CAMPOS,
    )
    assert en_campos == 0
