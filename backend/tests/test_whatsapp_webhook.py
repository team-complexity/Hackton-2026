"""Verificación, firma, respuestas y estados del webhook de Meta (spec 007, T043)."""

import hashlib
import hmac
import json
from collections.abc import Callable
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.almacen import ErrorDeAlmacen
from app.config import Configuracion
from app.eventos import Difusor
from app.reloj import RelojFalso
from tests.conftest import CELULAR_FICTICIO, MetaSimulado

RUTA = "/webhooks/whatsapp"
RESPUESTA_FIJA = (
    "Hola. Este número envía los cobros de los negocios que usan PAGO FÁCIL. "
    "Si tienes una duda sobre un cobro, escríbele directo al negocio."
)


def _verificar(cliente: TestClient, token: str, modo: str = "subscribe") -> httpx.Response:
    return cliente.get(
        RUTA, params={"hub.mode": modo, "hub.verify_token": token, "hub.challenge": "007"}
    )


def _mensaje(reloj: RelojFalso, indice: int = 0, **cambios: object) -> dict:
    return {
        "from": f"52{CELULAR_FICTICIO}",
        "id": f"wamid.entrada{indice}",
        "timestamp": str(int(reloj.ahora())),
        "type": "text",
        "text": {"body": "hola"},
        **cambios,
    }


def _enviar(cliente: TestClient, config: Configuracion, **valor: list[dict]) -> httpx.Response:
    cuerpo = json.dumps({"entry": [{"changes": [{"value": valor}]}]}).encode()
    secreto = config.whatsapp_app_secret.get_secret_value().encode()
    firma = hmac.new(secreto, cuerpo, hashlib.sha256).hexdigest()
    return cliente.post(RUTA, content=cuerpo, headers={"X-Hub-Signature-256": f"sha256={firma}"})


def test_meta_verifica_el_webhook_con_el_token_correcto(
    cliente_meta: TestClient, configuracion_meta: Configuracion
) -> None:
    respuesta = _verificar(
        cliente_meta, configuracion_meta.whatsapp_verify_token.get_secret_value()
    )
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("text/plain")
    assert respuesta.text == "007"


@pytest.mark.parametrize("caso", ["incorrecto", "sin configurar", "otro modo", "no ASCII"])
def test_un_token_incorrecto_se_rechaza(
    abrir_con_meta: Callable[..., TestClient], configuracion_meta: Configuracion, caso: str
) -> None:
    config = configuracion_meta
    token = config.whatsapp_verify_token.get_secret_value()
    modo = "subscribe"
    if caso == "sin configurar":
        config = config.model_copy(update={"whatsapp_verify_token": SecretStr("")})
        token = ""
    elif caso == "otro modo":
        modo = "otro"
    elif caso == "no ASCII":
        token = "inválido"
    else:
        token = "incorrecto"
    with abrir_con_meta(config) as cliente:
        respuesta = _verificar(cliente, token, modo)
    assert respuesta.status_code == 403
    assert respuesta.content == b""


@pytest.mark.parametrize("firma", [None, "mal formada", "sha256=" + "0" * 64])
def test_un_aviso_de_whatsapp_sin_firma_se_rechaza_sin_leerlo(
    cliente_meta: TestClient, meta: MetaSimulado, firma: str | None
) -> None:
    encabezados = {} if firma is None else {"X-Hub-Signature-256": firma}
    respuesta = cliente_meta.post(RUTA, content=b"no es JSON", headers=encabezados)
    assert respuesta.status_code == 401
    assert not meta.mensajes


@pytest.mark.parametrize("tipo", ["text", "audio", "image", "location"])
def test_un_mensaje_recibe_la_respuesta_fija(
    cliente_meta: TestClient,
    configuracion_meta: Configuracion,
    reloj: RelojFalso,
    meta: MetaSimulado,
    tipo: str,
) -> None:
    mensaje = _mensaje(reloj, type=tipo)
    if tipo != "text":
        del mensaje["text"]
        mensaje[tipo] = {"id": "medio-ficticio"}
    respuesta = _enviar(cliente_meta, configuracion_meta, messages=[mensaje])
    assert respuesta.status_code == 200
    (salida,) = meta.mensajes
    assert salida["type"] == "text"
    assert salida["text"]["body"] == RESPUESTA_FIJA


def test_un_mensaje_reenviado_se_contesta_una_vez(
    cliente_meta: TestClient,
    configuracion_meta: Configuracion,
    reloj: RelojFalso,
    meta: MetaSimulado,
) -> None:
    mensaje = _mensaje(reloj)
    assert _enviar(cliente_meta, configuracion_meta, messages=[mensaje, mensaje]).status_code == 200
    assert _enviar(cliente_meta, configuracion_meta, messages=[mensaje]).status_code == 200
    assert len(meta.mensajes) == 1
    assert cliente_meta.app.state.almacen.datos.avisos[mensaje["id"]] == "whatsapp.mensaje"


def test_se_guarda_la_hora_del_ultimo_mensaje(
    cliente_meta: TestClient, configuracion_meta: Configuracion, reloj: RelojFalso
) -> None:
    anterior = int(reloj.ahora()) - 60
    lote = [_mensaje(reloj), _mensaje(reloj, 1, timestamp=str(anterior))]
    assert _enviar(cliente_meta, configuracion_meta, messages=lote).status_code == 200
    assert (
        cliente_meta.portal.call(cliente_meta.app.state.almacen.ultimo_mensaje, CELULAR_FICTICIO)
        == reloj.ahora()
    )


def test_el_mensaje_21_del_minuto_no_se_contesta(
    cliente_meta: TestClient,
    configuracion_meta: Configuracion,
    reloj: RelojFalso,
    meta: MetaSimulado,
) -> None:
    mensajes = [_mensaje(reloj, indice) for indice in range(21)]
    mensajes.append(_mensaje(reloj, 21, **{"from": "525512345678"}))
    assert _enviar(cliente_meta, configuracion_meta, messages=mensajes).status_code == 200
    assert len([m for m in meta.mensajes if m["to"] == f"52{CELULAR_FICTICIO}"]) == 20
    assert meta.mensajes[-1]["to"] == "525512345678"
    reloj.avanzar(60)
    assert (
        _enviar(cliente_meta, configuracion_meta, messages=[_mensaje(reloj, 22)]).status_code == 200
    )
    assert meta.mensajes[-1]["to"] == f"52{CELULAR_FICTICIO}"
    assert len(meta.mensajes) == 22


def test_un_mensaje_largo_se_recorta_a_1000(
    cliente_meta: TestClient,
    configuracion_meta: Configuracion,
    reloj: RelojFalso,
    meta: MetaSimulado,
    caplog: pytest.LogCaptureFixture,
) -> None:
    texto = "<script>" + "a" * 1200 + "entrada-privada-ficticia"
    entrada = _mensaje(reloj, text={"body": texto})
    assert _enviar(cliente_meta, configuracion_meta, messages=[entrada]).status_code == 200
    assert meta.mensajes[0]["text"]["body"] == RESPUESTA_FIJA
    assert texto[:1000] not in caplog.text
    assert "entrada-privada-ficticia" not in caplog.text

    from app.whatsapp import interpretar_mensaje

    assert interpretar_mensaje(entrada).texto == texto[:1000]


def test_un_wa_id_con_521_se_normaliza_a_10_digitos(
    cliente_meta: TestClient,
    configuracion_meta: Configuracion,
    reloj: RelojFalso,
    meta: MetaSimulado,
) -> None:
    mensaje = _mensaje(reloj, **{"from": f"521{CELULAR_FICTICIO}"})
    assert _enviar(cliente_meta, configuracion_meta, messages=[mensaje]).status_code == 200
    assert meta.mensajes[0]["to"] == f"52{CELULAR_FICTICIO}"
    assert (
        cliente_meta.portal.call(cliente_meta.app.state.almacen.ultimo_mensaje, CELULAR_FICTICIO)
        == reloj.ahora()
    )


@pytest.mark.parametrize("campo", ["aviso", "confirmacion"])
def test_un_estado_failed_de_meta_marca_el_aviso_como_no_llego(
    cliente_meta: TestClient,
    configuracion_meta: Configuracion,
    reloj: RelojFalso,
    monkeypatch: pytest.MonkeyPatch,
    campo: str,
) -> None:
    eventos = []
    monkeypatch.setattr(Difusor, "publicar", lambda _, *datos: eventos.append(datos))
    repositorio = cliente_meta.app.state.cobros
    cobro = repositorio.nuevo(
        Decimal("1.50"),
        "Pastel",
        600,
        reloj.ahora(),
        canal="celular",
        celular=CELULAR_FICTICIO,
        avisar_whatsapp=True,
    )
    setattr(cobro, f"whatsapp_{campo}", "enviado")
    setattr(cobro, f"whatsapp_{campo}_id", "wamid.salida")
    cliente_meta.portal.call(repositorio.guardar_nuevo, cobro)
    estados = [
        {"id": "wamid.salida", "status": "delivered"},
        {"id": "wamid.desconocido", "status": "failed"},
        {"id": "wamid.salida", "status": "failed"},
        {"id": "wamid.salida", "status": "failed"},
    ]
    assert _enviar(cliente_meta, configuracion_meta, statuses=estados).status_code == 200
    assert getattr(cobro, f"whatsapp_{campo}") == "no_llego"
    assert eventos == [(cobro.id, "whatsapp", cobro.publico())]


@pytest.mark.parametrize("operacion", ["guardar_contacto", "guardar_aviso"])
def test_la_base_caida_responde_503_sin_marcar_los_mensajes(
    cliente_meta: TestClient,
    configuracion_meta: Configuracion,
    reloj: RelojFalso,
    meta: MetaSimulado,
    monkeypatch: pytest.MonkeyPatch,
    operacion: str,
) -> None:
    almacen = cliente_meta.app.state.almacen
    entrada = _mensaje(reloj)

    async def fallar(*_argumentos: object) -> None:
        raise ErrorDeAlmacen("guardar mensaje", "FallaFicticia")

    with monkeypatch.context() as parche:
        parche.setattr(almacen, operacion, fallar, raising=False)
        assert _enviar(cliente_meta, configuracion_meta, messages=[entrada]).status_code == 503
    assert not cliente_meta.portal.call(almacen.aviso_visto, entrada["id"])
    assert not meta.mensajes
    assert _enviar(cliente_meta, configuracion_meta, messages=[entrada]).status_code == 200
    assert len(meta.mensajes) == 1


def test_si_falla_la_respuesta_fija_el_lote_igual_responde_200(
    cliente_meta: TestClient,
    configuracion_meta: Configuracion,
    reloj: RelojFalso,
    meta: MetaSimulado,
) -> None:
    meta.tiempo_agotado = True
    mensajes = [_mensaje(reloj), _mensaje(reloj, 1)]
    assert _enviar(cliente_meta, configuracion_meta, messages=mensajes).status_code == 200
    assert _enviar(cliente_meta, configuracion_meta, messages=mensajes).status_code == 200
    assert len(meta.mensajes) == 2
