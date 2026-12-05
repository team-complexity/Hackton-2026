"""Pruebas de alta y selección de cuentas bancarias (spec 010, N-11)."""

import json

from fastapi.testclient import TestClient


def clabe_de_prueba() -> str:
    """Genera una CLABE ficticia con dígito verificador correcto."""
    prefijo = "12345678901234567"
    suma = sum(int(digito) * peso for digito, peso in zip(prefijo, (3, 7, 1) * 6, strict=False))
    return prefijo + str((10 - suma % 10) % 10)


def entrada_cuenta(clabe: str | None = None) -> dict[str, str]:
    return {
        "alias": "Cuenta de prueba",
        "banco": "Banco ficticio",
        "nombre_titular": "Titular de prueba",
        "clabe": clabe or clabe_de_prueba(),
        "tipo_titular": "BUSINESS",
    }


def test_registrar_cuenta_envia_clabe_a_pey_y_devuelve_solo_metadatos(cliente, pey, caplog) -> None:
    clabe = clabe_de_prueba()
    respuesta = cliente.post("/api/cuentas", json=entrada_cuenta(clabe))

    assert respuesta.status_code == 201
    cuenta = respuesta.json()
    assert cuenta == {
        "id": "cuenta-pey-prueba",
        "alias": "Cuenta de prueba",
        "banco": "Banco ficticio",
        "ultimos4": clabe[-4:],
        "estado": "PENDING",
    }
    solicitud = pey.solicitudes[0]
    assert solicitud.method == "POST"
    assert solicitud.url.path == "/bank-account"
    assert json.loads(solicitud.content) == {
        "alias": "Cuenta de prueba",
        "name": "Titular de prueba",
        "clabe": clabe,
        "entity": "BUSINESS",
    }
    assert clabe not in respuesta.text
    assert clabe not in caplog.text


def test_clabe_invalida_se_rechaza_antes_de_llamar_a_pey(cliente, pey) -> None:
    invalida = clabe_de_prueba()[:-1] + str((int(clabe_de_prueba()[-1]) + 1) % 10)

    respuesta = cliente.post("/api/cuentas", json=entrada_cuenta(invalida))

    assert respuesta.status_code == 422
    assert pey.solicitudes == []


def test_listado_refresca_estado_y_no_devuelve_clabe_ni_nombre_legal(cliente, pey) -> None:
    clabe = clabe_de_prueba()
    alta = cliente.post("/api/cuentas", json=entrada_cuenta(clabe))
    assert alta.status_code == 201
    pey.estado_cuenta = "ACTIVE"

    respuesta = cliente.get("/api/cuentas")

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "cuentas": [
            {
                "id": "cuenta-pey-prueba",
                "alias": "Cuenta de prueba",
                "banco": "Banco ficticio",
                "ultimos4": clabe[-4:],
                "estado": "ACTIVE",
            }
        ]
    }
    assert clabe not in respuesta.text
    assert "Titular de prueba" not in respuesta.text


def test_solo_el_negocio_propietario_ve_y_usa_su_cuenta(cliente, pey) -> None:
    alta = cliente.post("/api/cuentas", json=entrada_cuenta())
    assert alta.status_code == 201
    pey.estado_cuenta = "ACTIVE"
    id_cuenta = alta.json()["id"]
    app = cliente.app
    with TestClient(app) as otro_cliente:
        registro = otro_cliente.post(
            "/api/auth/registro",
            json={
                "nombre": "Otro negocio",
                "correo": "otro-negocio@example.com",
                "contrasena": "Otra-contrasena-segura-123",
            },
        )
        assert registro.status_code == 201

        listado = otro_cliente.get("/api/cuentas")
        cobro = otro_cliente.post(
            "/api/cobros",
            json={"monto": 0.01, "concepto": "Tacos", "cuenta_bancaria_id": id_cuenta},
        )

    assert listado.status_code == 200
    assert listado.json() == {"cuentas": []}
    assert cobro.status_code == 404
    assert not any(s.url.path == "/codi/qr" for s in pey.solicitudes)


def test_cobro_envia_a_pey_el_id_de_la_cuenta_activa(cliente, pey) -> None:
    alta = cliente.post("/api/cuentas", json=entrada_cuenta())
    assert alta.status_code == 201
    pey.estado_cuenta = "ACTIVE"

    respuesta = cliente.post(
        "/api/cobros",
        json={
            "monto": 0.01,
            "concepto": "Tacos",
            "cuenta_bancaria_id": alta.json()["id"],
        },
    )

    assert respuesta.status_code == 201
    solicitud_qr = next(s for s in pey.solicitudes if s.url.path == "/codi/qr")
    assert json.loads(solicitud_qr.content)["bankAccountId"] == alta.json()["id"]


def test_cuenta_no_activa_no_crea_un_cobro(cliente, pey) -> None:
    alta = cliente.post("/api/cuentas", json=entrada_cuenta())
    assert alta.status_code == 201

    respuesta = cliente.post(
        "/api/cobros",
        json={
            "monto": 0.01,
            "concepto": "Tacos",
            "cuenta_bancaria_id": alta.json()["id"],
        },
    )

    assert respuesta.status_code == 409
    assert not any(s.url.path == "/codi/qr" for s in pey.solicitudes)


def test_rutas_de_cuentas_requieren_sesion(cliente_sin_sesion) -> None:
    assert cliente_sin_sesion.get("/api/cuentas").status_code == 401
    respuesta = cliente_sin_sesion.post("/api/cuentas", json=entrada_cuenta())
    assert respuesta.status_code == 401
