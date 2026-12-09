"""Ningún texto de la web queda escrito a mano: todo pasa por i18n y tiene su inglés (FE-35).

Revisa el código sin abrirlo en el navegador, así atrapa también los textos de vistas que las
pruebas de pantalla no recorren. Detalle de cómo traducir en docs/frontend/IDIOMAS.md.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from conftest import abrir
from playwright.sync_api import Page
from servidor_simulado import ServidorSimulado
from test_idiomas import _mensajes_del_servidor

_WEB = Path(__file__).resolve().parents[1]
_TABLA = _WEB / "js" / "textos_en.js"
_PAGINAS = sorted(_WEB.glob("*.html"))
_CODIGO = sorted((_WEB / "js").glob("*.js")) + [_WEB / "sw.js"]

# Atributos que se ven o que lee un lector de pantalla.
_ATRIBUTOS = {"aria-label", "aria-description", "aria-valuetext", "title", "placeholder", "alt"}
_LETRA = re.compile(r"[A-Za-zÁÉÍÓÚÑÜáéíóúñü]")
_ACENTO = re.compile(r"[áéíóúñü¿¡ÁÉÍÓÚÑÜ]")
_MARCA = re.compile(r"\{(\w+)\}")
# Un correo es un dato, como un monto: no se traduce (IDIOMAS, DF-29).
_CORREO = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")

# Lo único que puede ir escrito a mano, cada cosa con su razón. Agregar aquí pide aprobación.
_PERMITIDOS: dict[str, tuple[str, re.Pattern[str]]] = {
    "i18n.js": ("El nombre de cada idioma va en su propio idioma", re.compile(r"Español|English")),
    "bocina.js": (
        "Los números que dice la voz en español; el inglés lo arma monto_en_ingles",
        re.compile(r"[a-záéíóúñ\0 ]+"),
    ),
    "iconos.js": ("Familia de cada icono en el catálogo; no se muestra", re.compile(r"navegación")),
    "sw_logica.js": (
        "El trabajador no importa módulos: traduce la notificación con su propia tabla",
        re.compile(
            r"Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|You received \$1|You asked for \$1"
            r"|Aviso de prueba: así te avisaremos cuando te paguen"
            r"|Test alert: this is how we'll let you know when you get paid"
        ),
    ),
}
# Nombres propios que se escriben igual en todos los idiomas.
_MARCAS = {"PAGO FÁCIL", "CoDi"}
# Nombres de teclas y de errores del navegador: no son texto para la persona.
_NOMBRES_DEL_NAVEGADOR = {"Backspace", "Escape", "Enter", "AbortError", "NotAllowedError"}


def _literales(fuente: str) -> list[tuple[int, int, str]]:
    """(inicio, fin, texto) de cada cadena de un archivo JS, sin comentarios ni expresiones
    regulares. En una plantilla, cada `${…}` queda como \\0."""
    salida: list[tuple[int, int, str]] = []
    i, largo = 0, len(fuente)
    while i < largo:
        letra = fuente[i]
        if fuente.startswith("//", i):
            fin = fuente.find("\n", i)
            i = largo if fin < 0 else fin
        elif fuente.startswith("/*", i):
            i = fuente.index("*/", i) + 2
        elif letra in "\"'`":
            j, texto = i + 1, []
            while fuente[j] != letra:
                if fuente[j] == "\\":
                    texto.append(fuente[j + 1])
                    j += 2
                elif letra == "`" and fuente.startswith("${", j):
                    profundidad, j = 1, j + 2
                    while profundidad:
                        profundidad += {"{": 1, "}": -1}.get(fuente[j], 0)
                        j += 1
                    texto.append("\0")
                else:
                    texto.append(fuente[j])
                    j += 1
            salida.append((i, j + 1, "".join(texto)))
            i = j + 1
        elif letra == "/" and re.search(
            r"([(,=:!&|?{};\[]|return)\s*$", fuente[max(0, i - 12) : i]
        ):
            j, en_clase = i + 1, False
            while fuente[j] != "/" or en_clase:
                if fuente[j] == "\\":
                    j += 1
                elif fuente[j] in "[]":
                    en_clase = fuente[j] == "["
                j += 1
            i = j + 1
        else:
            i += 1
    return salida


def _tabla() -> dict[str, str]:
    """Español → inglés, leído de js/textos_en.js."""
    fuente = _TABLA.read_text(encoding="utf-8")
    fuente = fuente[: fuente.index("export const PATRONES")]
    literales = _literales(fuente)
    pares: dict[str, str] = {}
    for numero, (_inicio, fin, texto) in enumerate(literales):
        if fuente[fin:].lstrip().startswith(":"):
            pares[texto] = literales[numero + 1][2]
    for clave, valor in re.findall(r'^\s*([^\W\d]\w*):\s*"([^"]*)"', fuente, re.MULTILINE):
        pares[clave] = valor
    return pares


def _parece_texto(texto: str) -> bool:
    """Lo que una persona leería: frases, palabras con acento o una palabra con mayúscula."""
    limpio = texto.replace("\0", " ").strip()
    if not _LETRA.search(limpio) or limpio in _NOMBRES_DEL_NAVEGADOR:
        return False
    if re.fullmatch(r"[a-z0-9-]+( [a-z0-9-]+)+", limpio):
        return False  # lista de clases de CSS
    frase = re.search(r"[^\W\d_]{2,} +[^\W\d_$]", limpio) and not re.search(
        r"[=\[\]{}();]|^[.#]|\bvar\(|\d+px", limpio
    )
    return bool(
        frase or _ACENTO.search(limpio) or re.fullmatch(r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+[.!?]?", limpio)
    )


def _para_desarrollo(fuente: str, inicio: int) -> bool:
    """Mensajes de consola y errores internos: no llegan a la pantalla."""
    return bool(re.search(r"(console\.\w+|new Error)\(\s*$", fuente[max(0, inicio - 30) : inicio]))


class _RevisorHtml(HTMLParser):
    """Texto suelto o atributos sin `data-i18n`. Guarda también lo que sí se traduce."""

    _SIN_CIERRE = {"input", "img", "br", "meta", "link", "path", "circle", "rect", "source", "hr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.pila: list[tuple[str, list[str] | None, bool, str]] = []
        self.sueltos: list[str] = []
        self.traducibles: list[str] = []
        # Páginas sin scripts (spec 007): el texto va en los dos idiomas, marcado con lang.
        self.bilingues: list[tuple[str, str]] = []

    def handle_starttag(self, etiqueta: str, atributos: list[tuple[str, str | None]]) -> None:
        valores = dict(atributos)
        listados = set((valores.get("data-i18n-atributos") or "").split())
        for nombre, valor in valores.items():
            if nombre in _ATRIBUTOS and valor and _LETRA.search(valor.replace("\0", "")):
                if nombre in listados:
                    self.traducibles.append(valor)
                else:
                    self.sueltos.append(f'{nombre}="{valor}" en <{etiqueta}>')
        if etiqueta in self._SIN_CIERRE:
            return
        aparte = etiqueta in ("script", "style", "svg")
        lengua = valores.get("lang") or "" if etiqueta != "html" else ""
        self.pila.append((etiqueta, [] if "data-i18n" in valores else None, aparte, lengua))

    def handle_startendtag(self, etiqueta: str, atributos: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(etiqueta, atributos)
        if etiqueta not in self._SIN_CIERRE:
            self.handle_endtag(etiqueta)

    def handle_endtag(self, etiqueta: str) -> None:
        while self.pila:
            cerrada, juntado, _, _ = self.pila.pop()
            if juntado is not None:
                # La clave es el texto completo del elemento, como en traducir_pagina.
                self.traducibles.append("".join(juntado).strip())
            if cerrada == etiqueta:
                break

    def handle_data(self, datos: str) -> None:
        if any(aparte for _, _, aparte, _ in self.pila) or _CORREO.fullmatch(datos.strip()):
            return
        lengua = next((lengua for *_, lengua in reversed(self.pila) if lengua), "")
        if lengua and datos.strip():
            self.bilingues.append((lengua, datos.strip()))
            return
        abiertos = [juntado for _, juntado, _, _ in self.pila if juntado is not None]
        for juntado in abiertos:
            juntado.append(datos)
        texto = datos.strip()
        if not abiertos and texto not in _MARCAS and _LETRA.search(texto.replace("\0", "")):
            self.sueltos.append(f'"{texto}" en <{self.pila[-1][0] if self.pila else "?"}>')


def _revisar_html(fuente: str) -> _RevisorHtml:
    revisor = _RevisorHtml()
    revisor.feed(fuente)
    revisor.close()
    return revisor


def _fragmentos_html() -> list[tuple[str, str]]:
    """(origen, html) de cada página y de cada plantilla de HTML dentro del código."""
    salida = [(pagina.name, pagina.read_text(encoding="utf-8")) for pagina in _PAGINAS]
    for ruta in _CODIGO:
        fuente = ruta.read_text(encoding="utf-8")
        for inicio, _fin, texto in _literales(fuente):
            if re.search(r"<[a-z]", texto):
                salida.append((f"{ruta.name}:{fuente.count(chr(10), 0, inicio) + 1}", texto))
    return salida


def _linea(fuente: str, inicio: int) -> int:
    return fuente.count("\n", 0, inicio) + 1


def _revisar_bilingues(
    origen: str, bilingues: list[tuple[str, str]], tabla: dict[str, str]
) -> list[str]:
    """Cada texto en español de un bloque bilingüe va con su inglés de la tabla al lado."""
    malos = []
    ingleses = [texto for lengua, texto in bilingues if lengua == "en"]
    for lengua, texto in bilingues:
        if lengua == "es" and tabla.get(texto) not in ingleses:
            malos.append(f"{origen}: {texto!r} sin su inglés de la tabla al lado")
        elif lengua == "en" and texto not in tabla.values():
            malos.append(f"{origen}: {texto!r} no es el inglés de ningún texto de la tabla")
        elif lengua not in ("es", "en"):
            malos.append(f"{origen}: idioma {lengua!r} desconocido")
    return malos


def test_el_html_no_tiene_texto_sin_traduccion() -> None:
    tabla = _tabla()
    sueltos, sin_ingles = [], []
    for origen, html in _fragmentos_html():
        revisor = _revisar_html(html)
        sueltos += [f"{origen}: {texto}" for texto in revisor.sueltos]
        for texto in revisor.traducibles:
            if "\0" in texto:
                sueltos.append(f"{origen}: un dato dentro de un texto traducido: {texto!r}")
            elif texto not in tabla:
                sin_ingles.append(f"{origen}: {texto!r}")

        sueltos += _revisar_bilingues(origen, revisor.bilingues, tabla)

    # Texto visible sin data-i18n, o atributo que no está en data-i18n-atributos.
    assert sueltos == []
    # Texto marcado para traducir que no tiene inglés en js/textos_en.js.
    assert sin_ingles == []


def test_un_correo_es_un_dato_y_no_se_traduce() -> None:
    revisor = _revisar_html(
        '<p lang="es">Escríbenos a: <a href="mailto:a@b.mx">a@b.mx</a></p>'
        '<p><a href="mailto:a@b.mx">a@b.mx</a></p>'
    )

    assert revisor.bilingues == [("es", "Escríbenos a:")]
    assert revisor.sueltos == []


def test_el_codigo_no_escribe_textos_a_mano() -> None:
    tabla = _tabla()
    a_mano = []
    for ruta in _CODIGO:
        if ruta == _TABLA:
            continue
        fuente = ruta.read_text(encoding="utf-8")
        permitido = _PERMITIDOS.get(ruta.name, ("", re.compile(r"(?!)")))[1]
        for inicio, _fin, texto in _literales(fuente):
            if re.search(r"<[a-z]", texto) or texto in tabla or not _parece_texto(texto):
                continue
            if _para_desarrollo(fuente, inicio) or permitido.fullmatch(texto):
                continue
            a_mano.append(f"{ruta.name}:{_linea(fuente, inicio)}: {texto!r}")

    # Cada texto para la persona va como clave de t, poner o atributo, con su inglés.
    assert a_mano == []


_DESTINOS_DE_TEXTO = re.compile(
    r"\.(textContent|innerText|title|placeholder|ariaLabel|alt)\s*=\s*[\"'`]"
    r"|setAttribute\(\s*[\"'](aria-label|aria-description|title|placeholder|alt)[\"']\s*,\s*[\"'`]"
    r"|\b(alert|confirm|prompt)\("
)


def test_ningun_texto_se_escribe_sin_pasar_por_i18n() -> None:
    directos = []
    for ruta in _CODIGO:
        if ruta.name in ("i18n.js", "sw.js", "sw_logica.js"):
            continue
        fuente = ruta.read_text(encoding="utf-8")
        for encontrado in _DESTINOS_DE_TEXTO.finditer(fuente):
            directos.append(
                f"{ruta.name}:{_linea(fuente, encontrado.start())}: {encontrado.group()}"
            )

    # Un texto escrito directo no cambia al cambiar de idioma: usa poner o atributo.
    assert directos == []


_LLAMADAS = re.compile(r"\b(?:t\(|poner\([^,()]+,\s*|atributo\([^,()]+,[^,()]+,\s*)$")


def test_toda_clave_que_usa_el_codigo_esta_en_la_tabla() -> None:
    tabla = _tabla()
    faltan = []
    for ruta in _CODIGO:
        fuente = ruta.read_text(encoding="utf-8")
        for inicio, _fin, texto in _literales(fuente):
            llamada = _LLAMADAS.search(fuente[max(0, inicio - 80) : inicio])
            if llamada and _LETRA.search(texto.replace("\0", "")) and texto not in tabla:
                faltan.append(f"{ruta.name}:{_linea(fuente, inicio)}: {texto!r}")

    assert faltan == []


def test_cada_ingles_esta_completo() -> None:
    malos = []
    for espanol, ingles in _tabla().items():
        if not ingles.strip():
            malos.append(f"{espanol!r}: vacío")
        if set(_MARCA.findall(espanol)) != set(_MARCA.findall(ingles)):
            malos.append(f"{espanol!r}: los {{datos}} no coinciden con {ingles!r}")
        if _ACENTO.search(ingles.replace("PAGO FÁCIL", "")):
            malos.append(f"{espanol!r}: el inglés trae español: {ingles!r}")

    assert malos == []


def test_no_hay_traducciones_sin_uso() -> None:
    usados: set[str] = set(_mensajes_del_servidor())
    for ruta in _CODIGO:
        if ruta != _TABLA:
            usados |= {texto for _i, _f, texto in _literales(ruta.read_text(encoding="utf-8"))}
    for _origen, html in _fragmentos_html():
        revisor = _revisar_html(html)
        usados |= set(revisor.traducibles) | {
            t for lengua, t in revisor.bilingues if lengua == "es"
        }
    sobran = sorted(set(_tabla()) - usados)

    # Un texto que ya no existe se borra de la tabla, para que no crezca sin control.
    assert sobran == []


@pytest.mark.only_browser("chromium")
def test_la_tabla_leida_coincide_con_la_del_navegador(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    abrir(pagina, servidor)
    en_el_navegador = pagina.evaluate("""async () => (await import("/js/textos_en.js")).INGLES""")

    # Si cambia la forma de escribir textos_en.js, las revisiones de arriba lo notan aquí.
    assert _tabla() == en_el_navegador
