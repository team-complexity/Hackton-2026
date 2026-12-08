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


_CELULAR_FICTICIO = "0" * 6 + "4321"
_INSERTAR_COBRO = """
    insert into cobros (
        id, concepto, num_ref, creado_en, expira_en, fin_ventana, monto,
        canal, celular, pn_transaccion_id, enlace_id, whatsapp_aviso,
        whatsapp_confirmacion, whatsapp_aviso_id, whatsapp_confirmacion_id
    )
    values (
        %s, 'Pastel', '1', '2020-01-01', %s, '2020-01-03', %s,
        %s, %s, %s, %s, %s, %s, %s, %s
    )
"""


def _insertar_cobro_al_celular(
    conexion: psycopg.Connection, identificador: str = "c-celular", **cambios: object
) -> None:
    campos = {
        "expira_en": "2020-01-02",
        "monto": 100,
        "canal": "celular",
        "celular": _CELULAR_FICTICIO,
        "pn_transaccion_id": None,
        "enlace_id": None,
        "whatsapp_aviso": None,
        "whatsapp_confirmacion": None,
        "whatsapp_aviso_id": None,
        "whatsapp_confirmacion_id": None,
    }
    conexion.execute(_INSERTAR_COBRO, (identificador, *(campos | cambios).values()))


def test_la_0007_declara_las_columnas_y_los_indices(conexion: psycopg.Connection) -> None:
    """Comprueba tipos, valores iniciales e índices (spec 007, RF-005, RF-082)."""
    filas = conexion.execute("""
        select column_name, data_type, character_maximum_length, is_nullable, column_default
        from information_schema.columns where table_schema = 'public' and table_name = 'cobros'
        """).fetchall()
    columnas = {nombre: info for nombre, *info in filas}
    assert columnas["canal"] == ["text", None, "NO", "'qr'::text"]
    assert columnas["celular"] == ["character", 10, "YES", None]
    assert columnas["avisar_whatsapp"] == ["boolean", None, "NO", "false"]
    for nombre in (
        "pn_transaccion_id",
        "enlace_id",
        "enlace_url",
        "whatsapp_aviso",
        "whatsapp_confirmacion",
        "whatsapp_aviso_id",
        "whatsapp_confirmacion_id",
    ):
        assert columnas[nombre] == ["text", None, "YES", None]

    filas = conexion.execute("""
        select c.relname, i.indisunique, pg_get_expr(i.indpred, i.indrelid)
        from pg_index i join pg_class c on c.oid = i.indexrelid
        where i.indrelid = 'cobros'::regclass
        """).fetchall()
    indices = {nombre: (unico, predicado) for nombre, unico, predicado in filas}
    assert indices["cobros_celular_por_fecha"] == (False, "(canal = 'celular'::text)")
    for campo in ("whatsapp_aviso", "whatsapp_confirmacion"):
        assert indices[f"cobros_por_{campo}"] == (True, f"({campo}_id IS NOT NULL)")


@pytest.mark.parametrize(
    "cambios",
    [
        {"canal": "otro"},
        {"celular": "x" * 10},
        {"celular": "0" * 9},
        {"celular": None},
        {"monto": None},
        {"expira_en": None},
        {"canal": "qr"},
        {"canal": "qr", "celular": None, "pn_transaccion_id": "push"},
        {"canal": "qr", "celular": None, "enlace_id": "enlace"},
        {"whatsapp_aviso": "otro"},
        {"whatsapp_confirmacion": "pendiente"},
    ],
)
def test_la_0007_rechaza_cobros_fuera_del_modelo(
    conexion: psycopg.Connection, cambios: dict[str, object]
) -> None:
    """Cada restricción se comprueba con su propio insert (spec 007, RF-005, RF-082)."""
    with pytest.raises(psycopg.errors.CheckViolation), conexion.transaction():
        _insertar_cobro_al_celular(conexion, **cambios)


@pytest.mark.parametrize(
    "campo", ["pn_transaccion_id", "enlace_id", "whatsapp_aviso_id", "whatsapp_confirmacion_id"]
)
def test_la_0007_rechaza_identificadores_repetidos(
    conexion: psycopg.Connection, campo: str
) -> None:
    """Los identificadores externos pertenecen a un solo cobro (spec 007, RF-006, RF-023)."""
    _insertar_cobro_al_celular(conexion, "c-primero", **{campo: "id-repetido"})
    with pytest.raises(psycopg.errors.UniqueViolation), conexion.transaction():
        _insertar_cobro_al_celular(conexion, "c-segundo", **{campo: "id-repetido"})


@pytest.mark.parametrize("metodo", [None, "CODI", "CARD", "otro"])
def test_la_0007_limita_el_metodo_del_pago(
    conexion: psycopg.Connection, metodo: str | None
) -> None:
    """Admite CoDi, tarjeta y los pagos anteriores sin método (spec 007, RF-060)."""
    orden = """
        insert into pagos (
            cobro_id, transaccion_id, numero, monto_recibido, pagado_en, fuente, metodo
        )
        values ('prueba-pagado', 'otra-transaccion', 2, 100, '2020-01-02', 'aviso', %s)
        returning metodo
        """
    if metodo == "otro":
        with pytest.raises(psycopg.errors.CheckViolation), conexion.transaction():
            conexion.execute(orden, (metodo,))
    else:
        assert conexion.execute(orden, (metodo,)).fetchone() == (metodo,)


def test_los_contactos_whatsapp_tienen_llave_y_quedan_privados(
    conexion: psycopg.Connection,
) -> None:
    """Verifica contacto, fecha, RLS y revocación de permisos (spec 007, RF-016, RF-082)."""
    orden = "insert into contactos_whatsapp (celular, ultimo_mensaje_en) values (%s, %s)"
    assert conexion.execute(
        "select relrowsecurity from pg_class where oid = 'contactos_whatsapp'::regclass"
    ).fetchone() == (True,)
    conexion.execute(orden, (_CELULAR_FICTICIO, "2020-01-02"))
    casos = [
        (psycopg.errors.UniqueViolation, _CELULAR_FICTICIO, "2020-01-03"),
        (psycopg.errors.CheckViolation, "x" * 10, "2020-01-03"),
        (psycopg.errors.NotNullViolation, "0" * 6 + "1234", None),
    ]
    for error, celular, instante in casos:
        with pytest.raises(error), conexion.transaction():
            conexion.execute(orden, (celular, instante))
    for rol in ("anon", "authenticated"):
        for relacion in ("contactos_whatsapp", "cobros_con_estado"):
            for permiso in ("select", "insert", "update", "delete"):
                assert conexion.execute(
                    "select has_table_privilege(%s, %s, %s)", (rol, relacion, permiso)
                ).fetchone() == (False,)


def test_la_vista_solo_marca_doble_pago_en_cobros_al_celular(
    conexion: psycopg.Connection,
) -> None:
    """Expone los campos nuevos y conserva el cálculo del estado (spec 007, RF-061)."""
    _insertar_cobro_al_celular(conexion, enlace_id="enlace", pn_transaccion_id="push")
    consulta = """
        select canal, celular, enlace_id, pn_transaccion_id, enlace_url, avisar_whatsapp,
               whatsapp_aviso, whatsapp_confirmacion, whatsapp_aviso_id, whatsapp_confirmacion_id,
               pagado_dos_veces, estado
        from cobros_con_estado where id = 'c-celular'
        """
    resultado = conexion.execute(consulta).fetchone()
    assert resultado is not None
    assert resultado == (
        "celular",
        _CELULAR_FICTICIO,
        "enlace",
        "push",
        None,
        False,
        None,
        None,
        None,
        None,
        False,
        "vencido",
    )
    for numero in (1, 2):
        conexion.execute(
            """
            insert into pagos (cobro_id, transaccion_id, numero, monto_recibido, pagado_en, fuente)
            values ('c-celular', %s, %s, 100, '2020-01-03', 'aviso')
            """,
            (f"p-celular-{numero}", numero),
        )
        fila = conexion.execute(consulta).fetchone()
        assert fila is not None
        assert fila[-2:] == (numero == 2, "pagado")
    conexion.execute(INSERTAR_PAGO, ("segundo-qr",))
    assert conexion.execute(
        "select pagado_dos_veces from cobros_con_estado where id = 'prueba-pagado'"
    ).fetchone() == (False,)
