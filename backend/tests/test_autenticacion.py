from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.reloj import RelojFalso


def registrar(
    cliente: TestClient,
    correo: str = "ana@example.com",
    nombre: str = "Tienda Ana",
) -> dict:
    respuesta = cliente.post(
        "/api/auth/registro",
        json={"nombre": nombre, "correo": correo, "contrasena": "Segura-123456!"},
    )
    assert respuesta.status_code == 201
    return respuesta.json()


def test_registro_inicia_sesion_con_cookie_no_legible_por_javascript(
    cliente_sin_sesion: TestClient,
) -> None:
    registro = cliente_sin_sesion.post(
        "/api/auth/registro",
        json={"nombre": "Tienda Ana", "correo": "ana@example.com", "contrasena": "Segura-123456!"},
    )
    assert registro.status_code == 201
    cuenta = registro.json()

    assert cuenta["correo"] == "ana@example.com"
    assert cuenta["nombre"] == "Tienda Ana"
    assert registro.headers["cache-control"] == "no-store"
    cookie = cliente_sin_sesion.cookies.get("pago_facil_sesion")
    assert cookie
    assert "httponly" in registro.headers["set-cookie"].lower()
    respuesta = cliente_sin_sesion.get("/api/auth/sesion")

    assert respuesta.status_code == 200
    assert respuesta.json() == cuenta
    assert respuesta.headers["cache-control"] == "no-store"


def test_cookie_y_cors_funcionan_para_el_origen_web_configurado(
    cliente_sin_sesion: TestClient,
) -> None:
    respuesta = cliente_sin_sesion.post(
        "/api/auth/registro",
        headers={"Origin": "http://localhost:5173"},
        json={"nombre": "Tienda Ana", "correo": "ana@example.com", "contrasena": "Segura-123456!"},
    )

    assert respuesta.status_code == 201
    assert "samesite=none" in respuesta.headers["set-cookie"].lower()
    assert "secure" in respuesta.headers["set-cookie"].lower()
    assert respuesta.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert respuesta.headers["access-control-allow-credentials"] == "true"


def test_correo_inexistente_no_inicia_sesion(cliente_sin_sesion: TestClient) -> None:
    respuesta = cliente_sin_sesion.post(
        "/api/auth/iniciar-sesion",
        json={"correo": "nadie@example.com", "contrasena": "Segura-123456!"},
    )

    assert respuesta.status_code == 401
    assert cliente_sin_sesion.get("/api/auth/sesion").status_code == 401


def test_registro_rechaza_contrasena_corta(cliente_sin_sesion: TestClient) -> None:
    respuesta = cliente_sin_sesion.post(
        "/api/auth/registro",
        json={"nombre": "Tienda", "correo": "ana@example.com", "contrasena": "corta"},
    )

    assert respuesta.status_code == 422


def test_sesion_expira_despues_de_catorce_dias(cliente_sin_sesion: TestClient, reloj) -> None:
    registrar(cliente_sin_sesion)
    reloj.avanzar(14 * 24 * 60 * 60)

    assert cliente_sin_sesion.get("/api/auth/sesion").status_code == 401


def test_duplicado_y_contrasena_incorrecta_no_autentican(cliente_sin_sesion: TestClient) -> None:
    registrar(cliente_sin_sesion)
    cliente_sin_sesion.post("/api/auth/cerrar-sesion")

    duplicado = cliente_sin_sesion.post(
        "/api/auth/registro",
        json={"nombre": "Otra", "correo": "ANA@example.com", "contrasena": "Segura-123456!"},
    )
    assert duplicado.status_code == 409

    incorrecta = cliente_sin_sesion.post(
        "/api/auth/iniciar-sesion",
        json={"correo": "ana@example.com", "contrasena": "No-es-la-clave"},
    )
    assert incorrecta.status_code == 401
    assert cliente_sin_sesion.get("/api/auth/sesion").status_code == 401

    correcta = cliente_sin_sesion.post(
        "/api/auth/iniciar-sesion",
        json={"correo": "ANA@example.com", "contrasena": "Segura-123456!"},
    )
    assert correcta.status_code == 200
    assert cliente_sin_sesion.get("/api/auth/sesion").status_code == 200


def test_cobros_requieren_sesion_y_solo_son_visibles_para_su_negocio(
    cliente_sin_sesion: TestClient,
) -> None:
    sin_sesion = cliente_sin_sesion.post("/api/cobros", json={"monto": 1, "concepto": "Pedido"})
    assert sin_sesion.status_code == 401

    registrar(cliente_sin_sesion)
    creado = cliente_sin_sesion.post("/api/cobros", json={"monto": 1, "concepto": "Pedido"})
    assert creado.status_code == 201
    cobro_id = creado.json()["id"]

    registrar(cliente_sin_sesion, "beto@example.com", "Tienda Beto")
    ajeno = cliente_sin_sesion.get(f"/api/cobros/{cobro_id}")
    assert ajeno.status_code == 404

    cancelar_ajeno = cliente_sin_sesion.post(f"/api/cobros/{cobro_id}/cancelar")
    assert cancelar_ajeno.status_code == 404


def test_cerrar_sesion_revoca_la_cookie(cliente_sin_sesion: TestClient) -> None:
    registrar(cliente_sin_sesion)

    cerrada = cliente_sin_sesion.post("/api/auth/cerrar-sesion")

    assert cerrada.status_code == 204
    assert cliente_sin_sesion.get("/api/auth/sesion").status_code == 401


_TOPE_DE_REGISTROS = "Ya se crearon 3 cuentas hoy desde esta conexión. Inténtalo mañana."


def _registrar_tres_cuentas(cliente: TestClient) -> None:
    for indice in range(3):
        registrar(cliente, f"negocio-{indice}@example.com")


def test_la_cuarta_cuenta_del_dia_desde_una_ip_se_rechaza(
    cliente_sin_sesion: TestClient,
) -> None:
    _registrar_tres_cuentas(cliente_sin_sesion)
    # Un JSON roto permite comprobar que el tope se aplica antes de validar el cuerpo.
    respuesta = cliente_sin_sesion.post("/api/auth/registro", content=b"{")
    assert respuesta.status_code == 429
    assert respuesta.json() == {"detail": _TOPE_DE_REGISTROS}


def test_un_registro_fallido_no_cuenta_para_el_tope(cliente_sin_sesion: TestClient) -> None:
    cliente = cliente_sin_sesion
    registrar(cliente)
    invalido = cliente.post("/api/auth/registro", json={})
    duplicado = cliente.post(
        "/api/auth/registro",
        json={"nombre": "Tienda Ana", "correo": "ana@example.com", "contrasena": "Segura-123456!"},
    )
    assert invalido.status_code == 422
    assert duplicado.status_code == 409
    registrar(cliente, "dos@example.com")
    registrar(cliente, "tres@example.com")
    respuesta = cliente.post("/api/auth/registro", json={})
    assert respuesta.status_code == 429


def test_el_tope_de_registros_se_reinicia_a_medianoche_de_la_ciudad_de_mexico(
    cliente_sin_sesion: TestClient, reloj: RelojFalso
) -> None:
    zona = ZoneInfo("America/Mexico_City")
    antes = datetime(2027, 1, 1, 17, 59, tzinfo=zona).timestamp()
    reloj.avanzar(antes - reloj.ahora())
    _registrar_tres_cuentas(cliente_sin_sesion)
    reloj.avanzar(6 * 3600)
    assert cliente_sin_sesion.post("/api/auth/registro", json={}).status_code == 429
    reloj.avanzar(60)
    registrar(cliente_sin_sesion, "cuarta@example.com")


def test_una_cuenta_nueva_es_gratuita(cliente_sin_sesion: TestClient) -> None:
    cuenta = registrar(cliente_sin_sesion)
    almacen = cliente_sin_sesion.app.state.almacen
    assert almacen.datos.cuentas[cuenta["id"]].plan == "gratis"


def test_el_limite_por_minuto_va_antes_del_tope_diario(cliente_sin_sesion: TestClient) -> None:
    _registrar_tres_cuentas(cliente_sin_sesion)
    for _ in range(9):
        respuesta = cliente_sin_sesion.post("/api/auth/registro", json={})
        assert respuesta.json() == {"detail": _TOPE_DE_REGISTROS}
    respuesta = cliente_sin_sesion.post("/api/auth/registro", json={})
    assert respuesta.status_code == 429
    assert respuesta.json() == {
        "detail": "Demasiados intentos. Espera un minuto e inténtalo otra vez."
    }
