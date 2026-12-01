"""Arranque de la web: la marca, la política de seguridad y el nombre del PNG (spec 002 y 004)."""

import http.client
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from conftest import abrir, reloj, tocar
from playwright.sync_api import ConsoleMessage, Page, expect
from servidor_simulado import ServidorSimulado


class _LectorDePolitica(HTMLParser):
    """Saca el content de la política de seguridad de contenido."""

    def __init__(self) -> None:
        super().__init__()
        self.content = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "meta":
            return
        datos = {nombre: valor or "" for nombre, valor in attrs}
        if datos.get("http-equiv") == "Content-Security-Policy":
            self.content = datos["content"]


def test_la_politica_permite_el_api_https_configurado() -> None:
    """El API puede tener origen HTTPS sin cambiar el resto de la política (spec 003, RF-029)."""
    html = (Path(__file__).resolve().parents[1] / "index.html").read_text(encoding="utf-8")
    lector = _LectorDePolitica()
    lector.feed(html)
    directivas = {}
    for trozo in lector.content.split(";"):
        parte = trozo.strip()
        if not parte:
            continue
        nombre, _, valor = parte.partition(" ")
        directivas[nombre] = valor
    assert directivas["connect-src"] == "'self' http://localhost:* http://127.0.0.1:* https:"
    assert directivas["default-src"] == "'self'"
    assert directivas["script-src"] == "'self'"
    assert directivas["style-src"] == "'self'"
    assert directivas["img-src"] == "'self' data:"
    assert directivas["media-src"] == "'self' blob:"


def test_la_pagina_abre_y_muestra_pago_facil(pagina: Page, servidor: ServidorSimulado) -> None:
    """La marca se lee PAGO FÁCIL al abrir la página (spec 002, RF-060)."""
    abrir(pagina, servidor)
    expect(pagina.locator('[data-prueba="marca"]')).to_have_text("PAGO FÁCIL")


def test_la_pagina_carga_sin_errores_ni_bloqueos_de_la_politica(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """La carga no escribe errores ni dispara securitypolicyviolation (spec 002, RF-077)."""
    errores: list[str] = []

    def anotar(mensaje: ConsoleMessage) -> None:
        if mensaje.type == "error":
            errores.append(mensaje.text)

    pagina.on("console", anotar)
    pagina.add_init_script(
        """
        window.__violaciones = [];
        document.addEventListener("securitypolicyviolation", (evento) => {
          window.__violaciones.push(evento.violatedDirective || "");
        });
        """
    )
    abrir(pagina, servidor)
    violaciones = pagina.evaluate("() => window.__violaciones")
    assert errores == []
    assert violaciones == []


def test_el_servidor_simulado_no_sirve_los_archivos_de_las_pruebas(
    servidor: ServidorSimulado,
) -> None:
    """Ninguna ruta, ni con puntos, deja leer web/tests/ desde el simulado (spec 002, T005)."""
    rutas = (
        "/tests/conftest.py",
        "/js/../tests/conftest.py",
        "/./tests/conftest.py",
        "/js/%2e%2e/tests/conftest.py",
    )
    for ruta in rutas:
        conexion = http.client.HTTPConnection("127.0.0.1", servidor.puerto)
        try:
            conexion.request("GET", ruta)
            assert conexion.getresponse().status == 404, ruta
        finally:
            conexion.close()


_HORA = 1_700_000_000


def _teclear(pagina: Page, monto: str) -> None:
    nombres = ["tecla-punto" if caracter == "." else f"tecla-{caracter}" for caracter in monto]
    tocar(pagina, *nombres)


def _cabe(pagina: Page) -> None:
    expect(pagina.locator('[data-prueba="marca"]')).to_be_visible()
    assert pagina.evaluate("() => document.documentElement.scrollWidth") <= 320


def _cobrar(pagina: Page, servidor: ServidorSimulado) -> str:
    _teclear(pagina, "25.50")
    pagina.locator('[data-prueba="concepto"]').fill("Tacos")
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    ids = list(servidor.cobros)
    assert ids
    return str(ids[-1])


def _esperar_abierto(pagina: Page, id_cobro: str) -> None:
    pagina.wait_for_function(
        """(id) => window.__canales.some(
          (canal) => canal.url.includes(id) && canal.readyState === 1
        )""",
        arg=id_cobro,
        timeout=5_000,
    )


def test_todas_las_vistas_caben_en_320_px_y_muestran_pago_facil(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Cada vista cabe en 320 px y muestra la marca (spec 002, RF-060, RF-061, CE-007)."""
    alto = 640 if pagina.viewport_size is None else pagina.viewport_size["height"]
    pagina.set_viewport_size({"width": 320, "height": alto})
    reloj(pagina, _HORA)
    servidor.fijar_hora(_HORA)
    abrir(pagina, servidor)
    _cabe(pagina)

    servidor.responder_crear(demora=1)
    _teclear(pagina, "25.50")
    pagina.locator('[data-prueba="concepto"]').fill("Tacos")
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-generando"]')).to_be_visible()
    _cabe(pagina)
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    _cabe(pagina)
    caja = pagina.locator('[data-prueba="qr"]').bounding_box()
    ancho = pagina.evaluate("() => document.documentElement.clientWidth")
    assert caja is not None
    assert caja["width"] >= ancho * 0.7 - 1

    id_cobro = str(list(servidor.cobros)[-1])
    _esperar_abierto(pagina, id_cobro)
    servidor.agregar_pago(id_cobro, 25.5)
    expect(pagina.locator('[data-prueba="vista-pagado"]')).to_be_visible()
    _cabe(pagina)

    pagina.evaluate("() => localStorage.removeItem('pago_facil_escucha')")
    pagina.reload()
    id_cobro = _cobrar(pagina, servidor)
    _esperar_abierto(pagina, id_cobro)
    servidor.emitir(id_cobro, "vencido", dict(servidor.cobros[id_cobro]))
    expect(pagina.locator('[data-prueba="vista-vencido"]')).to_be_visible()
    _cabe(pagina)

    pagina.evaluate("() => localStorage.removeItem('pago_facil_escucha')")
    pagina.reload()
    id_cobro = _cobrar(pagina, servidor)
    _esperar_abierto(pagina, id_cobro)
    servidor.olvidar(id_cobro)
    servidor.cortar_canal(id_cobro, rechazar_con=404)
    expect(pagina.locator('[data-prueba="reconectando"]')).to_be_visible()
    pagina.clock.run_for(3_000)
    expect(pagina.locator('[data-prueba="vista-error"]')).to_be_visible()
    _cabe(pagina)


def test_la_web_solo_pide_cosas_al_servidor_configurado(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Crear, pagar, consultar, vencer y el error solo hablan con el simulado (spec 002, RF-063)."""
    urls: list[str] = []
    pagina.on("request", lambda peticion: urls.append(peticion.url))
    reloj(pagina, _HORA)
    servidor.fijar_hora(_HORA)
    abrir(pagina, servidor)
    id_cobro = _cobrar(pagina, servidor)
    _esperar_abierto(pagina, id_cobro)
    servidor.agregar_pago(id_cobro, 25.5)
    expect(pagina.locator('[data-prueba="vista-pagado"]')).to_be_visible()
    pagina.locator('[data-prueba="nuevo-cobro"]').locator("visible=true").click()
    id_cobro = _cobrar(pagina, servidor)
    _esperar_abierto(pagina, id_cobro)
    servidor.emitir(id_cobro, "vencido", dict(servidor.cobros[id_cobro]))
    expect(pagina.locator('[data-prueba="vista-vencido"]')).to_be_visible()
    servidor.cortar_canal(id_cobro, rechazar_con=503)
    expect(pagina.locator('[data-prueba="reconectando"]')).to_be_visible()
    pagina.clock.run_for(3_000)
    servidor.olvidar(id_cobro)
    pagina.clock.run_for(3_000)
    expect(pagina.locator('[data-prueba="vista-error"]')).to_be_visible()

    # El sonido es un blob: de esta misma página (R-7), no una llamada a otro servidor.
    def propia(url: str) -> bool:
        return url.startswith(servidor.origen) or url.startswith(f"blob:{servidor.origen}/")

    ajenas = [url for url in urls if not propia(url)]
    assert ajenas == []


def test_la_expresion_y_el_monto_se_pintan_como_texto_sin_ejecutar_html(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """La expresión y el monto no ejecutan HTML ni disparan eval (spec 004, RF-031, RF-043)."""
    pagina.add_init_script(
        """
        window.__violaciones = [];
        window.__xss = 0;
        document.addEventListener("securitypolicyviolation", (evento) => {
          window.__violaciones.push(evento.violatedDirective || "");
        });
        """
    )
    abrir(pagina, servidor)
    resultado = pagina.evaluate(
        """async () => {
          const { mostrar_teclado } = await import("/js/vistas.js");
          const codigo = await (await fetch("/js/teclado.js")).text();
          let evals = 0;
          const evaluar = window.eval;
          window.eval = function (...argumentos) {
            evals += 1;
            return evaluar.apply(this, argumentos);
          };
          const carga = '<img src=x onerror="window.__xss=1"> × 1';
          mostrar_teclado({ expresion: carga, monto: carga, concepto: "", mensaje: "" });
          const expresion = document.querySelector('[data-prueba="expresion"]');
          const monto = document.querySelector('[data-prueba="monto"]');
          return {
            hay_expresion: expresion !== null,
            texto_expresion: expresion ? expresion.textContent : "",
            hijos_expresion: expresion ? expresion.childElementCount : -1,
            hijos_monto: monto ? monto.childElementCount : -1,
            xss: window.__xss,
            evals,
            violaciones: window.__violaciones,
            evalua: codigo.includes("eval(") || codigo.includes("new Function"),
          };
        }"""
    )
    assert resultado["hay_expresion"] is True
    assert resultado["texto_expresion"] == '<img src=x onerror="window.__xss=1"> × 1'
    assert resultado["hijos_expresion"] == 0
    assert resultado["hijos_monto"] == 0
    assert resultado["xss"] == 0
    assert resultado["evals"] == 0
    assert resultado["violaciones"] == []
    assert resultado["evalua"] is False


@pytest.mark.only_browser("chromium")
def test_topes_anteriores_malformados_descartan_el_recuerdo(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Un tope inválido tira el recuerdo entero; uno válido se conserva (spec 004, RF-044)."""
    abrir(pagina, servidor)
    resultado = pagina.evaluate(
        """async () => {
          const { guardar, leer } = await import("/js/memoria.js");
          const id_pantalla = "Xk3vQ9aZ1bNc";
          const id_anterior = "Ab12Cd34Ef56";
          const base = {
            en_pantalla: id_pantalla,
            anteriores: [id_anterior],
          };
          const poner = (topes) => {
            localStorage.setItem(
              "pago_facil_escucha",
              JSON.stringify({ ...base, topes_anteriores: topes }),
            );
            return leer();
          };
          guardar(id_pantalla, [id_anterior], {});
          const vacio = JSON.parse(localStorage.getItem("pago_facil_escucha"));
          guardar(id_pantalla, [id_anterior], { [id_anterior]: 1794701200 });
          const guardado = leer();
          const reservadas = ["__proto__", "constructor", "prototype"].map((clave) => {
            const texto =
              '{"en_pantalla":"Xk3vQ9aZ1bNc","anteriores":["Ab12Cd34Ef56"],' +
              '"topes_anteriores":{"' + clave + '":1794701200}}';
            localStorage.setItem("pago_facil_escucha", texto);
            return leer();
          });
          localStorage.setItem(
            "pago_facil_escucha",
            JSON.stringify({ ...base, topes_anteriores: { [id_anterior]: 10 }, sobra: 1 }),
          );
          const extra = leer();
          const original = JSON.parse;
          JSON.parse = (texto) => {
            const datos = original(texto);
            if (datos && datos.topes_anteriores && datos.topes_anteriores.forzar_proto) {
              const topes = Object.create({ inyectado: true });
              topes[id_anterior] = 1794701200;
              datos.topes_anteriores = topes;
            }
            return datos;
          };
          const proto = poner({ forzar_proto: 1, [id_anterior]: 1794701200 });
          JSON.parse = original;
          return {
            vacio_sin_clave: !("topes_anteriores" in vacio),
            guardado,
            extra,
            reservadas,
            proto,
            ajeno: poner({ NoEstaEnAnteriores12: 1794701200 }),
            cero: poner({ [id_anterior]: 0 }),
            negativo: poner({ [id_anterior]: -5 }),
            decimal: poner({ [id_anterior]: 1.5 }),
            booleano: poner({ [id_anterior]: true }),
            texto: poner({ [id_anterior]: "1794701200" }),
            id_raro: poner({ "id con espacio": 1794701200 }),
          };
        }"""
    )
    assert resultado["vacio_sin_clave"] is True
    assert resultado["guardado"] == {
        "en_pantalla": "Xk3vQ9aZ1bNc",
        "anteriores": ["Ab12Cd34Ef56"],
        "topes_anteriores": {"Ab12Cd34Ef56": 1794701200},
    }
    assert resultado["extra"] is None
    assert resultado["reservadas"] == [None, None, None]
    assert resultado["proto"] is None
    assert resultado["ajeno"] is None
    assert resultado["cero"] is None
    assert resultado["negativo"] is None
    assert resultado["decimal"] is None
    assert resultado["booleano"] is None
    assert resultado["texto"] is None
    assert resultado["id_raro"] is None


_PATRON_NOMBRE = re.compile(r"[a-z0-9-]+\.png\Z")


@pytest.mark.only_browser("chromium")
def test_nombre_archivo_qr_deja_fuera_rutas_scripts_acentos_y_simbolos(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Rutas, HTML, acentos y símbolos no llegan al nombre del PNG (spec 004, RF-026, RF-043)."""
    abrir(pagina, servidor)
    conceptos = [
        "../etc/passwd",
        "..\\..\\windows",
        "<script>alert(1)</script>",
        "José Niño",
        "¡¿Café!!",
    ]
    nombres = pagina.evaluate(
        """async (conceptos) => {
          const { nombre_archivo_qr } = await import("/js/descarga.js");
          return conceptos.map((concepto) => nombre_archivo_qr({ monto: 10, concepto }));
        }""",
        conceptos,
    )
    assert nombres == [
        "pago-facil-10-00-etc-passwd.png",
        "pago-facil-10-00-windows.png",
        "pago-facil-10-00-script-alert-1-script.png",
        "pago-facil-10-00-jose-nino.png",
        "pago-facil-10-00-cafe.png",
    ]
    for nombre in nombres:
        assert _PATRON_NOMBRE.fullmatch(nombre)
        assert ".." not in nombre
        assert "/" not in nombre
        assert "\\" not in nombre


def test_descargar_el_qr_no_dispara_violaciones_de_la_politica(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Guardar el PNG no dispara securitypolicyviolation (spec 004, RF-026, RF-043)."""
    pagina.add_init_script(
        """
        window.__violaciones = [];
        document.addEventListener("securitypolicyviolation", (evento) => {
          window.__violaciones.push(evento.violatedDirective || "");
        });
        """
    )
    abrir(pagina, servidor)
    pagina.evaluate("""async () => { await import("/js/descarga.js"); }""")
    _teclear(pagina, "25.50")
    pagina.locator('[data-prueba="concepto"]').fill("Tacos")
    tocar(pagina, "cobrar")
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    pagina.evaluate("() => { window.__violaciones = []; }")
    with pagina.expect_download():
        pagina.locator('[data-prueba="descargar-qr"]').click()
    assert pagina.evaluate("() => window.__violaciones") == []
