"""El flujo de frontend con skills se puede seguir tal como está escrito (docs/frontend/SKILLS.md).

Si alguien mueve un documento, renombra una skill o cambia un comando de verificación, estas
pruebas fallan antes de que una persona nueva, o su agente, se tope con una instrucción rota.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_RAIZ = Path(__file__).resolve().parents[2]
_FRONTEND = _RAIZ / "docs" / "frontend"
_SKILLS_DOC = _FRONTEND / "SKILLS.md"
_FLUJO = _FRONTEND / "FLUJO_DE_TRABAJO.md"
_CARPETAS = [_RAIZ / ".claude" / "skills", _RAIZ / ".agents" / "skills"]
# Lo único que no se copia a .agents/skills: los scripts de verificar (SKILLS.md lo dice).
# Archivos que cada quien crea en su computadora y git ignora.
_CREADOS_POR_CADA_QUIEN = {"backend/.env"}
_SOLO_EN_CLAUDE = {
    Path("frontend-verificar/revisar_diseno.py"),
    Path("frontend-verificar/capturar.py"),
}


def _skills_documentadas() -> list[str]:
    """Las skills de las tablas de SKILLS.md, en orden."""
    return re.findall(r"^\| `([a-z0-9-]+)` \|", _SKILLS_DOC.read_text(encoding="utf-8"), re.M)


def _frontmatter(skill: Path) -> dict[str, str]:
    texto = skill.read_text(encoding="utf-8")
    assert texto.startswith("---\n"), f"{skill} no empieza con frontmatter"
    cabecera = texto.split("---\n", 2)[1]
    return dict(re.findall(r"^(\w[\w-]*): *(.*)$", cabecera, re.M))


def _documentos() -> list[Path]:
    """Lo que lee quien hace una pantalla: la bóveda de frontend y sus skills propias."""
    return [
        *sorted(_FRONTEND.glob("*.md")),
        *sorted(_FRONTEND.glob("plantillas/*.md")),
        *sorted((_RAIZ / ".claude" / "skills").glob("frontend-*/SKILL.md")),
    ]


def test_las_skills_de_skills_md_existen_en_las_dos_carpetas() -> None:
    documentadas = _skills_documentadas()
    assert {"frontend-construir", "frontend-antislop", "frontend-verificar"} <= set(documentadas)
    faltan = []
    for nombre in documentadas:
        for carpeta in _CARPETAS:
            archivo = carpeta / nombre / "SKILL.md"
            if not archivo.is_file():
                faltan.append(str(archivo.relative_to(_RAIZ)))
            elif _frontmatter(archivo).get("name", "").strip("\"'") != nombre:
                faltan.append(f"{archivo.relative_to(_RAIZ)}: su name no es {nombre}")

    assert faltan == []


def test_toda_skill_de_frontend_esta_documentada() -> None:
    en_disco = {
        ruta.name for carpeta in _CARPETAS for ruta in carpeta.glob("frontend-*") if ruta.is_dir()
    }

    assert en_disco - set(_skills_documentadas()) == set()


@pytest.mark.parametrize("nombre", _skills_documentadas())
def test_las_dos_copias_de_cada_skill_son_iguales(nombre: str) -> None:
    claude, agentes = (carpeta / nombre for carpeta in _CARPETAS)
    archivos_claude = {r.relative_to(claude) for r in claude.rglob("*") if r.is_file()}
    archivos_agentes = {r.relative_to(agentes) for r in agentes.rglob("*") if r.is_file()}
    solo_claude = {Path(nombre) / r for r in archivos_claude - archivos_agentes}

    assert solo_claude <= _SOLO_EN_CLAUDE
    assert archivos_agentes <= archivos_claude
    distintos = [
        str(r) for r in archivos_agentes if (claude / r).read_bytes() != (agentes / r).read_bytes()
    ]
    assert distintos == []


def test_cada_skill_de_frontend_dice_cuando_usarla() -> None:
    sin_descripcion = [
        nombre
        for nombre in _skills_documentadas()
        if nombre.startswith("frontend-")
        and len(_frontmatter(_CARPETAS[0] / nombre / "SKILL.md").get("description", "")) < 30
    ]

    assert sin_descripcion == []


def test_los_enlaces_y_rutas_del_flujo_existen() -> None:
    rotos = []
    for documento in _documentos():
        texto = documento.read_text(encoding="utf-8")
        nombre = documento.relative_to(_RAIZ)
        for destino in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", texto):
            if not destino.startswith(("http://", "https://", "mailto:")):
                if not (documento.parent / destino).exists():
                    rotos.append(f"{nombre}: enlace {destino}")
        for ruta in re.findall(
            r"`((?:web|docs|backend|specs|\.claude|\.agents|\.specify|\.github)/[^`\s]*)`", texto
        ):
            if ruta in _CREADOS_POR_CADA_QUIEN or re.search(r"[<>*{}]", ruta):
                continue
            if not (_RAIZ / ruta.rstrip("/")).exists():
                rotos.append(f"{nombre}: ruta {ruta}")

    assert rotos == []


def _comandos(texto: str) -> list[str]:
    return re.findall(r"`((?:python3|uv) [^`]+)`", texto)


def test_la_skill_de_verificar_corre_las_mismas_puertas_que_el_flujo() -> None:
    flujo = _FLUJO.read_text(encoding="utf-8")
    puertas = flujo[flujo.index("## 4. Puertas") :]
    puertas = puertas[: puertas.index("\n## ", 1)]
    skill = (_CARPETAS[0] / "frontend-verificar" / "SKILL.md").read_text(encoding="utf-8")
    skill = skill[skill.index("\nCorre las puertas") :]

    assert _comandos(puertas)
    assert _comandos(skill) == _comandos(puertas)


def _ancla(titulo: str) -> str:
    """El ancla que GitHub y Obsidian dan a un encabezado."""
    return re.sub(r"[^\w\- ]", "", titulo.strip().lower()).replace(" ", "-")


def test_los_enlaces_a_secciones_llegan_a_un_encabezado() -> None:
    rotos = []
    for documento in [*_documentos(), _RAIZ / "README.md"]:
        texto = documento.read_text(encoding="utf-8")
        for destino, ancla in re.findall(r"\]\(([^)#\s]*\.md)#([^)]+)\)", texto):
            objetivo = documento.parent / destino
            if objetivo.exists():
                titulos = re.findall(r"^#{1,6} (.+)$", objetivo.read_text(encoding="utf-8"), re.M)
                if ancla not in {_ancla(titulo) for titulo in titulos}:
                    rotos.append(f"{documento.relative_to(_RAIZ)}: {destino}#{ancla}")

    assert rotos == []


def test_el_readme_lleva_al_flujo_de_pantallas() -> None:
    readme = (_RAIZ / "README.md").read_text(encoding="utf-8")

    assert "docs/frontend/FLUJO_DE_TRABAJO.md#3-pantalla-nueva-paso-a-paso" in readme


def test_el_flujo_dice_que_skill_va_en_cada_paso() -> None:
    flujo = _FLUJO.read_text(encoding="utf-8")
    pasos = flujo[flujo.index("## 3. Pantalla nueva") : flujo.index("## 4. Puertas")]
    arranque = flujo[flujo.index("**Mensaje para arrancar") : flujo.index("## 3. Pantalla nueva")]

    for skill in ["frontend-construir", "antislop", "frontend-antislop", "frontend-verificar"]:
        assert f"`{skill}`" in pasos, skill
    assert "antislop en modo during" in arranque
    assert "frontend-construir" in arranque and "frontend-verificar" in arranque


def test_ningun_documento_sirve_la_web_en_otro_puerto() -> None:
    politica = (_RAIZ / "web" / "index.html").read_text(encoding="utf-8")
    assert "connect-src 'self'" in politica
    documentos = [*_documentos(), _RAIZ / "README.md", _RAIZ / "web" / "README.md"]

    # Con connect-src 'self', una web servida en otro puerto no llega al backend.
    assert [d.name for d in documentos if "http.server" in d.read_text(encoding="utf-8")] == []


def _capturar():
    import importlib.util

    ruta = _RAIZ / ".claude" / "skills" / "frontend-verificar" / "capturar.py"
    especificacion = importlib.util.spec_from_file_location("capturar", ruta)
    assert especificacion and especificacion.loader
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def test_cada_destino_de_la_navegacion_tiene_su_captura() -> None:
    html = (_RAIZ / "web" / "index.html").read_text(encoding="utf-8")
    navegacion = html[html.index('id="navegacion-panel"') : html.index("</nav>")]
    destinos = set(re.findall(r'data-prueba="([a-z-]+)"', navegacion))
    propios = {"panel-mas": None, "cerrar-sesion": None, "demo-ir-cobro": "cobrar"}
    esperadas = {propios.get(d, "demo-inicio" if d == "panel-inicio" else d) for d in destinos} - {
        None
    }

    # Una vista nueva en la navegación también se agrega a _VISTAS de capturar.py.
    assert esperadas - set(_capturar()._VISTAS) == set()


def test_las_capturas_no_se_guardan_en_el_repositorio(monkeypatch: pytest.MonkeyPatch) -> None:
    modulo = _capturar()
    monkeypatch.setattr("sys.argv", ["capturar.py", "--salida", str(_RAIZ / "capturas")])

    assert modulo.main() == 2
    assert not (_RAIZ / "capturas").exists()
