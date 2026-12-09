"""Puerta de diseño: contraste de tokens, colores sueltos, recursos externos y QR ficticios.

Reglas: NN-01, FE-01, FE-09 y FE-16.

La revisión de QR es por indicios: no sustituye mirar las capturas.

Uso: python3 revisar_diseno.py <carpeta con tokens.css>
"""

import re
import sys
from pathlib import Path

PARES = [
    ("tinta", "hoja", 4.5),
    ("tinta", "niebla", 4.5),
    ("gris", "hoja", 4.5),
    ("gris", "niebla", 4.5),
    ("recibido", "hoja", 4.5),
    ("alerta", "hoja", 4.5),
    ("sobre-oscuro", "negro", 4.5),
    ("sobre-oscuro-2", "cobalto", 4.5),
    ("azul", "niebla", 3.0),
]
COLOR_SUELTO = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgb|rgba|hsl|hsla)\(")
# Indicios de un QR que no viene del servidor (NN-01).
QR_FICTICIO = re.compile(
    r"""data-qr\b|qr[-_]?(?:falso|demo|ejemplo|muestra|ficticio)|new\s+QRCode|qrcode(?:\.min)?\.js"""
    r"""|<canvas[^>]*qr|<img[^>]*src=["'][^"'{$]*qr""",
    re.IGNORECASE,
)
IMAGEN = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
EXTERNO = re.compile(r"""(?:url\(|src=|href=|@import )\s*["']?https?://""")


def luminancia(hexadecimal: str) -> float:
    canales = [int(hexadecimal[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lineales = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
    return 0.2126 * lineales[0] + 0.7152 * lineales[1] + 0.0722 * lineales[2]


def contraste(a: str, b: str) -> float:
    claro, oscuro = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (claro + 0.05) / (oscuro + 0.05)


def main(carpeta: Path) -> int:
    archivo_tokens = carpeta / "tokens.css"
    if not archivo_tokens.is_file():
        print(f"FALLA: no existe {archivo_tokens}")
        return 1
    tokens = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})\s*;", archivo_tokens.read_text()))
    fallas = []
    for texto, fondo, minimo in PARES:
        if texto not in tokens or fondo not in tokens:
            fallas.append(f"falta el token {texto} o {fondo}")
            continue
        valor = contraste(tokens[texto], tokens[fondo])
        if valor < minimo:
            fallas.append(f"contraste {texto} sobre {fondo}: {valor:.2f} < {minimo}")
    for ruta in sorted(carpeta.rglob("*")):
        if "tests" in ruta.parts or "capturas" in ruta.parts:
            continue
        if ruta.suffix in IMAGEN and "qr" in ruta.stem.lower():
            fallas.append(f"NN-01: imagen de QR guardada en {ruta.relative_to(carpeta)}")
        if ruta.suffix not in {".css", ".html", ".js"}:
            continue
        for numero, linea in enumerate(ruta.read_text().splitlines(), 1):
            if ruta.suffix == ".css" and ruta.name != "tokens.css" and COLOR_SUELTO.search(linea):
                fallas.append(f"color suelto en {ruta.relative_to(carpeta)}:{numero}")
            if QR_FICTICIO.search(linea):
                fallas.append(f"NN-01: QR ficticio en {ruta.relative_to(carpeta)}:{numero}")
            if EXTERNO.search(linea):
                fallas.append(f"recurso externo en {ruta.relative_to(carpeta)}:{numero}")
    for falla in fallas[:25]:
        print("FALLA:", falla)
    print(f"{len(fallas)} fallas" if fallas else "diseño: ok")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "web")))
