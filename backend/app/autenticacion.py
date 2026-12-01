"""Funciones criptográficas y validación de datos para sesiones de negocio."""

import hashlib
import hmac
import re
import secrets

_PATRON_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_COSTO_SCRYPT = 2**14
_BYTES_HASH = 64
HASH_CONTRASENA_FALSO = (
    "scrypt$16384$8$1$00000000000000000000000000000000$"
    "00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"
)


def normalizar_correo(correo: str) -> str:
    return correo.strip().lower()


def correo_valido(correo: str) -> bool:
    return len(correo) <= 254 and _PATRON_CORREO.fullmatch(correo) is not None


def hash_contrasena(contrasena: str) -> str:
    sal = secrets.token_bytes(16)
    hash_bytes = hashlib.scrypt(
        contrasena.encode("utf-8"),
        salt=sal,
        n=_COSTO_SCRYPT,
        r=8,
        p=1,
        dklen=_BYTES_HASH,
    )
    return f"scrypt${_COSTO_SCRYPT}$8$1${sal.hex()}${hash_bytes.hex()}"


def verificar_contrasena(contrasena: str, almacenada: str) -> bool:
    try:
        algoritmo, costo, r, p, sal_hex, hash_hex = almacenada.split("$")
        if algoritmo != "scrypt" or int(costo) != _COSTO_SCRYPT or int(r) != 8 or int(p) != 1:
            return False
        sal = bytes.fromhex(sal_hex)
        hash_esperado = bytes.fromhex(hash_hex)
    except (ValueError, TypeError):
        return False
    calculado = hashlib.scrypt(
        contrasena.encode("utf-8"), salt=sal, n=_COSTO_SCRYPT, r=8, p=1, dklen=_BYTES_HASH
    )
    return hmac.compare_digest(calculado, hash_esperado)


def nuevo_token_sesion() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def contrasena_valida(contrasena: str) -> bool:
    return 12 <= len(contrasena) <= 128
