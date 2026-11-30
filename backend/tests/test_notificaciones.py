"""Pruebas de las llaves VAPID y del script que las escribe (spec 005, RF-047).

Las llaves las genera la propia prueba o el script sobre un archivo temporal.
Nunca se leen de ``backend/.env``.
"""

import base64
import importlib.util
from pathlib import Path

from pydantic import SecretStr

from app.config import Configuracion

PRIVADA_FICTICIA = "llave-privada-ficticia-que-no-debe-verse"
PUBLICA_FICTICIA = "b" * 87


def _configuracion(**cambios: object) -> Configuracion:
    """Configuración de prueba, sin archivo ``.env`` (spec 005, RF-047)."""
    datos: dict[str, object] = {
        "_env_file": None,
        "vapid_llave_privada": PRIVADA_FICTICIA,
        "vapid_llave_publica": PUBLICA_FICTICIA,
        "vapid_contacto": "mailto:prueba@ejemplo.test",
    }
    datos.update(cambios)
    return Configuracion(**datos)


def _cargar_script():
    """Carga ``generar_llaves_vapid`` desde su archivo (spec 005, RF-047)."""
    ruta = Path(__file__).resolve().parents[1] / "scripts" / "generar_llaves_vapid.py"
    spec = importlib.util.spec_from_file_location("generar_llaves_vapid", ruta)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _variables(ruta: Path) -> dict[str, str]:
    valores: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        nombre, valor = linea.split("=", 1)
        valores[nombre] = valor
    return valores


def _decodificar(texto: str) -> bytes:
    relleno = "=" * (-len(texto) % 4)
    return base64.urlsafe_b64decode(texto + relleno)


def test_los_avisos_quedan_activos_solo_con_las_tres_variables() -> None:
    """Sin alguna de las tres variables, los avisos quedan apagados (spec 005, RF-047)."""
    assert Configuracion(_env_file=None).avisos_activos is False
    assert _configuracion(vapid_llave_privada="").avisos_activos is False
    assert _configuracion(vapid_llave_publica="").avisos_activos is False
    assert _configuracion(vapid_contacto="").avisos_activos is False
    assert _configuracion().avisos_activos is True


def test_un_contacto_vapid_sin_mailto_ni_https_apaga_los_avisos() -> None:
    """El contacto tiene que empezar por mailto: o https: (spec 005, RF-047, QP-8)."""
    assert _configuracion(vapid_contacto="hugo@ejemplo.test").avisos_activos is False
    assert _configuracion(vapid_contacto="http://x").avisos_activos is False
    assert _configuracion(vapid_contacto="mailto:prueba@ejemplo.test").avisos_activos is True
    assert _configuracion(vapid_contacto="https://ejemplo.test").avisos_activos is True


def test_la_llave_privada_no_sale_en_repr() -> None:
    """La privada es ``SecretStr`` y no aparece en ``repr`` (spec 005, RF-047)."""
    config = _configuracion()
    assert isinstance(config.vapid_llave_privada, SecretStr)
    assert config.vapid_llave_privada.get_secret_value() == PRIVADA_FICTICIA
    assert PRIVADA_FICTICIA not in repr(config)


def test_el_script_escribe_las_llaves_sin_imprimir_la_privada(tmp_path: Path, capsys) -> None:
    """El script escribe las dos variables y no imprime la privada (spec 005, RF-047)."""
    ruta = tmp_path / ".env"
    codigo = _cargar_script().main(["--archivo", str(ruta)])
    assert codigo == 0
    valores = _variables(ruta)
    privada = valores["VAPID_LLAVE_PRIVADA"]
    publica = valores["VAPID_LLAVE_PUBLICA"]
    assert privada
    assert publica
    salida = capsys.readouterr()
    assert salida.out.strip() == f"Llaves VAPID escritas en {ruta}"
    assert salida.err == ""
    assert privada not in salida.out
    assert privada not in salida.err


def test_el_script_no_pisa_llaves_sin_reemplazar(tmp_path: Path, capsys) -> None:
    """Con llaves ya escritas sale con error; ``--reemplazar`` las cambia (spec 005, RF-047)."""
    ruta = tmp_path / ".env"
    original = (
        "OTRA=sigue\n"
        "VAPID_LLAVE_PRIVADA=privada-vieja\n"
        "VAPID_CONTACTO=mailto:prueba@ejemplo.test\n"
        "VAPID_LLAVE_PUBLICA=publica-vieja\n"
    )
    ruta.write_text(original, encoding="utf-8")
    codigo = _cargar_script().main(["--archivo", str(ruta)])
    assert codigo != 0
    assert ruta.read_text(encoding="utf-8") == original
    salida = capsys.readouterr()
    assert "privada-vieja" not in salida.out
    assert "privada-vieja" not in salida.err

    codigo = _cargar_script().main(["--archivo", str(ruta), "--reemplazar"])
    assert codigo == 0
    texto = ruta.read_text(encoding="utf-8")
    assert "OTRA=sigue" in texto
    assert "VAPID_CONTACTO=mailto:prueba@ejemplo.test" in texto
    assert "privada-vieja" not in texto
    assert "publica-vieja" not in texto
    valores = _variables(ruta)
    assert valores["VAPID_LLAVE_PRIVADA"]
    assert valores["VAPID_LLAVE_PUBLICA"]
    salida = capsys.readouterr()
    assert valores["VAPID_LLAVE_PRIVADA"] not in salida.out
    assert valores["VAPID_LLAVE_PRIVADA"] not in salida.err


def test_la_llave_privada_en_base64url_firma_y_se_verifica(tmp_path: Path, capsys) -> None:
    """La privada son 32 bytes y la pública 65; el JWT se verifica con la pública (QP-8)."""
    from py_vapid import Vapid
    from py_vapid.jwt import decode

    ruta = tmp_path / ".env"
    assert _cargar_script().main(["--archivo", str(ruta)]) == 0
    capsys.readouterr()
    valores = _variables(ruta)
    privada = valores["VAPID_LLAVE_PRIVADA"]
    publica = valores["VAPID_LLAVE_PUBLICA"]
    assert len(privada) == 43
    assert len(_decodificar(privada)) == 32
    assert "=" not in privada
    publica_bytes = _decodificar(publica)
    assert len(publica) == 87
    assert len(publica_bytes) == 65
    assert publica_bytes[0] == 0x04
    assert "=" not in publica

    vapid = Vapid.from_raw(privada.encode("ascii"))
    firmado = vapid.sign(
        {
            "aud": "https://ejemplo.test",
            "exp": 1_800_000_000,
            "sub": "mailto:prueba@ejemplo.test",
        }
    )
    token = firmado["Authorization"].split(" ", 1)[1].split(",", 1)[0].removeprefix("t=")
    assert decode(token, publica)["aud"] == "https://ejemplo.test"
    assert privada not in firmado["Authorization"]
