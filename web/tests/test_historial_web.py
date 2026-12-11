"""Pantalla real de historial y corte del día a 320 px (spec 006, #39, T007)."""

from __future__ import annotations

import json
import urllib.request

import pytest
from conftest import abrir, reloj, tocar
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado

pytestmark = pytest.mark.only_browser("chromium")

_HORA = 1_700_000_000  # 2023-11-14 en America/Mexico_City
_FECHA = "2023-11-14"


def _guardar_cobro(servidor: ServidorSimulado, monto: float, concepto: str) -> str:
    """Crea un cobro en el simulado sin pasar por la pantalla."""
    cuerpo = json.dumps({"monto": monto, "concepto": concepto}).encode()
    peticion = urllib.request.Request(
        f"{servidor.origen}/api/cobros",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(peticion) as respuesta:
        datos = json.load(respuesta)
    assert isinstance(datos, dict)
    return str(datos["id"])


def _preparar(pagina: Page, servidor: ServidorSimulado) -> None:
    reloj(pagina, _HORA)
    servidor.fijar_hora(_HORA)
    abrir(pagina, servidor)
    pagina.set_viewport_size({"width": 320, "height": 740})


def _abrir_historial(pagina: Page) -> None:
    destino = pagina.locator('#navegacion-panel [data-prueba="demo-historial"]')
    if not destino.is_visible():
        pagina.locator('#navegacion-panel [data-prueba="panel-mas"]').click()
    destino.click()
    expect(pagina.locator('[data-prueba="vista-historial"]')).to_be_visible()


def _movimientos(pagina: Page):
    return pagina.locator('[data-prueba="historial-movimiento"]:visible')


def _semilla(servidor: ServidorSimulado) -> None:
    """Dos pagos ($100 y $50) y un pendiente, en orden de creación conocido."""
    servidor.fijar_hora(_HORA)
    primero = _guardar_cobro(servidor, 100, "Tacos")
    servidor.agregar_pago(primero, 100, avisar=False)
    servidor.fijar_hora(_HORA + 60)
    segundo = _guardar_cobro(servidor, 50, "Agua")
    servidor.agregar_pago(segundo, 50, avisar=False)
    servidor.fijar_hora(_HORA + 120)
    _guardar_cobro(servidor, 25.5, "Refresco pendiente")
    servidor.fijar_hora(_HORA + 180)


def test_historial_muestra_corte_filtros_y_estados(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Corte arriba con ahorro 3.5 %, filtros por estado y vacío por fecha (RF-014 a RF-016)."""
    _semilla(servidor)
    _preparar(pagina, servidor)
    _abrir_historial(pagina)

    expect(pagina.locator('[data-prueba="historial-corte-total"]')).to_have_text("$150.00")
    expect(pagina.locator('[data-prueba="historial-numero-pagos"]')).to_contain_text(
        "2 pagos recibidos"
    )
    expect(pagina.locator('[data-prueba="historial-pendientes"]')).to_contain_text("1 pendientes")
    expect(pagina.locator('[data-prueba="historial-ahorro"]')).to_contain_text("$5.25")
    expect(pagina.locator('[data-prueba="historial-fecha"]')).to_have_value(_FECHA)

    expect(_movimientos(pagina)).to_have_count(3)
    # El más reciente primero: el pendiente fue el último en crearse.
    expect(_movimientos(pagina).first).to_contain_text("Refresco pendiente")
    expect(_movimientos(pagina).first).to_contain_text("Pendiente")

    pagina.locator('[data-prueba="historial-filtro-pagado"]').click()
    expect(_movimientos(pagina)).to_have_count(2)
    pagina.locator('[data-prueba="historial-filtro-pendiente"]').click()
    expect(_movimientos(pagina)).to_have_count(1)

    pagina.evaluate(
        """() => {
          const entrada = document.querySelector('[data-prueba="historial-fecha"]');
          entrada.value = "2023-11-13";
          entrada.dispatchEvent(new Event("change", { bubbles: true }));
        }"""
    )
    expect(_movimientos(pagina)).to_have_count(0)
    expect(pagina.locator('[data-prueba="historial-vacio"]')).to_be_visible()

    enlace = pagina.locator('[data-prueba="historial-descargar"]')
    expect(enlace).to_have_attribute(
        "href", "/api/historial/exportar.csv?fecha=2023-11-13&estado=pendiente"
    )


def test_historial_error_muestra_reintentar_y_se_recupera(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Sin datos previos, un 503 muestra error con reintento (RF-016)."""
    servidor.responder_historial(503)
    _preparar(pagina, servidor)
    _abrir_historial(pagina)

    expect(pagina.locator('[data-prueba="historial-error"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="historial-error-texto"]')).to_contain_text(
        "No se pudo consultar el historial"
    )
    servidor.responder_historial(None)
    pagina.locator('[data-prueba="historial-reintentar"]').click()
    expect(pagina.locator('[data-prueba="historial-error"]')).to_be_hidden()
    expect(pagina.locator('[data-prueba="historial-vacio"]')).to_be_visible()


def test_historial_se_actualiza_cuando_llega_un_pago(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Un pago a un cobro anterior refresca el corte abierto (RF-015)."""
    _preparar(pagina, servidor)
    tocar(pagina, "tecla-3", "tecla-0", "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    id_cobro = str(list(servidor.cobros)[-1])
    pagina.wait_for_function(
        "() => window.__canales.some((canal) => canal.readyState === 1)", timeout=10_000
    )
    pagina.locator('[data-prueba="nuevo-cobro"]').locator("visible=true").click()

    _abrir_historial(pagina)
    expect(pagina.locator('[data-prueba="historial-corte-total"]')).to_have_text("$0.00")
    expect(_movimientos(pagina).first).to_contain_text("Pendiente")

    servidor.agregar_pago(id_cobro, 30)
    expect(pagina.locator('[data-prueba="historial-corte-total"]')).to_have_text("$30.00")
    expect(_movimientos(pagina).first).to_contain_text("Pagado")
    expect(pagina.locator("#breadcrumb")).to_have_text("Historial")
