"""Reintentos de avisos y conciliación de ventanas terminadas (spec 003, RF-048, RF-061).

La lista de reintentos y el contador de fallas del latido viven solo en memoria.
"""

import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import NotRequired, TypedDict

from app.almacen import Almacen, ErrorDeAlmacen, ErrorDeDatos, registrar_falla
from app.cobros import Cobro, RepositorioCobros
from app.pey import ClientePey, ErrorPey, ResultadoConsulta
from app.reloj import Reloj
from app.respaldo import ConsultaDeRespaldo

registro = logging.getLogger("pago_facil")

EVENTO_QR_PAGADO = "codi.qr.payment_received"
EVENTO_PUSH_PAGADO = "codi.pn.payment_received"
EVENTO_ENLACE = "payment_link.status_updated"
ESPERA_REINTENTO_SEGUNDOS = 15
ESPERA_LATIDO_SEGUNDOS = 60
FALLAS_PARA_SALTAR = 10


@dataclass(frozen=True)
class PagoDeAviso:
    """Datos de una transacción confirmada por pey (spec 007, RF-006, RF-060, RF-076)."""

    transaccion_id: str
    monto_recibido: Decimal
    pagado_en: int | None
    monto_base: Decimal | None = None
    metodo: str | None = None


@dataclass(frozen=True)
class AvisoDePey:
    """Partes del aviso necesarias para buscar y registrar pagos (spec 007, RF-006, RF-054)."""

    tipo: str
    id_pey: str | None
    referencia: str | None
    request_id: str | None
    pagos: tuple[PagoDeAviso, ...]


class AvisoPendiente(TypedDict):
    """Aviso validado que el almacén no pudo registrar (spec 003, RF-048; spec 007, RF-006)."""

    aviso: AvisoDePey
    intentos: int
    codi_qr_id: NotRequired[str]
    transaccion_id: NotRequired[str]
    monto_recibido: NotRequired[Decimal]
    pagado_en: NotRequired[int | None]


class ReintentosDeAvisos:
    """Procesa y reintenta avisos de pey (spec 003, RF-048; spec 007, RF-006, RF-054)."""

    def __init__(self, repositorio: RepositorioCobros, consulta: ConsultaDeRespaldo) -> None:
        self._repositorio = repositorio
        self._consulta = consulta
        self.avisos: dict[str, AvisoPendiente] = {}

    def agregar(
        self,
        webhook_id: str,
        *,
        codi_qr_id: str,
        transaccion_id: str,
        monto_recibido: Decimal,
        pagado_en: int | None,
    ) -> None:
        """Conserva la entrada para un aviso QR (spec 003, RF-048, RF-009)."""
        aviso = AvisoDePey(
            EVENTO_QR_PAGADO,
            codi_qr_id,
            None,
            None,
            (PagoDeAviso(transaccion_id, monto_recibido, pagado_en),),
        )
        self.avisos.setdefault(
            webhook_id,
            {
                "aviso": aviso,
                "codi_qr_id": codi_qr_id,
                "transaccion_id": transaccion_id,
                "monto_recibido": monto_recibido,
                "pagado_en": pagado_en,
                "intentos": 0,
            },
        )

    def agregar_aviso(self, webhook_id: str, aviso: AvisoDePey) -> None:
        """Encola el aviso completo una vez, por si contiene varios pagos (spec 007, RF-006)."""
        self.avisos.setdefault(webhook_id, {"aviso": aviso, "intentos": 0})

    async def procesar(self, webhook_id: str, aviso: AvisoDePey) -> bool:
        """Registra los pagos del aviso y lo marca visto al terminar (spec 007, RF-006, RF-075)."""
        cobro = None
        try:
            if await self._repositorio.aviso_ya_visto(webhook_id):
                self._anotar(logging.INFO, "repetido", aviso, None)
                return False
            if aviso.pagos:
                cobro = await self._buscar_cobro(aviso)
            if cobro is None:
                nivel = logging.WARNING if aviso.pagos else logging.INFO
                self._anotar(nivel, "ignorado", aviso, None)
                await self._repositorio.marcar_aviso(webhook_id, aviso.tipo)
                return False

            self._anotar(logging.INFO, "recibido", aviso, cobro.id)
            hubo_pago = False
            # El enlace puede traer varios pagos. Su webhook-id se marca después de procesarlos.
            id_aviso = webhook_id if aviso.tipo != EVENTO_ENLACE else None
            for datos in aviso.pagos:
                pago = await self._consulta.registrar_y_avisar(
                    cobro,
                    datos.transaccion_id,
                    datos.monto_recibido,
                    datos.monto_base,
                    datos.pagado_en,
                    "aviso",
                    webhook_id=id_aviso,
                    tipo_aviso=aviso.tipo,
                    metodo=datos.metodo,
                )
                hubo_pago |= pago is not None
            if aviso.tipo == EVENTO_ENLACE or not hubo_pago:
                await self._repositorio.marcar_aviso(webhook_id, aviso.tipo)
            return hubo_pago
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            cobro_id = None if cobro is None else cobro.id
            self._anotar(logging.WARNING, "pendiente", aviso, cobro_id)
            registrar_falla(error, cobro_id)
            raise

    async def _buscar_cobro(self, aviso: AvisoDePey) -> Cobro | None:
        if aviso.tipo == EVENTO_QR_PAGADO:
            return await self._repositorio.por_codi_qr(aviso.id_pey) if aviso.id_pey else None
        if aviso.tipo == EVENTO_PUSH_PAGADO:
            cobro = (
                await self._repositorio.por_pn_transaccion(aviso.id_pey) if aviso.id_pey else None
            )
        else:
            cobro = await self._repositorio.por_enlace(aviso.id_pey) if aviso.id_pey else None
        if cobro is not None:
            if aviso.referencia is not None and aviso.referencia != cobro.id:
                self._anotar(logging.WARNING, "con referencia distinta", aviso, cobro.id)
            return cobro
        if aviso.referencia is None:
            return None
        cobro = await self._repositorio.obtener(aviso.referencia)
        if cobro is None or cobro.canal != "celular":
            return None
        if aviso.tipo == EVENTO_PUSH_PAGADO and cobro.pn_transaccion_id is not None:
            return None
        return cobro

    def _anotar(self, nivel: int, estado: str, aviso: AvisoDePey, cobro_id: str | None) -> None:
        registro.log(
            nivel,
            "Aviso %s type=%s cobro=%s id_pey=%s transactionId=%s requestId=%s",
            estado,
            aviso.tipo,
            cobro_id,
            aviso.id_pey,
            ",".join(pago.transaccion_id for pago in aviso.pagos) or None,
            aviso.request_id,
        )

    async def una_vez(self) -> None:
        """Reintenta cada aviso sin repetir pagos (spec 003, RF-048; spec 007, RF-006)."""
        for webhook_id, pendiente in list(self.avisos.items()):
            try:
                await self.procesar(webhook_id, pendiente["aviso"])
                self.avisos.pop(webhook_id, None)
            except ErrorDeAlmacen:
                pendiente["intentos"] += 1
            except ErrorDeDatos:
                self.avisos.pop(webhook_id, None)


class LatidoDeConciliacion:
    """Revisa en pey, una vez, cada cobro cuya ventana ya terminó (spec 003, RF-061, DP-39).

    No publica en el canal: nadie está escuchando. El contador de fallas pasajeras
    vive en memoria y se pierde al reiniciar (QP-13).
    """

    def __init__(
        self,
        repositorio: RepositorioCobros,
        pey: ClientePey,
        reloj: Reloj,
        almacen: Almacen,
    ) -> None:
        self._repositorio = repositorio
        self._pey = pey
        self._reloj = reloj
        self._almacen = almacen
        self._fallas: dict[str, int] = {}

    async def una_vez(self) -> None:
        """Una pasada. Una falla del almacén no sale de aquí (spec 003, RF-039, RF-061)."""
        try:
            marca = await self._almacen.leer_conciliado_hasta()
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            _fallo_de_almacen(error, None)
            return
        ahora = self._reloj.ahora()
        if marca is None:
            try:
                await self._almacen.guardar_conciliado_hasta(ahora)
            except (ErrorDeAlmacen, ErrorDeDatos) as error:
                _fallo_de_almacen(error, None)
            return
        try:
            candidatos = await self._almacen.cobros_con_ventana_terminada(marca, ahora)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            _fallo_de_almacen(error, None)
            return

        destino = ahora
        anterior = marca
        for candidato in candidatos:
            try:
                cobro = await self._repositorio.obtener(candidato.id)
            except (ErrorDeAlmacen, ErrorDeDatos) as error:
                if not self._cuenta_falla_de_almacen(error, candidato.id):
                    destino = anterior
                    break
                anterior = candidato.fin_ventana
                continue
            if cobro is None:
                anterior = candidato.fin_ventana
                continue
            try:
                fin = await self._conciliar(cobro)
            except (ErrorDeAlmacen, ErrorDeDatos) as error:
                if not self._cuenta_falla_de_almacen(error, cobro.id):
                    destino = anterior
                    break
                anterior = cobro.fin_ventana
                continue
            if fin is None:
                destino = anterior
                break
            anterior = fin
        try:
            await self._almacen.guardar_conciliado_hasta(destino)
        except (ErrorDeAlmacen, ErrorDeDatos) as error:
            _fallo_de_almacen(error, None)

    async def _conciliar(self, cobro: Cobro) -> float | None:
        """Concilia un cobro y devuelve su ``fin_ventana`` si se sigue con el próximo.

        ``None`` pide detenerse en la marca anterior (spec 003, RF-061; spec 007, RF-007).
        """
        try:
            vistas = {pago.transaccion_id for pago in cobro.pagos}
            resultado = await self._pey.pagos_del_cobro(cobro, vistas)
        except ErrorPey as error:
            return self._pey_fallo(cobro, error)
        nuevos = 0
        for pago in resultado.pagos:
            quedo = await self._repositorio.registrar_pago(
                cobro,
                pago.id,
                pago.monto,
                pago.monto_base,
                pago.pagado_en,
                "consulta",
                metodo=pago.metodo,
            )
            if quedo is not None:
                nuevos += 1
        _anotar_consulta(cobro.id, resultado, nuevos)
        self._fallas.pop(cobro.id, None)
        return cobro.fin_ventana

    def _pey_fallo(self, cobro: Cobro, error: ErrorPey) -> float | None:
        """4xx se salta. Una falla pasajera se reintenta; a la décima también se salta."""
        if 400 <= error.estado < 500:
            _anotar_pey(cobro.id, error.request_id, logging.WARNING)
            self._fallas.pop(cobro.id, None)
            return cobro.fin_ventana
        veces = self._fallas.get(cobro.id, 0) + 1
        self._fallas[cobro.id] = veces
        nivel = logging.ERROR if veces >= FALLAS_PARA_SALTAR else logging.WARNING
        _anotar_pey(cobro.id, error.request_id, nivel)
        if veces >= FALLAS_PARA_SALTAR:
            self._fallas.pop(cobro.id, None)
            return cobro.fin_ventana
        return None

    def _cuenta_falla_de_almacen(self, error: ErrorDeAlmacen | ErrorDeDatos, cobro_id: str) -> bool:
        """A la décima el cobro se salta; antes, el latido se detiene (spec 003, QP-13)."""
        _fallo_de_almacen(error, cobro_id)
        veces = self._fallas.get(cobro_id, 0) + 1
        self._fallas[cobro_id] = veces
        if veces >= FALLAS_PARA_SALTAR:
            self._fallas.pop(cobro_id, None)
            return True
        return False


def _fallo_de_almacen(error: ErrorDeAlmacen | ErrorDeDatos, cobro_id: str | None) -> None:
    """La línea dice ``latido``, no el texto ni la operación interna (spec 003, RF-016)."""
    registrar_falla(type(error)("latido", error.clase), cobro_id)


def _anotar_pey(cobro_id: str, request_id: str | None, nivel: int) -> None:
    """4xx o falla pasajera de pey, sin datos de quien paga (spec 003, RF-009, RF-061)."""
    if request_id:
        registro.log(
            nivel,
            "No se pudo conciliar el cobro %s en pey (requestId=%s)",
            cobro_id,
            request_id,
        )
        return
    registro.log(nivel, "No se pudo conciliar el cobro %s en pey", cobro_id)


def _anotar_consulta(cobro_id: str, resultado: ResultadoConsulta, nuevos: int) -> None:
    """Misma forma que la consulta de respaldo, con otro prefijo (spec 003, RF-061)."""
    if resultado.request_id:
        registro.info(
            "Conciliación cobro=%s paginas=%s pagos_nuevos=%s requestId=%s",
            cobro_id,
            resultado.paginas,
            nuevos,
            resultado.request_id,
        )
        return
    registro.info(
        "Conciliación cobro=%s paginas=%s pagos_nuevos=%s",
        cobro_id,
        resultado.paginas,
        nuevos,
    )


async def correr_tareas(
    reintentos: ReintentosDeAvisos,
    reloj: Reloj,
    latido: LatidoDeConciliacion | None = None,
) -> None:
    """Reintentos cada 15 s. Con latido, también al empezar y cada 60 s (spec 003, RF-048, RF-061).

    Una falla que no sea del almacén se anota solo con el nombre de su clase y el bucle sigue.
    """
    hasta_latido = ESPERA_LATIDO_SEGUNDOS
    while True:
        try:
            await reintentos.una_vez()
            if latido is not None and hasta_latido >= ESPERA_LATIDO_SEGUNDOS:
                await latido.una_vez()
                hasta_latido = 0
        except Exception as error:
            registro.error("%s", type(error).__name__)
        await reloj.dormir(ESPERA_REINTENTO_SEGUNDOS)
        if latido is not None:
            hasta_latido += ESPERA_REINTENTO_SEGUNDOS
