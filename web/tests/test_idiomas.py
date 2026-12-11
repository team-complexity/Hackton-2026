"""Español o inglés según el dispositivo, con botón para cambiar (docs/frontend/IDIOMAS.md)."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest
from conftest import abrir, anuncios, con_voces, tocar
from playwright.sync_api import Page, expect
from servidor_simulado import ServidorSimulado

_WEB = Path(__file__).resolve().parents[1]
_BACKEND = _WEB.parent / "backend" / "app"

# Lo que delata español en pantalla. La marca y CoDi se escriben igual en los dos idiomas.
_ESPANOL = re.compile(
    r"[áéíóúñ¿¡]|\b(el|la|los|las|una|del|que|con|sin|para|tu|cobro|cobros|cobrar|pago|pagos|"
    r"volver|inicio|cuenta|cuentas|avisos|enviar|cancelar|nuevo|monto|vence|ejemplo|celular)\b",
    re.IGNORECASE,
)


def _dispositivo(pagina: Page, *idiomas: str) -> None:
    lista = json.dumps(list(idiomas))
    pagina.add_init_script(
        f"""Object.defineProperty(navigator, "languages", {{ get: () => {lista} }});
        Object.defineProperty(navigator, "language", {{ get: () => {lista}[0] }});"""
    )


def _textos(pagina: Page) -> list[str]:
    """Todo lo que se lee o se oye con un lector de pantalla, también en vistas ocultas."""
    return pagina.evaluate(
        """() => {
          const salida = [document.title];
          const recorrido = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
          while (recorrido.nextNode()) {
            const nodo = recorrido.currentNode;
            if (!nodo.parentElement.closest("script, [lang='es'], [data-prueba='nombre-cuenta']")) {
              salida.push(nodo.textContent);
            }
          }
          for (const elemento of document.body.querySelectorAll("*:not([lang='es'])")) {
            for (const nombre of ["aria-label", "placeholder", "alt", "title"]) {
              if (elemento.hasAttribute(nombre)) salida.push(elemento.getAttribute(nombre));
            }
          }
          return salida;
        }"""
    )


def _sin_espanol(pagina: Page) -> None:
    quedan = []
    for texto in _textos(pagina):
        limpio = re.sub(r"https?://\S+", "", texto.replace("PAGO FÁCIL", ""))
        if _ESPANOL.search(limpio):
            quedan.append(texto.strip())
    assert quedan == []


@pytest.mark.parametrize(
    ("idiomas", "esperado"),
    [
        (["es-MX"], "es"),
        (["es-ES", "en-US"], "es"),
        (["es"], "es"),
        (["en-US"], "en"),
        (["fr-FR", "es-MX"], "en"),
        (["pt-BR"], "en"),
    ],
)
def test_el_idioma_sale_del_dispositivo(
    pagina: Page, servidor: ServidorSimulado, idiomas: list[str], esperado: str
) -> None:
    _dispositivo(pagina, *idiomas)
    abrir(pagina, servidor)

    expect(pagina.locator("html")).to_have_attribute("lang", esperado)
    expect(pagina.locator('[data-prueba="cobrar"]')).to_have_text(
        "Cobrar" if esperado == "es" else "Charge"
    )
    expect(pagina.locator(f'[data-prueba="idioma-{esperado}"]')).to_have_attribute(
        "aria-pressed", "true"
    )


def test_el_boton_cambia_el_idioma_sin_perder_lo_escrito_y_lo_recuerda(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    expect(pagina.locator('[data-prueba="idioma-es"]')).to_have_text("ES")
    expect(pagina.locator('[data-prueba="idioma-en"]')).to_have_text("EN")
    tocar(pagina, "tecla-5", "tecla-0")
    pagina.locator('[data-prueba="concepto"]').fill("Tacos de la casa")

    tocar(pagina, "idioma-en")

    expect(pagina.locator('[data-prueba="cobrar"]')).to_have_text("Charge")
    expect(pagina.locator('[data-prueba="monto"]')).to_have_text("$50")
    expect(pagina.locator('[data-prueba="concepto"]')).to_have_value("Tacos de la casa")
    expect(pagina.locator('[data-prueba="demo-ir-cobro"]')).to_contain_text("Charge")

    pagina.reload()
    expect(pagina.locator('[data-prueba="cobrar"]')).to_have_text("Charge")

    tocar(pagina, "idioma-es")
    expect(pagina.locator('[data-prueba="cobrar"]')).to_have_text("Cobrar")


def test_un_qr_en_pantalla_cambia_de_idioma_sin_recargar(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    pagina.evaluate("() => { window.__misma_pagina = true; }")
    tocar(pagina, "tecla-5", "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()

    tocar(pagina, "idioma-en")

    expect(pagina.locator('[data-prueba="indicacion-codi"]')).to_have_text(
        "Scan it from your bank's app, under CoDi"
    )
    expect(pagina.locator('[data-prueba="descargar-qr"]')).to_have_text("Download QR")
    expect(pagina.locator('[data-prueba="descargar-qr"] svg')).to_have_count(1)
    assert pagina.evaluate("() => window.__misma_pagina") is True


def test_en_ingles_no_queda_espanol_en_el_cobro_ni_en_las_demos(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    _dispositivo(pagina, "en-US")
    abrir(pagina, servidor)
    expect(pagina.locator('[data-prueba="vista-teclado"]')).to_be_visible()
    pagina.locator(".avisos summary").click()
    _sin_espanol(pagina)

    for seccion in ["inicio", "historial", "cuentas", "cupones", "premium", "chatbot"]:
        boton = "panel-inicio" if seccion == "inicio" else f"demo-{seccion}"
        pagina.evaluate(f"""() => document.querySelector('[data-prueba="{boton}"]').click()""")
        # El historial ya es real (spec 006, #39): su marca es vista-historial, no data-demo.
        marca = "vista-historial" if seccion == "historial" else f'data-demo="{seccion}"'
        selector = f'[data-prueba="{marca}"]' if seccion == "historial" else f"[{marca}]"
        expect(pagina.locator(selector)).to_be_visible()
        _sin_espanol(pagina)

    pagina.evaluate("""() => document.querySelector('[data-prueba="demo-ir-cobro"]').click()""")
    tocar(pagina, "tecla-5", "enviar-al-celular")
    expect(pagina.locator('[data-prueba="vista-celular"]')).to_be_visible()
    _sin_espanol(pagina)

    tocar(pagina, "volver-celular", "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    _sin_espanol(pagina)


def test_en_ingles_no_queda_espanol_en_el_acceso(pagina: Page, servidor: ServidorSimulado) -> None:
    _dispositivo(pagina, "en-US")
    pagina.route(
        "**/api/auth/sesion",
        lambda ruta: ruta.fulfill(status=401, json={"detail": "Inicia sesión para continuar"}),
    )
    pagina.route(
        "**/api/auth/iniciar-sesion",
        lambda ruta: ruta.fulfill(status=401, json={"detail": "Correo o contraseña incorrectos"}),
    )
    abrir(pagina, servidor)
    expect(pagina.locator('[data-prueba="acceso-titulo"]')).to_have_text("Log in")
    _sin_espanol(pagina)

    pagina.locator('[data-prueba="acceso-correo"]').fill("tienda@example.com")
    pagina.locator('[data-prueba="acceso-contrasena"]').fill("Contrasena-segura-123")
    tocar(pagina, "acceso-enviar")
    mensaje = pagina.locator('[data-prueba="mensaje-acceso"]')
    expect(mensaje).to_have_text("Wrong email or password")

    tocar(pagina, "idioma-es")
    expect(mensaje).to_have_text("Correo o contraseña incorrectos")


def test_la_pagina_sin_conexion_sigue_el_idioma(pagina: Page, servidor: ServidorSimulado) -> None:
    _dispositivo(pagina, "de-DE")
    pagina.goto(f"{servidor.origen}/sin_conexion.html")

    expect(pagina.locator("[role=status]")).to_have_text(
        "You're offline: you can't charge right now. Check your internet."
    )
    _sin_espanol(pagina)
    tocar(pagina, "idioma-es")
    expect(pagina.locator("html")).to_have_attribute("lang", "es")


@pytest.mark.parametrize(
    ("nombre", "espanol", "ingles"),
    [
        (
            "pago-listo.html",
            "Listo. El negocio recibirá la confirmación.",
            "Done. The business will get the confirmation.",
        ),
        (
            "pago-sin-completar.html",
            "El pago no se completó. Puedes volver a abrir el enlace que te mandaron.",
            "The payment wasn't completed. You can open the link you were sent again.",
        ),
    ],
)
def test_las_paginas_de_regreso_de_pey_dicen_los_dos_idiomas_sin_scripts(
    pagina: Page, servidor: ServidorSimulado, nombre: str, espanol: str, ingles: str
) -> None:
    """La spec 007 no admite scripts en estas páginas: no hay selector, van los dos idiomas."""
    _dispositivo(pagina, "en-US")
    fuente = pagina.request.get(f"{servidor.origen}/{nombre}").text()
    pagina.goto(f"{servidor.origen}/{nombre}")

    assert "<script" not in fuente.lower()
    expect(pagina.locator('h1[lang="es"]')).to_have_text(espanol)
    expect(pagina.locator('[lang="en"]')).to_have_text(ingles)
    expect(pagina.locator(".idiomas")).to_have_count(0)


@pytest.mark.only_browser("chromium")
def test_en_ingles_la_bocina_habla_ingles(pagina: Page, servidor: ServidorSimulado) -> None:
    _dispositivo(pagina, "en-US")
    con_voces(pagina, "es-MX", "en-US")
    abrir(pagina, servidor)
    pagina.evaluate("""async () => (await import("/js/bocina.js")).anunciar(125005)""")

    assert [(a["texto"], a["idioma"]) for a in anuncios(pagina)] == [
        ("You received 1,250 pesos and 5 centavos", "en-US")
    ]


@pytest.mark.only_browser("chromium")
def test_la_notificacion_se_traduce_sin_tocar_el_concepto(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    pagina.add_script_tag(url="/js/sw_logica.js")
    salida = pagina.evaluate(
        """() => [
          "Recibiste $1,250.00 · Pediste tacos · 8 dic · 14:05 · Pediste $1,300.00",
          "Aviso de prueba: así te avisaremos cuando te paguen",
        ].map((cuerpo) => self.cuerpo_en_ingles(cuerpo))"""
    )

    assert salida == [
        "You received $1,250.00 · Pediste tacos · Dec 8 · 14:05 · You asked for $1,300.00",
        "Test alert: this is how we'll let you know when you get paid",
    ]


# Módulos cuyos textos nunca llegan a la pantalla de la web.
_SIN_PANTALLA = {
    "migraciones.py": "Mensajes de la terminal al aplicar migraciones de la base",
}
_SQL = re.compile(r"\s*(select|insert|update|delete|with|create|alter)\b", re.IGNORECASE)


def _mensajes_del_servidor() -> set[str]:
    """Textos que el backend puede mandar a la pantalla."""
    mensajes: set[str] = set()
    # Todos los módulos: uno nuevo del backend queda revisado sin tocar esta prueba.
    for modulo in sorted(_BACKEND.glob("*.py")):
        if modulo.name in _SIN_PANTALLA:
            continue
        arbol = ast.parse(modulo.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            candidatos: list[ast.expr] = []
            if isinstance(nodo, ast.Call) and getattr(nodo.func, "id", "") == "HTTPException":
                candidatos = nodo.args[1:2]
            elif isinstance(nodo, ast.Assign) and isinstance(nodo.targets[0], ast.Name):
                destino = nodo.targets[0].id
                if destino.isupper() or destino == "detalle":
                    candidatos = [nodo.value]
            for valor in candidatos:
                if isinstance(valor, ast.Constant) and isinstance(valor.value, str):
                    texto = valor.value
                    frase = _ESPANOL.search(texto) or re.match(r"[A-ZÁÉÍÓÚ¿¡]", texto)
                    if " " in texto and frase and not _SQL.match(texto):
                        mensajes.add(texto)
    # No llegan a la pantalla: un registro del arranque y la respuesta fija, que va al chat de
    # WhatsApp (spec 007, RF-015).
    return mensajes - {
        "Sin DATABASE_URL: los cobros se guardan en memoria",
        "Hola. Este número envía los cobros de los negocios que usan PAGO FÁCIL. Si tienes una duda"
        " sobre un cobro, escríbele directo al negocio.",
    }


@pytest.mark.only_browser("chromium")
def test_todo_mensaje_del_servidor_tiene_ingles(pagina: Page, servidor: ServidorSimulado) -> None:
    mensajes = sorted(_mensajes_del_servidor())
    assert len(mensajes) > 20
    _dispositivo(pagina, "en-US")
    abrir(pagina, servidor)
    faltan = pagina.evaluate(
        """async (mensajes) => {
          const { t } = await import("/js/i18n.js");
          return mensajes.filter((mensaje) => t(mensaje) === mensaje);
        }""",
        [*mensajes, "El monto máximo de la demo es $500"],
    )

    assert faltan == []


@pytest.mark.parametrize(
    ("idioma", "vacio", "correo", "corta"),
    [
        ("en-US", "Fill in this field.", "Enter a valid email.", "Use at least 12 characters."),
        (
            "es-MX",
            "Rellena este campo.",
            "Escribe un correo válido.",
            "Usa al menos 12 caracteres.",
        ),
    ],
)
def test_los_avisos_del_formulario_van_en_el_idioma_de_la_web(
    pagina: Page, servidor: ServidorSimulado, idioma: str, vacio: str, correo: str, corta: str
) -> None:
    _dispositivo(pagina, idioma)
    pagina.route(
        "**/api/auth/sesion",
        lambda ruta: ruta.fulfill(status=401, json={"detail": "Inicia sesión para continuar"}),
    )
    abrir(pagina, servidor)
    campo_correo = pagina.locator('[data-prueba="acceso-correo"]')
    campo_contrasena = pagina.locator('[data-prueba="acceso-contrasena"]')
    aviso = "(campo) => campo.validationMessage"

    tocar(pagina, "acceso-enviar")
    assert campo_correo.evaluate(aviso) == vacio

    campo_correo.fill("tienda")
    tocar(pagina, "acceso-enviar")
    assert campo_correo.evaluate(aviso) == correo

    campo_correo.fill("tienda@example.com")
    campo_contrasena.fill("corta")
    tocar(pagina, "acceso-enviar")
    assert campo_correo.evaluate(aviso) == ""
    assert campo_contrasena.evaluate(aviso) == corta


@pytest.mark.parametrize("nombre", ["sin_conexion.html", "index.html"])
def test_en_ingles_no_se_ve_espanol_mientras_carga(
    pagina: Page, servidor: ServidorSimulado, nombre: str
) -> None:
    _dispositivo(pagina, "en-US")
    pagina.route("**/js/pagina_aparte.js", lambda ruta: ruta.abort())
    pagina.route("**/js/app.js", lambda ruta: ruta.abort())
    pagina.goto(f"{servidor.origen}/{nombre}")

    expect(pagina.locator("html")).to_have_attribute("lang", "en")
    assert pagina.evaluate("() => getComputedStyle(document.body).visibility") == "hidden"
    # Si el script no llega, la página se muestra igual: nunca se queda en blanco.
    expect(pagina.locator("body")).to_be_visible(timeout=6000)


def test_en_espanol_la_pagina_no_se_oculta_mientras_carga(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    pagina.route("**/js/pagina_aparte.js", lambda ruta: ruta.abort())
    pagina.goto(f"{servidor.origen}/sin_conexion.html")

    assert pagina.evaluate("() => getComputedStyle(document.body).visibility") == "visible"
    expect(pagina.locator("[role=status]")).to_have_text(
        "Sin conexión: no se puede cobrar. Revisa tu internet."
    )


def test_traducida_la_pagina_se_muestra(pagina: Page, servidor: ServidorSimulado) -> None:
    _dispositivo(pagina, "en-US")
    pagina.goto(f"{servidor.origen}/sin_conexion.html")

    expect(pagina.locator("[role=status]")).to_be_visible()
    expect(pagina.locator("[role=status]")).to_have_text(
        "You're offline: you can't charge right now. Check your internet."
    )
