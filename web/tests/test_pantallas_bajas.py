"""Cobrar en celulares bajos: todas las duraciones a la vista y el teclado sin desplazar (FE-06)."""

from __future__ import annotations

import pytest
from conftest import abrir
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado


@pytest.mark.only_browser("chromium")
@pytest.mark.parametrize("tamano", [(320, 640), (360, 640), (375, 667), (390, 700)])
def test_en_un_celular_bajo_se_ven_todas_las_duraciones(
    pagina: Page, servidor: ServidorSimulado, tamano: tuple[int, int]
) -> None:
    ancho, alto = tamano
    pagina.set_viewport_size({"width": ancho, "height": alto})
    abrir(pagina, servidor)
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()

    medidas = pagina.evaluate(
        """() => {
          const selector = document.querySelector('[data-prueba="selector-duracion"]');
          const caja = selector.getBoundingClientRect();
          const cortadas = [...selector.querySelectorAll("button")]
            .filter((boton) => {
              const r = boton.getBoundingClientRect();
              return r.left < caja.left || r.right > caja.right || r.right > innerWidth;
            })
            .map((boton) => boton.textContent);
          const libre = document.querySelector('[data-prueba="monto-libre"]');
          const barra = document.querySelector(".barra-lateral");
          return {
            cortadas,
            desliza: selector.scrollWidth > selector.clientWidth,
            libre_abajo: libre.getBoundingClientRect().bottom,
            barra_arriba: barra.getBoundingClientRect().top,
          };
        }"""
    )

    assert medidas["cortadas"] == []
    assert medidas["desliza"] is False
    assert medidas["libre_abajo"] <= medidas["barra_arriba"]
