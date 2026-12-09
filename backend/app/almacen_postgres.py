"""Almacén sobre PostgreSQL (spec 003, RF-001 a RF-009, RF-020, RF-021).

El constructor no abre conexiones: las pruebas importan la app y, si lo hiciera,
con ``DATABASE_URL`` en el entorno tocarían la base real (QT-8, CE-011).
"""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal
from types import EllipsisType
from typing import TypeVar

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from pydantic import SecretStr

from app.almacen import (
    _EDAD_MAXIMA_PENDIENTE,
    Almacen,
    Cuenta,
    ErrorDeAlmacen,
    ErrorDeDatos,
    NotificacionPendiente,
    Suscripcion,
)
from app.cobros import Cobro, Pago
from app.reloj import Reloj

_T = TypeVar("_T")
_Fila = dict[str, object]

# Horas del Reloj, nunca now() (DP-10). ultima_consulta_pey no se escribe (DP-12).
# Parámetros %s: el SQL no se arma con los datos.
_SQL_INSERTAR_COBRO = """
insert into cobros (
    id, negocio_id, monto, concepto, num_ref, codi_qr_id, qr, qr_imagen,
    creado_en, expira_en, fin_ventana, cancelado_en, dispositivo_hash,
    canal, celular, pn_transaccion_id, enlace_id, enlace_url, avisar_whatsapp,
    whatsapp_aviso, whatsapp_confirmacion, whatsapp_aviso_id, whatsapp_confirmacion_id
) values (
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
)
"""

_SQL_GUARDAR_QR = """
update cobros
set codi_qr_id = %s, qr = %s, qr_imagen = %s
where id = %s
"""

_SQL_BORRAR = "delete from cobros where id = %s"

_SQL_VINCULAR_PUSH = """
update cobros set pn_transaccion_id = %s where id = %s
"""

_SQL_VINCULAR_ENLACE = """
update cobros set enlace_id = %s, enlace_url = %s
where id = %s and enlace_id is null
returning enlace_id, enlace_url
"""

_SQL_ENLACE_GUARDADO = "select enlace_id, enlace_url from cobros where id = %s"

_SQL_CANCELAR_DUDOSO = """
update cobros set cancelado_en = coalesce(cancelado_en, %s), pn_transaccion_id = null
where id = %s
returning cancelado_en
"""

_SQL_CANCELAR = """
update cobros
set cancelado_en = %s
where id = %s and cancelado_en is null
"""

_SQL_PAGO = """
insert into pagos (
    cobro_id, transaccion_id, numero, monto_recibido, monto_base,
    pagado_en, fuente, registrado_en, metodo
) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
on conflict (transaccion_id) do nothing
returning id
"""

_SQL_AVISO = """
insert into avisos_webhook (webhook_id, tipo, recibido_en)
values (%s, %s, %s)
on conflict (webhook_id) do nothing
returning webhook_id
"""

_SQL_AVISO_VISTO = "select 1 from avisos_webhook where webhook_id = %s"

_SQL_LEER_COBRO = """
select id, negocio_id, monto, concepto, num_ref, codi_qr_id, qr, qr_imagen,
       creado_en, expira_en, fin_ventana, cancelado_en, dispositivo_hash,
       canal, celular, pn_transaccion_id, enlace_id, enlace_url, avisar_whatsapp,
       whatsapp_aviso, whatsapp_confirmacion, whatsapp_aviso_id, whatsapp_confirmacion_id
from cobros
"""

_SQL_POR_ID = _SQL_LEER_COBRO + "where id = %s"
_SQL_POR_QR = _SQL_LEER_COBRO + "where codi_qr_id = %s"
_SQL_POR_PUSH = _SQL_LEER_COBRO + "where pn_transaccion_id = %s"
_SQL_POR_ENLACE = _SQL_LEER_COBRO + "where enlace_id = %s"
_SQL_POR_WHATSAPP = (
    _SQL_LEER_COBRO + "where whatsapp_aviso_id = %s or whatsapp_confirmacion_id = %s"
)

_SQL_GUARDAR_CONTACTO = """
insert into contactos_whatsapp (celular, ultimo_mensaje_en)
values (%s, %s)
on conflict (celular) do update
set ultimo_mensaje_en = greatest(contactos_whatsapp.ultimo_mensaje_en, excluded.ultimo_mensaje_en)
"""

_SQL_ULTIMO_MENSAJE = "select ultimo_mensaje_en from contactos_whatsapp where celular = %s"

_SQL_ESTADO_WHATSAPP = """
update cobros
set whatsapp_aviso = coalesce(%s, whatsapp_aviso),
    whatsapp_confirmacion = coalesce(%s, whatsapp_confirmacion),
    whatsapp_aviso_id = case when %s then %s else whatsapp_aviso_id end,
    whatsapp_confirmacion_id = case when %s then %s else whatsapp_confirmacion_id end
where id = %s
returning id
"""
_SQL_VENTANA = (
    _SQL_LEER_COBRO
    + """
where fin_ventana > %s
  and fin_ventana <= %s
  and (
    (canal = 'qr' and nullif(codi_qr_id, '') is not null)
    or (canal = 'celular' and (pn_transaccion_id is not null or enlace_id is not null))
  )
order by fin_ventana
"""
)

_SQL_CONTAR_CELULAR_DESDE = """
select count(*) as total from cobros where canal = 'celular' and creado_en >= %s
"""
_SQL_CONTAR_POR_NEGOCIO = _SQL_CONTAR_CELULAR_DESDE + "and negocio_id = %s"
_SQL_CONTAR_POR_CELULAR = _SQL_CONTAR_CELULAR_DESDE + "and celular = %s"

_SQL_GUARDAR_DISPOSITIVO = """
insert into dispositivos (
    dispositivo_hash, endpoint, p256dh, auth, creado_en, confirmado_en
) values (%s, %s, %s, %s, %s, %s)
on conflict (dispositivo_hash) do update
set endpoint = excluded.endpoint,
    p256dh = excluded.p256dh,
    auth = excluded.auth,
    confirmado_en = excluded.confirmado_en,
    retirado_en = null
"""

_SQL_DISPOSITIVO_VIGENTE = """
select dispositivo_hash, endpoint, p256dh, auth, creado_en, confirmado_en
from dispositivos
where dispositivo_hash = %s and retirado_en is null
"""

_SQL_RETIRAR_DISPOSITIVO = """
update dispositivos
set retirado_en = %s
where dispositivo_hash = %s
"""

_SQL_RESERVAR = """
insert into notificaciones (
    transaccion_id, cobro_id, dispositivo_hash, estado, intentos,
    creada_en, actualizada_en
) values (%s, %s, %s, 'pendiente', 0, %s, %s)
on conflict (transaccion_id) do nothing
returning transaccion_id
"""

_SQL_MARCAR = """
update notificaciones
set estado = %s, intentos = %s, clase_error = %s, actualizada_en = %s
where transaccion_id = %s
"""

_SQL_VIEJAS = """
update notificaciones
set estado = 'fallida', actualizada_en = %s
where estado = 'pendiente' and creada_en <= %s
"""

_SQL_PENDIENTES = """
select transaccion_id, cobro_id, dispositivo_hash, estado, intentos,
       clase_error, creada_en
from notificaciones
where estado = 'pendiente' and intentos < 4
order by creada_en
"""

_SQL_PAGOS = """
select cobro_id, transaccion_id, numero, monto_recibido, monto_base,
       pagado_en, fuente, metodo
from pagos
where cobro_id = any(%s)
order by numero
"""

_SQL_LEER_MARCA = "select conciliado_hasta from estado_del_servidor where unico"

_SQL_GUARDAR_MARCA = """
insert into estado_del_servidor (unico, conciliado_hasta)
values (true, %s)
on conflict (unico) do update
set conciliado_hasta = excluded.conciliado_hasta
"""

_SQL_RESPONDE = "select 1"

_SQL_CREAR_CUENTA = """
insert into negocios (id, nombre, correo, contrasena_hash)
values (%s, %s, %s, %s)
"""
_SQL_CUENTA_POR_CORREO = """
select id, nombre, correo, contrasena_hash, plan
from negocios
where lower(correo) = %s
"""
_SQL_CUENTA_POR_ID = """
select id, nombre, correo, contrasena_hash, plan
from negocios
where id = %s
"""
_SQL_GUARDAR_SESION = """
insert into sesiones_autenticacion (token_hash, negocio_id, creada_en, expira_en)
values (%s, %s, %s, %s)
"""
_SQL_CUENTA_DE_SESION = """
select negocios.id, negocios.nombre, negocios.correo, negocios.contrasena_hash, negocios.plan
from sesiones_autenticacion
join negocios on negocios.id = sesiones_autenticacion.negocio_id
where sesiones_autenticacion.token_hash = %s
  and sesiones_autenticacion.expira_en > %s
"""
_SQL_REVOCAR_SESION = "delete from sesiones_autenticacion where token_hash = %s"


class _SinRegistrosDelPool(logging.Filter):
    """Descarta lo que registra psycopg_pool al fallar una conexión.

    Ese texto trae el usuario, el host y el puerto de la URL (RF-021, CE-010). Quien
    llama ya deja su línea con la operación y la clase del error.
    """

    def filter(self, registro: logging.LogRecord) -> bool:
        """Nada del pool llega a los registros (spec 003, RF-021)."""
        del registro
        return False


def _callar_al_pool() -> None:
    """Pone el filtro una sola vez, aunque se abran varios almacenes (spec 003, RF-021)."""
    registro = logging.getLogger("psycopg.pool")
    if not any(isinstance(filtro, _SinRegistrosDelPool) for filtro in registro.filters):
        registro.addFilter(_SinRegistrosDelPool())


class AlmacenPostgres(Almacen):
    """Pool de 1 a 3 conexiones y el SQL del modelo (spec 003, RF-020, RF-006, DP-10).

    ``configurado`` es verdadero: hay URL, aunque la base todavía no responda.
    """

    def __init__(self, url: SecretStr, reloj: Reloj) -> None:
        self._reloj = reloj
        self.configurado = True
        # open=False y nada de connect aquí (QT-8, CE-011). El nombre no es la URL (RF-021).
        self._pool = AsyncConnectionPool(
            url.get_secret_value(),
            min_size=1,
            max_size=3,
            open=False,
            name="almacen",
            kwargs={"connect_timeout": 5},
        )

    async def abrir(self) -> None:
        """Abre el pool sin esperar a que la base conteste (spec 003, RF-020, RF-021)."""
        _callar_al_pool()
        await self._pool.open(wait=False)

    async def cerrar(self) -> None:
        """Cierra el pool (spec 003, RF-020)."""
        await self._pool.close()

    async def guardar_cobro(self, cobro: Cobro, espera: float = 5) -> None:
        """Inserta el cobro con la hora del reloj (spec 003, RF-001, DP-12).

        No escribe ``ultima_consulta_pey``: esa hora se queda en memoria.
        """

        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(_SQL_INSERTAR_COBRO, _parametros_cobro(cobro))

        await self._correr("guardar cobro", espera, trabajo)

    async def guardar_qr(self, cobro: Cobro, espera: float = 5) -> None:
        """Guarda el id de pey, el texto del QR y la imagen (spec 003, RF-010, RF-011)."""

        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(
                    _SQL_GUARDAR_QR,
                    (
                        _vacio_a_null(cobro.codi_qr_id),
                        _vacio_a_null(cobro.qr),
                        cobro.qr_imagen,
                        cobro.id,
                    ),
                )

        await self._correr("guardar QR", espera, trabajo)

    async def borrar_cobro(self, cobro_id: str, espera: float = 5) -> None:
        """Borra la fila del cobro (spec 003, RF-052)."""

        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(_SQL_BORRAR, (cobro_id,))

        await self._correr("borrar cobro", espera, trabajo)

    async def cancelar(self, cobro_id: str, cancelado_en: int, espera: float = 5) -> None:
        """Escribe la hora solo si ``cancelado_en`` sigue vacío (spec 003, RF-004)."""

        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(
                    _SQL_CANCELAR,
                    (_instante(cancelado_en), cobro_id),
                )

        await self._correr("cancelar", espera, trabajo)

    async def registrar_pago(
        self,
        cobro_id: str,
        *,
        transaccion_id: str,
        numero: int,
        monto_recibido: Decimal,
        monto_base: Decimal | None,
        pagado_en: int,
        fuente: str,
        webhook_id: str | None = None,
        tipo_aviso: str = "",
        espera: float = 5,
        metodo: str | None = None,
    ) -> bool:
        """Inserta el pago y, si viene, el aviso, en una transacción (spec 003, RF-007, DP-9).

        Devuelve verdadero solo si el ``insert`` del pago devolvió fila.
        No guarda datos de quien paga: no hay columna para ellos (RF-009).
        Conserva el método informado por pey (spec 007, RF-060).
        """

        async def trabajo() -> bool:
            ahora = _instante(self._reloj.ahora())
            async with self._conexion(espera) as conexion, conexion.transaction():
                cursor = await conexion.execute(
                    _SQL_PAGO,
                    (
                        cobro_id,
                        transaccion_id,
                        numero,
                        monto_recibido,
                        monto_base,
                        _instante(pagado_en),
                        fuente,
                        ahora,
                        metodo,
                    ),
                )
                fila = await cursor.fetchone()
                if webhook_id:
                    await conexion.execute(_SQL_AVISO, (webhook_id, tipo_aviso, ahora))
                return fila is not None

        return await self._correr("registrar pago", espera, trabajo)

    async def guardar_aviso(self, webhook_id: str, tipo: str, espera: float = 5) -> bool:
        """Guarda una sola vez y dice si lo insertó (spec 003, RF-003; spec 007, RF-014)."""

        async def trabajo() -> bool:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(
                    _SQL_AVISO,
                    (webhook_id, tipo, _instante(self._reloj.ahora())),
                )
                return await cursor.fetchone() is not None

        return await self._correr("guardar aviso", espera, trabajo)

    async def aviso_visto(self, webhook_id: str, espera: float = 5) -> bool:
        """Verdadero si ese ``webhook-id`` ya está guardado (spec 003, RF-003)."""

        async def trabajo() -> bool:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(_SQL_AVISO_VISTO, (webhook_id,))
                return await cursor.fetchone() is not None

        return await self._correr("cargar cobro", espera, trabajo)

    async def guardar_contacto(self, celular: str, momento: float, espera: float = 5) -> None:
        """Conserva la hora más reciente del cliente (spec 007, RF-016)."""

        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(_SQL_GUARDAR_CONTACTO, (celular, _instante(momento)))

        await self._correr("guardar contacto de WhatsApp", espera, trabajo)

    async def ultimo_mensaje(self, celular: str, espera: float = 5) -> float | None:
        """Devuelve la hora del último mensaje (spec 007, RF-016, RF-021)."""

        async def trabajo() -> float | None:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(_SQL_ULTIMO_MENSAJE, (celular,))
                fila = await cursor.fetchone()
                return _fecha(fila["ultimo_mensaje_en"]).timestamp() if fila is not None else None

        return await self._correr("cargar contacto de WhatsApp", espera, trabajo)

    async def guardar_estado_whatsapp(
        self,
        cobro: Cobro,
        *,
        aviso: str | None = None,
        confirmacion: str | None = None,
        aviso_id: str | None | EllipsisType = ...,
        confirmacion_id: str | None | EllipsisType = ...,
        espera: float = 5,
    ) -> None:
        """Actualiza los campos indicados de WhatsApp (spec 007, RF-023, RF-025)."""
        operacion = "guardar estado de WhatsApp"

        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(
                    _SQL_ESTADO_WHATSAPP,
                    (
                        aviso,
                        confirmacion,
                        aviso_id is not ...,
                        None if aviso_id is ... else aviso_id,
                        confirmacion_id is not ...,
                        None if confirmacion_id is ... else confirmacion_id,
                        cobro.id,
                    ),
                )
                if await cursor.fetchone() is None:
                    raise ErrorDeDatos(operacion, "ForeignKeyViolation")

        await self._correr(operacion, espera, trabajo)

    async def cargar_por_whatsapp_id(self, wamid: str, espera: float = 5) -> Cobro | None:
        """Arma el cobro por el id del aviso o la confirmación (spec 007, RF-023, RF-025)."""
        return await self._cargar_un_cobro(_SQL_POR_WHATSAPP, (wamid, wamid), espera)

    async def cargar_por_id(self, cobro_id: str, espera: float = 5) -> Cobro | None:
        """Arma el cobro y sus pagos ordenados por número (spec 003, RF-005, RF-008)."""
        return await self._cargar_un_cobro(_SQL_POR_ID, (cobro_id,), espera)

    async def cargar_por_codi_qr(self, codi_qr_id: str, espera: float = 5) -> Cobro | None:
        """Arma el cobro a partir del id de pey (spec 003, RF-005)."""
        return await self._cargar_un_cobro(_SQL_POR_QR, (codi_qr_id,), espera)

    async def cargar_por_pn_transaccion(
        self, transaccion_id: str, espera: float = 5
    ) -> Cobro | None:
        """Arma el cobro por el id del push (spec 007, RF-006)."""
        return await self._cargar_un_cobro(_SQL_POR_PUSH, (transaccion_id,), espera)

    async def cargar_por_enlace(self, enlace_id: str, espera: float = 5) -> Cobro | None:
        """Arma el cobro por el id del enlace (spec 007, RF-006)."""
        return await self._cargar_un_cobro(_SQL_POR_ENLACE, (enlace_id,), espera)

    async def _cargar_un_cobro(
        self, consulta: str, identificadores: tuple[str, ...], espera: float
    ) -> Cobro | None:

        async def trabajo() -> Cobro | None:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(consulta, identificadores)
                fila = await cursor.fetchone()
                if fila is None:
                    return None
                return (await self._armar_varios(conexion, [fila]))[0]

        return await self._correr("cargar cobro", espera, trabajo)

    async def vincular_push(self, cobro_id: str, transaccion_id: str, espera: float = 5) -> None:
        """Guarda el identificador único de la transacción de push (spec 007, RF-005, RF-006)."""

        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(_SQL_VINCULAR_PUSH, (transaccion_id, cobro_id))

        await self._correr("vincular push", espera, trabajo)

    async def vincular_enlace(
        self, cobro_id: str, enlace_id: str, enlace_url: str, espera: float = 5
    ) -> tuple[str, str | None] | None:
        """Devuelve el enlace definitivo aunque otra petición lo haya creado (spec 007, RF-073)."""

        async def trabajo() -> tuple[str, str | None] | None:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(
                    _SQL_VINCULAR_ENLACE, (enlace_id, enlace_url, cobro_id)
                )
                if await cursor.fetchone() is not None:
                    return enlace_id, enlace_url
                # Una nueva sentencia ve el enlace confirmado por una transacción concurrente.
                cursor = await conexion.execute(_SQL_ENLACE_GUARDADO, (cobro_id,))
                fila = await cursor.fetchone()
                if fila is None or fila["enlace_id"] is None:
                    return None
                return str(fila["enlace_id"]), _texto_o_nada(fila["enlace_url"])

        return await self._correr("vincular enlace", espera, trabajo)

    async def cancelar_dudoso(
        self, cobro_id: str, cancelado_en: int, espera: float = 5
    ) -> int | None:
        """Cancela el cobro y deja vacío el id de push (spec 007, RF-008, DP-2)."""

        async def trabajo() -> int | None:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(
                    _SQL_CANCELAR_DUDOSO, (_instante(cancelado_en), cobro_id)
                )
                fila = await cursor.fetchone()
                return None if fila is None else _unix_o_nada(fila["cancelado_en"])

        return await self._correr("cancelar cobro dudoso", espera, trabajo)

    async def contar_al_celular_desde(
        self, negocio_id: str, desde: float, espera: float = 5
    ) -> int:
        """Cuenta los cobros al celular de la cuenta (spec 007, RF-056)."""
        return await self._contar_cobros(_SQL_CONTAR_POR_NEGOCIO, negocio_id, desde, espera)

    async def contar_celular_desde(self, celular: str, desde: float, espera: float = 5) -> int:
        """Cuenta los cobros dirigidos al celular (spec 007, RF-068)."""
        return await self._contar_cobros(_SQL_CONTAR_POR_CELULAR, celular, desde, espera)

    async def _contar_cobros(self, consulta: str, valor: str, desde: float, espera: float) -> int:
        async def trabajo() -> int:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(consulta, (_instante(desde), valor))
                fila = await cursor.fetchone()
                assert fila is not None
                return int(str(fila["total"]))

        return await self._correr("contar cobros al celular", espera, trabajo)

    async def cobros_con_ventana_terminada(
        self, desde: float, hasta: float, espera: float = 5
    ) -> list[Cobro]:
        """Cobros consultables ordenados por fin de ventana (spec 003, RF-061; spec 007, RF-007)."""

        async def trabajo() -> list[Cobro]:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(
                    _SQL_VENTANA,
                    (_instante(desde), _instante(hasta)),
                )
                filas = await cursor.fetchall()
                return await self._armar_varios(conexion, list(filas))

        return await self._correr("conciliar", espera, trabajo)

    async def leer_conciliado_hasta(self, espera: float = 5) -> float | None:
        """La marca, o nada si la tabla sigue vacía (spec 003, RF-061)."""

        async def trabajo() -> float | None:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(_SQL_LEER_MARCA)
                fila = await cursor.fetchone()
                if fila is None:
                    return None
                momento = fila["conciliado_hasta"]
                if not isinstance(momento, datetime):
                    raise ErrorDeDatos("latido", "DataError")
                return _unix_marca(momento)

        return await self._correr("latido", espera, trabajo)

    async def guardar_conciliado_hasta(self, momento: float, espera: float = 5) -> None:
        """Crea o sustituye la única fila de la marca (spec 003, RF-061, DP-10)."""

        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(_SQL_GUARDAR_MARCA, (_instante(momento),))

        await self._correr("latido", espera, trabajo)

    async def responde(self, espera: float = 2) -> bool:
        """``select 1``. Por defecto espera 2 s (spec 003, RF-023, DP-31)."""

        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(_SQL_RESPONDE)

        await self._correr("salud", espera, trabajo)
        return True

    async def crear_cuenta(self, cuenta: Cuenta, espera: float = 5) -> None:
        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(
                    _SQL_CREAR_CUENTA,
                    (cuenta.id, cuenta.nombre, cuenta.correo, cuenta.contrasena_hash),
                )

        await self._correr("crear cuenta", espera, trabajo)

    async def cuenta_por_correo(self, correo: str, espera: float = 5) -> Cuenta | None:
        async def trabajo() -> Cuenta | None:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(_SQL_CUENTA_POR_CORREO, (correo.lower(),))
                fila = await cursor.fetchone()
                return None if fila is None else _cuenta(fila)

        return await self._correr("buscar cuenta", espera, trabajo)

    async def cuenta_por_id(self, cuenta_id: str, espera: float = 5) -> Cuenta | None:
        async def trabajo() -> Cuenta | None:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(_SQL_CUENTA_POR_ID, (cuenta_id,))
                fila = await cursor.fetchone()
                return None if fila is None else _cuenta(fila)

        return await self._correr("buscar cuenta", espera, trabajo)

    async def guardar_sesion(
        self, token_hash: str, cuenta_id: str, expira_en: float, espera: float = 5
    ) -> None:
        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(
                    _SQL_GUARDAR_SESION,
                    (
                        token_hash,
                        cuenta_id,
                        _instante(self._reloj.ahora()),
                        _instante(expira_en),
                    ),
                )

        await self._correr("guardar sesión", espera, trabajo)

    async def cuenta_de_sesion(
        self, token_hash: str, ahora: float, espera: float = 5
    ) -> Cuenta | None:
        async def trabajo() -> Cuenta | None:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(
                    _SQL_CUENTA_DE_SESION, (token_hash, _instante(ahora))
                )
                fila = await cursor.fetchone()
                return None if fila is None else _cuenta(fila)

        return await self._correr("consultar sesión", espera, trabajo)

    async def revocar_sesion(self, token_hash: str, espera: float = 5) -> None:
        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(_SQL_REVOCAR_SESION, (token_hash,))

        await self._correr("revocar sesión", espera, trabajo)

    async def guardar_dispositivo(
        self,
        dispositivo_hash: str,
        endpoint: str,
        p256dh: str,
        auth: str,
        ahora: float,
        espera: float = 5,
    ) -> None:
        """Inserta o confirma. El conflicto vacía ``retirado_en`` y no toca ``creado_en``.

        (spec 005, RF-012).
        """
        momento = _instante(ahora)

        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(
                    _SQL_GUARDAR_DISPOSITIVO,
                    (dispositivo_hash, endpoint, p256dh, auth, momento, momento),
                )

        await self._correr("guardar dispositivo", espera, trabajo)

    async def dispositivo_vigente(
        self, dispositivo_hash: str, espera: float = 5
    ) -> Suscripcion | None:
        """La fila vigente, o nada si está retirada o no existe (spec 005, RF-012, RF-024)."""

        async def trabajo() -> Suscripcion | None:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(_SQL_DISPOSITIVO_VIGENTE, (dispositivo_hash,))
                fila = await cursor.fetchone()
                if fila is None:
                    return None
                return _suscripcion(fila)

        return await self._correr("cargar dispositivo", espera, trabajo)

    async def retirar_dispositivo(
        self, dispositivo_hash: str, ahora: float, espera: float = 5
    ) -> None:
        """Escribe ``retirado_en`` (spec 005, RF-024)."""

        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(
                    _SQL_RETIRAR_DISPOSITIVO,
                    (_instante(ahora), dispositivo_hash),
                )

        await self._correr("retirar dispositivo", espera, trabajo)

    async def reservar_notificacion(
        self,
        transaccion_id: str,
        cobro_id: str,
        dispositivo_hash: str,
        ahora: float,
        espera: float = 5,
    ) -> bool:
        """Inserta con ``on conflict do nothing``. Verdadero solo si insertó (spec 005, RF-020)."""
        momento = _instante(ahora)

        async def trabajo() -> bool:
            async with self._conexion(espera) as conexion:
                cursor = await conexion.execute(
                    _SQL_RESERVAR,
                    (transaccion_id, cobro_id, dispositivo_hash, momento, momento),
                )
                return await cursor.fetchone() is not None

        return await self._correr("reservar notificación", espera, trabajo)

    async def marcar_notificacion(
        self,
        transaccion_id: str,
        estado: str,
        intentos: int,
        clase_error: str | None,
        ahora: float,
        espera: float = 5,
    ) -> None:
        """Guarda estado, intentos y clase. Un dato inválido es ``ErrorDeDatos``.

        (spec 005, RF-023, RF-024).
        """

        async def trabajo() -> None:
            async with self._conexion(espera) as conexion:
                await conexion.execute(
                    _SQL_MARCAR,
                    (estado, intentos, clase_error, _instante(ahora), transaccion_id),
                )

        await self._correr("marcar notificación", espera, trabajo)

    async def notificaciones_pendientes(
        self, ahora: float, espera: float = 5
    ) -> list[NotificacionPendiente]:
        """Marca fallidas las pendientes de 24 h o más y devuelve el resto (data-model §3)."""
        momento = _instante(ahora)
        limite = _instante(ahora - _EDAD_MAXIMA_PENDIENTE)

        async def trabajo() -> list[NotificacionPendiente]:
            async with self._conexion(espera) as conexion, conexion.transaction():
                await conexion.execute(_SQL_VIEJAS, (momento, limite))
                cursor = await conexion.execute(_SQL_PENDIENTES)
                filas = await cursor.fetchall()
                return [_notificacion(fila) for fila in filas]

        return await self._correr("notificaciones pendientes", espera, trabajo)

    @asynccontextmanager
    async def _conexion(self, espera: float) -> AsyncIterator[psycopg.AsyncConnection]:
        """Saca una conexión del pool y lee las filas como diccionarios."""
        async with self._pool.connection(timeout=espera) as conexion:
            conexion.row_factory = dict_row
            yield conexion

    async def _correr(
        self,
        operacion: str,
        espera: float,
        trabajo: Callable[[], Awaitable[_T]],
    ) -> _T:
        """Corta a ``espera`` segundos, sin el texto de psycopg (spec 003, RF-021, DP-15)."""
        try:
            return await asyncio.wait_for(trabajo(), espera)
        except TimeoutError:
            raise ErrorDeAlmacen(operacion, TimeoutError.__name__) from None
        except psycopg.Error as error:
            raise _clasificar(error, operacion) from None

    async def _armar_varios(
        self,
        conexion: psycopg.AsyncConnection,
        filas: list[_Fila],
    ) -> list[Cobro]:
        """Carga los pagos de esas filas, ordenados por ``numero`` (spec 003, RF-008)."""
        if not filas:
            return []
        ids = [str(fila["id"]) for fila in filas]
        cursor = await conexion.execute(_SQL_PAGOS, (ids,))
        por_cobro: dict[str, list[_Fila]] = {cobro_id: [] for cobro_id in ids}
        for pago in await cursor.fetchall():
            por_cobro[str(pago["cobro_id"])].append(pago)
        return [self._cobro(fila, por_cobro[str(fila["id"])]) for fila in filas]

    def _cobro(self, fila: _Fila, pagos: list[_Fila]) -> Cobro:
        """Cobro nuevo con el reloj del servidor (spec 003, RF-006; spec 004, RF-008).

        Null de texto vuelve como ``""``. ``expira_en`` null vuelve como None.
        """
        monto = _decimal_o_nada(fila["monto"])
        ordenados = sorted(pagos, key=lambda pago: int(str(pago["numero"])))
        return Cobro(
            id=str(fila["id"]),
            negocio_id=None if fila["negocio_id"] is None else str(fila["negocio_id"]),
            monto=monto,
            concepto=str(fila["concepto"]),
            num_ref=str(fila["num_ref"]),
            creado_en=_unix_entero(_fecha(fila["creado_en"])),
            expira_en=_unix_o_nada(fila["expira_en"]),
            fin_ventana=_unix_entero(_fecha(fila["fin_ventana"])),
            reloj=self._reloj,
            codi_qr_id=_null_a_vacio(fila["codi_qr_id"]),
            qr=_null_a_vacio(fila["qr"]),
            qr_imagen=_texto_o_nada(fila["qr_imagen"]),
            cancelado_en=_unix_o_nada(fila["cancelado_en"]),
            dispositivo_hash=_hash_o_nada(fila["dispositivo_hash"]),
            canal=str(fila["canal"]),
            celular=_texto_o_nada(fila["celular"]),
            pn_transaccion_id=_texto_o_nada(fila["pn_transaccion_id"]),
            enlace_id=_texto_o_nada(fila["enlace_id"]),
            enlace_url=_texto_o_nada(fila["enlace_url"]),
            avisar_whatsapp=bool(fila["avisar_whatsapp"]),
            whatsapp_aviso=_texto_o_nada(fila["whatsapp_aviso"]),
            whatsapp_confirmacion=_texto_o_nada(fila["whatsapp_confirmacion"]),
            whatsapp_aviso_id=_texto_o_nada(fila["whatsapp_aviso_id"]),
            whatsapp_confirmacion_id=_texto_o_nada(fila["whatsapp_confirmacion_id"]),
            pagos=[_pago(pago, monto) for pago in ordenados],
        )


def _clasificar(error: psycopg.Error, operacion: str) -> ErrorDeAlmacen | ErrorDeDatos:
    """Un dato rechazado es ``ErrorDeDatos``; el resto, sin respuesta (spec 003, DP-34).

    ``on conflict do nothing`` no llega aquí. Solo se usa el nombre de la clase (RF-021).
    """
    clase = type(error).__name__
    if isinstance(error, (psycopg.DataError, psycopg.IntegrityError)):
        return ErrorDeDatos(operacion, clase)
    return ErrorDeAlmacen(operacion, clase)


def _parametros_cobro(cobro: Cobro) -> tuple[object, ...]:
    """Columnas del insert. ``""`` se va como null; la hora es la del cobro (spec 003, DP-10)."""
    return (
        cobro.id,
        cobro.negocio_id,
        cobro.monto,
        cobro.concepto,
        cobro.num_ref,
        _vacio_a_null(cobro.codi_qr_id),
        _vacio_a_null(cobro.qr),
        cobro.qr_imagen,
        _instante(cobro.creado_en),
        _instante(cobro.expira_en),
        _instante(cobro.fin_ventana),
        _instante(cobro.cancelado_en),
        cobro.dispositivo_hash,
        cobro.canal,
        cobro.celular,
        cobro.pn_transaccion_id,
        cobro.enlace_id,
        cobro.enlace_url,
        cobro.avisar_whatsapp,
        cobro.whatsapp_aviso,
        cobro.whatsapp_confirmacion,
        cobro.whatsapp_aviso_id,
        cobro.whatsapp_confirmacion_id,
    )


def _pago(fila: _Fila, monto_del_cobro: Decimal | None) -> Pago:
    """Arma el pago con el monto del cobro, que la tabla de pagos no guarda (spec 001, RF-019)."""
    return Pago(
        transaccion_id=str(fila["transaccion_id"]),
        numero=int(str(fila["numero"])),
        monto_recibido=_decimal(fila["monto_recibido"]),
        monto_base=_decimal_o_nada(fila["monto_base"]),
        pagado_en=_unix_entero(_fecha(fila["pagado_en"])),
        fuente=str(fila["fuente"]),
        monto_del_cobro=monto_del_cobro,
        metodo=_texto_o_nada(fila["metodo"]),
    )


def _instante(momento: float | None) -> datetime | None:
    """Unix a ``timestamptz`` en UTC. Nada sigue siendo nada (spec 003, DP-10)."""
    if momento is None:
        return None
    return datetime.fromtimestamp(momento, UTC)


def _fecha(valor: object) -> datetime:
    """La columna de hora que devolvió psycopg (spec 003, RF-006)."""
    if isinstance(valor, datetime):
        if valor.tzinfo is None:
            return valor.replace(tzinfo=UTC)
        return valor
    raise ErrorDeDatos("cargar cobro", "DataError")


def _unix_entero(momento: datetime) -> int:
    """Vuelve a segundos enteros, como los guarda el cobro en memoria (spec 003, RF-006)."""
    return int(momento.timestamp())


def _unix_o_nada(valor: object) -> int | None:
    """``null`` de la base a ``None`` (spec 003, RF-004)."""
    if valor is None:
        return None
    return _unix_entero(_fecha(valor))


def _unix_marca(momento: datetime) -> float:
    """La marca del latido. Si cayó en un segundo exacto, ese entero (spec 003, RF-061)."""
    segundos = momento.timestamp()
    if segundos.is_integer():
        return int(segundos)
    return segundos


def _vacio_a_null(texto: str) -> str | None:
    """``""`` en memoria es null en la base (spec 003, data-model §2.1)."""
    return texto or None


def _null_a_vacio(valor: object) -> str:
    """Null en la base vuelve como ``""`` (spec 003, data-model §2.1)."""
    if valor is None:
        return ""
    return str(valor)


def _hash_o_nada(valor: object) -> str | None:
    """``char(64)`` a hex sin espacios, o nada si la columna está vacía (spec 005, RF-018)."""
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


def _suscripcion(fila: _Fila) -> Suscripcion:
    return Suscripcion(
        dispositivo_hash=str(fila["dispositivo_hash"]).strip(),
        endpoint=str(fila["endpoint"]),
        p256dh=str(fila["p256dh"]),
        auth=str(fila["auth"]),
        creado_en=_fecha(fila["creado_en"]).timestamp(),
        confirmado_en=_fecha(fila["confirmado_en"]).timestamp(),
    )


def _notificacion(fila: _Fila) -> NotificacionPendiente:
    clase = fila["clase_error"]
    return NotificacionPendiente(
        transaccion_id=str(fila["transaccion_id"]),
        cobro_id=str(fila["cobro_id"]),
        dispositivo_hash=str(fila["dispositivo_hash"]).strip(),
        estado=str(fila["estado"]),
        intentos=int(str(fila["intentos"])),
        clase_error=None if clase is None else str(clase),
        creada_en=_fecha(fila["creada_en"]).timestamp(),
    )


def _texto_o_nada(valor: object) -> str | None:
    """La imagen vacía de la base es ``None``, no una cadena (spec 003, RF-011)."""
    if valor is None:
        return None
    return str(valor)


def _cuenta(fila: _Fila) -> Cuenta:
    return Cuenta(
        id=str(fila["id"]),
        nombre=str(fila["nombre"]),
        correo=str(fila["correo"]),
        contrasena_hash=str(fila["contrasena_hash"]),
        plan=str(fila["plan"]),
    )


def _decimal(valor: object) -> Decimal:
    """``numeric`` de la base a ``Decimal`` (spec 003, RF-001)."""
    if isinstance(valor, Decimal):
        return valor
    return Decimal(str(valor))


def _decimal_o_nada(valor: object) -> Decimal | None:
    """``numeric`` nulo a ``None`` (spec 003, RF-001)."""
    if valor is None:
        return None
    return _decimal(valor)
