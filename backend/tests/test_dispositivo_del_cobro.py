"""El dispositivo del cobro se guarda solo como hash (spec 005, RF-018, RF-051 a RF-053)."""

import hashlib
import inspect
import logging

import app.almacen
import app.almacen_postgres
import app.cobros

DISPOSITIVO = "q3Zr0x1Yw9b8n7m6l5k4j3h2g1f0e9d8c7b6a5Z4Y3X"
MENSAJE = "No se pudo identificar este dispositivo. Recarga la página."
CASOS_INVALIDOS = [
    DISPOSITIVO[:-1],
    DISPOSITIVO + "A",
    "A" * 42 + "+",
    "A" * 42 + "/",
    "A" * 42 + "=",
    123456,
    [DISPOSITIVO],
    {"id": DISPOSITIVO},
]


def test_el_dispositivo_se_guarda_con_hash_y_no_sale_en_el_cobro(cliente, pey, caplog) -> None:
    """El hash se guarda y ni el valor ni el hash salen del servidor (spec 005, CE-015, RF-052)."""
    caplog.set_level(logging.DEBUG)
    esperado = hashlib.sha256(DISPOSITIVO.encode()).hexdigest()
    respuesta = cliente.post(
        "/api/cobros",
        json={"monto": 25.5, "concepto": "Tacos", "dispositivo": DISPOSITIVO},
    )
    assert respuesta.status_code == 201
    assert len(pey.solicitudes) == 1
    cuerpo = respuesta.json()
    guardado = cliente.app.state.cobros._por_id[cuerpo["id"]]
    assert guardado.dispositivo_hash == esperado

    visto = cliente.get(f"/api/cobros/{cuerpo['id']}")
    cancelado = cliente.post(
        f"/api/cobros/{cuerpo['id']}/cancelar",
        json={"dispositivo": "A" * 43},
    )
    canal = cliente.get(f"/api/cobros/{cuerpo['id']}/eventos")
    textos = "\n".join(
        [
            respuesta.text,
            visto.text,
            cancelado.text,
            canal.text,
            caplog.text,
        ]
    )
    assert DISPOSITIVO not in textos
    assert esperado not in textos
    assert "dispositivo" not in cuerpo
    assert "dispositivo_hash" not in cuerpo


def test_un_dispositivo_mal_formado_se_rechaza(cliente, pey) -> None:
    """Un dispositivo inválido es 422, sin pey, sin cobro y sin gastar el límite (RF-051)."""
    for caso in CASOS_INVALIDOS:
        ids_antes = set(cliente.app.state.cobros._por_id)
        respuesta = cliente.post(
            "/api/cobros",
            json={"monto": 1, "concepto": "Tacos", "dispositivo": caso},
        )
        assert respuesta.status_code == 422, caso
        assert respuesta.json() == {"detail": MENSAJE}, caso
        assert pey.solicitudes == [], caso
        assert set(cliente.app.state.cobros._por_id) == ids_antes, caso

    estados = [
        cliente.post("/api/cobros", json={"monto": 1, "concepto": "Tacos"}).status_code
        for _ in range(5)
    ]
    assert estados == [201] * 5


def test_un_cobro_sin_dispositivo_se_crea_igual(cliente) -> None:
    """Sin la clave, o con null, el cobro se crea y el hash queda vacío (spec 005, RF-018)."""
    cuerpos = (
        {"monto": 1, "concepto": "Tacos"},
        {"monto": 1, "concepto": "Tacos", "dispositivo": None},
    )
    for cuerpo in cuerpos:
        respuesta = cliente.post("/api/cobros", json=cuerpo)
        assert respuesta.status_code == 201
        guardado = cliente.app.state.cobros._por_id[respuesta.json()["id"]]
        assert guardado.dispositivo_hash is None


def test_no_hay_forma_de_cambiar_el_dispositivo_de_un_cobro(cliente) -> None:
    """Cancelar con otro dispositivo no cambia el hash, y no hay un update (spec 005, RF-053)."""
    esperado = hashlib.sha256(DISPOSITIVO.encode()).hexdigest()
    creado = cliente.post(
        "/api/cobros",
        json={"monto": 1, "concepto": "Tacos", "dispositivo": DISPOSITIVO},
    )
    assert creado.status_code == 201
    cobro_id = creado.json()["id"]
    cancelado = cliente.post(
        f"/api/cobros/{cobro_id}/cancelar",
        json={"dispositivo": "B" * 43},
    )
    assert cancelado.status_code == 200
    guardado = cliente.app.state.cobros._por_id[cobro_id]
    assert guardado.dispositivo_hash == esperado
    for modulo in (app.cobros, app.almacen, app.almacen_postgres):
        fuente = inspect.getsource(modulo)
        for pedazo in fuente.split("update cobros")[1:]:
            sentencia = pedazo.split('"""', 1)[0]
            assert "dispositivo_hash" not in sentencia, modulo.__name__
