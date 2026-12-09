"""Manifiesto, metas y trabajador de la web instalable (spec 005, F3)."""

from __future__ import annotations

import json
import re
import struct
import zlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

import pytest
from conftest import abrir, tocar
from playwright.sync_api import ConsoleMessage, Page, Response, Route, expect
from servidor_simulado import ServidorSimulado

_WEB = Path(__file__).resolve().parents[1]
_TEXTO_SIN_CONEXION = "Sin conexión: no se puede cobrar. Revisa tu internet."
_FIRMA_PNG = b"\x89PNG\r\n\x1a\n"
_ESPERA_TRABAJADOR_MS = 15_000
_ARCHIVOS_CACHE = (
    "/sin_conexion.html",
    "/tokens.css",
    "/estilos.css",
    "/fuentes/HostGrotesk.ttf",
    "/iconos/icono-192.png",
    "/iconos/icono-512.png",
    "/iconos/icono-512-maskable.png",
    "/iconos/icono-180.png",
    "/iconos/insignia-96.png",
    "/js/pagina_aparte.js",
    "/js/idioma_inicial.js",
    "/js/i18n.js",
    "/js/textos_en.js",
)


def _fondo_de_la_vista_pagado(css: str) -> str:
    """El fondo de la vista de pago, que es el color de marca (spec 005, RF-001).

    La hoja de estilos solo nombra el token; su valor vive en tokens.css.
    """
    coincidencia = re.search(
        r'\[data-prueba="vista-pagado"\]\s*\{[^}]*?\bbackground-color:\s*var\((--[a-z0-9-]+)\)\s*;',
        css,
    )
    assert coincidencia is not None
    tokens = (_WEB / "tokens.css").read_text(encoding="utf-8")
    valor = re.search(rf"{coincidencia.group(1)}:\s*(#[0-9a-fA-F]{{3,8}})\s*;", tokens)
    assert valor is not None
    return valor.group(1).lower()


def _tamano_png(ruta: Path) -> tuple[int, int]:
    """Lee ancho y alto del IHDR, sin Pillow (spec 005, T029)."""
    datos = ruta.read_bytes()
    assert datos.startswith(_FIRMA_PNG)
    assert datos[12:16] == b"IHDR"
    ancho, alto = struct.unpack(">II", datos[16:24])
    return ancho, alto


def _paeth(izquierda: int, arriba: int, esquina: int) -> int:
    """Predictor Paeth del formato PNG para el filtro 4 (spec 005, RF-001)."""
    estimado = izquierda + arriba - esquina
    dist_izq = abs(estimado - izquierda)
    dist_arriba = abs(estimado - arriba)
    dist_esquina = abs(estimado - esquina)
    if dist_izq <= dist_arriba and dist_izq <= dist_esquina:
        return izquierda
    if dist_arriba <= dist_esquina:
        return arriba
    return esquina


def _leer_png_rgba(ruta: Path) -> tuple[int, int, int, list[list[tuple[int, int, int, int]]]]:
    """Decodifica IHDR e IDAT de un PNG RGBA de 8 bits sin Pillow (spec 005, RF-001)."""
    datos = ruta.read_bytes()
    assert datos.startswith(_FIRMA_PNG)
    posicion = len(_FIRMA_PNG)
    ihdr: bytes | None = None
    bloques_idat: list[bytes] = []
    while posicion + 8 <= len(datos):
        longitud, tipo = struct.unpack(">I4s", datos[posicion : posicion + 8])
        inicio = posicion + 8
        fin = inicio + longitud
        cuerpo = datos[inicio:fin]
        posicion = fin + 4
        if tipo == b"IHDR":
            ihdr = cuerpo
        elif tipo == b"IDAT":
            bloques_idat.append(cuerpo)
        elif tipo == b"IEND":
            break
    assert ihdr is not None
    ancho, alto, profundidad, tipo_color, compresion, filtro, entrelazado = struct.unpack(
        ">IIBBBBB", ihdr
    )
    assert profundidad == 8
    assert compresion == 0
    assert filtro == 0
    assert entrelazado == 0
    if tipo_color != 6:
        return ancho, alto, tipo_color, []

    crudos = zlib.decompress(b"".join(bloques_idat))
    bytes_por_pixel = 4
    largo_fila = ancho * bytes_por_pixel
    assert len(crudos) == alto * (1 + largo_fila)

    filas: list[list[tuple[int, int, int, int]]] = []
    anterior = bytearray(largo_fila)
    indice = 0
    for _ in range(alto):
        tipo_filtro = crudos[indice]
        indice += 1
        filtrada = crudos[indice : indice + largo_fila]
        indice += largo_fila
        actual = bytearray(largo_fila)
        for pos in range(largo_fila):
            valor = filtrada[pos]
            izquierda = actual[pos - bytes_por_pixel] if pos >= bytes_por_pixel else 0
            arriba = anterior[pos]
            esquina = anterior[pos - bytes_por_pixel] if pos >= bytes_por_pixel else 0
            if tipo_filtro == 0:
                reconstruido = valor
            elif tipo_filtro == 1:
                reconstruido = (valor + izquierda) & 0xFF
            elif tipo_filtro == 2:
                reconstruido = (valor + arriba) & 0xFF
            elif tipo_filtro == 3:
                reconstruido = (valor + ((izquierda + arriba) // 2)) & 0xFF
            elif tipo_filtro == 4:
                reconstruido = (valor + _paeth(izquierda, arriba, esquina)) & 0xFF
            else:
                raise AssertionError(f"Filtro PNG desconocido: {tipo_filtro}")
            actual[pos] = reconstruido
        anterior = actual
        filas.append(
            [
                (actual[col], actual[col + 1], actual[col + 2], actual[col + 3])
                for col in range(0, largo_fila, bytes_por_pixel)
            ]
        )
    return ancho, alto, tipo_color, filas


def _ruta_publica(src: str) -> Path:
    """Resuelve un src de la web contra la carpeta web/."""
    return _WEB / src.lstrip("/")


class _CabezaInstalable(HTMLParser):
    """Saca las metas de instalación del head."""

    def __init__(self) -> None:
        super().__init__()
        self.manifiesto = ""
        self.theme_color = ""
        self.apple = ""
        self.capable = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        datos = {nombre: valor or "" for nombre, valor in attrs}
        if tag == "link" and datos.get("rel") == "manifest":
            self.manifiesto = datos.get("href", "")
        elif tag == "meta" and datos.get("name") == "theme-color":
            self.theme_color = datos.get("content", "")
        elif tag == "link" and datos.get("rel") == "apple-touch-icon":
            self.apple = datos.get("href", "")
        elif tag == "meta" and datos.get("name") == "apple-mobile-web-app-capable":
            self.capable = datos.get("content", "")


def test_el_manifiesto_tiene_nombre_iconos_y_pantalla_completa() -> None:
    """Nombre, íconos y pantalla completa, con los colores del CSS (spec 005, RF-001, RF-002)."""
    manifiesto = json.loads((_WEB / "manifest.json").read_text(encoding="utf-8"))
    fondo = _fondo_de_la_vista_pagado((_WEB / "estilos.css").read_text(encoding="utf-8"))
    assert manifiesto["name"] == "PAGO FÁCIL"
    assert manifiesto["short_name"] == "PAGO FÁCIL"
    assert manifiesto["start_url"] == "/"
    assert manifiesto["scope"] == "/"
    assert manifiesto["display"] == "standalone"
    assert manifiesto["lang"] == "es-MX"
    assert str(manifiesto["background_color"]).lower() == fondo
    assert str(manifiesto["theme_color"]).lower() == fondo

    iconos = manifiesto["icons"]
    assert isinstance(iconos, list)
    hay_192 = False
    hay_512 = False
    hay_maskable = False
    for icono in iconos:
        assert isinstance(icono, dict)
        ancho, alto = _tamano_png(_ruta_publica(str(icono["src"])))
        assert icono["sizes"] == f"{ancho}x{alto}"
        assert icono["type"] == "image/png"
        propositos = set(str(icono.get("purpose", "any")).split())
        if (ancho, alto) == (192, 192) and "maskable" not in propositos:
            hay_192 = True
        if (ancho, alto) == (512, 512) and "maskable" not in propositos:
            hay_512 = True
        if (ancho, alto) == (512, 512) and "maskable" in propositos:
            hay_maskable = True
    assert hay_192
    assert hay_512
    assert hay_maskable
    insignias = [ruta for ruta in (_WEB / "iconos").glob("*.png") if _tamano_png(ruta) == (96, 96)]
    assert insignias


def test_la_pagina_trae_las_metas_de_instalacion() -> None:
    """Enlaza manifiesto, color, ícono de 180 y app de iPhone (spec 005, RF-001, RF-002)."""
    html = (_WEB / "index.html").read_text(encoding="utf-8")
    lector = _CabezaInstalable()
    lector.feed(html)
    fondo = _fondo_de_la_vista_pagado((_WEB / "estilos.css").read_text(encoding="utf-8"))
    assert lector.manifiesto.endswith("manifest.json")
    assert lector.theme_color.lower() == fondo
    assert lector.capable == "yes"
    assert lector.apple
    ancho, alto = _tamano_png(_ruta_publica(lector.apple))
    assert (ancho, alto) == (180, 180)


class _Precargas(HTMLParser):
    """Junta los `href` de `<link rel="modulepreload">` (spec 005, CE-003, TK-13)."""

    def __init__(self) -> None:
        super().__init__()
        self.rutas: list[str] = []

    def handle_starttag(self, etiqueta: str, atributos: list[tuple[str, str | None]]) -> None:
        datos = dict(atributos)
        if etiqueta == "link" and datos.get("rel") == "modulepreload":
            self.rutas.append(datos.get("href") or "")


def _modulos_de(inicio: str) -> set[str]:
    """Módulos que carga `inicio`, directa o indirectamente, como rutas `js/<nombre>.js`."""
    vistos: set[str] = set()
    pendientes = [inicio]
    while pendientes:
        ruta = pendientes.pop()
        if ruta in vistos:
            continue
        vistos.add(ruta)
        codigo = (_WEB / ruta).read_text(encoding="utf-8")
        for nombre in re.findall(r'from\s+"\./([a-z0-9_]+\.js)"', codigo):
            pendientes.append(f"js/{nombre}")
    return vistos


def test_la_pagina_precarga_todos_sus_modulos_en_una_sola_vuelta() -> None:
    """Sin precarga, los módulos bajan en cadena y abrir desde el aviso pasa de 3 s (CE-003)."""
    lector = _Precargas()
    lector.feed((_WEB / "index.html").read_text(encoding="utf-8"))
    modulos = _modulos_de("js/app.js")
    assert len(modulos) >= 12
    assert len(lector.rutas) == len(set(lector.rutas))
    assert set(lector.rutas) == modulos


def test_la_pagina_registra_el_trabajador_sin_cache(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Registra /sw.js con alcance / y sin caché del navegador (spec 005, RF-004)."""
    abrir(pagina, servidor)
    registros = pagina.evaluate("() => window.__trabajadores")
    assert registros == [
        {"ruta": "/sw.js", "opciones": {"scope": "/", "updateViaCache": "none"}},
    ]


@pytest.mark.only_browser("chromium")
def test_el_trabajador_nunca_guarda_respuestas_de_la_api(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """debe_guardarse es falso para el API, otro origen y lo que no es GET (spec 005, RF-003)."""
    abrir(pagina, servidor)
    pagina.add_script_tag(url="/js/sw_logica.js")
    decisiones = pagina.evaluate(
        """() => {
          const origen = location.origin;
          const casos = [
            ["api", new Request(origen + "/api/cobros")],
            ["api con consulta", new Request(origen + "/api/cobros/abc?x=1")],
            ["otro origen", new Request("https://ejemplo.invalid/cobros")],
            ["post", new Request(origen + "/", { method: "POST" })],
            ["put", new Request(origen + "/estilos.css", { method: "PUT" })],
            ["head", new Request(origen + "/estilos.css", { method: "HEAD" })],
            ["get de la pagina", new Request(origen + "/")],
            ["get del css", new Request(origen + "/estilos.css")],
          ];
          const salida = {};
          for (const [nombre, peticion] of casos) {
            salida[nombre] = self.debe_guardarse(peticion);
          }
          return salida;
        }"""
    )
    assert decisiones == {
        "api": False,
        "api con consulta": False,
        "otro origen": False,
        "post": False,
        "put": False,
        "head": False,
        "get de la pagina": False,
        "get del css": False,
    }


@pytest.mark.only_browser("chromium")
def test_el_trabajador_se_activa_sin_esperar_y_toma_las_paginas(
    trabajador_real: Page, servidor: ServidorSimulado
) -> None:
    """Tras la primera carga, el trabajador ya controla la página (spec 005, RF-004)."""
    abrir(trabajador_real, servidor)
    trabajador_real.wait_for_function(
        "() => navigator.serviceWorker.controller !== null",
        timeout=_ESPERA_TRABAJADOR_MS,
    )


@pytest.mark.only_browser("chromium")
def test_sin_conexion_se_muestra_la_pagina_de_sin_conexion(
    trabajador_real: Page, servidor: ServidorSimulado
) -> None:
    """Sin red, una navegación muestra el aviso con estilos y cabe en 320 px (spec 005, RF-005)."""
    abrir(trabajador_real, servidor)
    trabajador_real.wait_for_function(
        "() => navigator.serviceWorker.controller !== null",
        timeout=_ESPERA_TRABAJADOR_MS,
    )
    alto = 640
    if trabajador_real.viewport_size is not None:
        alto = trabajador_real.viewport_size["height"]
    trabajador_real.set_viewport_size({"width": 320, "height": alto})
    trabajador_real.context.set_offline(True)
    trabajador_real.goto(f"{servidor.origen}/")
    expect(trabajador_real.get_by_text(_TEXTO_SIN_CONEXION)).to_be_visible()
    assert trabajador_real.evaluate("() => document.documentElement.scrollWidth") <= 320
    tiene_estilos = trabajador_real.evaluate(
        """() => Array.from(document.styleSheets).some((hoja) => {
          try {
            return hoja.cssRules.length > 0;
          } catch (_error) {
            return false;
          }
        })"""
    )
    assert tiene_estilos


@pytest.mark.only_browser("chromium")
def test_el_trabajador_solo_atiende_lo_propio(pagina: Page, servidor: ServidorSimulado) -> None:
    """debe_atender solo acepta GET del mismo origen fuera de /api (spec 005, RF-003)."""
    abrir(pagina, servidor)
    pagina.add_script_tag(url="/js/sw_logica.js")
    decisiones = pagina.evaluate(
        """() => {
          const origen = location.origin;
          const casos = [
            ["api raiz", new Request(origen + "/api")],
            ["api cobros", new Request(origen + "/api/cobros")],
            ["api con consulta", new Request(origen + "/api/cobros/abc?x=1")],
            ["otro origen", new Request("https://ejemplo.invalid/cobros")],
            ["post", new Request(origen + "/", { method: "POST" })],
            ["put", new Request(origen + "/estilos.css", { method: "PUT" })],
            ["head", new Request(origen + "/estilos.css", { method: "HEAD" })],
            ["url ilegible", { method: "GET", url: "no es una url" }],
            ["raiz", new Request(origen + "/")],
            ["raiz con consulta", new Request(origen + "/?cobro=x")],
            ["estilos", new Request(origen + "/estilos.css")],
            ["apis css", new Request(origen + "/apis.css")],
          ];
          const salida = {};
          for (const [nombre, peticion] of casos) {
            salida[nombre] = self.debe_atender(peticion);
          }
          return salida;
        }"""
    )
    assert decisiones == {
        "api raiz": False,
        "api cobros": False,
        "api con consulta": False,
        "otro origen": False,
        "post": False,
        "put": False,
        "head": False,
        "url ilegible": False,
        "raiz": True,
        "raiz con consulta": True,
        "estilos": True,
        "apis css": True,
    }


@pytest.mark.only_browser("chromium")
def test_el_trabajador_no_toca_el_api_ni_guarda_respuestas(
    trabajador_real: Page, servidor: ServidorSimulado
) -> None:
    """El trabajador atiende estáticos, no toca /api y mantiene fija la caché (spec 005, RF-003)."""
    abrir(trabajador_real, servidor)
    trabajador_real.wait_for_function(
        "() => navigator.serviceWorker.controller !== null",
        timeout=_ESPERA_TRABAJADOR_MS,
    )
    desde_trabajador: dict[str, bool] = {}

    def anotar(respuesta: Response) -> None:
        desde_trabajador[urlparse(respuesta.url).path] = respuesta.from_service_worker

    trabajador_real.on("response", anotar)
    trabajador_real.evaluate(
        """async () => {
          await fetch("/estilos.css");
          await fetch("/manifest.json");
          await fetch("/api/cobros/no-existe");
        }"""
    )
    assert desde_trabajador.get("/estilos.css") is True
    assert desde_trabajador.get("/manifest.json") is True
    assert desde_trabajador.get("/api/cobros/no-existe") is False

    claves = trabajador_real.evaluate(
        """async () => {
          const cache = await caches.open("pago-facil-v1");
          const peticiones = await cache.keys();
          return peticiones.map((peticion) => new URL(peticion.url).pathname);
        }"""
    )
    assert sorted(claves) == sorted(_ARCHIVOS_CACHE)


def test_la_insignia_es_blanca_sobre_transparente() -> None:
    """La insignia de 96x96 es RGBA, blanca sobre fondo transparente (spec 005, RF-001)."""
    ancho, alto, tipo_color, filas = _leer_png_rgba(_WEB / "iconos" / "insignia-96.png")
    assert (ancho, alto) == (96, 96)
    assert tipo_color == 6
    for col, fila in ((0, 0), (95, 0), (0, 95), (95, 95)):
        assert filas[fila][col][3] == 0
    hay_opaco = False
    for fila_pixeles in filas:
        for rojo, verde, azul, alfa in fila_pixeles:
            if alfa > 0:
                assert (rojo, verde, azul) == (255, 255, 255)
            if alfa == 255:
                hay_opaco = True
    assert hay_opaco


@pytest.mark.only_browser("chromium")
def test_al_activarse_borra_las_caches_viejas(
    trabajador_real: Page, servidor: ServidorSimulado
) -> None:
    """Al activarse, el trabajador borra cachés viejas y deja pago-facil-v1 (spec 005, RF-004)."""
    trabajador_real.goto(f"{servidor.origen}/sin_conexion.html")
    caches_antes = trabajador_real.evaluate(
        """async () => {
          await caches.open("pago-facil-viejo");
          return await caches.keys();
        }"""
    )
    assert "pago-facil-viejo" in caches_antes

    abrir(trabajador_real, servidor)
    trabajador_real.wait_for_function(
        "() => navigator.serviceWorker.controller !== null",
        timeout=_ESPERA_TRABAJADOR_MS,
    )
    caches_despues = trabajador_real.evaluate("async () => await caches.keys()")
    assert caches_despues == ["pago-facil-v1"]


@pytest.mark.only_browser("chromium")
def test_el_trabajador_va_a_la_red_primero(
    trabajador_real: Page, servidor: ServidorSimulado
) -> None:
    """Aunque estilos.css esté en caché, el trabajador va primero a la red (spec 005, RF-003)."""
    abrir(trabajador_real, servidor)
    trabajador_real.wait_for_function(
        "() => navigator.serviceWorker.controller !== null",
        timeout=_ESPERA_TRABAJADOR_MS,
    )
    peticiones_a_red = 0

    def contar(ruta: Route) -> None:
        nonlocal peticiones_a_red
        peticiones_a_red += 1
        ruta.continue_()

    trabajador_real.context.route("**/estilos.css", contar)
    try:
        trabajador_real.evaluate('async () => { await fetch("/estilos.css"); }')
    finally:
        trabajador_real.context.unroute("**/estilos.css", contar)
    assert peticiones_a_red >= 1


def test_si_el_registro_falla_el_cobro_sigue(pagina: Page, servidor: ServidorSimulado) -> None:
    """Si falla el registro del trabajador, cobrar sigue sin errores (spec 005, RF-004)."""
    errores_consola: list[str] = []
    errores_pagina: list[str] = []

    def anotar_consola(mensaje: ConsoleMessage) -> None:
        if mensaje.type == "error":
            errores_consola.append(mensaje.text)

    def anotar_pagina(error: Exception) -> None:
        errores_pagina.append(str(error))

    pagina.on("console", anotar_consola)
    pagina.on("pageerror", anotar_pagina)
    pagina.add_init_script(
        """
        window.__error_registro = true;
        window.__rechazos = [];
        window.addEventListener("unhandledrejection", (evento) => {
          window.__rechazos.push(String(evento.reason || ""));
        });
        """
    )

    abrir(pagina, servidor)
    registros = pagina.evaluate("() => window.__trabajadores")
    assert registros == [
        {"ruta": "/sw.js", "opciones": {"scope": "/", "updateViaCache": "none"}},
    ]

    tocar(pagina, "tecla-2", "tecla-5", "tecla-punto", "tecla-5", "tecla-0")
    pagina.locator('[data-prueba="concepto"]').fill("Tacos")
    tocar(pagina, "cobrar")

    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    expect(pagina.locator('[data-prueba="qr"]')).to_have_attribute(
        "src", re.compile(r"^data:image/png;base64,")
    )
    rechazos = pagina.evaluate("() => window.__rechazos")
    assert errores_consola == []
    assert errores_pagina == []
    assert rechazos == []
