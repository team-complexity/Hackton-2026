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
    """Quita espacios externos y convierte el correo a minúsculas (issue #24)."""
    return correo.strip().lower()


def correo_valido(correo: str) -> bool:
    """Comprueba el formato del correo y el máximo de 254 caracteres (issue #24)."""
    return len(correo) <= 254 and _PATRON_CORREO.fullmatch(correo) is not None


def hash_contrasena(contrasena: str) -> str:
    """Genera un hash scrypt con sal aleatoria para almacenar la contraseña (issue #24)."""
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
    """Verifica una contraseña contra su hash scrypt con comparación segura (issue #24)."""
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
    """Genera un token de sesión aleatorio en formato seguro para URL (issue #24)."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Devuelve el SHA-256 hexadecimal del token para guardar solo su hash (issue #24)."""
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def contrasena_valida(contrasena: str) -> bool:
    """Comprueba que la contraseña tenga entre 12 y 128 caracteres (issue #24)."""
    return 12 <= len(contrasena) <= 128
