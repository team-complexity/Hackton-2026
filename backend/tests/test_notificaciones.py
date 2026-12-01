"""Pruebas de las llaves VAPID y del script que las escribe (spec 005, RF-047).

Las llaves las genera la propia prueba o el script sobre un archivo temporal.
Nunca se leen de ``backend/.env``.
"""

import base64
import hashlib
import importlib
import importlib.util
import json
import logging
import os
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.almacen import AlmacenEnMemoria, ErrorDeAlmacen, ErrorDeDatos, Suscripcion
from app.cobros import Cobro, Pago
from app.config import Configuracion
from app.eventos import Difusor
from app.main import crear_app
from app.pey import ClientePey
from app.reloj import RelojFalso
from app.respaldo import ConsultaDeRespaldo
from tests.conftest import (
    BASE_PEY_DE_PRUEBA,
    LLAVE_FALSA,
    SECRETO_FALSO,
    PeySimulado,
    autenticar_de_prueba,
    enviar_aviso,
    pago,
)

PRIVADA_FICTICIA = "llave-privada-ficticia-que-no-debe-verse"
PUBLICA_FICTICIA = "b" * 87


def _configuracion(**cambios: object) -> Configuracion:
    """Configuración de prueba, sin archivo ``.env`` (spec 005, RF-047)."""
    datos: dict[str, object] = {
        "_env_file": None,
        "vapid_llave_privada": PRIVADA_FICTICIA,
        "vapid_llave_publica": PUBLICA_FICTICIA,
        "vapid_contacto": "mailto:prueba@ejemplo.test",
    }
    datos.update(cambios)
    return Configuracion(**datos)


def _cargar_script():
    """Carga ``generar_llaves_vapid`` desde su archivo (spec 005, RF-047)."""
    ruta = Path(__file__).resolve().parents[1] / "scripts" / "generar_llaves_vapid.py"
    spec = importlib.util.spec_from_file_location("generar_llaves_vapid", ruta)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _variables(ruta: Path) -> dict[str, str]:
    valores: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        nombre, valor = linea.split("=", 1)
        valores[nombre] = valor
    return valores


def _decodificar(texto: str) -> bytes:
    relleno = "=" * (-len(texto) % 4)
    return base64.urlsafe_b64decode(texto + relleno)


def test_los_avisos_quedan_activos_solo_con_las_tres_variables() -> None:
    """Sin alguna de las tres variables, los avisos quedan apagados (spec 005, RF-047)."""
    assert Configuracion(_env_file=None).avisos_activos is False
    assert _configuracion(vapid_llave_privada="").avisos_activos is False
    assert _configuracion(vapid_llave_publica="").avisos_activos is False
    assert _configuracion(vapid_contacto="").avisos_activos is False
    assert _configuracion().avisos_activos is True


def test_un_contacto_vapid_sin_mailto_ni_https_apaga_los_avisos() -> None:
    """El contacto tiene que empezar por mailto: o https: (spec 005, RF-047, QP-8)."""
    assert _configuracion(vapid_contacto="hugo@ejemplo.test").avisos_activos is False
    assert _configuracion(vapid_contacto="http://x").avisos_activos is False
    assert _configuracion(vapid_contacto="mailto:prueba@ejemplo.test").avisos_activos is True
    assert _configuracion(vapid_contacto="https://ejemplo.test").avisos_activos is True


def test_la_llave_privada_no_sale_en_repr() -> None:
    """La privada es ``SecretStr`` y no aparece en ``repr`` (spec 005, RF-047)."""
    config = _configuracion()
    assert isinstance(config.vapid_llave_privada, SecretStr)
    assert config.vapid_llave_privada.get_secret_value() == PRIVADA_FICTICIA
    assert PRIVADA_FICTICIA not in repr(config)


def test_el_script_escribe_las_llaves_sin_imprimir_la_privada(tmp_path: Path, capsys) -> None:
    """El script escribe las dos variables y no imprime la privada (spec 005, RF-047)."""
    ruta = tmp_path / ".env"
    codigo = _cargar_script().main(["--archivo", str(ruta)])
    assert codigo == 0
    valores = _variables(ruta)
    privada = valores["VAPID_LLAVE_PRIVADA"]
    publica = valores["VAPID_LLAVE_PUBLICA"]
    assert privada
    assert publica
    salida = capsys.readouterr()
    assert salida.out.strip() == f"Llaves VAPID escritas en {ruta}"
    assert salida.err == ""
    assert privada not in salida.out
    assert privada not in salida.err


def test_el_script_no_pisa_llaves_sin_reemplazar(tmp_path: Path, capsys) -> None:
    """Con llaves ya escritas sale con error; ``--reemplazar`` las cambia (spec 005, RF-047)."""
    ruta = tmp_path / ".env"
    original = (
        "OTRA=sigue\n"
        "VAPID_LLAVE_PRIVADA=privada-vieja\n"
        "VAPID_CONTACTO=mailto:prueba@ejemplo.test\n"
        "VAPID_LLAVE_PUBLICA=publica-vieja\n"
    )
    ruta.write_text(original, encoding="utf-8")
    codigo = _cargar_script().main(["--archivo", str(ruta)])
    assert codigo != 0
    assert ruta.read_text(encoding="utf-8") == original
    salida = capsys.readouterr()
    assert "privada-vieja" not in salida.out
    assert "privada-vieja" not in salida.err

    codigo = _cargar_script().main(["--archivo", str(ruta), "--reemplazar"])
    assert codigo == 0
    texto = ruta.read_text(encoding="utf-8")
    assert "OTRA=sigue" in texto
    assert "VAPID_CONTACTO=mailto:prueba@ejemplo.test" in texto
    assert "privada-vieja" not in texto
    assert "publica-vieja" not in texto
    valores = _variables(ruta)
    assert valores["VAPID_LLAVE_PRIVADA"]
    assert valores["VAPID_LLAVE_PUBLICA"]
    salida = capsys.readouterr()
    assert valores["VAPID_LLAVE_PRIVADA"] not in salida.out
    assert valores["VAPID_LLAVE_PRIVADA"] not in salida.err


def test_la_llave_privada_en_base64url_firma_y_se_verifica(tmp_path: Path, capsys) -> None:
    """La privada son 32 bytes y la pública 65; el JWT se verifica con la pública (QP-8)."""
    from py_vapid import Vapid
    from py_vapid.jwt import decode

    ruta = tmp_path / ".env"
    assert _cargar_script().main(["--archivo", str(ruta)]) == 0
    capsys.readouterr()
    valores = _variables(ruta)
    privada = valores["VAPID_LLAVE_PRIVADA"]
    publica = valores["VAPID_LLAVE_PUBLICA"]
    assert len(privada) == 43
    assert len(_decodificar(privada)) == 32
    assert "=" not in privada
    publica_bytes = _decodificar(publica)
    assert len(publica) == 87
    assert len(publica_bytes) == 65
    assert publica_bytes[0] == 0x04
    assert "=" not in publica

    vapid = Vapid.from_raw(privada.encode("ascii"))
    firmado = vapid.sign(
        {
            "aud": "https://ejemplo.test",
            "exp": 1_800_000_000,
            "sub": "mailto:prueba@ejemplo.test",
        }
    )
    token = firmado["Authorization"].split(" ", 1)[1].split(",", 1)[0].removeprefix("t=")
    assert decode(token, publica)["aud"] == "https://ejemplo.test"
    assert privada not in firmado["Authorization"]


def _notificaciones():
    """El módulo de F2. Falla mientras no exista (spec 005, T014)."""
    return importlib.import_module("app.notificaciones")


def _cobro_pago(
    monto: Decimal | None,
    concepto: str,
    recibido: Decimal,
    pagado_en: int,
    *,
    base: Decimal | None = None,
) -> tuple[Cobro, Pago]:
    reloj = RelojFalso(inicio=pagado_en)
    cobro = Cobro(
        id="cobro-prueba",
        monto=monto,
        concepto=concepto,
        num_ref="1234567",
        creado_en=pagado_en,
        expira_en=pagado_en + 600,
        fin_ventana=pagado_en + 1200,
        reloj=reloj,
    )
    pago = Pago(
        transaccion_id="tx-secreta",
        numero=1,
        monto_recibido=recibido,
        monto_base=base,
        pagado_en=pagado_en,
        fuente="aviso",
        monto_del_cobro=monto,
    )
    return cobro, pago


PAGADO_UTC = int(datetime(2026, 11, 29, 18, 41, tzinfo=UTC).timestamp())


def test_texto_de_pago_con_miles_concepto_dia_y_hora_de_mexico() -> None:
    """$1,250.50 con concepto, en hora de México (spec 005, RF-026, R-8)."""
    texto = _notificaciones().texto_de_pago
    cobro, pago = _cobro_pago(Decimal("1250.50"), "Tacos", Decimal("1250.50"), PAGADO_UTC)
    titulo, cuerpo = texto(cobro, pago)
    assert titulo == "PAGO FÁCIL"
    assert cuerpo == "Recibiste $1,250.50 · Tacos · 29 nov · 12:41"


def test_texto_de_pago_sin_concepto() -> None:
    """Sin concepto no queda un hueco entre el monto y la fecha (spec 005, RF-026)."""
    texto = _notificaciones().texto_de_pago
    cobro, pago = _cobro_pago(Decimal("150"), "", Decimal("150"), PAGADO_UTC)
    _titulo, cuerpo = texto(cobro, pago)
    assert cuerpo == "Recibiste $150.00 · 29 nov · 12:41"


def test_texto_de_pago_con_monto_distinto() -> None:
    """El monto distinto lleva Pediste; el de monto libre, no (spec 005, RF-030)."""
    texto = _notificaciones().texto_de_pago
    cobro, pago = _cobro_pago(Decimal("25.50"), "Refresco", Decimal("20"), PAGADO_UTC)
    assert texto(cobro, pago)[1].endswith(" · Pediste $25.50")
    libre, pago_libre = _cobro_pago(None, "Libre", Decimal("20"), PAGADO_UTC)
    assert "Pediste" not in texto(libre, pago_libre)[1]


def test_los_meses_salen_de_la_tabla_en_espanol() -> None:
    """Los doce meses salen de la tabla, no del locale (spec 005, R-8)."""
    texto = _notificaciones().texto_de_pago
    meses = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
    for numero, nombre in enumerate(meses, start=1):
        pagado = int(datetime(2026, numero, 15, 18, 0, tzinfo=UTC).timestamp())
        cobro, pago = _cobro_pago(Decimal("1"), "Tacos", Decimal("1"), pagado)
        assert f"15 {nombre} · 12:00" in texto(cobro, pago)[1]


def test_texto_de_pago_sin_datos_de_quien_paga() -> None:
    """Nombre, CLABE y banco ficticios no entran al texto (spec 005, CE-008, RF-029)."""
    texto = _notificaciones().texto_de_pago
    cobro, pago = _cobro_pago(Decimal("10"), "Tacos", Decimal("10"), PAGADO_UTC)
    titulo, cuerpo = texto(cobro, pago)
    for dato in ("Nombre Falso", "CLABE-FALSA", "Banco Falso"):
        assert dato not in titulo
        assert dato not in cuerpo


def test_el_concepto_va_como_texto() -> None:
    """El concepto no se interpreta como HTML (spec 005, RF-028)."""
    texto = _notificaciones().texto_de_pago
    concepto = "<script>alert(1)</script>"
    cobro, pago = _cobro_pago(Decimal("1"), concepto, Decimal("1"), PAGADO_UTC)
    assert concepto in texto(cobro, pago)[1]


def test_el_mensaje_de_pago_lleva_cobro_y_numero_sin_transaccion() -> None:
    """El mensaje público no lleva el transactionId (spec 005, QP-1)."""
    modulo = _notificaciones()
    cobro, pago = _cobro_pago(Decimal("10"), "Tacos", Decimal("10"), PAGADO_UTC)
    mensaje = modulo.mensaje_de_pago(cobro, pago)
    assert set(mensaje) == {"tipo", "titulo", "cuerpo", "cobro_id", "numero"}
    assert mensaje["tipo"] == "pago"
    assert mensaje["cobro_id"] == cobro.id
    assert mensaje["numero"] == 1
    assert "tx-secreta" not in json.dumps(mensaje)


def test_el_mensaje_de_prueba_no_tiene_monto_ni_recibiste() -> None:
    """El aviso de prueba no habla de un pago (spec 005, RF-015)."""
    mensaje = _notificaciones().mensaje_de_prueba()
    assert mensaje == {
        "tipo": "prueba",
        "titulo": "PAGO FÁCIL",
        "cuerpo": "Aviso de prueba: así te avisaremos cuando te paguen",
    }
    assert "cobro_id" not in mensaje
    assert "numero" not in mensaje
    assert "Recibiste" not in mensaje["cuerpo"]


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def _par_vapid() -> tuple[str, str]:
    clave = ec.generate_private_key(ec.SECP256R1())
    privada = clave.private_numbers().private_value.to_bytes(32, "big")
    publica = clave.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    return _b64(privada), _b64(publica)


def _suscripcion_navegador(endpoint: str) -> tuple[ec.EllipticCurvePrivateKey, bytes, Suscripcion]:
    clave = ec.generate_private_key(ec.SECP256R1())
    publica = clave.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    auth = os.urandom(16)
    suscripcion = Suscripcion(
        dispositivo_hash="ab" * 32,
        endpoint=endpoint,
        p256dh=_b64(publica),
        auth=_b64(auth),
        creado_en=0,
        confirmado_en=0,
    )
    return clave, auth, suscripcion


def _claims(autorizacion: str) -> dict:
    token = autorizacion.split(" ", 1)[1].split(",", 1)[0].removeprefix("t=")
    carga = token.split(".")[1]
    relleno = "=" * (-len(carga) % 4)
    return json.loads(base64.urlsafe_b64decode(carga + relleno))


@pytest.mark.asyncio
async def test_el_mensaje_va_cifrado_con_los_encabezados_del_contrato() -> None:
    """Cifrado aes128gcm y JWT VAPID con aud, exp y sub (spec 005, RF-023, RF-047)."""
    import http_ece

    modulo = _notificaciones()
    privada, _publica = _par_vapid()
    endpoint = "https://fcm.googleapis.com/fcm/send/prueba"
    clave, auth, suscripcion = _suscripcion_navegador(endpoint)
    servicio = ServicioPush(RelojFalso(inicio=0))
    cliente = httpx.AsyncClient(transport=httpx.MockTransport(servicio))
    mensajero = modulo.Mensajero(privada, "mailto:prueba@ejemplo.test", cliente)
    ahora = 1_800_000_000
    mensaje = {"tipo": "pago", "titulo": "PAGO FÁCIL", "cuerpo": "Recibiste $1.00", "numero": 1}
    clase = await mensajero.enviar(suscripcion, mensaje, ahora)
    assert clase == "mandada"
    peticion = servicio.peticiones[0]
    assert peticion.headers["content-encoding"] == "aes128gcm"
    assert peticion.headers["ttl"] == "86400"
    assert peticion.headers["urgency"] == "high"
    autorizacion = peticion.headers["authorization"]
    assert autorizacion.startswith("vapid t=")
    assert ",k=" in autorizacion
    claims = _claims(autorizacion)
    assert claims["aud"] == "https://fcm.googleapis.com"
    assert claims["sub"] == "mailto:prueba@ejemplo.test"
    assert claims["exp"] - ahora <= 12 * 3600
    assert b"Recibiste" not in peticion.content
    claro = http_ece.decrypt(
        peticion.content, private_key=clave, auth_secret=auth, version="aes128gcm"
    )
    assert json.loads(claro)["cuerpo"] == "Recibiste $1.00"
    await cliente.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("estado", "esperado", "timeout"),
    [
        (201, "mandada", False),
        (200, "mandada", False),
        (404, "vencida", False),
        (410, "vencida", False),
        (429, "temporal", False),
        (500, "temporal", False),
        (503, "temporal", False),
        (400, "rechazada", False),
        (403, "rechazada", False),
        (413, "rechazada", False),
        (0, "temporal", True),
    ],
)
async def test_las_respuestas_se_clasifican_como_dice_el_contrato(
    estado: int, esperado: str, timeout: bool
) -> None:
    """Cada respuesta del servicio cae en su clase (spec 005, RF-023, RF-024)."""
    modulo = _notificaciones()
    privada, _publica = _par_vapid()
    _clave, _auth, suscripcion = _suscripcion_navegador("https://fcm.googleapis.com/fcm/send/x")
    reloj = RelojFalso(inicio=1_000)
    servicio = ServicioPush(reloj)
    servicio.estado = estado
    servicio.timeout = timeout
    if timeout:
        servicio.al_pedir = lambda: reloj.avanzar(10)
    cliente = httpx.AsyncClient(transport=httpx.MockTransport(servicio))
    mensajero = modulo.Mensajero(privada, "mailto:prueba@ejemplo.test", cliente)
    clase = await mensajero.enviar(suscripcion, {"tipo": "prueba", "cuerpo": "hola"}, 1_000)
    assert clase == esperado
    await cliente.aclose()


class ServicioPush:
    """Servicio de notificaciones simulado. No sale a la red (spec 005, principio V)."""

    def __init__(self, reloj: RelojFalso) -> None:
        self.reloj = reloj
        self.peticiones: list[httpx.Request] = []
        self.momentos: list[float] = []
        self.estado = 201
        self.timeout = False
        self.al_pedir = None

    def __call__(self, solicitud: httpx.Request) -> httpx.Response:
        self.momentos.append(self.reloj.ahora())
        self.peticiones.append(solicitud)
        if self.al_pedir is not None:
            self.al_pedir()
        if self.timeout:
            raise httpx.ReadTimeout("sin respuesta")
        return httpx.Response(self.estado)


class _Entorno:
    def __init__(self) -> None:
        self.reloj = RelojFalso(inicio=1_794_700_000)
        self.pey = PeySimulado()
        self.servicio = ServicioPush(self.reloj)
        self.almacen = AlmacenEnMemoria(reloj=self.reloj)
        config = Configuracion(
            _env_file=None,
            pey_api_key=LLAVE_FALSA,
            pey_webhook_secret=SECRETO_FALSO,
            gracia_segundos=0,
            limite_cobros_por_minuto=30,
        )
        http = httpx.AsyncClient(transport=httpx.MockTransport(self.pey))
        cliente_pey = ClientePey(BASE_PEY_DE_PRUEBA, config.pey_api_key.get_secret_value(), http)
        self.app = crear_app(
            config,
            cliente_pey,
            self.reloj,
            almacen=self.almacen,
            tareas_en_segundo_plano=False,
        )
        self.cliente: TestClient
        self.notificador = None


@pytest.fixture
def entorno():
    """App con pey simulado y el servicio de avisos aún sin enganchar."""
    mundo = _Entorno()
    with TestClient(mundo.app) as cliente:
        autenticar_de_prueba(cliente)
        mundo.cliente = cliente
        yield mundo


def _activar(mundo: _Entorno):
    """Engancha el Notificador de la prueba. Falla si el módulo no existe."""
    modulo = _notificaciones()
    privada, _publica = _par_vapid()
    cliente_http = httpx.AsyncClient(transport=httpx.MockTransport(mundo.servicio))
    mensajero = modulo.Mensajero(privada, "mailto:prueba@ejemplo.test", cliente_http)

    async def esperar(segundos: float) -> None:
        mundo.reloj.avanzar(segundos)

    notificador = modulo.Notificador(mundo.almacen, mensajero, mundo.reloj, esperar=esperar)
    mundo.app.state.cobros.agregar_oyente(notificador.al_pagar)
    mundo.notificador = notificador
    return notificador


def _hash(dispositivo: str) -> str:
    return hashlib.sha256(dispositivo.encode()).hexdigest()


def _dispositivo(numero: int) -> str:
    crudo = f"disp-{numero:02d}".encode().ljust(32, b"x")
    return _b64(crudo)


async def _suscribir(mundo: _Entorno, dispositivo: str, endpoint: str) -> Suscripcion:
    _clave, _auth, suscripcion = _suscripcion_navegador(endpoint)
    suscripcion = Suscripcion(
        dispositivo_hash=_hash(dispositivo),
        endpoint=endpoint,
        p256dh=suscripcion.p256dh,
        auth=suscripcion.auth,
        creado_en=mundo.reloj.ahora(),
        confirmado_en=mundo.reloj.ahora(),
    )
    await mundo.almacen.guardar_dispositivo(
        suscripcion.dispositivo_hash,
        suscripcion.endpoint,
        suscripcion.p256dh,
        suscripcion.auth,
        mundo.reloj.ahora(),
    )
    return suscripcion


def _crear(mundo: _Entorno, dispositivo: str | None, **extra: object) -> dict:
    cuerpo: dict[str, object] = {"monto": 0.01, "concepto": "Tacos", "duracion_segundos": 600}
    cuerpo.update(extra)
    if dispositivo is not None:
        cuerpo["dispositivo"] = dispositivo
    respuesta = mundo.cliente.post("/api/cobros", json=cuerpo)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def _esperar(mundo: _Entorno) -> None:
    mundo.cliente.portal.call(mundo.notificador.esperar_envios)


def test_un_pago_por_aviso_de_pey_se_notifica(entorno) -> None:
    """Un aviso firmado manda un mensaje al dispositivo del cobro (spec 005, RF-017)."""
    _activar(entorno)
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    _crear(entorno, dispositivo)
    respuesta = enviar_aviso(entorno.cliente, pago())
    assert respuesta.status_code == 200
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 1
    assert str(entorno.servicio.peticiones[0].url).startswith(
        "https://fcm.googleapis.com/fcm/send/uno"
    )


def test_un_pago_por_reintento_se_notifica(entorno) -> None:
    """El reintento de un aviso guardado también notifica (spec 005, RF-017)."""
    _activar(entorno)
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    cobro = _crear(entorno, dispositivo)

    def guardar() -> None:
        entorno.app.state.reintentos.agregar(
            "msg_reintento",
            codi_qr_id=cobro["codi_qr_id"],
            transaccion_id="tx-reintento",
            monto_recibido=Decimal("0.01"),
            pagado_en=int(entorno.reloj.ahora()),
        )

    guardar()
    entorno.cliente.portal.call(entorno.app.state.reintentos.una_vez)
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 1


def test_un_pago_por_consulta_de_respaldo_se_notifica(entorno) -> None:
    """La consulta de respaldo notifica el pago nuevo (spec 005, RF-017)."""
    _activar(entorno)
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    cobro = _crear(entorno, dispositivo)
    entorno.pey.para_el_qr(
        cobro["codi_qr_id"],
        transacciones=[{"id": "tx-consulta", "status": "PAID", "amount": 0.01, "datePaid": 100}],
    )

    async def consultar() -> None:
        http = httpx.AsyncClient(transport=httpx.MockTransport(entorno.pey))
        cliente_pey = ClientePey(BASE_PEY_DE_PRUEBA, "llave", http)
        try:
            consulta = ConsultaDeRespaldo(
                cliente_pey, entorno.app.state.cobros, Difusor(), entorno.reloj
            )
            guardado = entorno.app.state.cobros._por_id[cobro["id"]]
            await consulta.consultar(guardado, 0)
        finally:
            await cliente_pey.cerrar()

    entorno.cliente.portal.call(consultar)
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 1


def test_un_pago_por_conciliacion_se_notifica(entorno) -> None:
    """La conciliación notifica aunque no publique en el canal (spec 005, RF-017)."""
    _activar(entorno)
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    cobro = _crear(entorno, dispositivo)
    entorno.cliente.portal.call(entorno.app.state.latido.una_vez)
    entorno.reloj.avanzar(600)
    entorno.pey.para_el_qr(
        cobro["codi_qr_id"],
        transacciones=[{"id": "tx-latido", "status": "PAID", "amount": 0.01, "datePaid": 100}],
    )
    entorno.cliente.portal.call(entorno.app.state.latido.una_vez)
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 1


def test_un_pago_no_se_notifica_a_otro_dispositivo(entorno) -> None:
    """El pago del primero no llega al segundo (spec 005, CE-006)."""
    _activar(entorno)
    uno = _dispositivo(1)
    dos = _dispositivo(2)
    entorno.cliente.portal.call(_suscribir, entorno, uno, "https://fcm.googleapis.com/fcm/send/uno")
    entorno.cliente.portal.call(_suscribir, entorno, dos, "https://fcm.googleapis.com/fcm/send/dos")
    _crear(entorno, uno)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 1
    assert "send/dos" not in str(entorno.servicio.peticiones[0].url)


def test_un_pago_72_horas_despues_de_un_qr_sin_vencimiento_se_notifica(entorno) -> None:
    """Un cobro sin vencimiento se notifica aunque pasen 72 h (spec 005, CE-007)."""
    _activar(entorno)
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    _crear(entorno, dispositivo, duracion_segundos=0)
    entorno.reloj.avanzar(72 * 3600)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 1


def test_un_pago_tardio_de_un_cobro_que_vence_se_notifica(entorno) -> None:
    """Un pago tardío y uno de un cobro cancelado se notifican (spec 005, RF-019)."""
    _activar(entorno)
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    cobro = _crear(entorno, dispositivo)
    entorno.reloj.avanzar(cobro["fin_ventana"] - cobro["creado_en"] + 10)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    cancelado = _crear(entorno, dispositivo)
    assert entorno.cliente.post(f"/api/cobros/{cancelado['id']}/cancelar").status_code == 200
    aviso = pago("tx-cancelado")
    aviso["codiQrId"] = cancelado["codi_qr_id"]
    assert enviar_aviso(entorno.cliente, aviso, webhook_id="msg_cancelado").status_code == 200
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 2


def test_un_pago_repetido_por_aviso_y_consulta_se_notifica_una_vez(entorno) -> None:
    """Dos avisos y la consulta del mismo pago producen un mensaje (spec 005, CE-004)."""
    _activar(entorno)
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    cobro = _crear(entorno, dispositivo)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    assert enviar_aviso(entorno.cliente, pago(), webhook_id="msg_2").status_code == 200
    entorno.pey.para_el_qr(
        cobro["codi_qr_id"],
        transacciones=[{"id": "01TX", "status": "PAID", "amount": 0.01, "datePaid": 100}],
    )

    async def consultar() -> None:
        http = httpx.AsyncClient(transport=httpx.MockTransport(entorno.pey))
        cliente_pey = ClientePey(BASE_PEY_DE_PRUEBA, "llave", http)
        try:
            consulta = ConsultaDeRespaldo(
                cliente_pey, entorno.app.state.cobros, Difusor(), entorno.reloj
            )
            guardado = entorno.app.state.cobros._por_id[cobro["id"]]
            await consulta.consultar(guardado, 0)
        finally:
            await cliente_pey.cerrar()

    entorno.cliente.portal.call(consultar)
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 1


def test_un_aviso_sin_firma_no_notifica_nada(entorno) -> None:
    """Sin firma no hay pago ni mensaje (spec 005, CE-005)."""
    _activar(entorno)
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    _crear(entorno, dispositivo)
    assert entorno.cliente.post("/webhooks/pey", json=pago()).status_code == 401
    _esperar(entorno)
    assert entorno.servicio.peticiones == []


def test_un_pago_sin_dispositivo_o_sin_suscripcion_no_crea_notificacion(entorno, caplog) -> None:
    """Sin dispositivo o sin suscripción no hay fila ni envío (spec 005, RF-018)."""
    _activar(entorno)
    caplog.set_level(logging.INFO, logger="pago_facil")
    _crear(entorno, None)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    _esperar(entorno)
    assert entorno.servicio.peticiones == []
    assert entorno.almacen.datos.notificaciones == {}
    assert any(
        mensaje.startswith("Pago sin dispositivo suscrito cobro=")
        for mensaje in (registro.getMessage() for registro in caplog.records)
    )


def test_si_el_servicio_falla_se_reintenta_tres_veces_en_60_segundos(entorno) -> None:
    """Cuatro intentos a los 0, 5, 20 y 60 s, y el pago sigue (spec 005, CE-011, DP-16)."""
    _activar(entorno)
    entorno.servicio.estado = 500
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    cobro = _crear(entorno, dispositivo)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    _esperar(entorno)
    base = entorno.servicio.momentos[0]
    assert [momento - base for momento in entorno.servicio.momentos] == [0, 5, 20, 60]
    assert entorno.almacen.datos.notificaciones["01TX"]["estado"] == "fallida"
    assert entorno.cliente.get(f"/api/cobros/{cobro['id']}").json()["estado"] == "pagado"


def test_un_error_de_conexion_se_reintenta_como_temporal(entorno: _Entorno) -> None:
    """Reintenta un error de conexión y agota los intentos previstos (spec 005, RF-023)."""
    _activar(entorno)

    def fallar_conexion() -> None:
        raise httpx.ConnectError("sin conexión")

    entorno.servicio.al_pedir = fallar_conexion
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    _crear(entorno, dispositivo)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    _esperar(entorno)

    inicio = entorno.servicio.momentos[0]
    assert [momento - inicio for momento in entorno.servicio.momentos] == [0, 5, 20, 60]
    fila = entorno.almacen.datos.notificaciones["01TX"]
    assert (fila["estado"], fila["intentos"], fila["clase_error"]) == ("fallida", 4, "temporal")


def test_un_reintento_no_empieza_antes_de_que_termine_el_anterior(entorno) -> None:
    """Si el primero tarda 10 s, el segundo no sale a los 5 (spec 005, DP-16)."""
    _activar(entorno)
    entorno.servicio.timeout = True
    entorno.servicio.al_pedir = lambda: entorno.reloj.avanzar(10)
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    _crear(entorno, dispositivo)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    _esperar(entorno)
    assert entorno.servicio.momentos[1] - entorno.servicio.momentos[0] == 10


def test_el_webhook_responde_sin_esperar_al_envio(entorno, caplog) -> None:
    """El pago queda registrado antes de que salga el aviso (spec 005, DP-2)."""
    _activar(entorno)
    caplog.set_level(logging.INFO, logger="pago_facil")
    entorno.servicio.estado = 500
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    _crear(entorno, dispositivo)
    respuesta = enviar_aviso(entorno.cliente, pago())
    assert respuesta.status_code == 200
    mensajes = [
        registro.getMessage() for registro in caplog.records if registro.name == "pago_facil"
    ]
    pago_en = next(
        indice for indice, texto in enumerate(mensajes) if texto.startswith("Pago cobro=")
    )
    aviso_en = next(
        indice for indice, texto in enumerate(mensajes) if texto.startswith("Notificación ")
    )
    assert pago_en < aviso_en
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 4


def test_una_suscripcion_410_se_retira_y_no_recibe_mas(entorno) -> None:
    """Un 410 retira el dispositivo y el pago siguiente no se intenta (spec 005, RF-024)."""
    _activar(entorno)
    entorno.servicio.estado = 410
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    _crear(entorno, dispositivo)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    _esperar(entorno)
    assert (
        entorno.cliente.portal.call(entorno.almacen.dispositivo_vigente, _hash(dispositivo)) is None
    )
    entorno.servicio.estado = 201
    segundo = _crear(entorno, dispositivo)
    aviso = pago("tx-siguiente")
    aviso["codiQrId"] = segundo["codi_qr_id"]
    assert enviar_aviso(entorno.cliente, aviso, webhook_id="msg_siguiente").status_code == 200
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 1


@pytest.mark.parametrize("error", [ErrorDeAlmacen, ErrorDeDatos])
def test_si_falla_retirar_la_suscripcion_se_registra_y_se_marca_vencida(
    entorno: _Entorno,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    error: type[ErrorDeAlmacen] | type[ErrorDeDatos],
) -> None:
    """Un retiro fallido se registra y el envío queda vencido (spec 005, RF-024)."""
    _activar(entorno)
    entorno.servicio.estado = 410
    caplog.set_level(logging.ERROR, logger="pago_facil")

    async def retirar(dispositivo_hash: str, ahora: float, espera: float = 5) -> None:
        raise error("retirar dispositivo", "FallaSimulada")

    monkeypatch.setattr(entorno.almacen, "retirar_dispositivo", retirar)
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    cobro = _crear(entorno, dispositivo)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    _esperar(entorno)

    assert f"No se pudo retirar la suscripción cobro={cobro['id']}" in caplog.messages
    assert len(entorno.servicio.peticiones) == 1
    fila = entorno.almacen.datos.notificaciones["01TX"]
    assert (fila["estado"], fila["intentos"], fila["clase_error"]) == ("vencida", 1, "vencida")


def test_tras_reiniciar_se_manda_una_notificacion_pendiente(entorno) -> None:
    """Al arrancar sale la pendiente reciente y la de más de 24 h queda fallida (DP-16)."""
    modulo = _notificaciones()
    dispositivo = _dispositivo(1)
    cobro = _crear(entorno, dispositivo)
    guardado = entorno.app.state.cobros._por_id[cobro["id"]]

    async def preparar() -> None:
        await entorno.almacen.registrar_pago(
            guardado.id,
            transaccion_id="tx-pendiente",
            numero=1,
            monto_recibido=Decimal("0.01"),
            monto_base=None,
            pagado_en=int(entorno.reloj.ahora()),
            fuente="aviso",
        )
        await _suscribir(entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno")
        await entorno.almacen.reservar_notificacion(
            "tx-pendiente", guardado.id, _hash(dispositivo), entorno.reloj.ahora()
        )
        await entorno.almacen.registrar_pago(
            guardado.id,
            transaccion_id="tx-vieja",
            numero=2,
            monto_recibido=Decimal("0.01"),
            monto_base=None,
            pagado_en=int(entorno.reloj.ahora()),
            fuente="aviso",
        )
        await entorno.almacen.reservar_notificacion(
            "tx-vieja",
            guardado.id,
            _hash(dispositivo),
            entorno.reloj.ahora() - 90_000,
        )

    entorno.cliente.portal.call(preparar)
    privada, _publica = _par_vapid()
    cliente_http = httpx.AsyncClient(transport=httpx.MockTransport(entorno.servicio))
    mensajero = modulo.Mensajero(privada, "mailto:prueba@ejemplo.test", cliente_http)

    async def esperar(segundos: float) -> None:
        entorno.reloj.avanzar(segundos)

    notificador = modulo.Notificador(entorno.almacen, mensajero, entorno.reloj, esperar=esperar)
    entorno.notificador = notificador
    entorno.cliente.portal.call(notificador.arrancar)
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 1
    assert entorno.almacen.datos.notificaciones["tx-vieja"]["estado"] == "fallida"


@pytest.mark.parametrize("error", [ErrorDeAlmacen, ErrorDeDatos])
def test_si_falla_cargar_una_pendiente_al_arrancar_se_retoman_las_demas(
    entorno: _Entorno,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    error: type[ErrorDeAlmacen] | type[ErrorDeDatos],
) -> None:
    """Un cobro pendiente que no carga no impide retomar los demás (spec 005, DP-16)."""
    caplog.set_level(logging.ERROR, logger="pago_facil")
    portal = entorno.cliente.portal
    dispositivo = _dispositivo(1)
    portal.call(_suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno")
    primero = _crear(entorno, dispositivo)
    segundo = _crear(entorno, dispositivo)
    ahora = entorno.reloj.ahora()
    for indice, cobro in enumerate((primero, segundo)):
        transaccion = f"tx-pendiente-{indice}"
        aviso = pago(transaccion)
        aviso["codiQrId"] = cobro["codi_qr_id"]
        respuesta = enviar_aviso(entorno.cliente, aviso, webhook_id=f"msg_{indice}")
        assert respuesta.status_code == 200
        assert portal.call(
            entorno.almacen.reservar_notificacion,
            transaccion,
            cobro["id"],
            _hash(dispositivo),
            ahora - 1 + indice,
        )

    cargar_por_id = entorno.almacen.cargar_por_id

    async def cargar(cobro_id: str, espera: float = 5) -> Cobro | None:
        if cobro_id == primero["id"]:
            raise error("cargar cobro", "FallaSimulada")
        return await cargar_por_id(cobro_id, espera)

    monkeypatch.setattr(entorno.almacen, "cargar_por_id", cargar)
    notificador = _activar(entorno)
    portal.call(notificador.arrancar)
    _esperar(entorno)

    assert any("No se pudieron retomar las notificaciones" in texto for texto in caplog.messages)
    assert len(entorno.servicio.peticiones) == 1
    assert entorno.almacen.datos.notificaciones["tx-pendiente-0"]["estado"] == "pendiente"
    assert entorno.almacen.datos.notificaciones["tx-pendiente-1"]["estado"] == "mandada"


def test_tras_reiniciar_no_se_repite_una_notificacion_mandada(entorno) -> None:
    """Una notificación ya mandada no se reenvía al arrancar (spec 005, DP-16)."""
    modulo = _notificaciones()
    dispositivo = _dispositivo(1)
    cobro = _crear(entorno, dispositivo)
    guardado = entorno.app.state.cobros._por_id[cobro["id"]]

    async def preparar() -> None:
        await entorno.almacen.registrar_pago(
            guardado.id,
            transaccion_id="tx-lista",
            numero=1,
            monto_recibido=Decimal("0.01"),
            monto_base=None,
            pagado_en=int(entorno.reloj.ahora()),
            fuente="aviso",
        )
        await _suscribir(entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno")
        await entorno.almacen.reservar_notificacion(
            "tx-lista", guardado.id, _hash(dispositivo), entorno.reloj.ahora()
        )
        await entorno.almacen.marcar_notificacion(
            "tx-lista", "mandada", 1, None, entorno.reloj.ahora()
        )

    entorno.cliente.portal.call(preparar)
    privada, _publica = _par_vapid()
    cliente_http = httpx.AsyncClient(transport=httpx.MockTransport(entorno.servicio))
    mensajero = modulo.Mensajero(privada, "mailto:prueba@ejemplo.test", cliente_http)
    notificador = modulo.Notificador(entorno.almacen, mensajero, entorno.reloj)
    entorno.notificador = notificador
    entorno.cliente.portal.call(notificador.arrancar)
    _esperar(entorno)
    assert entorno.servicio.peticiones == []


def test_al_apagar_se_cancelan_los_envios_y_quedan_pendientes(entorno) -> None:
    """Apagar cancela el envío y la constancia sigue pendiente (spec 005, DP-16)."""
    notificador = _activar(entorno)
    entorno.servicio.estado = 500

    async def esperar(segundos: float) -> None:
        if segundos > 0:
            import asyncio

            await asyncio.Event().wait()

    notificador._esperar = esperar
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    _crear(entorno, dispositivo)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    entorno.cliente.portal.call(notificador.apagar)
    assert entorno.almacen.datos.notificaciones["01TX"]["estado"] == "pendiente"


def test_el_registro_de_la_notificacion_no_tiene_endpoint_ni_datos_de_quien_paga(
    entorno, caplog
) -> None:
    """El registro lleva resultado, intentos y tras, sin endpoint ni quien paga (QT-4)."""
    _activar(entorno)
    caplog.set_level(logging.INFO, logger="pago_facil")
    dispositivo = _dispositivo(1)
    endpoint = "https://fcm.googleapis.com/fcm/send/uno"
    entorno.cliente.portal.call(_suscribir, entorno, dispositivo, endpoint)
    _crear(entorno, dispositivo)
    aviso = pago()
    aviso["metadata"] = {"nombre": "Nombre Falso", "clabe": "CLABE-FALSA", "banco": "Banco Falso"}
    assert enviar_aviso(entorno.cliente, aviso).status_code == 200
    _esperar(entorno)
    lineas = [
        registro.getMessage()
        for registro in caplog.records
        if registro.name == "pago_facil" and registro.getMessage().startswith("Notificación ")
    ]
    assert lineas
    assert lineas[0].startswith("Notificación cobro=")
    assert "resultado=mandada" in lineas[0]
    assert "intentos=1" in lineas[0]
    assert "tras=" in lineas[0]
    texto = "\n".join(
        registro.getMessage() for registro in caplog.records if registro.name == "pago_facil"
    )
    for dato in (endpoint, "Nombre Falso", "CLABE-FALSA", "Banco Falso", dispositivo):
        assert dato not in texto


def test_si_falla_la_reserva_el_pago_se_notifica_igual(entorno, caplog) -> None:
    """Si la reserva falla, el mensaje sale y no hay fila (spec 005, QT-3)."""
    _activar(entorno)
    caplog.set_level(logging.ERROR, logger="pago_facil")

    async def reservar(*_args, **_kwargs):
        raise ErrorDeAlmacen("reservar notificación", "OperationalError")

    entorno.almacen.reservar_notificacion = reservar
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    cobro = _crear(entorno, dispositivo)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 1
    assert entorno.almacen.datos.notificaciones == {}
    assert any(
        f"Notificación sin constancia cobro={cobro['id']}" == registro.getMessage()
        for registro in caplog.records
    )


def test_si_falla_marcar_la_notificacion_se_registra(entorno, caplog) -> None:
    """Si marcar falla después de un 201, no se reintenta el envío (spec 005, QT-3)."""
    _activar(entorno)
    caplog.set_level(logging.ERROR, logger="pago_facil")

    async def marcar(*_args, **_kwargs):
        raise ErrorDeAlmacen("marcar notificación", "OperationalError")

    entorno.almacen.marcar_notificacion = marcar
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    cobro = _crear(entorno, dispositivo)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    _esperar(entorno)
    assert len(entorno.servicio.peticiones) == 1
    assert any(
        f"No se pudo marcar la notificación cobro={cobro['id']}" == registro.getMessage()
        for registro in caplog.records
    )


def test_si_falla_marcar_tras_un_temporal_se_sigue_reintentando(
    entorno: _Entorno, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Si la marca de un temporal falla, el envío agota los intentos (spec 005, QT-3)."""
    _activar(entorno)
    entorno.servicio.estado = 500
    caplog.set_level(logging.ERROR, logger="pago_facil")

    async def marcar(
        transaccion_id: str,
        estado: str,
        intentos: int,
        clase_error: str | None,
        ahora: float,
        espera: float = 5,
    ) -> None:
        raise ErrorDeAlmacen("marcar notificación", "FallaSimulada")

    monkeypatch.setattr(entorno.almacen, "marcar_notificacion", marcar)
    dispositivo = _dispositivo(1)
    entorno.cliente.portal.call(
        _suscribir, entorno, dispositivo, "https://fcm.googleapis.com/fcm/send/uno"
    )
    cobro = _crear(entorno, dispositivo)
    assert enviar_aviso(entorno.cliente, pago()).status_code == 200
    _esperar(entorno)

    assert len(entorno.servicio.peticiones) == 4
    assert f"No se pudo marcar la notificación cobro={cobro['id']}" in caplog.messages


def test_un_error_en_un_oyente_no_rompe_el_registro_del_pago(entorno, caplog) -> None:
    """Un oyente que falla no impide devolver el pago (spec 005, DP-1)."""
    _notificaciones()
    caplog.set_level(logging.ERROR, logger="pago_facil")

    async def rompe(_cobro, _pago) -> None:
        raise RuntimeError("falla de oyente")

    entorno.app.state.cobros.agregar_oyente(rompe)
    cobro = _crear(entorno, None)
    respuesta = enviar_aviso(entorno.cliente, pago())
    assert respuesta.status_code == 200
    assert respuesta.json()["procesado"] is True
    assert entorno.cliente.get(f"/api/cobros/{cobro['id']}").json()["estado"] == "pagado"
    assert any(
        mensaje.startswith("Oyente de pago falló cobro=")
        for mensaje in (registro.getMessage() for registro in caplog.records)
    )
