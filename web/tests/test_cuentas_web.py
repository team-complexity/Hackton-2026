import json

from conftest import abrir, tocar
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado


def _clabe_de_prueba() -> str:
    prefijo = "12345678901234567"
    suma = sum(int(digito) * peso for digito, peso in zip(prefijo, (3, 7, 1) * 6, strict=False))
    return prefijo + str((10 - suma % 10) % 10)


def test_registra_lista_y_selecciona_la_cuenta_del_cobro(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    servidor.fijar_cuentas(
        [
            {
                "id": "cuenta-principal",
                "alias": "Principal",
                "banco": "Banco A",
                "ultimos4": "1234",
                "estado": "ACTIVE",
            },
            {
                "id": "cuenta-sucursal",
                "alias": "Sucursal",
                "banco": "Banco B",
                "ultimos4": "5678",
                "estado": "ACTIVE",
            },
        ]
    )
    abrir(pagina, servidor)
    pagina.locator('#navegacion-panel [data-prueba="panel-cuentas"]').click()

    tarjetas = pagina.locator('[data-prueba="cuenta-bancaria"]')
    expect(tarjetas).to_have_count(2)
    expect(tarjetas.nth(0)).to_contain_text("Principal")
    expect(tarjetas.nth(0)).to_contain_text("•••• 1234")
    for tarjeta in tarjetas.all():
        expect(tarjeta).not_to_contain_text(_clabe_de_prueba())

    clabe = _clabe_de_prueba()
    pagina.locator('[data-prueba="cuenta-alias"]').fill("Cuenta nueva")
    pagina.locator('[data-prueba="cuenta-banco"]').fill("Banco C")
    pagina.locator('[data-prueba="cuenta-titular"]').fill("Titular de prueba")
    pagina.locator('[data-prueba="cuenta-clabe"]').fill(clabe)
    pagina.locator('[data-prueba="cuenta-registrar"]').click()

    expect(pagina.locator('[data-prueba="cuenta-clabe"]')).to_have_value("")
    expect(pagina.locator('[data-prueba="cuenta-bancaria"]')).to_have_count(3)
    expect(pagina.locator('[data-prueba="cuenta-bancaria"]').nth(2)).to_contain_text("Pendiente")
    assert clabe not in json.dumps(servidor.cuentas_bancarias)
    assert clabe not in json.dumps(pagina.evaluate("() => Object.values(localStorage)"))
    pagina.set_viewport_size({"width": 320, "height": 740})
    assert pagina.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

    pagina.locator('#navegacion-panel [data-prueba="demo-ir-cobro"]').click()
    selector = pagina.locator('[data-prueba="selector-cuenta-bancaria"]')
    expect(selector).to_be_visible()
    selector.select_option("cuenta-sucursal")
    tocar(pagina, "tecla-0", "tecla-punto", "tecla-0", "tecla-1", "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()

    solicitudes = [
        cuerpo
        for metodo, ruta, cuerpo in servidor.peticiones
        if metodo == "POST" and ruta == "/api/cobros"
    ]
    assert solicitudes[-1]["monto"] == 0.01
    assert solicitudes[-1]["cuenta_bancaria_id"] == "cuenta-sucursal"

    pagina.set_viewport_size({"width": 320, "height": 740})
    assert pagina.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_una_cuenta_no_activa_no_se_puede_seleccionar_ni_cobrar(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    servidor.fijar_cuentas(
        [
            {
                "id": "cuenta-pendiente",
                "alias": "En validación",
                "banco": "Banco A",
                "ultimos4": "1234",
                "estado": "PENDING",
            }
        ]
    )
    abrir(pagina, servidor)

    selector = pagina.locator('[data-prueba="selector-cuenta-bancaria"]')
    expect(selector).to_be_disabled()
    expect(selector.locator('option[value="cuenta-pendiente"]')).to_be_disabled()
    expect(pagina.locator('[data-prueba="cobrar"]')).to_be_disabled()
    assert not any(ruta == "/api/cobros" for _, ruta, _ in servidor.peticiones)