"""Validación compartida de las solicitudes de cobro QR y al celular."""

import json
import re
from decimal import Decimal, InvalidOperation

from fastapi import HTTPException, Request

MENSAJE_MONTO = "Escribe un monto mayor a $0 con máximo 2 decimales"
MENSAJE_CONCEPTO_LARGO = "El concepto puede tener máximo 40 letras"
MENSAJE_CONCEPTO_RARO = "El concepto tiene caracteres no válidos"
MENSAJE_DURACION = "Elige una duración entre 6 minutos y 24 horas, o sin vencimiento"
MENSAJE_DISPOSITIVO = "No se pudo identificar este dispositivo. Recarga la página."
_DISPOSITIVO = re.compile(r"^[A-Za-z0-9_-]{43}$")
DURACION_MINIMA_SEGUNDOS = 360
DURACION_MAXIMA_SEGUNDOS = 86_400


def validar_monto(valor: object, maximo: Decimal) -> Decimal | None:
    """Monto fijo, o None si el cobro es de monto libre (spec 001, RF-002, RF-003, RF-004).

    None, ausente y 0 dejan que el cliente escriba la cantidad. Negativo, texto
    y más de 2 decimales se rechazan.
    """
    if isinstance(valor, bool):
        raise HTTPException(422, MENSAJE_MONTO)
    if valor is None:
        return None
    if isinstance(valor, str):
        try:
            monto = Decimal(valor)
        except InvalidOperation:
            raise HTTPException(422, MENSAJE_MONTO) from None
    elif isinstance(valor, Decimal):
        monto = valor
    elif isinstance(valor, int):
        monto = Decimal(valor)
    elif isinstance(valor, float):
        monto = Decimal(str(valor))
    else:
        raise HTTPException(422, MENSAJE_MONTO)
    exponente = monto.as_tuple().exponent
    if isinstance(exponente, str) or exponente < -2 or not monto.is_finite():
        raise HTTPException(422, MENSAJE_MONTO)
    if monto == 0:
        return None
    if monto > maximo:
        raise HTTPException(422, f"El monto máximo de la demo es ${maximo}")
    if monto < 0:
        raise HTTPException(422, MENSAJE_MONTO)
    return monto


def validar_concepto(valor: object) -> str:
    """Valida el concepto o usa Cobro (spec 001, RF-005; spec 007, RF-003)."""
    if valor is None:
        return "Cobro"
    if not isinstance(valor, str) or any(not caracter.isprintable() for caracter in valor):
        raise HTTPException(422, MENSAJE_CONCEPTO_RARO)
    limpio = " ".join(valor.split())
    if not limpio:
        return "Cobro"
    if len(limpio) > 40:
        raise HTTPException(422, MENSAJE_CONCEPTO_LARGO)
    return limpio


def validar_duracion(
    valor: object,
    *,
    permitir_sin_vencimiento: bool = False,
    por_defecto: int,
) -> int:
    """Duración del QR en segundos, o ``por_defecto`` si falta (spec 004, RF-001, RF-006, RF-008).

    ``por_defecto`` es ``config.expiracion_segundos``. Con
    ``permitir_sin_vencimiento`` el 0 es un cobro que no vence. Lo demás
    fuera de 360..86400, y lo que no es entero, se rechaza.
    """
    if valor is None:
        return por_defecto
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise HTTPException(422, MENSAJE_DURACION)
    if valor == 0 and permitir_sin_vencimiento:
        return 0
    if valor < DURACION_MINIMA_SEGUNDOS or valor > DURACION_MAXIMA_SEGUNDOS:
        raise HTTPException(422, MENSAJE_DURACION)
    return valor


def validar_dispositivo(valor: object) -> str | None:
    """El identificador, o None si no vino. Si vino mal, 422 (spec 005, RF-051)."""
    if valor is None:
        return None
    if not isinstance(valor, str) or _DISPOSITIVO.fullmatch(valor) is None:
        raise HTTPException(422, MENSAJE_DISPOSITIVO)
    return valor


async def leer_json_cobro(request: Request, mensaje: str) -> dict[str, object]:
    """Lee un objeto JSON y conserva decimales exactos (spec 001, RF-004; spec 007, RF-003)."""
    try:
        bruto = await request.body()
        cuerpo = json.loads(bruto or b"{}", parse_float=Decimal)
    except json.JSONDecodeError:
        raise HTTPException(422, mensaje) from None
    if not isinstance(cuerpo, dict):
        raise HTTPException(422, mensaje)
    return cuerpo


async def leer_solicitud(
    request: Request, monto_maximo: Decimal, expiracion_por_defecto: int
) -> tuple[Decimal | None, str, int, str | None]:
    """Lee el JSON y valida monto, concepto, duración y dispositivo antes del límite por IP.

    (spec 001, RF-004, RF-034; spec 004, RF-001, RF-002, RF-006, RF-008; spec 005, RF-051).
    """
    cuerpo = await leer_json_cobro(request, MENSAJE_MONTO)
    monto = validar_monto(cuerpo.get("monto"), monto_maximo)
    concepto = validar_concepto(cuerpo.get("concepto"))
    duracion = validar_duracion(
        cuerpo.get("duracion_segundos"),
        permitir_sin_vencimiento=True,
        por_defecto=expiracion_por_defecto,
    )
    dispositivo = validar_dispositivo(cuerpo.get("dispositivo"))
    return monto, concepto, duracion, dispositivo
