"""Pruebas del historial, corte del día y exportación (#38, RF-005, RF-007 a RF-018)."""

import asyncio
import csv
from datetime import datetime, time, timedelta
from decimal import Decimal
from io import StringIO
from zoneinfo import ZoneInfo

import pytest

ZONA_HORARIA = ZoneInfo("America/Mexico_City")


def _dia_local(reloj) -> tuple[str, int, int]:
    fecha = datetime.fromtimestamp(reloj.ahora(), ZONA_HORARIA).date()
    inicio = datetime.combine(fecha, time.min, tzinfo=ZONA_HORARIA)
    fin = datetime.combine(fecha + timedelta(days=1), time.min, tzinfo=ZONA_HORARIA)
    return fecha.isoformat(), int(inicio.timestamp()), int(fin.timestamp())


def _reloj_tras_medianoche(reloj) -> tuple[str, int, int]:
    _, inicio, _ = _dia_local(reloj)
    if reloj.ahora() < inicio + 1800:
        reloj.avanzar(inicio + 1800 - reloj.ahora())
    return _dia_local(reloj)


def _crear_cobro(
    cliente,
    negocio_id: str,
    creado_en: int,
    *,
    monto: str = "10.00",
    concepto: str = "Producto",
    expiracion: int = 0,
):
    cobro = cliente.app.state.cobros.nuevo(
        Decimal(monto), concepto, expiracion, creado_en, negocio_id=negocio_id
    )
    asyncio.run(cliente.app.state.almacen.guardar_cobro(cobro))
    return cobro


def _registrar_pago(
    cliente,
    cobro_id: str,
    transaccion_id: str,
    monto: str,
    pagado_en: int,
    numero: int,
) -> None:
    asyncio.run(
        cliente.app.state.almacen.registrar_pago(
            cobro_id,
            transaccion_id=transaccion_id,
            numero=numero,
            monto_recibido=Decimal(monto),
            monto_base=None,
            pagado_en=pagado_en,
            fuente="aviso",
        )
    )


def _cancelar_cobro(cliente, cobro_id: str) -> None:
    asyncio.run(cliente.app.state.almacen.cancelar(cobro_id, int(cliente.app.state.reloj.ahora())))


def test_historial_filtra_por_fecha_estado_y_limite(cliente) -> None:
    reloj = cliente.app.state.reloj
    fecha, inicio, _ = _reloj_tras_medianoche(reloj)
    negocio_id = cliente.get("/api/auth/sesion").json()["id"]
    ahora = int(reloj.ahora())

    pagado = _crear_cobro(cliente, negocio_id, ahora - 30)
    _registrar_pago(cliente, pagado.id, "tx-historial-1", "7.25", ahora - 20, 1)
    pendiente = _crear_cobro(cliente, negocio_id, ahora - 10, concepto="Pendiente")
    cancelado = _crear_cobro(cliente, negocio_id, ahora - 5, concepto="Cancelado")
    _cancelar_cobro(cliente, cancelado.id)
    fuera_de_fecha = _crear_cobro(cliente, negocio_id, inicio - 1, concepto="Día anterior")

    respuesta = cliente.get("/api/historial", params={"fecha": fecha})

    assert respuesta.status_code == 200
    assert respuesta.headers["cache-control"] == "no-store"
    assert respuesta.json()["fecha"] == fecha
    assert [fila["cobro_id"] for fila in respuesta.json()["cobros"]] == [
        cancelado.id,
        pendiente.id,
        pagado.id,
    ]
    assert all(fila["cobro_id"] != fuera_de_fecha.id for fila in respuesta.json()["cobros"])
    assert respuesta.json()["cobros"][-1]["monto"] == "10.00"
    assert respuesta.json()["cobros"][-1]["estado"] == "pagado"

    por_estado = cliente.get(
        "/api/historial", params={"fecha": fecha, "estado": "pagado", "limite": 1}
    )
    assert [fila["cobro_id"] for fila in por_estado.json()["cobros"]] == [pagado.id]

    por_defecto = cliente.get("/api/historial")
    assert por_defecto.status_code == 200
    assert por_defecto.json()["fecha"] == fecha

    for parametros in (
        {"fecha": "2026-02-31"},
        {"fecha": "ayer"},
        {"estado": "desconocido"},
        {"limite": 0},
        {"limite": 101},
    ):
        assert cliente.get("/api/historial", params=parametros).status_code == 422


def test_historial_aisla_los_cobros_por_negocio(cliente) -> None:
    reloj = cliente.app.state.reloj
    fecha, _, _ = _reloj_tras_medianoche(reloj)
    primer_negocio = cliente.get("/api/auth/sesion").json()
    cobro_propio = _crear_cobro(
        cliente, primer_negocio["id"], int(reloj.ahora()), concepto="Solo negocio uno"
    )

    assert cliente.post("/api/auth/cerrar-sesion").status_code == 204
    registro = cliente.post(
        "/api/auth/registro",
        json={
            "nombre": "Segundo negocio",
            "correo": "segundo-negocio@example.com",
            "contrasena": "Otra-contrasena-456",
        },
    )
    assert registro.status_code == 201

    historial_segundo = cliente.get("/api/historial", params={"fecha": fecha})
    assert historial_segundo.status_code == 200
    assert historial_segundo.json()["cobros"] == []

    assert cliente.post("/api/auth/cerrar-sesion").status_code == 204
    inicio_sesion = cliente.post(
        "/api/auth/iniciar-sesion",
        json={
            "correo": primer_negocio["correo"],
            "contrasena": "Contrasena-segura-123",
        },
    )
    assert inicio_sesion.status_code == 200
    historial_primero = cliente.get("/api/historial", params={"fecha": fecha})
    assert [fila["cobro_id"] for fila in historial_primero.json()["cobros"]] == [cobro_propio.id]


def test_historial_y_corte_requieren_sesion(cliente_sin_sesion) -> None:
    assert cliente_sin_sesion.get("/api/historial").status_code == 401
    assert cliente_sin_sesion.get("/api/historial/corte").status_code == 401


def test_corte_suma_pagos_reales_y_cuenta_estados_del_dia(cliente) -> None:
    reloj = cliente.app.state.reloj
    fecha, inicio, _ = _reloj_tras_medianoche(reloj)
    negocio_id = cliente.get("/api/auth/sesion").json()["id"]
    ahora = int(reloj.ahora())

    pagado = _crear_cobro(cliente, negocio_id, ahora - 50, monto="10.00", concepto="Monto distinto")
    _registrar_pago(cliente, pagado.id, "tx-corte-1", "7.00", ahora - 40, 1)
    _registrar_pago(cliente, pagado.id, "tx-corte-2", "4.25", ahora - 30, 2)

    pago_tardio = _crear_cobro(
        cliente, negocio_id, inicio - 100, monto="1.00", concepto="Pago tardío"
    )
    _registrar_pago(cliente, pago_tardio.id, "tx-corte-3", "0.50", ahora - 20, 1)

    cobro_vencido = _crear_cobro(
        cliente, negocio_id, ahora - 700, expiracion=600, concepto="Vencido"
    )
    cobro_pendiente = _crear_cobro(cliente, negocio_id, ahora - 10, concepto="Pendiente")
    cobro_cancelado = _crear_cobro(
        cliente, negocio_id, ahora - 5, expiracion=600, concepto="Cancelado"
    )
    _cancelar_cobro(cliente, cobro_cancelado.id)

    respuesta = cliente.get("/api/historial/corte", params={"fecha": fecha})

    assert respuesta.status_code == 200
    assert respuesta.headers["cache-control"] == "no-store"
    assert respuesta.json() == {
        "fecha": fecha,
        "zona_horaria": "America/Mexico_City",
        "total_cobrado": "11.75",
        "numero_de_pagos": 3,
        "pendientes": 1,
        "vencidos": 1,
        "cancelados": 1,
        "ahorro_estimado": "0.41",
    }
    assert cobro_vencido.id != cobro_pendiente.id != cobro_cancelado.id


def test_corte_respeta_medianoche_en_hora_de_mexico(cliente) -> None:
    reloj = cliente.app.state.reloj
    fecha, inicio, fin = _dia_local(reloj)
    reloj.avanzar(fin + 60 - reloj.ahora())
    negocio_id = cliente.get("/api/auth/sesion").json()["id"]
    cobro = _crear_cobro(
        cliente, negocio_id, inicio - 3600, monto="20.00", concepto="Cruza medianoche"
    )

    for numero, (monto, pagado_en) in enumerate(
        (("1.00", inicio - 1), ("2.00", inicio), ("3.00", fin - 1), ("4.00", fin)),
        start=1,
    ):
        _registrar_pago(
            cliente,
            cobro.id,
            f"tx-medianoche-{numero}",
            monto,
            pagado_en,
            numero,
        )

    respuesta = cliente.get("/api/historial/corte", params={"fecha": fecha})

    assert respuesta.status_code == 200
    assert respuesta.json()["total_cobrado"] == "5.00"
    assert respuesta.json()["numero_de_pagos"] == 2


@pytest.mark.parametrize(
    "concepto",
    ["=1+1", "+SUM(A1:A2)", "-1+1", "@SUM(A1:A2)", "\t=1+1", "\r=1+1"],
)
def test_csv_escapa_celdas_que_pueden_inyectar_formulas(cliente, concepto: str) -> None:
    reloj = cliente.app.state.reloj
    fecha, _, _ = _reloj_tras_medianoche(reloj)
    negocio_id = cliente.get("/api/auth/sesion").json()["id"]
    _crear_cobro(cliente, negocio_id, int(reloj.ahora()), concepto=concepto)

    respuesta = cliente.get("/api/historial/exportar.csv", params={"fecha": fecha})

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == "text/csv; charset=utf-8"
    assert f'filename="corte-{fecha}.csv"' in respuesta.headers["content-disposition"]
    filas = list(csv.reader(StringIO(respuesta.content.decode("utf-8-sig"))))
    assert any("'" + concepto in fila for fila in filas)
