"""Cobros y la caché en memoria sobre el almacén (spec 001, RF-008; spec 003, DP-7)."""

from __future__ import annotations

import asyncio
import logging
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import TYPE_CHECKING

from app.reloj import Reloj

if TYPE_CHECKING:
    from app.almacen import Almacen

registro = logging.getLogger("pago_facil")

PENDIENTE = "pendiente"
PAGADO = "pagado"
VENCIDO = "vencido"
CANCELADO = "cancelado"


class NoSePuedeCancelar(Exception):
    """El cobro no está pendiente, así que no se cancela (spec 001, RF-024)."""


def _numero(monto: Decimal) -> float:
    return float(monto)


@dataclass
class Pago:
    """Pago de un cobro (spec 001, RF-014, RF-016, RF-018, RF-019; spec 007, RF-060)."""

    transaccion_id: str
    numero: int
    monto_recibido: Decimal
    monto_base: Decimal | None
    pagado_en: int
    fuente: str
    monto_del_cobro: Decimal | None = field(repr=False)
    metodo: str | None = None

    @property
    def monto_distinto(self) -> bool:
        """Monto fijo cuyo base, o el recibido si no hay base, no es el pedido (RF-019, RF-020)."""
        if self.monto_del_cobro is None:
            return False
        comparado = self.monto_base if self.monto_base is not None else self.monto_recibido
        return comparado != self.monto_del_cobro

    def publico(self) -> dict:
        """Pago sin id de transacción, con su método (spec 001, RF-018; spec 007, RF-060)."""
        return {
            "numero": self.numero,
            "monto_recibido": _numero(self.monto_recibido),
            "monto_distinto": self.monto_distinto,
            "pagado_en": self.pagado_en,
            "metodo": self.metodo or "CODI",
        }


@dataclass
class Cobro:
    """Cobro en memoria para QR o celular (spec 001, RF-008; spec 007, RF-009, RF-080)."""

    id: str
    monto: Decimal | None
    concepto: str
    num_ref: str
    creado_en: int
    expira_en: int | None
    fin_ventana: int
    reloj: Reloj = field(repr=False)
    codi_qr_id: str = ""
    qr: str = ""
    qr_imagen: str | None = None
    cancelado_en: int | None = None
    dispositivo_hash: str | None = None
    negocio_id: str | None = None
    pagos: list[Pago] = field(default_factory=list)
    ultima_consulta_pey: float = field(default=0.0, repr=False)
    canal: str = "qr"
    celular: str | None = field(default=None, repr=False)
    pn_transaccion_id: str | None = None
    enlace_id: str | None = None
    enlace_url: str | None = None
    avisar_whatsapp: bool = False
    whatsapp_aviso: str | None = None
    whatsapp_confirmacion: str | None = None
    whatsapp_aviso_id: str | None = None
    whatsapp_confirmacion_id: str | None = None

    @property
    def pagado_dos_veces(self) -> bool:
        """El cobro al celular recibió dos pagos o más (spec 007, RF-061)."""
        return self.canal == "celular" and self.numero_de_pagos >= 2

    @property
    def monto_libre(self) -> bool:
        """Verdadero cuando el cliente escribe la cantidad (spec 001, RF-003)."""
        return self.monto is None

    @property
    def numero_de_pagos(self) -> int:
        return len(self.pagos)

    @property
    def total_recibido(self) -> Decimal:
        return sum((pago.monto_recibido for pago in self.pagos), Decimal(0))

    @property
    def pagado_en(self) -> int | None:
        """Hora del último pago, o nada si todavía no hay (spec 001, RF-008)."""
        if not self.pagos:
            return None
        return self.pagos[-1].pagado_en

    @property
    def duracion_segundos(self) -> int:
        """Segundos de vigencia, o 0 si el cobro no vence (spec 004, RF-007)."""
        if self.expira_en is None:
            return 0
        return self.expira_en - self.creado_en

    def estado(self, ahora: float) -> str:
        """Pagos, luego cancelado, luego vencido, luego pendiente (spec 001, RF-017, RF-021).

        Si ``expira_en`` es None, el cobro no vence (spec 004, RF-009).
        """
        if self.pagos:
            return PAGADO
        if self.cancelado_en is not None:
            return CANCELADO
        if self.expira_en is not None and ahora >= self.expira_en:
            return VENCIDO
        return PENDIENTE

    def en_ventana(self, ahora: float) -> bool:
        """La escucha sigue mientras `ahora` sea anterior a fin_ventana (spec 001, RF-032)."""
        return ahora < self.fin_ventana

    def publico(self, *, incluir_datos_a_distancia: bool = True) -> dict:
        """Publica el cobro y los últimos cuatro dígitos (spec 007, RF-009, RF-010, RF-083).

        `hora_servidor` deja a la pantalla calcular su desfase con el servidor (C-2).
        """
        datos = {
            "id": self.id,
            "codi_qr_id": self.codi_qr_id,
            "monto": None if self.monto is None else _numero(self.monto),
            "monto_libre": self.monto_libre,
            "concepto": self.concepto,
            "estado": self.estado(self.reloj.ahora()),
            "qr": self.qr if self.canal == "qr" else None,
            "qr_imagen": self.qr_imagen if self.canal == "qr" else None,
            "creado_en": self.creado_en,
            "duracion_segundos": self.duracion_segundos,
            "expira_en": self.expira_en,
            "fin_ventana": self.fin_ventana,
            "numero_de_pagos": self.numero_de_pagos,
            "total_recibido": _numero(self.total_recibido),
            "pagado_en": self.pagado_en,
            "pagos": [pago.publico() for pago in self.pagos],
            "hora_servidor": int(self.reloj.ahora()),
        }
        if incluir_datos_a_distancia:
            whatsapp = None
            if self.avisar_whatsapp:
                whatsapp = {
                    "aviso": self.whatsapp_aviso or "pendiente",
                    "confirmacion": self.whatsapp_confirmacion,
                }
            datos.update(
                canal=self.canal,
                celular_ultimos4=self.celular[-4:]
                if self.canal == "celular" and self.celular
                else None,
                enlace_url=self.enlace_url,
                pagado_dos_veces=self.pagado_dos_veces,
                whatsapp=whatsapp,
            )
        return datos


Oyente = Callable[[Cobro, Pago], Awaitable[None]]


class RepositorioCobros:
    """Caché de escritura directa: primero el almacén, después la memoria (spec 003, DP-7).

    Si el almacén falla, la memoria no cambia. ``ErrorDeAlmacen`` y ``ErrorDeDatos``
    salen hacia quien llama. La excepción es ``descartar``, que suelta el cobro igual.
    """

    def __init__(
        self,
        almacen: Almacen,
        reloj: Reloj | None = None,
        gracia_segundos: int = 0,
    ) -> None:
        self._almacen = almacen
        self._reloj = reloj or Reloj()
        self._gracia = gracia_segundos
        self._por_id: dict[str, Cobro] = {}
        self._por_codi_qr: dict[str, str] = {}
        self._por_pn_transaccion: dict[str, str] = {}
        self._por_enlace: dict[str, str] = {}
        self._avisos: set[str] = set()
        self._candados: dict[str, asyncio.Lock] = {}
        self._oyentes: list[Oyente] = []

    def agregar_oyente(self, oyente: Oyente) -> None:
        """Registra un oyente de cada pago nuevo (spec 005, RF-017, DP-1)."""
        self._oyentes.append(oyente)

    def nuevo(
        self,
        monto: Decimal | None,
        concepto: str,
        expiracion: int,
        ahora: float,
        dispositivo_hash: str | None = None,
        negocio_id: str | None = None,
        *,
        canal: str = "qr",
        celular: str | None = None,
        avisar_whatsapp: bool = False,
    ) -> Cobro:
        """Arma el cobro con la hora del reloj, sin guardarlo (spec 001, RF-008; spec 004, RF-008).

        ``monto`` None es un cobro de monto libre: no hay cantidad pedida.
        ``expiracion`` 0 no vence: ``expira_en`` queda vacío y la ventana cierra a las 24 h
        (spec 004, RF-010).
        ``dispositivo_hash`` se fija aquí y no cambia después. ``publico`` no lo incluye
        (spec 005, RF-018, RF-052, RF-053).
        El canal y el celular quedan asociados al cobro (spec 007, RF-005, RF-082).
        """
        creado_en = int(ahora)
        if expiracion == 0:
            expira_en = None
            fin_ventana = creado_en + 86_400
        else:
            expira_en = creado_en + expiracion
            fin_ventana = creado_en + expiracion + self._gracia
        return Cobro(
            id=secrets.token_urlsafe(9),
            monto=monto,
            concepto=concepto,
            # Referencia numérica de hasta 7 dígitos, como pide CoDi.
            num_ref=str(secrets.randbelow(9_000_000) + 1_000_000),
            creado_en=creado_en,
            expira_en=expira_en,
            fin_ventana=fin_ventana,
            reloj=self._reloj,
            dispositivo_hash=dispositivo_hash,
            negocio_id=negocio_id,
            canal=canal,
            celular=celular,
            avisar_whatsapp=avisar_whatsapp,
        )

    async def guardar_nuevo(self, cobro: Cobro, espera: float = 2) -> None:
        """Escribe el cobro y, si respondió, lo deja en memoria (spec 003, RF-001, DP-35)."""
        await self._almacen.guardar_cobro(cobro, espera=espera)
        self._indexar(cobro)

    async def vincular_qr(
        self,
        cobro: Cobro,
        codi_qr_id: str,
        qr: str,
        qr_imagen: str | None,
        espera: float = 2,
    ) -> None:
        """Guarda una copia con el QR; el cobro original cambia solo si el almacén respondió.

        (spec 003, RF-010, DP-7, DP-35).
        """
        copia = replace(cobro, codi_qr_id=codi_qr_id, qr=qr, qr_imagen=qr_imagen)
        await self._almacen.guardar_qr(copia, espera=espera)
        anterior = cobro.codi_qr_id
        cobro.codi_qr_id = codi_qr_id
        cobro.qr = qr
        cobro.qr_imagen = qr_imagen
        if anterior and anterior != codi_qr_id and self._por_codi_qr.get(anterior) == cobro.id:
            self._por_codi_qr.pop(anterior, None)
        self._por_codi_qr[codi_qr_id] = cobro.id

    async def vincular_push(self, cobro: Cobro, transaccion_id: str, espera: float = 2) -> None:
        """Confirma el id de pey en el almacén y en la caché (spec 007, RF-005, RF-006)."""
        async with self._candado_de(cobro.id):
            await self._almacen.vincular_push(cobro.id, transaccion_id, espera=espera)
            self._quitar_indice(self._por_pn_transaccion, cobro.pn_transaccion_id, cobro.id)
            cobro.pn_transaccion_id = transaccion_id
            self._por_pn_transaccion[transaccion_id] = cobro.id

    async def vincular_enlace(
        self, cobro: Cobro, enlace_id: str, enlace_url: str, espera: float = 2
    ) -> None:
        """Adopta el primer enlace confirmado por el almacén (spec 007, RF-002, RF-073)."""
        async with self._candado_de(cobro.id):
            guardado = await self._almacen.vincular_enlace(
                cobro.id, enlace_id, enlace_url, espera=espera
            )
            if guardado is not None:
                self._quitar_indice(self._por_enlace, cobro.enlace_id, cobro.id)
                cobro.enlace_id, cobro.enlace_url = guardado
                self._por_enlace[cobro.enlace_id] = cobro.id

    def olvidar(self, cobro: Cobro) -> None:
        """Quita el cobro de la memoria, sin tocar el almacén (spec 003, RF-013, TK-16)."""
        self._por_id.pop(cobro.id, None)
        self._quitar_indice(self._por_codi_qr, cobro.codi_qr_id, cobro.id)
        self._quitar_indice(self._por_pn_transaccion, cobro.pn_transaccion_id, cobro.id)
        self._quitar_indice(self._por_enlace, cobro.enlace_id, cobro.id)

    def _quitar_indice(
        self, indice: dict[str, str], identificador: str | None, cobro_id: str
    ) -> None:
        if identificador is not None and indice.get(identificador) == cobro_id:
            indice.pop(identificador)

    async def descartar(self, cobro: Cobro, espera: float = 2) -> None:
        """Borra el cobro del almacén y lo suelta de la memoria aunque el borrado falle.

        (spec 003, RF-052, DP-35). La excepción del almacén sigue hacia quien llama.
        """
        try:
            await self._almacen.borrar_cobro(cobro.id, espera=espera)
        finally:
            self.olvidar(cobro)

    async def obtener(self, cobro_id: str) -> Cobro | None:
        """El de memoria, o el del almacén: un solo objeto por id (spec 003, RF-005, DP-33)."""
        encontrado = self._por_id.get(cobro_id)
        if encontrado is not None:
            return encontrado
        cargado = await self._almacen.cargar_por_id(cobro_id)
        encontrado = self._por_id.get(cobro_id)
        if encontrado is not None:
            return encontrado
        if cargado is None:
            return None
        self._indexar(cargado)
        return cargado

    async def por_codi_qr(self, codi_qr_id: str) -> Cobro | None:
        """Busca por el id de pey: memoria y, si no está, el almacén (spec 003, RF-005, DP-33)."""
        return await self._por_identificador(
            codi_qr_id, self._por_codi_qr, self._almacen.cargar_por_codi_qr
        )

    async def por_pn_transaccion(self, transaccion_id: str) -> Cobro | None:
        """Busca por el id de push de pey (spec 007, RF-006, DP-14)."""
        return await self._por_identificador(
            transaccion_id, self._por_pn_transaccion, self._almacen.cargar_por_pn_transaccion
        )

    async def por_enlace(self, enlace_id: str) -> Cobro | None:
        """Busca por el enlace de pey (spec 007, RF-002, RF-006)."""
        return await self._por_identificador(
            enlace_id, self._por_enlace, self._almacen.cargar_por_enlace
        )

    async def _por_identificador(
        self,
        identificador: str,
        indice: dict[str, str],
        cargar: Callable[[str], Awaitable[Cobro | None]],
    ) -> Cobro | None:
        cobro_id = indice.get(identificador)
        if cobro_id is not None:
            return self._por_id.get(cobro_id)
        cargado = await cargar(identificador)
        if cargado is None:
            return None
        encontrado = self._por_id.get(cargado.id)
        if encontrado is not None:
            indice[identificador] = encontrado.id
            return encontrado
        self._indexar(cargado)
        return cargado

    async def aviso_ya_visto(self, webhook_id: str) -> bool:
        """Verdadero si el aviso está en memoria o en el almacén (spec 003, RF-003)."""
        if webhook_id in self._avisos:
            return True
        visto = await self._almacen.aviso_visto(webhook_id)
        if visto:
            self._avisos.add(webhook_id)
        return visto

    async def marcar_aviso(self, webhook_id: str, tipo: str) -> None:
        """Guarda el aviso en el almacén y después lo recuerda (spec 003, RF-003, DP-7)."""
        await self._almacen.guardar_aviso(webhook_id, tipo)
        self._avisos.add(webhook_id)

    async def registrar_pago(
        self,
        cobro: Cobro,
        transaccion_id: str,
        monto_recibido: Decimal,
        monto_base: Decimal | None,
        pagado_en: int | None,
        fuente: str,
        webhook_id: str | None = None,
        tipo_aviso: str = "",
        *,
        metodo: str | None = None,
    ) -> Pago | None:
        """Registra el pago una sola vez, con el candado del cobro (spec 003, RF-007, RF-008, DP-8).

        Si la transacción ya está en el cobro, no llama al almacén. El pago entra a la
        memoria solo cuando el almacén dice que es nuevo. Los oyentes corren después
        de soltar el candado; uno que falla no cambia el resultado (spec 005, DP-1).
        Se conserva el método de pago informado por pey (spec 007, RF-060).
        """
        async with self._candado_de(cobro.id):
            if any(pago.transaccion_id == transaccion_id for pago in cobro.pagos):
                return None
            numero = len(cobro.pagos) + 1
            hora = int(self._reloj.ahora() if pagado_en is None else pagado_en)
            nuevo = await self._almacen.registrar_pago(
                cobro.id,
                transaccion_id=transaccion_id,
                numero=numero,
                monto_recibido=monto_recibido,
                monto_base=monto_base,
                pagado_en=hora,
                fuente=fuente,
                webhook_id=webhook_id,
                tipo_aviso=tipo_aviso,
                metodo=metodo,
            )
            if not nuevo:
                return None
            pago = Pago(
                transaccion_id=transaccion_id,
                numero=numero,
                monto_recibido=monto_recibido,
                monto_base=monto_base,
                pagado_en=hora,
                fuente=fuente,
                monto_del_cobro=cobro.monto,
                metodo=metodo,
            )
            cobro.pagos.append(pago)
            if pago.monto_distinto:
                comparado = pago.monto_base if pago.monto_base is not None else pago.monto_recibido
                registro.warning(
                    "Cobro %s: se pidió %s y se recibió %s",
                    cobro.id,
                    cobro.monto,
                    comparado,
                )
        for oyente in self._oyentes:
            try:
                await oyente(cobro, pago)
            except Exception:
                registro.error("Oyente de pago falló cobro=%s", cobro.id)
        return pago

    async def cancelar(self, cobro: Cobro, ahora: float) -> None:
        """Guarda la cancelación si el cobro sigue pendiente (spec 003, RF-004)."""
        if cobro.estado(ahora) != PENDIENTE:
            raise NoSePuedeCancelar
        hora = int(ahora)
        await self._almacen.cancelar(cobro.id, hora)
        cobro.cancelado_en = hora

    async def cancelar_dudoso(self, cobro: Cobro, ahora: float, espera: float = 2) -> None:
        """Conserva el cobro para un posible pago tardío (spec 007, RF-008, RF-079, DP-2)."""
        async with self._candado_de(cobro.id):
            hora = await self._almacen.cancelar_dudoso(cobro.id, int(ahora), espera=espera)
            if hora is not None:
                self._quitar_indice(self._por_pn_transaccion, cobro.pn_transaccion_id, cobro.id)
                cobro.pn_transaccion_id = None
                cobro.cancelado_en = hora

    async def contar_al_celular_desde(self, negocio_id: str, desde: float) -> int:
        """Cuenta solicitudes al celular de la cuenta (spec 007, RF-056)."""
        return await self._almacen.contar_al_celular_desde(negocio_id, desde)

    async def contar_celular_desde(self, celular: str, desde: float) -> int:
        """Cuenta solicitudes dirigidas a ese celular (spec 007, RF-068)."""
        return await self._almacen.contar_celular_desde(celular, desde)

    def _indexar(self, cobro: Cobro) -> None:
        """Indexa el mismo objeto por sus referencias (spec 003, DP-33; spec 007, RF-006)."""
        self._por_id[cobro.id] = cobro
        if cobro.codi_qr_id:
            self._por_codi_qr[cobro.codi_qr_id] = cobro.id
        if cobro.pn_transaccion_id:
            self._por_pn_transaccion[cobro.pn_transaccion_id] = cobro.id
        if cobro.enlace_id:
            self._por_enlace[cobro.enlace_id] = cobro.id

    def _candado_de(self, cobro_id: str) -> asyncio.Lock:
        """Un candado por cobro, creado sin await para que las dos peticiones compartan el mismo."""
        candado = self._candados.get(cobro_id)
        if candado is None:
            candado = asyncio.Lock()
            self._candados[cobro_id] = candado
        return candado
