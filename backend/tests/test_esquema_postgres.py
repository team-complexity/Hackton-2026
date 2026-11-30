"""Pruebas del esquema contra un PostgreSQL desechable (issue #110).

Convierten en pruebas automáticas las secciones C y D de
``supabase/consultas_de_verificacion.sql``: el estado de los cobros y que un
pago no se cuente dos veces (principio II).

Aplican las migraciones con ``app.migraciones`` en entorno local y cargan
``supabase/datos_de_prueba.sql``. Sin ``PRUEBAS_DATABASE_URL`` se saltan y no
imprimen la URL.
"""

from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from psycopg import sql

from app.migraciones import ejecutar

CARPETA_MIGRACIONES = Path(__file__).resolve().parents[2] / "supabase" / "migraciones"
TRANSACCION_EXISTENTE = "01PRUEBATRANSACCION0000001"

INSERTAR_PAGO = """
    insert into pagos (cobro_id, transaccion_id, numero, monto_recibido, pagado_en, fuente)
    values ('prueba-pagado', %s, 2, 80.00, now(), 'consulta')
"""


@pytest.fixture
def base_con_datos(base_vacia: str) -> str:
    """Base desechable con las migraciones y los datos de prueba (entorno local)."""
    codigo, _texto = ejecutar(
        base_vacia,
        CARPETA_MIGRACIONES,
        "aplicar",
        entorno="local",
        datos_de_prueba=True,
    )
    assert codigo == 0, "No se pudieron aplicar las migraciones con los datos de prueba."
    return base_vacia


@pytest.fixture
def conexion(base_con_datos: str) -> Iterator[psycopg.Connection]:
    """Conexión a la base con datos. Si falla, el error no incluye la URL."""
    try:
        abierta = psycopg.connect(base_con_datos, connect_timeout=5)
    except psycopg.Error as error:
        raise AssertionError(
            f"No se pudo conectar con la base desechable ({type(error).__name__})."
        ) from None
    with abierta:
        yield abierta


def _pagos_del_cobro(conexion: psycopg.Connection, cobro_id: str) -> tuple[int, object]:
    """Devuelve cuántos pagos tiene el cobro y su ``total_recibido`` según la vista."""
    fila = conexion.execute(
        "select numero_de_pagos, total_recibido from cobros_con_estado where id = %s",
        (cobro_id,),
    ).fetchone()
    assert fila is not None
    return int(fila[0]), fila[1]


def test_la_vista_devuelve_el_estado_de_cada_cobro_de_prueba(
    conexion: psycopg.Connection,
) -> None:
    """cobros_con_estado marca pendiente, pagado, vencido y cancelado (consultas, sección D)."""
    filas = conexion.execute(
        "select id, estado from cobros_con_estado where id like 'prueba-%' order by id"
    ).fetchall()
    assert dict(filas) == {
        "prueba-pendiente": "pendiente",
        "prueba-pagado": "pagado",
        "prueba-vencido": "vencido",
        "prueba-cancelado": "cancelado",
    }


def test_un_pago_repetido_con_on_conflict_no_se_cuenta_dos_veces(
    conexion: psycopg.Connection,
) -> None:
    """Repetir un transaccion_id con on conflict no agrega filas (principio II, sección C)."""
    antes = _pagos_del_cobro(conexion, "prueba-pagado")
    assert antes[0] == 1

    cursor = conexion.execute(
        INSERTAR_PAGO + " on conflict (transaccion_id) do nothing",
        (TRANSACCION_EXISTENTE,),
    )
    conexion.commit()

    assert cursor.rowcount == 0
    assert _pagos_del_cobro(conexion, "prueba-pagado") == antes


def test_un_transaccion_id_repetido_sin_on_conflict_lo_rechaza_la_base(
    conexion: psycopg.Connection,
) -> None:
    """Sin on conflict, la base lanza UniqueViolation y el pago no cambia (principio II)."""
    antes = _pagos_del_cobro(conexion, "prueba-pagado")

    with pytest.raises(psycopg.errors.UniqueViolation):
        conexion.execute(INSERTAR_PAGO, (TRANSACCION_EXISTENTE,))
    conexion.rollback()

    assert _pagos_del_cobro(conexion, "prueba-pagado") == antes


def test_vista_cobros_con_estado_no_vence_cobro_sin_expira_en(
    conexion: psycopg.Connection,
) -> None:
    """Un cobro con expira_en null sigue pendiente aunque lleve 48 h (spec 004, RF-009)."""
    conexion.execute(
        """
        insert into cobros (
            id, concepto, num_ref, creado_en, expira_en, fin_ventana, cancelado_en
        )
        values (
            'sin-vence', 'Tacos', '7654321',
            now() - interval '48 hours',
            null,
            now() - interval '24 hours',
            null
        )
        """
    )
    conexion.commit()
    fila = conexion.execute(
        "select estado from cobros_con_estado where id = %s",
        ("sin-vence",),
    ).fetchone()
    assert fila is not None
    assert fila[0] == "pendiente"


def _columnas(conexion: psycopg.Connection, tabla: str) -> dict[str, tuple]:
    """Nombre → (nullable, tipo, largo). Vacío si la tabla no existe (spec 005, T005)."""
    filas = conexion.execute(
        """
        select column_name, is_nullable, data_type, character_maximum_length
        from information_schema.columns
        where table_schema = 'public' and table_name = %s
        """,
        (tabla,),
    ).fetchall()
    return {str(fila[0]): (fila[1], fila[2], fila[3]) for fila in filas}


def _definiciones(conexion: psycopg.Connection, tabla: str, tipo: str) -> list[str]:
    filas = conexion.execute(
        """
        select pg_get_constraintdef(oid)
        from pg_constraint
        where conrelid = %s::regclass and contype = %s
        """,
        (f"public.{tabla}", tipo),
    ).fetchall()
    return [str(fila[0]).lower() for fila in filas]


def test_cobros_dispositivo_hash_es_char_64_y_rechaza_mayusculas_o_63(
    conexion: psycopg.Connection,
) -> None:
    """Hash opcional de 64 hex minúsculas. Mayúsculas o 63 caracteres no pasan (RF-018)."""
    columna = _columnas(conexion, "cobros").get("dispositivo_hash")
    assert columna == ("YES", "character", 64)
    checks = " ".join(_definiciones(conexion, "cobros", "c"))
    assert "dispositivo_hash" in checks
    assert "[0-9a-f]{64}" in checks

    conexion.execute(
        """
        insert into cobros (id, concepto, num_ref, creado_en, expira_en, fin_ventana)
        values ('hash-ok-1', 'Tacos', '1234567', now(), now() + interval '10 min',
                now() + interval '20 min')
        """
    )
    conexion.execute(
        "update cobros set dispositivo_hash = %s where id = 'hash-ok-1'",
        ("ab" * 32,),
    )
    fila = conexion.execute("select dispositivo_hash from cobros where id = 'hash-ok-1'").fetchone()
    assert fila is not None
    assert str(fila[0]).strip() == "ab" * 32
    conexion.commit()

    for valor in ("AB" * 32, "a" * 63):
        with pytest.raises(psycopg.errors.CheckViolation):
            conexion.execute(
                "update cobros set dispositivo_hash = %s where id = 'hash-ok-1'",
                (valor,),
            )
        conexion.rollback()


def test_dispositivos_guarda_la_suscripcion_con_retirado_opcional(
    conexion: psycopg.Connection,
) -> None:
    """La suscripción exige endpoint y llaves; retirado_en puede faltar (spec 005, RF-012)."""
    columnas = _columnas(conexion, "dispositivos")
    assert set(columnas) == {
        "dispositivo_hash",
        "endpoint",
        "p256dh",
        "auth",
        "creado_en",
        "confirmado_en",
        "retirado_en",
    }
    assert columnas["dispositivo_hash"] == ("NO", "character", 64)
    assert columnas["endpoint"][:2] == ("NO", "text")
    assert columnas["p256dh"][:2] == ("NO", "text")
    assert columnas["auth"][:2] == ("NO", "text")
    assert columnas["creado_en"][:2] == ("NO", "timestamp with time zone")
    assert columnas["confirmado_en"][:2] == ("NO", "timestamp with time zone")
    assert columnas["retirado_en"][:2] == ("YES", "timestamp with time zone")
    primarias = conexion.execute(
        """
        select a.attname
        from pg_index i
        join pg_attribute a
          on a.attrelid = i.indrelid and a.attnum = any (i.indkey)
        where i.indrelid = 'public.dispositivos'::regclass and i.indisprimary
        """
    ).fetchall()
    assert [fila[0] for fila in primarias] == ["dispositivo_hash"]


def test_notificaciones_referencia_el_pago_y_solo_acepta_sus_estados(
    conexion: psycopg.Connection,
) -> None:
    """Una notificación por pago, con estado, intentos y clase acotados (spec 005, RF-020)."""
    columnas = _columnas(conexion, "notificaciones")
    assert columnas["transaccion_id"][0] == "NO"
    assert columnas["cobro_id"][:2] == ("NO", "text")
    assert columnas["dispositivo_hash"] == ("NO", "character", 64)
    assert columnas["estado"][:2] == ("NO", "text")
    assert columnas["intentos"][:2] == ("NO", "integer")
    assert columnas["creada_en"][0] == "NO"
    assert columnas["actualizada_en"][0] == "NO"
    assert columnas["clase_error"][0] == "YES"
    for texto in _definiciones(conexion, "notificaciones", "f"):
        assert "references" in texto
    referencias = " ".join(_definiciones(conexion, "notificaciones", "f"))
    assert "references pagos" in referencias
    assert "references cobros" in referencias
    assert "references dispositivos" in referencias
    checks = " ".join(_definiciones(conexion, "notificaciones", "c"))
    for estado in ("pendiente", "mandada", "fallida", "vencida"):
        assert estado in checks
    assert "intentos" in checks
    for clase in ("temporal", "rechazada", "vencida"):
        assert clase in checks

    conexion.execute(
        """
        insert into cobros (id, concepto, num_ref, creado_en, expira_en, fin_ventana)
        values ('cobro-aviso', 'Tacos', '1234567', now(), now() + interval '10 min',
                now() + interval '20 min')
        """
    )
    conexion.execute(
        """
        insert into pagos (cobro_id, transaccion_id, numero, monto_recibido, pagado_en, fuente)
        values ('cobro-aviso', 'tx-aviso-1', 1, 1.00, now(), 'aviso')
        """
    )
    conexion.execute(
        """
        insert into dispositivos (
            dispositivo_hash, endpoint, p256dh, auth, creado_en, confirmado_en
        )
        values (%s, 'https://fcm.googleapis.com/ficticio', 'llave', 'auth', now(), now())
        """,
        ("ab" * 32,),
    )
    conexion.execute(
        """
        insert into notificaciones (
            transaccion_id, cobro_id, dispositivo_hash, estado, intentos,
            creada_en, actualizada_en, clase_error
        )
        values ('tx-aviso-1', 'cobro-aviso', %s, 'pendiente', 0, now(), now(), null)
        """,
        ("ab" * 32,),
    )
    conexion.commit()

    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        conexion.execute(
            """
            insert into notificaciones (
                transaccion_id, cobro_id, dispositivo_hash, estado, intentos,
                creada_en, actualizada_en
            )
            values ('tx-inexistente', 'cobro-aviso', %s, 'pendiente', 0, now(), now())
            """,
            ("ab" * 32,),
        )
    conexion.rollback()
    with pytest.raises(psycopg.errors.CheckViolation):
        conexion.execute(
            "update notificaciones set estado = 'otra' where transaccion_id = 'tx-aviso-1'"
        )
    conexion.rollback()
    with pytest.raises(psycopg.errors.CheckViolation):
        conexion.execute(
            "update notificaciones set intentos = -1 where transaccion_id = 'tx-aviso-1'"
        )
    conexion.rollback()
    with pytest.raises(psycopg.errors.CheckViolation):
        conexion.execute(
            "update notificaciones set clase_error = 'otra' where transaccion_id = 'tx-aviso-1'"
        )
    conexion.rollback()


def test_las_tablas_nuevas_tienen_rls_y_anon_no_entra(conexion: psycopg.Connection) -> None:
    """RLS activo y anon y authenticated sin permisos (spec 003, RF-022; spec 005)."""
    filas = conexion.execute(
        """
        select c.relname, c.relrowsecurity
        from pg_class c
        join pg_namespace n on n.oid = c.relnamespace
        where n.nspname = 'public'
          and c.relname in ('dispositivos', 'notificaciones')
        order by c.relname
        """
    ).fetchall()
    assert filas == [("dispositivos", True), ("notificaciones", True)]
    for rol in ("anon", "authenticated"):
        for tabla in ("dispositivos", "notificaciones"):
            conexion.execute(sql.SQL("set role {}").format(sql.Identifier(rol)))
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conexion.execute(sql.SQL("select * from {}").format(sql.Identifier(tabla)))
            conexion.rollback()
            conexion.execute("reset role")


def test_la_vista_trae_dispositivo_hash_con_security_invoker(
    conexion: psycopg.Connection,
) -> None:
    """cobros_con_estado sigue con security_invoker y ahora trae el hash (spec 005, plan H-8)."""
    columnas_vista = _columnas(conexion, "cobros_con_estado")
    assert columnas_vista.get("dispositivo_hash") is not None
    opciones = conexion.execute(
        "select reloptions from pg_class where relname = 'cobros_con_estado'"
    ).fetchone()
    assert opciones is not None and opciones[0] is not None
    assert "security_invoker=true" in opciones[0]
