"""Genera el par de llaves VAPID y lo escribe en un archivo, sin imprimir la privada.

(spec 005, RF-047, DP-14, R-7). Se corre con
``cd backend && uv run python scripts/generar_llaves_vapid.py``.
"""

import argparse
import base64
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

RAIZ = Path(__file__).resolve().parent.parent
_PRIVADA = "VAPID_LLAVE_PRIVADA"
_PUBLICA = "VAPID_LLAVE_PUBLICA"


def _b64url(datos: bytes) -> str:
    """Base64url sin relleno (spec 005, QP-8)."""
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def _generar() -> tuple[str, str]:
    """Privada de 32 bytes y pública sin comprimir, de 65 (spec 005, R-7)."""
    clave = ec.generate_private_key(ec.SECP256R1())
    privada = clave.private_numbers().private_value.to_bytes(32, "big")
    publica = clave.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    return _b64url(privada), _b64url(publica)


def _valor(linea: str, nombre: str) -> str | None:
    prefijo = f"{nombre}="
    if linea.startswith(prefijo):
        return linea[len(prefijo) :]
    return None


def _hay_llaves(archivo: Path) -> bool:
    if not archivo.is_file():
        return False
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        for nombre in (_PRIVADA, _PUBLICA):
            if _valor(linea, nombre):
                return True
    return False


def _guardar(archivo: Path, privada: str, publica: str) -> None:
    """Sustituye o agrega las dos llaves. No toca el resto ni el contacto."""
    texto = archivo.read_text(encoding="utf-8") if archivo.is_file() else ""
    nuevas = {_PRIVADA: privada, _PUBLICA: publica}
    vistas: set[str] = set()
    salida: list[str] = []
    for linea in texto.splitlines():
        sustituida = False
        for nombre, valor in nuevas.items():
            if _valor(linea, nombre) is not None:
                salida.append(f"{nombre}={valor}")
                vistas.add(nombre)
                sustituida = True
                break
        if not sustituida:
            salida.append(linea)
    for nombre, valor in nuevas.items():
        if nombre not in vistas:
            salida.append(f"{nombre}={valor}")
    archivo.write_text("\n".join(salida) + "\n", encoding="utf-8")


def main(argumentos: list[str] | None = None) -> int:
    """Escribe el par en ``--archivo``. No imprime la privada (spec 005, RF-047)."""
    parser = argparse.ArgumentParser(
        description="Genera llaves VAPID y las escribe en un archivo, sin imprimir la privada."
    )
    parser.add_argument("--archivo", type=Path, default=RAIZ / ".env")
    parser.add_argument(
        "--reemplazar",
        action="store_true",
        help="Sustituye las llaves si el archivo ya las tiene.",
    )
    args = parser.parse_args(argumentos)
    if _hay_llaves(args.archivo) and not args.reemplazar:
        print(
            f"Ya hay llaves VAPID en {args.archivo}. Usa --reemplazar para cambiarlas.",
            file=sys.stderr,
        )
        return 1
    privada, publica = _generar()
    _guardar(args.archivo, privada, publica)
    print(f"Llaves VAPID escritas en {args.archivo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
