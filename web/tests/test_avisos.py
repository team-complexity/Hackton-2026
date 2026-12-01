"""Avisos de pago y manejadores del trabajador (spec 005, F4)."""

from __future__ import annotations

import base64
import re
from pathlib import Path

import pytest
from conftest import abrir, tocar
from playwright.sync_api import Locator, Page, expect
from servidor_simulado import ServidorSimulado

_WEB = Path(__file__).resolve().parents[1]
_ACTIVAR = "Activar avisos de pago"
_ACTIVOS = "Avisos de pago activados"
_PROBAR = "Probar aviso"
_SIN_SOPORTE = "En este navegador solo te avisamos con la página abierta"
_BLOQUEADOS = "Los avisos están bloqueados. Actívalos en los ajustes del navegador para PAGO FÁCIL"
_PASOS_IPHONE = 'Para recibir avisos, toca Compartir y luego "Agregar a pantalla de inicio"'
_EXPLICACION = "Para enterarte de tus pagos aunque la pantalla esté bloqueada"
_ERROR_ACTIVAR = "No se pudieron activar los avisos. Intenta de nuevo."
_LLAVE = bytes([4, *range(63, -1, -1)])
_PAGO = {
    "tipo": "pago",
    "titulo": "PAGO FÁCIL",
    "cuerpo": "Recibiste $20.00 · Tacos · 29 nov · 12:41",
    "cobro_id": "abc123",
    "numero": 2,
}
_PRUEBA = {
    "tipo": "prueba",
    "titulo": "PAGO FÁCIL",
    "cuerpo": "Aviso de prueba: así te avisaremos cuando te paguen",
}


def _apartado(pagina: Page) -> Locator:
    apartado = pagina.locator("details").filter(has_text="Avisos")
    apartado.locator("summary").click(timeout=2_000)
    return apartado


def _cobrar(pagina: Page, servidor: ServidorSimulado) -> str:
    tocar(pagina, "tecla-2", "cobrar")
    expect(pagina.locator('[data-prueba="qr-monto"]')).to_have_text("$2.00")
    return next(reversed(servidor.cobros))


def _cuerpos(servidor: ServidorSimulado, ruta: str) -> list[object]:
    return [
        cuerpo
        for metodo, camino, cuerpo in servidor.peticiones
        if (metodo, camino) == ("POST", ruta)
    ]


def test_el_identificador_se_crea_una_vez_y_viaja_en_cada_cobro(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """32 bytes de crypto, persistidos y enviados solo en cuerpos (spec 005, RF-051)."""
    pagina.add_init_script(
        """window.__llamadas_azar = [];
        crypto.getRandomValues = (destino) => {
          window.__llamadas_azar.push(destino.byteLength);
          return destino.fill(251);
        };
        window.__permiso_al_pedir = "granted";"""
    )
    urls = []
    pagina.on("request", lambda peticion: urls.append(peticion.url))
    abrir(pagina, servidor)
    _cobrar(pagina, servidor)
    esperado = base64.urlsafe_b64encode(bytes([251] * 32)).decode().rstrip("=")
    assert re.fullmatch(r"[A-Za-z0-9_-]{43}", esperado)
    assert pagina.evaluate("window.__llamadas_azar") == [32]
    assert pagina.evaluate("localStorage.getItem('pago_facil_dispositivo')") == esperado
    pagina.reload()
    expect(pagina.locator('[data-prueba="vista-qr"]')).to_be_visible()
    assert pagina.evaluate("window.__llamadas_azar") == []
    pagina.locator('[data-prueba="nuevo-cobro"]:visible').click()
    apartado = _apartado(pagina)
    apartado.get_by_role("button", name=_ACTIVAR).click(timeout=2_000)
    probar = apartado.get_by_role("button", name=_PROBAR)
    with pagina.expect_response("**/api/avisos/prueba", timeout=3_000):
        probar.click()
    _cobrar(pagina, servidor)

    cobros = _cuerpos(servidor, "/api/cobros")
    assert len(cobros) == 2
    assert all(cobro["dispositivo"] == esperado for cobro in cobros)
    assert _cuerpos(servidor, "/api/avisos/suscripcion")[0]["dispositivo"] == esperado
    assert _cuerpos(servidor, "/api/avisos/prueba") == [{"dispositivo": esperado}]
    assert all(esperado not in url for url in urls)


@pytest.mark.parametrize("operacion", ["getItem", "setItem"])
def test_sin_almacenamiento_el_cobro_omite_el_dispositivo(
    pagina: Page, servidor: ServidorSimulado, operacion: str
) -> None:
    """Si falla leer o guardar, cobrar funciona y los avisos explican el límite (RF-051)."""
    pagina.add_init_script(
        f"""Storage.prototype.{operacion} = () => {{ throw new Error("No disponible"); }};"""
    )
    abrir(pagina, servidor)
    apartado = _apartado(pagina)
    expect(apartado.get_by_text(_SIN_SOPORTE, exact=True)).to_be_visible()
    _cobrar(pagina, servidor)
    assert _cuerpos(servidor, "/api/cobros") == [
        {"monto": 2, "concepto": "", "duracion_segundos": 600}
    ]


@pytest.mark.only_browser("webkit")
@pytest.mark.parametrize(("standalone", "instalar"), [("false", True), ("undefined", False)])
def test_en_iphone_sin_instalar_se_muestran_los_pasos(
    pagina: Page, servidor: ServidorSimulado, standalone: str, instalar: bool
) -> None:
    """Solo iOS con standalone exactamente false muestra cómo instalar (RF-010)."""
    pagina.add_init_script(f"window.__standalone = {standalone};")
    abrir(pagina, servidor)
    apartado = _apartado(pagina)
    if instalar:
        expect(apartado.get_by_text(_PASOS_IPHONE, exact=True)).to_be_visible()
        expect(apartado.get_by_role("button", name=_ACTIVAR)).to_be_hidden()
    else:
        expect(apartado.get_by_role("button", name=_ACTIVAR)).to_be_visible()
        expect(apartado.get_by_text(_PASOS_IPHONE, exact=True)).to_be_hidden()
    assert pagina.evaluate("window.__permisos_pedidos") == 0


@pytest.mark.parametrize(
    "quitar",
    ["notificaciones", "push", "trabajador"],
)
def test_navegador_sin_notificaciones_avisa_que_solo_hay_aviso_en_pagina(
    pagina: Page, servidor: ServidorSimulado, quitar: str
) -> None:
    """Cualquiera de las tres API faltantes deja disponibles los avisos de la página (RF-011)."""
    pagina.add_init_script(f"window.__sin_{quitar} = true;")
    abrir(pagina, servidor)
    apartado = _apartado(pagina)
    expect(apartado.get_by_text(_SIN_SOPORTE, exact=True)).to_be_visible()
    expect(apartado.get_by_role("button", name=_ACTIVAR)).to_be_hidden()


@pytest.mark.parametrize(
    ("ajuste", "texto"),
    [
        ('window.__permiso_notificacion = "denied";', _BLOQUEADOS),
        ("window.__sin_notificaciones = true;", _SIN_SOPORTE),
    ],
    ids=["permiso-rechazado", "sin-notificaciones"],
)
def test_sin_notificaciones_un_cobro_completo_funciona_como_en_la_002(
    pagina: Page, servidor: ServidorSimulado, ajuste: str, texto: str
) -> None:
    """Aun con permiso rechazado o sin soporte, funciona monto, QR y pago (CE-009)."""
    pagina.add_init_script(ajuste)
    abrir(pagina, servidor)
    expect(_apartado(pagina).get_by_text(texto, exact=True)).to_be_visible()
    id_cobro = _cobrar(pagina, servidor)
    expect(pagina.locator('[data-prueba="qr"]')).to_be_visible()
    pagina.wait_for_function("() => window.__canales.some((canal) => canal.readyState === 1)")
    servidor.agregar_pago(id_cobro, 2)
    expect(pagina.get_by_text("Pago recibido", exact=True)).to_be_visible()
    assert pagina.evaluate("window.__permisos_pedidos") == 0


def test_el_permiso_solo_se_pide_al_tocar_activar_avisos(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El permiso queda sin pedir al abrir la web y al desplegar Avisos (RF-006, RF-007)."""
    pagina.add_init_script('window.__permiso_al_pedir = "denied";')
    abrir(pagina, servidor)
    apartado = _apartado(pagina)
    expect(apartado.get_by_text(_EXPLICACION, exact=True)).to_be_visible()
    assert pagina.evaluate("window.__permisos_pedidos") == 0
    assert not [ruta for _, ruta, _ in servidor.peticiones if ruta.startswith("/api/avisos/")]
    apartado.get_by_role("button", name=_ACTIVAR).click(timeout=2_000)
    expect(apartado.get_by_text(_BLOQUEADOS, exact=True)).to_be_visible()
    assert pagina.evaluate("window.__permisos_pedidos") == 1
    assert not [ruta for _, ruta, _ in servidor.peticiones if ruta.startswith("/api/avisos/")]


def test_al_aceptar_el_permiso_se_registra_la_suscripcion_y_se_ve_activados(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Usa la llave recibida y la suscripción que devuelve el navegador (RF-008, RF-013)."""
    llave = base64.urlsafe_b64encode(_LLAVE).decode().rstrip("=")
    servidor.responder_aviso("llave", 200, {"llave_publica": llave})
    pagina.add_init_script('window.__permiso_al_pedir = "granted";')
    abrir(pagina, servidor)
    apartado = _apartado(pagina)
    apartado.get_by_role("button", name=_ACTIVAR).click(timeout=2_000)
    expect(apartado.get_by_text(_ACTIVOS, exact=True)).to_be_visible()
    expect(apartado.get_by_role("button", name=_PROBAR)).to_be_visible()
    assert pagina.evaluate("window.__permisos_pedidos") == 1
    assert pagina.evaluate("window.__suscripciones_pedidas") == 1
    assert pagina.evaluate("window.__ultima_suscripcion") == {
        "userVisibleOnly": True,
        "applicationServerKey": list(_LLAVE),
    }
    peticiones = [(m, r) for m, r, _ in servidor.peticiones if r.startswith("/api/avisos/")]
    assert peticiones == [("GET", "/api/avisos/llave"), ("POST", "/api/avisos/suscripcion")]
    assert _cuerpos(servidor, "/api/avisos/suscripcion") == [
        {
            "dispositivo": pagina.evaluate("localStorage.getItem('pago_facil_dispositivo')"),
            "suscripcion": pagina.evaluate("window.__suscripcion.toJSON()"),
        }
    ]


@pytest.mark.parametrize("falla", ["llave", "navegador", "suscripcion"])
def test_si_falla_activar_avisos_muestra_el_texto_y_se_puede_cobrar(
    pagina: Page, servidor: ServidorSimulado, falla: str
) -> None:
    """Cubre fallos al pedir la llave, crear la suscripción y confirmarla (RF-008)."""
    pagina.add_init_script('window.__permiso_al_pedir = "granted";')
    if falla == "navegador":
        pagina.add_init_script("window.__error_suscripcion = true;")
    else:
        servidor.responder_aviso(falla, 503)
    abrir(pagina, servidor)
    apartado = _apartado(pagina)
    apartado.get_by_role("button", name=_ACTIVAR).click(timeout=2_000)
    expect(apartado.get_by_text(_ERROR_ACTIVAR, exact=True)).to_be_visible()
    expect(apartado.get_by_role("button", name=_PROBAR)).to_be_hidden()
    if falla == "llave":
        assert pagina.evaluate("window.__suscripciones_pedidas") == 0
    if falla != "suscripcion":
        assert not _cuerpos(servidor, "/api/avisos/suscripcion")
    _cobrar(pagina, servidor)


def _con_suscripcion(pagina: Page) -> None:
    pagina.add_init_script(
        """window.__permiso_notificacion = "granted";
        window.__suscripcion = {
          endpoint: "https://updates.push.services.mozilla.com/wpush/v2/prueba",
          keys: { p256dh: "c".repeat(87), auth: "d".repeat(22) },
        };"""
    )


def test_un_dispositivo_suscrito_confirma_su_registro_al_abrir(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Al iniciar confirma la suscripción existente, sin pedir llave ni permiso (RF-012)."""
    _con_suscripcion(pagina)
    with pagina.expect_response("**/api/avisos/suscripcion", timeout=3_000) as respuesta:
        abrir(pagina, servidor)
    assert respuesta.value.status == 200
    expect(_apartado(pagina).get_by_text(_ACTIVOS, exact=True)).to_be_visible()
    assert len(_cuerpos(servidor, "/api/avisos/suscripcion")) == 1
    assert not any(ruta == "/api/avisos/llave" for _, ruta, _ in servidor.peticiones)
    assert pagina.evaluate("[window.__permisos_pedidos, window.__suscripciones_pedidas]") == [0, 0]


def test_con_permiso_y_sin_suscripcion_se_vuelve_a_suscribir_sin_preguntar(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El intento al abrir es silencioso y el toque fallido muestra el error (QP-3)."""
    pagina.add_init_script('window.__permiso_notificacion = "granted";')
    servidor.responder_aviso("llave", 503)
    with pagina.expect_response("**/api/avisos/llave", timeout=3_000) as respuesta:
        abrir(pagina, servidor)
    assert respuesta.value.status == 503
    apartado = _apartado(pagina)
    activar = apartado.get_by_role("button", name=_ACTIVAR)
    mensaje = apartado.locator('[data-prueba="mensaje-avisos"]')
    expect(activar).to_be_visible()
    expect(activar).to_be_enabled()
    expect(mensaje).to_have_text("", timeout=2_000)
    expect(apartado.get_by_text(_ERROR_ACTIVAR, exact=True)).to_have_count(0)

    with pagina.expect_response("**/api/avisos/llave", timeout=3_000) as respuesta:
        activar.click()
    assert respuesta.value.status == 503
    expect(apartado.get_by_text(_ERROR_ACTIVAR, exact=True)).to_be_visible()
    expect(mensaje).to_have_text(_ERROR_ACTIVAR)

    servidor.responder_aviso("llave", 200)
    activar.click()
    expect(apartado.get_by_text(_ACTIVOS, exact=True)).to_be_visible()
    expect(mensaje).to_have_text("")
    assert pagina.evaluate("[window.__permisos_pedidos, window.__suscripciones_pedidas]") == [0, 1]
    assert len(_cuerpos(servidor, "/api/avisos/suscripcion")) == 1


def test_si_falla_la_confirmacion_al_abrir_solo_se_muestra_el_boton_para_reintentar(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Con una suscripción existente, el 503 al confirmar es silencioso (RF-012)."""
    _con_suscripcion(pagina)
    servidor.responder_aviso("suscripcion", 503)
    with pagina.expect_response("**/api/avisos/suscripcion", timeout=3_000) as respuesta:
        abrir(pagina, servidor)
    assert respuesta.value.status == 503
    apartado = _apartado(pagina)
    activar = apartado.get_by_role("button", name=_ACTIVAR)
    expect(activar).to_be_visible()
    expect(activar).to_be_enabled()
    expect(apartado.locator('[data-prueba="mensaje-avisos"]')).to_have_text("", timeout=2_000)
    expect(apartado.get_by_text(_ERROR_ACTIVAR, exact=True)).to_have_count(0)
    expect(apartado.get_by_text(_ACTIVOS, exact=True)).to_be_hidden()
    expect(apartado.get_by_role("button", name=_PROBAR)).to_be_hidden()

    servidor.responder_aviso("suscripcion", 200)
    with pagina.expect_response("**/api/avisos/suscripcion", timeout=3_000) as respuesta:
        activar.click()
    assert respuesta.value.status == 200
    expect(apartado.get_by_text(_ACTIVOS, exact=True)).to_be_visible()
    expect(apartado.get_by_role("button", name=_PROBAR)).to_be_visible()
    assert pagina.evaluate("[window.__permisos_pedidos, window.__suscripciones_pedidas]") == [0, 0]


def test_si_la_suscripcion_falla_al_abrir_solo_se_muestra_el_boton(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Si subscribe() rechaza al abrir, no muestra error hasta tocar el botón (RF-008, QP-3)."""
    pagina.add_init_script(
        """window.__permiso_notificacion = "granted";
        window.__error_suscripcion = true;"""
    )
    abrir(pagina, servidor)
    apartado = _apartado(pagina)
    activar = apartado.get_by_role("button", name=_ACTIVAR)
    mensaje = apartado.locator('[data-prueba="mensaje-avisos"]')
    expect(activar).to_be_visible()
    expect(activar).to_be_enabled()
    expect(mensaje).to_have_text("", timeout=2_000)
    expect(apartado.get_by_text(_ERROR_ACTIVAR, exact=True)).to_have_count(0)
    assert pagina.evaluate("window.__permisos_pedidos") == 0
    assert pagina.evaluate("window.__suscripciones_pedidas") == 1

    activar.click()
    expect(apartado.get_by_text(_ERROR_ACTIVAR, exact=True)).to_be_visible()
    expect(mensaje).to_have_text(_ERROR_ACTIVAR)

    pagina.evaluate("window.__error_suscripcion = false")
    activar.click()
    expect(apartado.get_by_text(_ACTIVOS, exact=True)).to_be_visible()
    expect(apartado.get_by_role("button", name=_PROBAR)).to_be_visible()
    expect(mensaje).to_have_text("")
    assert pagina.evaluate("window.__permisos_pedidos") == 0
    assert pagina.evaluate("window.__suscripciones_pedidas") == 3
    assert len(_cuerpos(servidor, "/api/avisos/suscripcion")) == 1


def test_con_permiso_y_sin_suscripcion_el_alta_automatica_funciona(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El permiso vigente permite dar de alta al abrir, sin ningún toque (QP-3)."""
    pagina.add_init_script('window.__permiso_notificacion = "granted";')
    with pagina.expect_response("**/api/avisos/suscripcion", timeout=3_000) as respuesta:
        abrir(pagina, servidor)
    assert respuesta.value.status == 200
    expect(_apartado(pagina).get_by_text(_ACTIVOS, exact=True)).to_be_visible()
    assert pagina.evaluate("[window.__permisos_pedidos, window.__suscripciones_pedidas]") == [0, 1]


def test_probar_aviso_muestra_el_mensaje_del_servidor(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """Muestra 404 y 429 como texto, y borra el error con el 202 (RF-014, RF-016, RF-077)."""
    _con_suscripcion(pagina)
    abrir(pagina, servidor)
    probar = _apartado(pagina).get_by_role("button", name=_PROBAR)
    avisos = [
        (404, "Activa los avisos de pago antes de probar"),
        (429, "Espera un minuto para volver a probar"),
        (503, "No se pudo mandar el aviso de prueba. Intenta de nuevo."),
        (429, '<b data-prueba="texto-insertado">Espera un minuto</b>'),
        (202, ""),
    ]
    anterior = ""
    for codigo, detalle in avisos:
        servidor.responder_aviso("prueba", codigo, {"detail": detalle} if detalle else None)
        with pagina.expect_response("**/api/avisos/prueba", timeout=3_000) as respuesta:
            probar.click(timeout=2_000)
        assert respuesta.value.status == codigo
        if detalle:
            expect(pagina.get_by_text(detalle, exact=True)).to_be_visible()
        if anterior:
            expect(pagina.get_by_text(anterior, exact=True)).to_be_hidden()
        anterior = detalle
    expect(pagina.locator('[data-prueba="texto-insertado"]')).to_have_count(0)
    assert _cuerpos(servidor, "/api/avisos/prueba") == [
        {"dispositivo": pagina.evaluate("localStorage.getItem('pago_facil_dispositivo')")}
    ] * len(avisos)


def test_los_controles_de_avisos_caben_en_320_px_y_tienen_nombre_accesible(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """El apartado plegable aparece debajo del teclado y se oculta al cobrar (RF-055)."""
    pagina.set_viewport_size({"width": 320, "height": 700})
    pagina.add_init_script('window.__permiso_al_pedir = "granted";')
    abrir(pagina, servidor)
    apartado = _apartado(pagina)
    expect(apartado.locator("summary")).to_have_accessible_name("Avisos")
    assert apartado.evaluate(
        """nodo => Boolean(document.querySelector(".teclas").compareDocumentPosition(nodo)
          & Node.DOCUMENT_POSITION_FOLLOWING)"""
    )
    boton = apartado.get_by_role("button", name=_ACTIVAR, exact=True)
    expect(boton).to_be_visible()
    boton.click()
    expect(apartado.get_by_role("button", name=_PROBAR, exact=True)).to_be_visible()
    assert pagina.evaluate("document.documentElement.scrollWidth <= 320")
    id_cobro = _cobrar(pagina, servidor)
    expect(apartado).to_be_hidden()
    servidor.agregar_pago(id_cobro, 2)
    expect(pagina.get_by_text("Pago recibido", exact=True)).to_be_visible()
    expect(apartado).to_be_hidden()


def test_servidor_de_avisos_rechaza_cuerpos_fuera_del_contrato(
    servidor: ServidorSimulado, pagina: Page
) -> None:
    """El simulado distingue campos inválidos de fallos programados (T034)."""
    abrir(pagina, servidor)
    dispositivo = "d" * 43
    suscripcion = {
        "endpoint": "https://fcm.googleapis.com/fcm/send/prueba",
        "keys": {"p256dh": "a" * 87, "auth": "b" * 22},
    }
    casos = [
        (
            "cobros",
            {"dispositivo": "d" * 42},
            "No se pudo identificar este dispositivo. Recarga la página.",
        ),
        ("avisos/prueba", {"dispositivo": 1}, "La solicitud no es válida"),
        (
            "avisos/prueba",
            {"dispositivo": dispositivo, "extra": "m" * 4096},
            "La solicitud no es válida",
        ),
    ]
    for suscripcion_mala in (
        {**suscripcion, "endpoint": "https://otro.example.test/envio"},
        {**suscripcion, "endpoint": "http://fcm.googleapis.com/envio"},
        {**suscripcion, "keys": {"p256dh": "a" * 86, "auth": "b" * 22}},
        {**suscripcion, "keys": {"p256dh": "a" * 87, "auth": "b" * 21 + "+"}},
    ):
        casos.append(
            (
                "avisos/suscripcion",
                {"dispositivo": dispositivo, "suscripcion": suscripcion_mala},
                "La suscripción no es válida",
            )
        )
    for ruta, cuerpo, detalle in casos:
        respuesta = pagina.request.post(f"{servidor.origen}/api/{ruta}", data=cuerpo)
        assert respuesta.status == 422
        assert respuesta.json() == {"detail": detalle}


def _ejecutar_trabajador(pagina: Page, programa: str, argumentos: dict[str, object]) -> object:
    logica = (_WEB / "js" / "sw_logica.js").read_text(encoding="utf-8")
    trabajador = (_WEB / "sw.js").read_text(encoding="utf-8")
    return pagina.evaluate(
        """
        async ({ pago, prueba, caso }) => {
          const llamadas = [];
          const oyentes = {};
          const ventanas = (caso.visibilidades || []).map((visibilityState, indice) => ({
            visibilityState,
            async focus() { llamadas.push(["enfocar", indice]); return this; },
            postMessage(datos) { llamadas.push(["mensaje", indice, datos]); },
          }));
          const self = {
            addEventListener: (nombre, funcion) => { oyentes[nombre] = funcion; },
            clients: {
              async matchAll(opciones) { llamadas.push(["buscar", opciones]); return ventanas; },
              async openWindow(url) { llamadas.push(["abrir", url]); },
            },
            registration: {
              async showNotification(titulo, opciones) {
                llamadas.push(["mostrar", titulo, opciones]);
              },
            },
          };
          function importScripts() {
        """
        + logica
        + """
          }
        """
        + trabajador
        + programa
        + "}",
        {"pago": _PAGO, "prueba": _PRUEBA, "caso": argumentos},
    )


@pytest.mark.only_browser("chromium")
def test_con_ventana_a_la_vista_la_notificacion_es_silenciosa(pagina: Page) -> None:
    """La visibilidad se traduce a silent, en las dos direcciones (RF-031)."""
    assert _ejecutar_trabajador(
        pagina,
        """return [true, false].map(
          visible => self.opciones_de_notificacion(pago, visible).silent);""",
        {},
    ) == [True, False]


@pytest.mark.only_browser("chromium")
def test_el_tag_identifica_el_pago_por_cobro_y_numero(pagina: Page) -> None:
    """Los distintos pagos tienen su propio tag y la prueba tiene uno fijo (QP-1, QP-7)."""
    assert _ejecutar_trabajador(
        pagina,
        """return [pago, {...pago, numero: 3}, {...pago, cobro_id: "otro"}, prueba].map(
          mensaje => self.opciones_de_notificacion(mensaje, false).tag);""",
        {},
    ) == ["pago-abc123-2", "pago-abc123-3", "pago-otro-2", "prueba"]


@pytest.mark.only_browser("chromium")
def test_el_aviso_de_prueba_vuelve_a_sonar_con_el_mismo_tag(pagina: Page) -> None:
    """La prueba pide otro aviso del sistema cuando reemplaza la anterior (QP-7)."""
    assert _ejecutar_trabajador(
        pagina,
        """return [prueba, pago].map(
          mensaje => self.opciones_de_notificacion(mensaje, false).renotify);""",
        {},
    ) == [True, False]


@pytest.mark.only_browser("chromium")
def test_la_busqueda_de_ventanas_incluye_las_no_controladas(pagina: Page) -> None:
    """La constante incluye páginas que aún no controla el trabajador (QP-7)."""
    assert _ejecutar_trabajador(pagina, "return self.OPCIONES_DE_BUSQUEDA;", {}) == {
        "type": "window",
        "includeUncontrolled": True,
    }


@pytest.mark.only_browser("chromium")
def test_la_url_al_tocar_lleva_cobro_y_numero(pagina: Page) -> None:
    """La URL contiene los datos públicos del pago y la prueba abre la raíz (QP-1)."""
    assert _ejecutar_trabajador(pagina, "return [pago, prueba].map(self.url_al_tocar);", {}) == [
        "/?cobro=abc123&pago=2",
        "/",
    ]


@pytest.mark.only_browser("chromium")
def test_notificado_solo_se_manda_sin_ventana_a_la_vista(pagina: Page) -> None:
    """El aviso de prueba y el pago a la vista no se marcan como notificados (QT-1)."""
    resultados = _ejecutar_trabajador(
        pagina,
        """return [pago, prueba].flatMap(mensaje => [true, false].map(
          visible => self.mensaje_para_ventanas(mensaje, visible)));""",
        {},
    )
    notificado = {"tipo": "notificado", "cobro_id": "abc123", "numero": 2}
    assert resultados == [None, notificado, None, None]


@pytest.mark.only_browser("chromium")
@pytest.mark.parametrize(
    ("tipo", "ventanas", "silenciosa", "mensajes"),
    [
        ("pago", [], False, []),
        ("pago", ["hidden", "hidden"], False, [0, 1]),
        ("pago", ["hidden", "visible"], True, []),
        ("prueba", ["hidden"], False, []),
        ("prueba", ["visible"], True, []),
    ],
    ids=["sin-ventanas", "ocultas", "una-visible", "prueba-oculta", "prueba-visible"],
)
def test_el_trabajador_siempre_muestra_una_notificacion(
    pagina: Page, tipo: str, ventanas: list[str], silenciosa: bool, mensajes: list[int]
) -> None:
    """El manejador muestra en waitUntil y avisa a las ventanas según visibilidad (RF-031)."""
    resultado = _ejecutar_trabajador(
        pagina,
        """
          const mensaje = caso.tipo === "pago" ? pago : prueba;
          let pendiente;
          if (!oyentes.push) return { registrado: false };
          oyentes.push({
            data: { json: () => mensaje },
            waitUntil: promesa => { pendiente = promesa; },
          });
          if (!pendiente || typeof pendiente.then !== "function") return { espera: false };
          await pendiente;
          return { llamadas };
        """,
        {"tipo": tipo, "visibilidades": ventanas},
    )
    assert resultado != {"registrado": False}, "sw.js no registra el manejador de push"
    assert resultado != {"espera": False}, "el manejador no entrega la promesa a waitUntil"
    buscar, mostrar, *enviados = resultado["llamadas"]
    assert buscar == ["buscar", {"type": "window", "includeUncontrolled": True}]
    es_pago = tipo == "pago"
    mensaje = _PAGO if es_pago else _PRUEBA
    assert mostrar[:2] == ["mostrar", mensaje["titulo"]]
    opciones = mostrar[2]
    assert opciones["body"] == mensaje["cuerpo"]
    assert opciones["tag"] == ("pago-abc123-2" if es_pago else "prueba")
    assert opciones["icon"] in ("/iconos/icono-192.png", "/iconos/icono-512.png")
    assert opciones["badge"] == "/iconos/insignia-96.png"
    assert opciones["silent"] is silenciosa
    assert opciones["renotify"] is not es_pago
    assert opciones["data"]["tipo"] == tipo
    if es_pago:
        assert opciones["data"]["cobro_id"] == "abc123"
        assert opciones["data"]["numero"] == 2
    else:
        assert "cobro_id" not in opciones["data"] and "numero" not in opciones["data"]
    assert enviados == [
        ["mensaje", indice, {"tipo": "notificado", "cobro_id": "abc123", "numero": 2}]
        for indice in mensajes
    ]


@pytest.mark.only_browser("chromium")
@pytest.mark.parametrize("tipo", ["pago", "prueba"])
@pytest.mark.parametrize("ventana", [True, False])
def test_tocar_notificacion_cierra_y_enfoca_o_abre_la_ventana(
    pagina: Page, tipo: str, ventana: bool
) -> None:
    """Prueba el click de pago y de prueba, con y sin ventana abierta (RF-032)."""
    resultado = _ejecutar_trabajador(
        pagina,
        """
          let pendiente;
          if (!oyentes.notificationclick) return { registrado: false };
          oyentes.notificationclick({
            notification: {
              data: caso.tipo === "pago" ? pago : prueba,
              close: () => llamadas.push(["cerrar"]),
            },
            waitUntil: promesa => { pendiente = promesa; },
          });
          if (!pendiente || typeof pendiente.then !== "function") return { espera: false };
          await pendiente;
          return { llamadas };
        """,
        {"tipo": tipo, "visibilidades": ["hidden"] if ventana else []},
    )
    assert resultado != {"registrado": False}, "sw.js no registra notificationclick"
    assert resultado != {"espera": False}, "el click no entrega su promesa a waitUntil"
    cerrar, buscar, *resto = resultado["llamadas"]
    assert cerrar == ["cerrar"]
    assert buscar == ["buscar", {"type": "window", "includeUncontrolled": True}]
    if ventana:
        esperado = [["enfocar", 0]]
        if tipo == "pago":
            esperado.append(
                ["mensaje", 0, {"tipo": "abrir_pago", "cobro_id": "abc123", "numero": 2}]
            )
    else:
        esperado = [["abrir", "/?cobro=abc123&pago=2" if tipo == "pago" else "/"]]
    assert resto == esperado


@pytest.mark.only_browser("chromium")
def test_las_rutas_de_avisos_devuelven_el_detalle_del_servidor(
    pagina: Page, servidor: ServidorSimulado
) -> None:
    """La capa de API conserva el detalle de los tres errores (spec 005, T037)."""
    servidor.responder_aviso("llave", 503)
    servidor.responder_aviso("suscripcion", 429)
    servidor.responder_aviso("prueba", 404)
    abrir(pagina, servidor)
    resultado = pagina.evaluate(
        """async () => {
          const api = await import("/js/servidor.js");
          const dispositivo = "d".repeat(43);
          const suscripcion = {
            endpoint: "https://fcm.googleapis.com/fcm/send/prueba",
            keys: { p256dh: "a".repeat(87), auth: "b".repeat(22) },
          };
          const cobro = await api.crear_cobro(2, "Tacos", 600, dispositivo);
          return {
            llave: await api.pedir_llave(),
            suscripcion: await api.mandar_suscripcion(dispositivo, suscripcion),
            prueba: await api.pedir_prueba(dispositivo),
            cobro: Boolean(cobro.cobro),
          };
        }"""
    )
    assert resultado == {
        "llave": {"mensaje": "Los avisos de pago no están configurados en el servidor"},
        "suscripcion": {"mensaje": "Demasiados intentos. Espera un minuto."},
        "prueba": {"mensaje": "Activa los avisos de pago antes de probar"},
        "cobro": True,
    }
    assert _cuerpos(servidor, "/api/cobros")[0]["dispositivo"] == "d" * 43
