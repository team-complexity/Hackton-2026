from conftest import abrir
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado


def test_sesion_vencida_durante_uso_vuelve_al_acceso(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    servidor.quitar_sesion()

    pagina.evaluate(
        """() => import("/js/servidor.js").then(({ ver_cobro }) => {
          void ver_cobro("CobroPrueba123");
        })"""
    )

    expect(pagina.locator('[data-prueba="vista-acceso"]')).to_be_visible()
    expect(pagina.locator("#navegacion-panel")).to_be_hidden()


def test_registro_cobro_cerrar_sesion_e_inicio_de_sesion(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    servidor.quitar_sesion()
    abrir(pagina, servidor)

    expect(pagina.locator('[data-prueba="vista-acceso"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_have_count(0)
    expect(pagina.locator("#navegacion-panel")).to_be_hidden()
    pagina.locator('[data-prueba="alternar-acceso"]').click()
    pagina.locator('[data-prueba="acceso-nombre"]').fill("Tienda de prueba")
    pagina.locator('[data-prueba="acceso-correo"]').fill("tienda@example.com")
    pagina.locator('[data-prueba="acceso-contrasena"]').fill("Contrasena-segura-123")
    pagina.locator('[data-prueba="acceso-enviar"]').click()

    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator('#navegacion-panel [aria-current="page"]')).to_have_attribute(
        "data-prueba", "demo-ir-cobro"
    )
    expect(pagina.locator('[data-prueba="nombre-cuenta"]')).to_have_text("Tienda de prueba")
    expect(pagina.locator('[data-prueba="cerrar-sesion"]')).to_be_visible()
    expect(pagina.locator("#navegacion-panel")).to_be_visible()

    pagina.locator('[data-prueba="cerrar-sesion"]').click()
    expect(pagina.locator('[data-prueba="vista-acceso"]')).to_be_visible()
    expect(pagina.locator("#navegacion-panel")).to_be_hidden()
    pagina.locator('[data-prueba="acceso-correo"]').fill("tienda@example.com")
    pagina.locator('[data-prueba="acceso-contrasena"]').fill("Contrasena-segura-123")
    pagina.locator('[data-prueba="acceso-enviar"]').click()

    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    expect(pagina.locator('#navegacion-panel [aria-current="page"]')).to_have_attribute(
        "data-prueba", "demo-ir-cobro"
    )
