import pytest
from conftest import abrir
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado

pytestmark = pytest.mark.only_browser("chromium")


def _claves_local_storage(pagina: Page) -> list[str]:
    return pagina.evaluate("Object.keys(localStorage)")


def _abrir_demo(pagina: Page, herramienta: str) -> None:
    """En el celular algunas secciones viven dentro de Más."""
    destino = pagina.locator(f'#navegacion-panel [data-prueba="demo-{herramienta}"]')
    if not destino.is_visible():
        pagina.locator('#navegacion-panel [data-prueba="panel-mas"]').click()
    destino.click()


def test_historial_filtra_busca_y_muestra_estado_vacio(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    _abrir_demo(pagina, "historial")
    movimientos = pagina.locator('[data-prueba="demo-movimiento"]:visible')
    expect(movimientos).to_have_count(3)

    pagina.locator('[data-prueba="demo-historial-filtro-pagado"]').click()
    expect(movimientos).to_have_count(2)
    pagina.locator('[data-prueba="demo-historial-filtro-pendiente"]').click()
    expect(movimientos).to_have_count(1)

    pagina.locator('[data-prueba="demo-historial-busqueda"]').fill("sin coincidencias")
    pagina.locator('[data-prueba="demo-historial-buscar"]').click()
    expect(movimientos).to_have_count(0)
    expect(pagina.locator('[data-prueba="demo-historial-vacio"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="demo-historial-resultados"]')).to_contain_text("0")

    pagina.locator('[data-prueba="demo-historial-limpiar"]').click()
    expect(movimientos).to_have_count(1)
    pagina.locator('[data-prueba="demo-historial-filtro-todos"]').click()
    expect(movimientos).to_have_count(3)
    assert not servidor.cobros


def test_seleccion_de_cuenta_solo_cambia_el_estado_local(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    claves_antes = _claves_local_storage(pagina)
    _abrir_demo(pagina, "cuentas")

    principal = pagina.locator('[data-prueba="demo-cuenta-principal"]')
    sucursal = pagina.locator('[data-prueba="demo-cuenta-sucursal"]')
    expect(principal).to_have_attribute("aria-pressed", "true")
    sucursal.click()
    expect(sucursal).to_have_attribute("aria-pressed", "true")
    expect(principal).to_have_attribute("aria-pressed", "false")
    expect(pagina.locator('[data-prueba="demo-cuentas-estado"]')).to_contain_text(
        "los cobros reales no cambian"
    )
    assert not servidor.cobros
    assert _claves_local_storage(pagina) == claves_antes

    pagina.locator('#navegacion-panel [data-prueba="demo-ir-cobro"]').click()
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$")


def test_cupon_muestra_enlace_ficticio_sin_publicarlo(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    claves_antes = _claves_local_storage(pagina)
    _abrir_demo(pagina, "cupones")
    expect(pagina.locator('[data-prueba="demo-aviso"]')).to_contain_text("Datos ficticios")

    pagina.locator('[data-prueba="demo-cupon-mostrar"]').click()
    estado = pagina.locator('[data-prueba="demo-cupon-estado"]')
    expect(estado).to_contain_text("https://pago-facil.demo/cupon/demo")
    expect(estado).to_contain_text("No está publicado")
    assert not servidor.cobros
    assert _claves_local_storage(pagina) == claves_antes


def test_cta_premium_solo_muestra_confirmacion_de_demo(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    claves_antes = _claves_local_storage(pagina)
    _abrir_demo(pagina, "premium")

    cta = pagina.locator('[data-prueba="demo-premium-cta"]')
    expect(cta).to_be_enabled()
    cta.click()
    expect(pagina.locator('[data-prueba="demo-premium-estado"]')).to_contain_text(
        "no se inició compra, cobro ni suscripción"
    )
    assert not servidor.cobros
    assert _claves_local_storage(pagina) == claves_antes


def test_chatbot_valida_y_muestra_respuesta_local_no_ia(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    claves_antes = _claves_local_storage(pagina)
    _abrir_demo(pagina, "chatbot")
    pagina.locator('[data-prueba="demo-chat-enviar"]').click()
    expect(pagina.locator('[data-prueba="demo-chat-validacion"]')).to_be_visible()

    pagina.locator('[data-prueba="demo-chat-texto"]').fill("Hola, esto es una prueba")
    pagina.locator('[data-prueba="demo-chat-enviar"]').click()
    conversacion = pagina.get_by_role("log", name="Conversación de demostración")
    expect(conversacion).to_contain_text("Tú: Hola, esto es una prueba")
    expect(conversacion).to_contain_text("no se envió a una IA ni se guardó")
    expect(pagina.locator('[data-prueba="demo-chat-estado"]')).to_contain_text(
        "solo en esta pantalla"
    )
    expect(pagina.locator('[data-prueba="demo-chat-texto"]')).to_have_value("")
    assert not servidor.cobros
    assert _claves_local_storage(pagina) == claves_antes


def test_dashboard_demo_navega_a_historial_y_cobrar(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    pagina.locator('[data-prueba="panel-inicio"]').click()
    pagina.locator('[data-prueba="demo-ir-historial"]').click()
    expect(pagina.locator("#breadcrumb")).to_have_text("Historial")
    expect(pagina.locator('[data-prueba="demo-historial"]')).to_have_attribute(
        "aria-current", "page"
    )
    pagina.locator('[data-prueba="panel-inicio"]').click()
    pagina.locator('#vistas [data-prueba="demo-ir-cobro"]').click()
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator("#breadcrumb")).to_have_text("Cobrar")
    assert not servidor.cobros


@pytest.mark.parametrize(
    ("herramienta", "titulo"),
    [
        ("historial", "Historial y corte"),
        ("cuentas", "Varias cuentas"),
        ("cupones", "Cupones por pagar"),
        ("premium", "Plan Premium"),
        ("chatbot", "Chatbot Premium"),
    ],
)
def test_demo_tiene_rotulo_regreso_y_diseno_responsive(
    pagina: Page,
    servidor: ServidorSimulado,
    herramienta: str,
    titulo: str,
) -> None:
    abrir(pagina, servidor)
    _abrir_demo(pagina, herramienta)
    expect(pagina.locator('[data-prueba="demo-titulo"]')).to_contain_text(titulo)
    expect(pagina.locator('[data-prueba="demo-aviso"]')).to_contain_text("Vista demo")
    assert pagina.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

    pagina.set_viewport_size({"width": 320, "height": 740})
    assert pagina.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    pagina.locator('[data-prueba="demo-volver"]').click()
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="demo-ir-cobro"]')).to_have_attribute(
        "aria-current", "page"
    )
    assert not servidor.cobros
