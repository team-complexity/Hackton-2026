"""Cada vista tiene como mucho un botón principal (docs/frontend/REGLAS.md, FE-02)."""

from __future__ import annotations

import pytest
from conftest import abrir
from playwright.sync_api import Page
from servidor_simulado import ServidorSimulado


@pytest.mark.only_browser("chromium")
def test_ninguna_vista_tiene_dos_botones_principales(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    repetidas = pagina.evaluate(
        """() => [...document.querySelectorAll('#vistas > section')]
            .map((vista) => [vista.dataset.prueba, [...vista.querySelectorAll('button')].filter(
                (boton) => !boton.hidden && !boton.disabled
                    && getComputedStyle(boton).backgroundColor === 'rgb(10, 11, 18)'
            ).length])
            .filter(([, principales]) => principales > 1)"""
    )
    assert repetidas == []
