"""Almacén de cobros: interfaz y copia en memoria (spec 003, DP-6).

La memoria no guarda los objetos ``Cobro``. Cada lectura arma uno nuevo con el
reloj del almacén, igual que hará la base de datos.
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal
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
    """Cuenta del negocio que crea cobros (schema inicial, negocios)."""

    id: str
    nombre: str
    correo: str
    contrasena_hash: str

    def publico(self) -> dict[str, str]:
        """Datos de la cuenta que pueden llegar a la web, nunca el hash."""
        return {"id": self.id, "nombre": self.nombre, "correo": self.correo}


@dataclass(frozen=True)
class CuentaBancaria:
    """Metadatos no sensibles de una cuenta registrada en pey (spec 010)."""

    id: str
    negocio_id: str
    alias: str
    banco: str
    ultimos4: str
    estado: str

    def publico(self) -> dict[str, str]:
        """Datos bancarios enmascarados que puede ver el negocio propietario."""
        return {
            "id": self.id,
            "alias": self.alias,
            "banco": self.banco,
            "ultimos4": self.ultimos4,
            "estado": self.estado,
        }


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
    cuentas_bancarias: dict[str, CuentaBancaria] = field(default_factory=dict)
    por_correo: dict[str, str] = field(default_factory=dict)
    sesiones: dict[str, tuple[str, float]] = field(default_factory=dict)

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
    ) -> bool:
        """Guarda el pago y, si viene, su aviso juntos (spec 003, RF-002, RF-007, DP-9).

        Devuelve verdadero solo si el pago es nuevo.
        """

    @abstractmethod
    async def guardar_aviso(self, webhook_id: str, tipo: str, espera: float = 5) -> None:
        """Recuerda un aviso que no trajo un pago nuevo (spec 003, RF-003)."""

    @abstractmethod
    async def aviso_visto(self, webhook_id: str, espera: float = 5) -> bool:
        """Dice si ese ``webhook-id`` ya se guardó (spec 003, RF-003)."""

    @abstractmethod
    async def cargar_por_id(self, cobro_id: str, espera: float = 5) -> Cobro | None:
        """Arma el cobro y sus pagos, o nada si no está (spec 003, RF-005)."""

    @abstractmethod
    async def cargar_por_codi_qr(self, codi_qr_id: str, espera: float = 5) -> Cobro | None:
        """Arma el cobro a partir del id de pey (spec 003, RF-005)."""

    @abstractmethod
    async def cobros_con_ventana_terminada(
        self, desde: float, hasta: float, espera: float = 5
    ) -> list[Cobro]:
        """Cobros con QR cuya ``fin_ventana`` cae en (desde, hasta] (spec 003, RF-061)."""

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

    @abstractmethod
    async def guardar_cuenta_bancaria(self, cuenta: CuentaBancaria, espera: float = 5) -> None:
        """Guarda metadatos de una cuenta de pey vinculados a su negocio (spec 010)."""

    @abstractmethod
    async def cuentas_bancarias_de_negocio(
        self, negocio_id: str, espera: float = 5
    ) -> list[CuentaBancaria]:
        """Lista solo las cuentas de recepción del negocio indicado (spec 010)."""

    @abstractmethod
    async def cuenta_bancaria_de_negocio(
        self, negocio_id: str, cuenta_id: str, espera: float = 5
    ) -> CuentaBancaria | None:
        """Busca una cuenta de recepción exigiendo que pertenezca al negocio (spec 010)."""

    @abstractmethod
    async def actualizar_estado_cuenta_bancaria(
        self, negocio_id: str, cuenta_id: str, estado: str, espera: float = 5
    ) -> None:
        """Actualiza el estado de una cuenta del negocio (spec 010)."""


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
        """Copia los campos del cobro, sin su lista de pagos (spec 003, RF-001)."""
        del espera
        if cobro.id in self.datos.cobros:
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
    ) -> bool:
        """Guarda el pago nuevo y, en el mismo paso, su aviso (spec 003, RF-007, DP-9)."""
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
                }
            )
            self.datos.transacciones.add(transaccion_id)
        if webhook_id:
            self.datos.avisos.setdefault(webhook_id, tipo_aviso)
        return nuevo

    async def guardar_aviso(self, webhook_id: str, tipo: str, espera: float = 5) -> None:
        """Guarda el aviso si ese ``webhook-id`` no estaba (spec 003, RF-003)."""
        del espera
        self.datos.avisos.setdefault(webhook_id, tipo)

    async def aviso_visto(self, webhook_id: str, espera: float = 5) -> bool:
        """Verdadero si el aviso ya está en los diccionarios (spec 003, RF-003)."""
        del espera
        return webhook_id in self.datos.avisos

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

    async def cobros_con_ventana_terminada(
        self, desde: float, hasta: float, espera: float = 5
    ) -> list[Cobro]:
        """(desde, hasta], solo con QR, en orden de ``fin_ventana`` (spec 003, RF-061)."""
        del espera
        planos = [
            plano
            for plano in self.datos.cobros.values()
            if plano["codi_qr_id"] and desde < plano["fin_ventana"] <= hasta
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

    async def guardar_cuenta_bancaria(self, cuenta: CuentaBancaria, espera: float = 5) -> None:
        del espera
        if cuenta.id in self.datos.cuentas_bancarias:
            raise ErrorDeDatos("guardar cuenta bancaria", "UniqueViolation")
        self.datos.cuentas_bancarias[cuenta.id] = cuenta

    async def cuentas_bancarias_de_negocio(
        self, negocio_id: str, espera: float = 5
    ) -> list[CuentaBancaria]:
        del espera
        return [
            cuenta
            for cuenta in self.datos.cuentas_bancarias.values()
            if cuenta.negocio_id == negocio_id
        ]

    async def cuenta_bancaria_de_negocio(
        self, negocio_id: str, cuenta_id: str, espera: float = 5
    ) -> CuentaBancaria | None:
        del espera
        cuenta = self.datos.cuentas_bancarias.get(cuenta_id)
        return cuenta if cuenta is not None and cuenta.negocio_id == negocio_id else None

    async def actualizar_estado_cuenta_bancaria(
        self, negocio_id: str, cuenta_id: str, estado: str, espera: float = 5
    ) -> None:
        del espera
        cuenta = await self.cuenta_bancaria_de_negocio(negocio_id, cuenta_id)
        if cuenta is not None:
            self.datos.cuentas_bancarias[cuenta_id] = CuentaBancaria(
                id=cuenta.id,
                negocio_id=cuenta.negocio_id,
                alias=cuenta.alias,
                banco=cuenta.banco,
                ultimos4=cuenta.ultimos4,
                estado=estado,
            )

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
