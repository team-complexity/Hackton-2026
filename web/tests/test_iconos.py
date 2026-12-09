"""Iconos propios de la web (docs/frontend/ICONOGRAFIA.md)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import abrir
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado

_WEB = Path(__file__).resolve().parents[1]
_CATALOGO = (_WEB / "js" / "iconos.js").read_text(encoding="utf-8")
_TONOS = {"m", "d", "l", "k", "w", "g", "sm", "sk", "sw"}
_PROHIBIDOS = re.compile(
    r"lucide|heroicons|phosphor|tabler|fontawesome|feather-icons|material-icons|iconify",
    re.IGNORECASE,
)


def _nombres_del_catalogo() -> set[str]:
    cuerpo = _CATALOGO.split("export const CATALOGO = {", 1)[1].split("\n};", 1)[0]
    return set(re.findall(r'^  "?([a-z0-9-]+)"?: \{', cuerpo, re.MULTILINE))


def _fuentes() -> list[Path]:
    return [
        ruta
        for ruta in [*_WEB.glob("*.html"), *(_WEB / "js").glob("*.js")]
        if ruta.name != "iconos.js"
    ]


def test_cada_icono_usado_existe_en_el_catalogo() -> None:
    """Un nombre sin dibujo dejaría una caja vacía sin error."""
    nombres = _nombres_del_catalogo()
    assert nombres
    faltan = []
    for ruta in _fuentes():
        texto = ruta.read_text(encoding="utf-8")
        usados = re.findall(r'data-icono="([a-z0-9-]+)"', texto)
        usados += re.findall(r'\bicono\("([a-z0-9-]+)"', texto)
        faltan += [f"{ruta.name}: {nombre}" for nombre in usados if nombre not in nombres]
    assert faltan == []


def test_cada_trazo_tiene_un_tono_conocido_y_cabe_en_la_reticula() -> None:
    """Retícula de 24 y tonos que pinta estilos.css."""
    for d, tono in re.findall(r'\["(M[^"]+)", "([a-z]+)"\]', _CATALOGO):
        assert tono in _TONOS, tono
        for numero in re.findall(r"-?\d*\.?\d+", d):
            assert -24 <= float(numero) <= 24, (d, numero)


def test_no_se_usan_iconos_de_terceros() -> None:
    for ruta in [*_fuentes(), _WEB / "estilos.css", _WEB / "index.html"]:
        assert not _PROHIBIDOS.search(ruta.read_text(encoding="utf-8")), ruta.name


@pytest.mark.only_browser("chromium")
def test_la_navegacion_pinta_sus_iconos_ocultos_al_lector(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    icono = pagina.locator('#navegacion-panel [data-prueba="panel-inicio"] svg[data-icono]')
    expect(icono).to_have_attribute("aria-hidden", "true")
    assert icono.locator("path").count() > 0


@pytest.mark.only_browser("chromium")
def test_mas_abre_y_cierra_las_demas_secciones(pagina: Page, servidor: ServidorSimulado) -> None:
    """En el celular, Más muestra Cuentas, Cupones, Premium y Asistente."""
    abrir(pagina, servidor)
    mas = pagina.locator('#navegacion-panel [data-prueba="panel-mas"]')
    cuentas = pagina.locator('#navegacion-panel [data-prueba="demo-cuentas"]')
    expect(mas).to_have_attribute("aria-expanded", "false")
    expect(cuentas).to_be_hidden()
    mas.click()
    expect(mas).to_have_attribute("aria-expanded", "true")
    cuentas.click()
    expect(pagina.locator('[data-prueba="demo-titulo"]')).to_contain_text("Varias cuentas")
    expect(mas).to_have_attribute("aria-expanded", "false")
    expect(cuentas).to_be_hidden()
    mas.click()
    pagina.keyboard.press("Escape")
    expect(mas).to_have_attribute("aria-expanded", "false")
    expect(mas).to_be_focused()
