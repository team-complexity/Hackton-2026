from conftest import abrir
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado


def test_navegacion_panel_conserva_cobro_y_vistas_demo(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)

    navegacion = pagina.locator("#navegacion-panel")
    expect(navegacion).to_be_visible()
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator("#breadcrumb")).to_have_text("Cobrar")
    expect(navegacion.locator('[aria-current="page"]')).to_have_attribute(
        "data-prueba", "demo-ir-cobro"
    )

    navegacion.locator('[data-prueba="panel-inicio"]').click()
    expect(pagina.locator('[data-prueba="demo-titulo"]')).to_contain_text("Inicio / dashboard")
    expect(pagina.locator("#breadcrumb")).to_have_text("Inicio")
    expect(navegacion.locator('[aria-current="page"]')).to_have_attribute(
        "data-prueba", "panel-inicio"
    )

    navegacion.locator('[data-prueba="demo-historial"]').click()
    # El historial ya es real (spec 006, #39): sin aviso de demo ni datos ficticios.
    expect(pagina.locator('[data-prueba="historial-titulo"]')).to_contain_text("Historial y corte")
    expect(pagina.locator('[data-prueba="vista-historial"]')).to_be_visible()
    expect(pagina.locator("#breadcrumb")).to_have_text("Historial")
    expect(navegacion.locator('[aria-current="page"]')).to_have_attribute(
        "data-prueba", "demo-historial"
    )

    pagina.locator('[data-prueba="historial-volver"]').click()
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator("#breadcrumb")).to_have_text("Cobrar")
    expect(navegacion.locator('[aria-current="page"]')).to_have_attribute(
        "data-prueba", "demo-ir-cobro"
    )

    navegacion.locator('[data-prueba="panel-inicio"]').click()
    pagina.locator('#vistas [data-prueba="demo-ir-cobro"]').click()
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator("#breadcrumb")).to_have_text("Cobrar")
    expect(navegacion.locator('[aria-current="page"]')).to_have_attribute(
        "data-prueba", "demo-ir-cobro"
    )

    pagina.set_viewport_size({"width": 320, "height": 740})
    assert pagina.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    expect(navegacion).to_be_visible()
    expect(navegacion.locator('[aria-current="page"]')).to_have_attribute(
        "data-prueba", "demo-ir-cobro"
    )
