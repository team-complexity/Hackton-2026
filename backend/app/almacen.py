"""Almacén de cobros: interfaz y copia en memoria (spec 003, DP-6).

La memoria no guarda los objetos ``Cobro``. Cada lectura arma uno nuevo con el
reloj del almacén, igual que hará la base de datos.
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal
from types import EllipsisType
from typing import TypedDict

from app.cobros import Cobro, Pago
from app.reloj import Reloj

registro = logging.getLogger("pago_facil")


class ErrorDeAlmacen(Exception):
    """La base de datos no respondió (spec 003, RF-016, RF-021, DP-15).

    El texto lleva la operación y el nombre de la clase del error original,
    nunca el texto de ese error: el de psycopg puede traer el servidor y el usuario.
    """

    def __init__(self, operacion: str, clase: str) -> None:
        self.operacion = operacion
        self.clase = clase
        super().__init__(f"Base de datos sin respuesta al {operacion} ({clase})")


class ErrorDeDatos(Exception):
    """PostgreSQL rechazó el valor (spec 003, DP-34, RF-021).

    No es «sin respuesta»: el dato no va a pasar por reintentarlo igual.
    El texto tampoco incluye el error original.
    """

    def __init__(self, operacion: str, clase: str) -> None:
        self.operacion = operacion
        self.clase = clase
        super().__init__(f"La base de datos rechazó los datos al {operacion} ({clase})")


def registrar_falla(error: ErrorDeAlmacen | ErrorDeDatos, cobro_id: str | None = None) -> None:
    """Línea única de una falla del almacén, sin el texto original (spec 003, RF-016, RF-021).

    ``ERROR`` si la base no respondió y ``WARNING`` si rechazó los datos. El id
    del cobro solo entra cuando quien llama lo tiene (TK-18).
    """
    if isinstance(error, ErrorDeAlmacen):
        nivel = logging.ERROR
        frase = "Base de datos sin respuesta"
    else:
        nivel = logging.WARNING
        frase = "La base de datos rechazó los datos"
    texto = f"{frase} al {error.operacion}"
    if cobro_id is not None:
        texto = f"{texto} cobro={cobro_id}"
    registro.log(nivel, "%s (%s)", texto, error.clase)


class _PagoPlano(TypedDict):
    transaccion_id: str
    numero: int
    monto_recibido: Decimal
    monto_base: Decimal | None
    pagado_en: int
    fuente: str
    metodo: str | None


class _CobroPlano(TypedDict):
    id: str
    negocio_id: str | None
    monto: Decimal | None
    concepto: str
    num_ref: str
    creado_en: int
    expira_en: int | None
    fin_ventana: int
    codi_qr_id: str
    qr: str
    qr_imagen: str | None
    cancelado_en: int | None
    dispositivo_hash: str | None
    canal: str
    celular: str | None
    pn_transaccion_id: str | None
    enlace_id: str | None
    enlace_url: str | None
    avisar_whatsapp: bool
    whatsapp_aviso: str | None
    whatsapp_confirmacion: str | None
    whatsapp_aviso_id: str | None
    whatsapp_confirmacion_id: str | None
    pagos: list[_PagoPlano]


class _DispositivoPlano(TypedDict):
    dispositivo_hash: str
    endpoint: str
    p256dh: str
    auth: str
    creado_en: float
    confirmado_en: float
    retirado_en: float | None


class _NotificacionPlana(TypedDict):
    transaccion_id: str
    cobro_id: str
    dispositivo_hash: str
    estado: str
    intentos: int
    clase_error: str | None
    creada_en: float
    actualizada_en: float


# El TTL del mensaje: una pendiente más vieja ya no se manda (data-model §3).
_EDAD_MAXIMA_PENDIENTE = 86_400
# Valores permitidos por los checks de 0005_notificaciones.sql (spec 005, RF-023, RF-024).
_ESTADOS_NOTIFICACION = frozenset({"pendiente", "mandada", "fallida", "vencida"})
_CLASES_ERROR_NOTIFICACION = frozenset({"temporal", "rechazada", "vencida"})


@dataclass(frozen=True)
class Suscripcion:
    """Suscripción de un dispositivo, sin datos de una persona (spec 005, RF-012)."""

    dispositivo_hash: str
    endpoint: str
    p256dh: str
    auth: str
    creado_en: float
    confirmado_en: float


@dataclass(frozen=True)
class NotificacionPendiente:
    """Constancia de una notificación, sin datos de quien paga (spec 005, RF-020)."""

    transaccion_id: str
    cobro_id: str
    dispositivo_hash: str
    estado: str
    intentos: int
    clase_error: str | None
    creada_en: float


@dataclass(frozen=True)
class Cuenta:
    """Cuenta del negocio con su plan de cobro (spec 007, RF-070, RF-071)."""

    id: str
    nombre: str
    correo: str
    contrasena_hash: str
    plan: str = "gratis"

    def publico(self) -> dict[str, str]:
        """Datos de la cuenta que pueden llegar a la web, nunca el hash."""
        return {"id": self.id, "nombre": self.nombre, "correo": self.correo}


@dataclass
class _Datos:
    """Diccionarios compartidos para simular un reinicio (spec 003, RF-005, DP-6)."""

    cobros: dict[str, _CobroPlano]
    por_qr: dict[str, str]
    transacciones: set[str]
    avisos: dict[str, str]
    conciliado_hasta: float | None
    dispositivos: dict[str, _DispositivoPlano] = field(default_factory=dict)
    notificaciones: dict[str, _NotificacionPlana] = field(default_factory=dict)
    cuentas: dict[str, Cuenta] = field(default_factory=dict)
    por_correo: dict[str, str] = field(default_factory=dict)
    sesiones: dict[str, tuple[str, float]] = field(default_factory=dict)
    contactos_whatsapp: dict[str, float] = field(default_factory=dict)

    @classmethod
    def vacios(cls) -> "_Datos":
        """Un almacén recién creado, sin cobros (spec 003, RF-005)."""
        return cls(cobros={}, por_qr={}, transacciones=set(), avisos={}, conciliado_hasta=None)


class Almacen(ABC):
    """Operaciones para guardar cobros, pagos y avisos (spec 003, DP-6).

    Cada operación espera como máximo ``espera`` segundos (5; 2 en ``responde``, DP-31).
    """

    configurado: bool

    @abstractmethod
    async def abrir(self) -> None:
        """Prepara el almacén. En PostgreSQL abre el pool sin esperar (spec 003, RF-020)."""

    @abstractmethod
    async def cerrar(self) -> None:
        """Suelta lo que ``abrir`` haya tomado (spec 003, RF-020)."""

    @abstractmethod
    async def guardar_cobro(self, cobro: Cobro, espera: float = 5) -> None:
        """Inserta el cobro antes de llamar a pey (spec 003, RF-001, RF-012)."""

    @abstractmethod
    async def guardar_qr(self, cobro: Cobro, espera: float = 5) -> None:
        """Guarda el QR y su imagen en el cobro ya insertado (spec 003, RF-010, RF-011)."""

    @abstractmethod
    async def borrar_cobro(self, cobro_id: str, espera: float = 5) -> None:
        """Quita el cobro si pey no creó el QR (spec 003, RF-052)."""

    @abstractmethod
    async def cancelar(self, cobro_id: str, cancelado_en: int, espera: float = 5) -> None:
        """Guarda la cancelación solo si todavía no hay una (spec 003, RF-004)."""

    @abstractmethod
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
        """Guarda el pago y, si viene, su aviso juntos (spec 003, RF-002, RF-007, DP-9).

        Incluye el método de pey (spec 007, RF-060). Devuelve verdadero si el pago es nuevo.
        """

    @abstractmethod
    async def guardar_aviso(self, webhook_id: str, tipo: str, espera: float = 5) -> bool:
        """Devuelve verdadero solo si guardó el aviso (spec 003, RF-003; spec 007, RF-014)."""

    @abstractmethod
    async def aviso_visto(self, webhook_id: str, espera: float = 5) -> bool:
        """Dice si ese ``webhook-id`` ya se guardó (spec 003, RF-003)."""

    @abstractmethod
    async def guardar_contacto(self, celular: str, momento: float, espera: float = 5) -> None:
        """Conserva la hora más reciente del cliente (spec 007, RF-016)."""

    @abstractmethod
    async def ultimo_mensaje(self, celular: str, espera: float = 5) -> float | None:
        """Devuelve la hora del último mensaje (spec 007, RF-016, RF-021)."""

    @abstractmethod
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
        """Actualiza los campos indicados. Un id None lo borra (spec 007, RF-023, RF-025)."""

    @abstractmethod
    async def cargar_por_whatsapp_id(self, wamid: str, espera: float = 5) -> Cobro | None:
        """Busca por el id del aviso o de la confirmación (spec 007, RF-023, RF-025)."""

    @abstractmethod
    async def cargar_por_id(self, cobro_id: str, espera: float = 5) -> Cobro | None:
        """Arma el cobro y sus pagos, o nada si no está (spec 003, RF-005)."""

    @abstractmethod
    async def cargar_por_codi_qr(self, codi_qr_id: str, espera: float = 5) -> Cobro | None:
        """Arma el cobro a partir del id de pey (spec 003, RF-005)."""

    @abstractmethod
    async def cargar_por_pn_transaccion(
        self, transaccion_id: str, espera: float = 5
    ) -> Cobro | None:
        """Busca el cobro por el id de la transacción del push (spec 007, RF-006)."""

    @abstractmethod
    async def cargar_por_enlace(self, enlace_id: str, espera: float = 5) -> Cobro | None:
        """Busca el cobro por el id del enlace (spec 007, RF-002, RF-006)."""

    @abstractmethod
    async def vincular_push(self, cobro_id: str, transaccion_id: str, espera: float = 5) -> None:
        """Guarda el id de la transacción del push (spec 007, RF-005, RF-006)."""

    @abstractmethod
    async def vincular_enlace(
        self, cobro_id: str, enlace_id: str, enlace_url: str, espera: float = 5
    ) -> tuple[str, str | None] | None:
        """Devuelve el primer enlace guardado para el cobro (spec 007, RF-002, RF-073)."""

    @abstractmethod
    async def cancelar_dudoso(
        self, cobro_id: str, cancelado_en: int, espera: float = 5
    ) -> int | None:
        """Conserva la cancelación y borra el id del push (spec 007, RF-008, DP-2)."""

    @abstractmethod
    async def contar_al_celular_desde(
        self, negocio_id: str, desde: float, espera: float = 5
    ) -> int:
        """Cuenta cobros al celular por negocio desde la hora dada (spec 007, RF-056)."""

    @abstractmethod
    async def contar_celular_desde(self, celular: str, desde: float, espera: float = 5) -> int:
        """Cuenta cobros al mismo celular desde la hora dada (spec 007, RF-068)."""

    @abstractmethod
    async def cobros_con_ventana_terminada(
        self, desde: float, hasta: float, espera: float = 5
    ) -> list[Cobro]:
        """Cobros consultables en (desde, hasta] (spec 003, RF-061; spec 007, RF-007)."""

    @abstractmethod
    async def leer_conciliado_hasta(self, espera: float = 5) -> float | None:
        """La marca del latido, o nada si todavía no hay fila (spec 003, RF-061)."""

    @abstractmethod
    async def guardar_conciliado_hasta(self, momento: float, espera: float = 5) -> None:
        """Deja la marca del latido en ``momento`` (spec 003, RF-061)."""

    @abstractmethod
    async def guardar_dispositivo(
        self,
        dispositivo_hash: str,
        endpoint: str,
        p256dh: str,
        auth: str,
        ahora: float,
        espera: float = 5,
    ) -> None:
        """Da de alta o confirma la suscripción y vacía el retiro (spec 005, RF-012)."""

    @abstractmethod
    async def dispositivo_vigente(
        self, dispositivo_hash: str, espera: float = 5
    ) -> Suscripcion | None:
        """La suscripción si no está retirada, o nada (spec 005, RF-012, RF-024)."""

    @abstractmethod
    async def retirar_dispositivo(
        self, dispositivo_hash: str, ahora: float, espera: float = 5
    ) -> None:
        """Marca la suscripción como retirada (spec 005, RF-024)."""

    @abstractmethod
    async def reservar_notificacion(
        self,
        transaccion_id: str,
        cobro_id: str,
        dispositivo_hash: str,
        ahora: float,
        espera: float = 5,
    ) -> bool:
        """Reserva una notificación. Falso si ese pago ya tenía una (spec 005, RF-020)."""

    @abstractmethod
    async def marcar_notificacion(
        self,
        transaccion_id: str,
        estado: str,
        intentos: int,
        clase_error: str | None,
        ahora: float,
        espera: float = 5,
    ) -> None:
        """Actualiza estado, intentos y clase (spec 005, RF-023, RF-024)."""

    @abstractmethod
    async def notificaciones_pendientes(
        self, ahora: float, espera: float = 5
    ) -> list[NotificacionPendiente]:
        """Pendientes de menos de 24 h con menos de 4 intentos.

        Las pendientes más viejas pasan a ``fallida`` (spec 005, data-model §3).
        """

    @abstractmethod
    async def responde(self, espera: float = 2) -> bool:
        """Verdadero si un ``select 1`` cabe en ``espera`` segundos (spec 003, RF-023, DP-31)."""

    @abstractmethod
    async def crear_cuenta(self, cuenta: Cuenta, espera: float = 5) -> None:
        """Registra un negocio con correo único y hash de contraseña."""

    @abstractmethod
    async def cuenta_por_correo(self, correo: str, espera: float = 5) -> Cuenta | None:
        """Busca una cuenta por su correo normalizado."""

    @abstractmethod
    async def cuenta_por_id(self, cuenta_id: str, espera: float = 5) -> Cuenta | None:
        """Busca una cuenta por id, sin devolverla a una API pública directamente."""

    @abstractmethod
    async def guardar_sesion(
        self, token_hash: str, cuenta_id: str, expira_en: float, espera: float = 5
    ) -> None:
        """Guarda una sesión opaca; solo se persiste el hash del token."""

    @abstractmethod
    async def cuenta_de_sesion(
        self, token_hash: str, ahora: float, espera: float = 5
    ) -> Cuenta | None:
        """Devuelve la cuenta de una sesión vigente, o nada si expiró/no existe."""

    @abstractmethod
    async def revocar_sesion(self, token_hash: str, espera: float = 5) -> None:
        """Revoca una sesión."""


class AlmacenEnMemoria(Almacen):
    """La misma interfaz con diccionarios (spec 003, DP-6, DP-16, CE-005).

    ``configurado`` es falso: sin ``DATABASE_URL`` la salud dice «sin configurar».
    ``espera`` está en la firma para quien llama; aquí no hay red que esperar.
    Un almacén nuevo con los mismos ``datos`` simula el reinicio.
    """

    def __init__(self, datos: _Datos | None = None, reloj: Reloj | None = None) -> None:
        self.datos = _Datos.vacios() if datos is None else datos
        self._reloj = reloj if reloj is not None else Reloj()
        self.configurado = False

    async def abrir(self) -> None:
        """No abre nada: los diccionarios ya están (spec 003, DP-6)."""

    async def cerrar(self) -> None:
        """No cierra nada: los diccionarios siguen para el siguiente almacén (spec 003, DP-6)."""

    async def guardar_cobro(self, cobro: Cobro, espera: float = 5) -> None:
        """Copia el cobro con sus identificadores externos (spec 003, RF-001; spec 007, RF-005)."""
        del espera
        if cobro.id in self.datos.cobros:
            raise ErrorDeDatos("guardar cobro", "UniqueViolation")
        for plano in self.datos.cobros.values():
            if (
                cobro.pn_transaccion_id is not None
                and cobro.pn_transaccion_id == plano["pn_transaccion_id"]
            ) or (cobro.enlace_id is not None and cobro.enlace_id == plano["enlace_id"]):
                raise ErrorDeDatos("guardar cobro", "UniqueViolation")
        self._ocupar_qr(cobro.id, cobro.codi_qr_id, "guardar cobro")
        self.datos.cobros[cobro.id] = _plano_de(cobro)

    async def guardar_qr(self, cobro: Cobro, espera: float = 5) -> None:
        """Actualiza el QR del cobro ya guardado (spec 003, RF-010, RF-011)."""
        del espera
        plano = self.datos.cobros.get(cobro.id)
        if plano is None:
            return
        if cobro.codi_qr_id != plano["codi_qr_id"]:
            # Primero el id nuevo: si ya es de otro cobro, el anterior sigue indexado.
            self._ocupar_qr(cobro.id, cobro.codi_qr_id, "guardar QR")
            self._soltar_qr(plano)
        plano["codi_qr_id"] = cobro.codi_qr_id
        plano["qr"] = cobro.qr
        plano["qr_imagen"] = cobro.qr_imagen

    async def borrar_cobro(self, cobro_id: str, espera: float = 5) -> None:
        """Quita el cobro y su QR; con pagos lo rechaza como la base (spec 003, RF-052, DP-34)."""
        del espera
        plano = self.datos.cobros.get(cobro_id)
        if plano is None:
            return
        if plano["pagos"]:
            # pagos.cobro_id no tiene on delete cascade (0001): PostgreSQL no deja borrarlo.
            raise ErrorDeDatos("borrar cobro", "ForeignKeyViolation")
        del self.datos.cobros[cobro_id]
        self._soltar_qr(plano)

    async def cancelar(self, cobro_id: str, cancelado_en: int, espera: float = 5) -> None:
        """Escribe la hora solo cuando ``cancelado_en`` está vacío (spec 003, RF-004)."""
        del espera
        plano = self.datos.cobros.get(cobro_id)
        if plano is not None and plano["cancelado_en"] is None:
            plano["cancelado_en"] = cancelado_en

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
        """Guarda el pago con su método y su aviso (spec 003, RF-007; spec 007, RF-060)."""
        del espera
        plano = self.datos.cobros.get(cobro_id)
        if plano is None:
            raise ErrorDeDatos("registrar pago", "ForeignKeyViolation")
        nuevo = transaccion_id not in self.datos.transacciones
        if nuevo and any(pago["numero"] == numero for pago in plano["pagos"]):
            raise ErrorDeDatos("registrar pago", "UniqueViolation")
        if nuevo:
            plano["pagos"].append(
                {
                    "transaccion_id": transaccion_id,
                    "numero": numero,
                    "monto_recibido": monto_recibido,
                    "monto_base": monto_base,
                    "pagado_en": pagado_en,
                    "fuente": fuente,
                    "metodo": metodo,
                }
            )
            self.datos.transacciones.add(transaccion_id)
        if webhook_id:
            self.datos.avisos.setdefault(webhook_id, tipo_aviso)
        return nuevo

    async def guardar_aviso(self, webhook_id: str, tipo: str, espera: float = 5) -> bool:
        """Guarda una sola vez y dice si lo insertó (spec 003, RF-003; spec 007, RF-014)."""
        del espera
        if webhook_id in self.datos.avisos:
            return False
        self.datos.avisos[webhook_id] = tipo
        return True

    async def aviso_visto(self, webhook_id: str, espera: float = 5) -> bool:
        """Verdadero si el aviso ya está en los diccionarios (spec 003, RF-003)."""
        del espera
        return webhook_id in self.datos.avisos

    async def guardar_contacto(self, celular: str, momento: float, espera: float = 5) -> None:
        """Conserva la hora más reciente del cliente (spec 007, RF-016)."""
        del espera
        contactos = self.datos.contactos_whatsapp
        contactos[celular] = max(contactos.get(celular, momento), momento)

    async def ultimo_mensaje(self, celular: str, espera: float = 5) -> float | None:
        """Devuelve la hora del último mensaje (spec 007, RF-016, RF-021)."""
        del espera
        return self.datos.contactos_whatsapp.get(celular)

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
        del espera
        plano = self.datos.cobros.get(cobro.id)
        if plano is None:
            raise ErrorDeDatos("guardar estado de WhatsApp", "ForeignKeyViolation")
        if aviso is not None:
            plano["whatsapp_aviso"] = aviso
        if confirmacion is not None:
            plano["whatsapp_confirmacion"] = confirmacion
        if aviso_id is not ...:
            plano["whatsapp_aviso_id"] = aviso_id
        if confirmacion_id is not ...:
            plano["whatsapp_confirmacion_id"] = confirmacion_id

    async def cargar_por_whatsapp_id(self, wamid: str, espera: float = 5) -> Cobro | None:
        """Busca por el id del aviso o de la confirmación (spec 007, RF-023, RF-025)."""
        del espera
        for plano in self.datos.cobros.values():
            if wamid in (plano["whatsapp_aviso_id"], plano["whatsapp_confirmacion_id"]):
                return self._armar(plano)
        return None

    async def cargar_por_id(self, cobro_id: str, espera: float = 5) -> Cobro | None:
        """Arma un cobro nuevo con el reloj de este almacén (spec 003, RF-005)."""
        del espera
        plano = self.datos.cobros.get(cobro_id)
        if plano is None:
            return None
        return self._armar(plano)

    async def cargar_por_codi_qr(self, codi_qr_id: str, espera: float = 5) -> Cobro | None:
        """Busca por el id de pey y arma un cobro nuevo (spec 003, RF-005)."""
        del espera
        cobro_id = self.datos.por_qr.get(codi_qr_id)
        if cobro_id is None:
            return None
        return self._armar(self.datos.cobros[cobro_id])

    async def cargar_por_pn_transaccion(
        self, transaccion_id: str, espera: float = 5
    ) -> Cobro | None:
        """Recupera el cobro por su transacción de push (spec 007, RF-006)."""
        del espera
        for plano in self.datos.cobros.values():
            if plano["pn_transaccion_id"] == transaccion_id:
                return self._armar(plano)
        return None

    async def cargar_por_enlace(self, enlace_id: str, espera: float = 5) -> Cobro | None:
        """Recupera el cobro por su enlace de pey (spec 007, RF-006)."""
        del espera
        for plano in self.datos.cobros.values():
            if plano["enlace_id"] == enlace_id:
                return self._armar(plano)
        return None

    async def vincular_push(self, cobro_id: str, transaccion_id: str, espera: float = 5) -> None:
        """Asigna el identificador único que devuelve pey (spec 007, RF-005, RF-006)."""
        plano = self.datos.cobros.get(cobro_id)
        if plano is None:
            return
        dueno = await self.cargar_por_pn_transaccion(transaccion_id, espera)
        if dueno is not None and dueno.id != cobro_id:
            raise ErrorDeDatos("vincular push", "UniqueViolation")
        if plano["canal"] != "celular":
            raise ErrorDeDatos("vincular push", "CheckViolation")
        plano["pn_transaccion_id"] = transaccion_id

    async def vincular_enlace(
        self, cobro_id: str, enlace_id: str, enlace_url: str, espera: float = 5
    ) -> tuple[str, str | None] | None:
        """Conserva el enlace si otra petición ya lo guardó (spec 007, RF-002, RF-073)."""
        plano = self.datos.cobros.get(cobro_id)
        if plano is None:
            return None
        if plano["enlace_id"] is not None:
            return plano["enlace_id"], plano["enlace_url"]
        dueno = await self.cargar_por_enlace(enlace_id, espera)
        if dueno is not None and dueno.id != cobro_id:
            raise ErrorDeDatos("vincular enlace", "UniqueViolation")
        if plano["canal"] != "celular":
            raise ErrorDeDatos("vincular enlace", "CheckViolation")
        plano["enlace_id"] = enlace_id
        plano["enlace_url"] = enlace_url
        return enlace_id, enlace_url

    async def cancelar_dudoso(
        self, cobro_id: str, cancelado_en: int, espera: float = 5
    ) -> int | None:
        """Guarda la cancelación de un push sin respuesta (spec 007, RF-008, DP-2)."""
        del espera
        plano = self.datos.cobros.get(cobro_id)
        if plano is None:
            return None
        if plano["cancelado_en"] is None:
            plano["cancelado_en"] = cancelado_en
        plano["pn_transaccion_id"] = None
        return plano["cancelado_en"]

    async def contar_al_celular_desde(
        self, negocio_id: str, desde: float, espera: float = 5
    ) -> int:
        """Cuenta los cobros al celular del negocio, incluidos los cancelados (spec 007, RF-056)."""
        del espera
        return sum(
            plano["negocio_id"] == negocio_id and plano["creado_en"] >= desde
            for plano in self.datos.cobros.values()
            if plano["canal"] == "celular"
        )

    async def contar_celular_desde(self, celular: str, desde: float, espera: float = 5) -> int:
        """Cuenta los cobros dirigidos a ese celular (spec 007, RF-068)."""
        del espera
        return sum(
            plano["celular"] == celular and plano["creado_en"] >= desde
            for plano in self.datos.cobros.values()
            if plano["canal"] == "celular"
        )

    async def cobros_con_ventana_terminada(
        self, desde: float, hasta: float, espera: float = 5
    ) -> list[Cobro]:
        """Cobros consultables ordenados por fin de ventana (spec 003, RF-061; spec 007, RF-007)."""
        del espera
        planos = [
            plano
            for plano in self.datos.cobros.values()
            if desde < plano["fin_ventana"] <= hasta
            and (
                plano["codi_qr_id"]
                if plano["canal"] == "qr"
                else plano["pn_transaccion_id"] or plano["enlace_id"]
            )
        ]
        planos.sort(key=lambda plano: plano["fin_ventana"])
        return [self._armar(plano) for plano in planos]

    async def leer_conciliado_hasta(self, espera: float = 5) -> float | None:
        """La marca guardada, o nada si el latido no ha corrido (spec 003, RF-061)."""
        del espera
        return self.datos.conciliado_hasta

    async def guardar_conciliado_hasta(self, momento: float, espera: float = 5) -> None:
        """Sustituye la marca del latido (spec 003, RF-061)."""
        del espera
        self.datos.conciliado_hasta = momento

    async def guardar_dispositivo(
        self,
        dispositivo_hash: str,
        endpoint: str,
        p256dh: str,
        auth: str,
        ahora: float,
        espera: float = 5,
    ) -> None:
        """Crea la suscripción o actualiza la vigente sin mover ``creado_en`` (spec 005, RF-012)."""
        del espera
        actual = self.datos.dispositivos.get(dispositivo_hash)
        if actual is None:
            self.datos.dispositivos[dispositivo_hash] = {
                "dispositivo_hash": dispositivo_hash,
                "endpoint": endpoint,
                "p256dh": p256dh,
                "auth": auth,
                "creado_en": ahora,
                "confirmado_en": ahora,
                "retirado_en": None,
            }
            return
        actual["endpoint"] = endpoint
        actual["p256dh"] = p256dh
        actual["auth"] = auth
        actual["confirmado_en"] = ahora
        actual["retirado_en"] = None

    async def dispositivo_vigente(
        self, dispositivo_hash: str, espera: float = 5
    ) -> Suscripcion | None:
        """Nada si no hay fila o ya fue retirada (spec 005, RF-012, RF-024)."""
        del espera
        fila = self.datos.dispositivos.get(dispositivo_hash)
        if fila is None or fila["retirado_en"] is not None:
            return None
        return _suscripcion(fila)

    async def retirar_dispositivo(
        self, dispositivo_hash: str, ahora: float, espera: float = 5
    ) -> None:
        """Deja ``retirado_en`` en la hora pedida (spec 005, RF-024)."""
        del espera
        fila = self.datos.dispositivos.get(dispositivo_hash)
        if fila is not None:
            fila["retirado_en"] = ahora

    async def reservar_notificacion(
        self,
        transaccion_id: str,
        cobro_id: str,
        dispositivo_hash: str,
        ahora: float,
        espera: float = 5,
    ) -> bool:
        """Inserta la constancia una sola vez (spec 005, RF-020)."""
        del espera
        if transaccion_id in self.datos.notificaciones:
            return False
        if (
            transaccion_id not in self.datos.transacciones
            or cobro_id not in self.datos.cobros
            or dispositivo_hash not in self.datos.dispositivos
        ):
            raise ErrorDeDatos("reservar notificación", "ForeignKeyViolation")
        self.datos.notificaciones[transaccion_id] = {
            "transaccion_id": transaccion_id,
            "cobro_id": cobro_id,
            "dispositivo_hash": dispositivo_hash,
            "estado": "pendiente",
            "intentos": 0,
            "clase_error": None,
            "creada_en": ahora,
            "actualizada_en": ahora,
        }
        return True

    async def marcar_notificacion(
        self,
        transaccion_id: str,
        estado: str,
        intentos: int,
        clase_error: str | None,
        ahora: float,
        espera: float = 5,
    ) -> None:
        """Cambia estado, intentos y clase de la constancia (spec 005, RF-023, RF-024)."""
        del espera
        fila = self.datos.notificaciones.get(transaccion_id)
        if fila is None:
            return
        if (
            estado not in _ESTADOS_NOTIFICACION
            or intentos < 0
            or (clase_error is not None and clase_error not in _CLASES_ERROR_NOTIFICACION)
        ):
            raise ErrorDeDatos("marcar notificación", "CheckViolation")
        fila["estado"] = estado
        fila["intentos"] = intentos
        fila["clase_error"] = clase_error
        fila["actualizada_en"] = ahora

    async def notificaciones_pendientes(
        self, ahora: float, espera: float = 5
    ) -> list[NotificacionPendiente]:
        """Devuelve las que todavía se pueden mandar y marca fallidas las viejas (data-model §3)."""
        del espera
        limite = ahora - _EDAD_MAXIMA_PENDIENTE
        for fila in self.datos.notificaciones.values():
            if fila["estado"] == "pendiente" and fila["creada_en"] <= limite:
                fila["estado"] = "fallida"
                fila["actualizada_en"] = ahora
        pendientes = [
            fila
            for fila in self.datos.notificaciones.values()
            if fila["estado"] == "pendiente" and fila["intentos"] < 4
        ]
        pendientes.sort(key=lambda fila: fila["creada_en"])
        return [_pendiente(fila) for fila in pendientes]

    async def responde(self, espera: float = 2) -> bool:
        """La memoria siempre responde (spec 003, RF-023, DP-31)."""
        del espera
        return True

    async def crear_cuenta(self, cuenta: Cuenta, espera: float = 5) -> None:
        del espera
        correo = cuenta.correo.lower()
        if cuenta.id in self.datos.cuentas or correo in self.datos.por_correo:
            raise ErrorDeDatos("crear cuenta", "UniqueViolation")
        self.datos.cuentas[cuenta.id] = cuenta
        self.datos.por_correo[correo] = cuenta.id

    async def cuenta_por_correo(self, correo: str, espera: float = 5) -> Cuenta | None:
        del espera
        cuenta_id = self.datos.por_correo.get(correo.lower())
        return None if cuenta_id is None else self.datos.cuentas.get(cuenta_id)

    async def cuenta_por_id(self, cuenta_id: str, espera: float = 5) -> Cuenta | None:
        del espera
        return self.datos.cuentas.get(cuenta_id)

    async def guardar_sesion(
        self, token_hash: str, cuenta_id: str, expira_en: float, espera: float = 5
    ) -> None:
        del espera
        if cuenta_id not in self.datos.cuentas:
            raise ErrorDeDatos("guardar sesión", "ForeignKeyViolation")
        self.datos.sesiones[token_hash] = (cuenta_id, expira_en)

    async def cuenta_de_sesion(
        self, token_hash: str, ahora: float, espera: float = 5
    ) -> Cuenta | None:
        del espera
        sesion = self.datos.sesiones.get(token_hash)
        if sesion is None:
            return None
        cuenta_id, expira_en = sesion
        if ahora >= expira_en:
            self.datos.sesiones.pop(token_hash, None)
            return None
        return self.datos.cuentas.get(cuenta_id)

    async def revocar_sesion(self, token_hash: str, espera: float = 5) -> None:
        del espera
        self.datos.sesiones.pop(token_hash, None)

    def _armar(self, plano: _CobroPlano) -> Cobro:
        """Cobro nuevo con el reloj de este almacén (spec 003, RF-006, DP-12)."""
        monto = plano["monto"]
        pagos = [
            Pago(
                transaccion_id=pago["transaccion_id"],
                numero=pago["numero"],
                monto_recibido=pago["monto_recibido"],
                monto_base=pago["monto_base"],
                pagado_en=pago["pagado_en"],
                fuente=pago["fuente"],
                monto_del_cobro=monto,
                metodo=pago.get("metodo"),
            )
            for pago in sorted(plano["pagos"], key=lambda pago: pago["numero"])
        ]
        return Cobro(
            id=plano["id"],
            negocio_id=plano["negocio_id"],
            monto=monto,
            concepto=plano["concepto"],
            num_ref=plano["num_ref"],
            creado_en=plano["creado_en"],
            expira_en=plano["expira_en"],
            fin_ventana=plano["fin_ventana"],
            reloj=self._reloj,
            codi_qr_id=plano["codi_qr_id"] or "",
            qr=plano["qr"] or "",
            qr_imagen=plano["qr_imagen"],
            cancelado_en=plano["cancelado_en"],
            dispositivo_hash=plano["dispositivo_hash"],
            canal=plano["canal"],
            celular=plano["celular"],
            pn_transaccion_id=plano["pn_transaccion_id"],
            enlace_id=plano["enlace_id"],
            enlace_url=plano["enlace_url"],
            avisar_whatsapp=plano["avisar_whatsapp"],
            whatsapp_aviso=plano["whatsapp_aviso"],
            whatsapp_confirmacion=plano["whatsapp_confirmacion"],
            whatsapp_aviso_id=plano["whatsapp_aviso_id"],
            whatsapp_confirmacion_id=plano["whatsapp_confirmacion_id"],
            pagos=pagos,
        )

    def _ocupar_qr(self, cobro_id: str, codi_qr_id: str, operacion: str) -> None:
        """Reserva el id de pey. Vacío no se indexa: todavía no hay QR (spec 003, RF-012)."""
        if not codi_qr_id:
            return
        dueno = self.datos.por_qr.get(codi_qr_id)
        if dueno is not None and dueno != cobro_id:
            raise ErrorDeDatos(operacion, "UniqueViolation")
        self.datos.por_qr[codi_qr_id] = cobro_id

    def _soltar_qr(self, plano: _CobroPlano) -> None:
        """Quita el índice del QR anterior de este cobro (spec 003, RF-010)."""
        anterior = plano["codi_qr_id"]
        if anterior and self.datos.por_qr.get(anterior) == plano["id"]:
            self.datos.por_qr.pop(anterior, None)


def _plano_de(cobro: Cobro) -> _CobroPlano:
    """Copia los campos. Los pagos entran solo por ``registrar_pago`` (spec 003, RF-001, RF-002)."""
    return {
        "id": cobro.id,
        "negocio_id": cobro.negocio_id,
        "monto": cobro.monto,
        "concepto": cobro.concepto,
        "num_ref": cobro.num_ref,
        "creado_en": cobro.creado_en,
        "expira_en": cobro.expira_en,
        "fin_ventana": cobro.fin_ventana,
        "codi_qr_id": cobro.codi_qr_id,
        "qr": cobro.qr,
        "qr_imagen": cobro.qr_imagen,
        "cancelado_en": cobro.cancelado_en,
        "dispositivo_hash": cobro.dispositivo_hash,
        "canal": cobro.canal,
        "celular": cobro.celular,
        "pn_transaccion_id": cobro.pn_transaccion_id,
        "enlace_id": cobro.enlace_id,
        "enlace_url": cobro.enlace_url,
        "avisar_whatsapp": cobro.avisar_whatsapp,
        "whatsapp_aviso": cobro.whatsapp_aviso,
        "whatsapp_confirmacion": cobro.whatsapp_confirmacion,
        "whatsapp_aviso_id": cobro.whatsapp_aviso_id,
        "whatsapp_confirmacion_id": cobro.whatsapp_confirmacion_id,
        "pagos": [],
    }


def _suscripcion(fila: _DispositivoPlano) -> Suscripcion:
    return Suscripcion(
        dispositivo_hash=fila["dispositivo_hash"],
        endpoint=fila["endpoint"],
        p256dh=fila["p256dh"],
        auth=fila["auth"],
        creado_en=fila["creado_en"],
        confirmado_en=fila["confirmado_en"],
    )


def _pendiente(fila: _NotificacionPlana) -> NotificacionPendiente:
    return NotificacionPendiente(
        transaccion_id=fila["transaccion_id"],
        cobro_id=fila["cobro_id"],
        dispositivo_hash=fila["dispositivo_hash"],
        estado=fila["estado"],
        intentos=fila["intentos"],
        clase_error=fila["clase_error"],
        creada_en=fila["creada_en"],
    )
