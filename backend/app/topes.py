"""Topes diarios de cobros al celular y de registro (spec 007, RF-056, RF-068 a RF-072)."""

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import date, datetime
from weakref import WeakValueDictionary
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from app.almacen import Cuenta, ErrorDeAlmacen, ErrorDeDatos, registrar_falla
from app.cobros import Cobro, RepositorioCobros
from app.reloj import Reloj

_ZONA = ZoneInfo("America/Mexico_City")
_TOPE_CUENTA = (
    "Llegaste a 5 cobros al celular hoy, el tope de la cuenta gratuita. "
    "Puedes seguir cobrando con QR."
)
_TOPE_CELULAR = "Ese celular ya recibió 3 cobros hoy. Prueba mañana o cobra con QR."
_TOPE_REGISTROS = "Ya se crearon 3 cuentas hoy desde esta conexión. Inténtalo mañana."
registro = logging.getLogger("pago_facil")


class TopesDiarios:
    """Protege los topes por cuenta y por celular (spec 007, RF-056, RF-068, RF-071)."""

    def __init__(self, cobros: RepositorioCobros, reloj: Reloj) -> None:
        self._cobros = cobros
        self._reloj = reloj
        self._por_celular: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()
        self._por_cuenta: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

    async def guardar(
        self, cuenta: Cuenta, celular: str, preparar: Callable[[float], Cobro]
    ) -> Cobro:
        """Cuenta y guarda bajo ambos candados, en el día local (spec 007, RF-056, RF-068)."""
        async with self._por_celular.setdefault(celular, asyncio.Lock()):
            async with self._por_cuenta.setdefault(cuenta.id, asyncio.Lock()):
                ahora = self._reloj.ahora()
                desde = (
                    datetime.fromtimestamp(ahora, _ZONA)
                    .replace(hour=0, minute=0, second=0, microsecond=0)
                    .timestamp()
                )
                cobro = None
                try:
                    if await self._cobros.contar_celular_desde(celular, desde) >= 3:
                        raise HTTPException(429, _TOPE_CELULAR)
                    if (
                        cuenta.plan != "premium"
                        and await self._cobros.contar_al_celular_desde(cuenta.id, desde) >= 5
                    ):
                        raise HTTPException(429, _TOPE_CUENTA)
                    cobro = preparar(ahora)
                    await self._cobros.guardar_nuevo(cobro)
                except (ErrorDeAlmacen, ErrorDeDatos) as error:
                    registrar_falla(error, cobro.id if cobro else None)
                    raise HTTPException(
                        503, "No se pudo guardar el cobro. Intenta de nuevo en un momento."
                    ) from None
                return cobro


class LimiteDiarioPorIp:
    """Cuenta altas exitosas en memoria por IP y por día (spec 007, RF-069, RF-072)."""

    def __init__(self, maximo: int, reloj: Reloj) -> None:
        self._maximo = maximo
        self._reloj = reloj
        self._dia: date | None = None
        self._registros: dict[str, int] = {}
        self._candados: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

    @asynccontextmanager
    async def registrar(self, ip: str) -> AsyncIterator[None]:
        """Aplica el tope antes del alta y cuenta solo si esta termina (spec 007, RF-069)."""
        async with self._candados.setdefault(ip, asyncio.Lock()):
            self._actualizar_dia()
            if self._registros.get(ip, 0) >= self._maximo:
                registro.info("Registro rechazado por el tope diario de la conexión")
                raise HTTPException(429, _TOPE_REGISTROS)
            yield
            self._actualizar_dia()
            self._registros[ip] = self._registros.get(ip, 0) + 1

    def _actualizar_dia(self) -> None:
        dia = datetime.fromtimestamp(self._reloj.ahora(), _ZONA).date()
        if dia != self._dia:
            self._dia = dia
            self._registros.clear()
