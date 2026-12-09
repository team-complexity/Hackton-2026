---
name: frontend-verificar
description: Usar antes de cada commit que toque web/ o el diseño de PAGO FÁCIL. Corre las puertas de docs/frontend/FLUJO_DE_TRABAJO.md §4.
---

# Verificar

**NO NEGOCIABLE (NN-01):** ningún QR que no sea de un cobro real, tampoco en capturas ni en datos simulados. El servidor simulado de las pruebas entrega como QR una imagen de 1 × 1 que no es un QR. El script detecta los casos obvios; las capturas se miran igual.

**NO NEGOCIABLE (NN-02):** ningún texto sin traducción. `web/tests/test_textos_traducidos.py` lo revisa en el paso 2; si falla, se traduce el texto, no se agrega una excepción sin decisión registrada.

La primera vez en una computadora: `uv sync --directory backend` y `uv run --directory backend playwright install chromium webkit` (`FLUJO_DE_TRABAJO.md` §1).

Corre las puertas de `docs/frontend/FLUJO_DE_TRABAJO.md` §4, desde la raíz del repositorio:

1. `python3 .claude/skills/frontend-verificar/revisar_diseno.py web` (contraste de tokens, colores fuera de `tokens.css`, recursos externos, indicios de QR falsos).
2. `uv run --directory backend pytest ../web -q` (unos 6 minutos; incluye textos traducidos y este flujo). Mientras trabajas, corre solo tu archivo: `uv run --directory backend pytest ../web/tests/<archivo>.py`.
3. `uv run --directory backend pytest -q` (pruebas del backend, unos 20 segundos; algunas leen `web/`, como la que exige que las páginas de regreso de pey no tengan scripts).
4. `uv run --directory backend ruff check --config pyproject.toml ../web`
5. `uv run --directory backend ruff format --check --config pyproject.toml ../web`
6. `uv run --directory backend python ../.claude/skills/frontend-verificar/capturar.py` (cada vista en 320, 390 y 1440 px, en español y en inglés; falla si la consola tiene errores). Mira las capturas que tocan tu cambio: desplazamiento horizontal, textos cortados, composición de escritorio y NN-01. Con `--movimiento-reducido` revisa sin animaciones. Las capturas quedan fuera del repositorio y no se suben.
7. Recorre el flujo con teclado: foco visible y orden lógico.

Informa cada paso con su resultado. Un paso que no se pudo correr se declara como no corrido y se anota en «Qué quedó pendiente» del pull request.
