"""Capturas de la web para la puerta «Capturas» (docs/frontend/FLUJO_DE_TRABAJO.md §4).

Levanta el servidor simulado de las pruebas (no llama a pey ni al backend real) y toma cada
vista en 320, 390 y 1440 px, en español y en inglés. Las capturas quedan FUERA del repositorio:
no se suben (se adjuntan al pull request).

Uso, desde la raíz del repositorio:

    uv run --directory backend python ../.claude/skills/frontend-verificar/capturar.py
    uv run --directory backend python ../.claude/skills/frontend-verificar/capturar.py \
        --vistas cobrar qr --idiomas en --movimiento-reducido

Termina con código 1 si la consola del navegador mostró errores.
El QR del simulado es una imagen de 1 × 1 que no es un QR (NN-01).
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

_RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_RAIZ / "web" / "tests"))

from servidor_simulado import ServidorSimulado  # noqa: E402

_TAMANOS = {"320": (320, 640), "390": (390, 844), "1440": (1440, 900)}
_DEMOS = ["inicio", "cuentas", "cupones", "premium", "chatbot"]


def _tocar(pagina: Page, *nombres: str) -> None:
    for nombre in nombres:
        # En celular varias secciones viven dentro de «Más»: se pulsan sin abrir el menú.
        pagina.evaluate(f"""() => document.querySelector('[data-prueba="{nombre}"]').click()""")


def _esperar(pagina: Page, prueba: str) -> None:
    pagina.locator(f'[data-prueba="{prueba}"]').first.wait_for(state="visible", timeout=8000)


def _cobrar(pagina: Page) -> None:
    _tocar(pagina, "tecla-8", "tecla-5", "cobrar")
    _esperar(pagina, "vista-qr")


def _pagado(pagina: Page, servidor: ServidorSimulado) -> None:
    _cobrar(pagina)
    id_cobro = list(servidor.cobros)[-1]
    pagina.wait_for_timeout(500)
    servidor.agregar_pago(id_cobro, 85)
    _esperar(pagina, "vista-pagado")


def _demo(nombre: str) -> Callable[[Page, ServidorSimulado], None]:
    def ir(pagina: Page, _servidor: ServidorSimulado) -> None:
        _tocar(pagina, "panel-inicio" if nombre == "inicio" else f"demo-{nombre}")
        pagina.locator(f'[data-demo="{nombre}"]').wait_for(state="visible", timeout=8000)

    return ir


# Cada vista: (página que se abre, cómo se llega a ella).
_VISTAS: dict[str, tuple[str, Callable[[Page, ServidorSimulado], None]]] = {
    "acceso": ("/", lambda pagina, _s: _esperar(pagina, "acceso-titulo")),
    "cobrar": ("/", lambda pagina, _s: _esperar(pagina, "vista-teclado")),
    "qr": ("/", lambda pagina, _s: _cobrar(pagina)),
    "pagado": ("/", _pagado),
    "celular": (
        "/",
        lambda pagina, _s: (
            _tocar(pagina, "tecla-5", "enviar-al-celular"),
            _esperar(pagina, "vista-celular"),
        ),
    ),
    "demo-historial": (
        "/",
        lambda pagina, _s: (_tocar(pagina, "demo-historial"), _esperar(pagina, "vista-historial")),
    ),
    **{f"demo-{nombre}": ("/", _demo(nombre)) for nombre in _DEMOS},
    "pago-listo": ("/pago-listo.html", lambda pagina, _s: pagina.locator("h1").wait_for()),
    "pago-sin-completar": (
        "/pago-sin-completar.html",
        lambda pagina, _s: pagina.locator("h1").wait_for(),
    ),
    "sin-conexion": ("/sin_conexion.html", lambda pagina, _s: pagina.locator("h1").wait_for()),
    "privacidad": ("/privacidad.html", lambda pagina, _s: pagina.locator("h1").wait_for()),
}


def _anotar(errores: list[str], vista: str, tipo: str, texto: str) -> None:
    # En «acceso» el 401 de la sesión es lo que se pide para ver la portada, no un error.
    if tipo == "error" and not (vista == "acceso" and "status of 401" in texto):
        errores.append(f"{vista}: {texto}")


def _argumentos() -> argparse.Namespace:
    lector = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    lector.add_argument("--vistas", nargs="+", choices=sorted(_VISTAS), default=list(_VISTAS))
    lector.add_argument("--tamanos", nargs="+", choices=list(_TAMANOS), default=list(_TAMANOS))
    lector.add_argument("--idiomas", nargs="+", choices=["es", "en"], default=["es", "en"])
    lector.add_argument("--movimiento-reducido", action="store_true")
    lector.add_argument(
        "--salida",
        type=Path,
        default=Path(tempfile.gettempdir()) / "pago-facil-capturas",
        help="Carpeta fuera del repositorio (por omisión, la temporal del sistema).",
    )
    return lector.parse_args()


def main() -> int:
    opciones = _argumentos()
    salida = opciones.salida.resolve()
    if salida.is_relative_to(_RAIZ):
        print("Las capturas no se guardan dentro del repositorio: usa otra --salida.")
        return 2
    salida.mkdir(parents=True, exist_ok=True)
    errores: list[str] = []
    servidor = ServidorSimulado()
    servidor.arrancar()
    try:
        with sync_playwright() as playwright:
            navegador = playwright.chromium.launch()
            for idioma in opciones.idiomas:
                lenguas = json.dumps(["es-MX", "es"] if idioma == "es" else ["en-US", "en"])
                for tamano in opciones.tamanos:
                    ancho, alto = _TAMANOS[tamano]
                    for vista in opciones.vistas:
                        servidor.reiniciar()
                        contexto = navegador.new_context(
                            viewport={"width": ancho, "height": alto},
                            device_scale_factor=2 if ancho < 1024 else 1,
                            is_mobile=ancho < 1024,
                            has_touch=ancho < 1024,
                            locale="es-MX" if idioma == "es" else "en-US",
                            reduced_motion="reduce" if opciones.movimiento_reducido else None,
                            service_workers="block",
                        )
                        pagina = contexto.new_page()
                        pagina.add_init_script(
                            "Object.defineProperty(navigator, 'languages', "
                            f"{{ get: () => {lenguas} }});"
                        )
                        pagina.on(
                            "console",
                            lambda mensaje, v=vista: _anotar(
                                errores, v, mensaje.type, mensaje.text
                            ),
                        )
                        pagina.on(
                            "pageerror", lambda error, v=vista: errores.append(f"{v}: {error}")
                        )
                        if vista == "acceso":
                            pagina.route(
                                "**/api/auth/sesion",
                                lambda ruta: ruta.fulfill(
                                    status=401, json={"detail": "Inicia sesión para continuar"}
                                ),
                            )
                        ruta, llegar = _VISTAS[vista]
                        pagina.goto(f"{servidor.origen}{ruta}")
                        try:
                            llegar(pagina, servidor)
                            pagina.wait_for_timeout(400)
                            archivo = salida / f"{idioma}-{tamano}-{vista}.png"
                            pagina.screenshot(path=str(archivo), full_page=True)
                        except Exception as error:  # noqa: BLE001 - se informa y se sigue con las demás
                            errores.append(
                                f"{vista} ({idioma}, {tamano}): no se pudo capturar: {error}"
                            )
                        contexto.close()
            navegador.close()
    finally:
        servidor.detener()
    print(f"Capturas en {salida}")
    for error in errores:
        print(f"ERROR {error}")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
