---
name: frontend-verificar
description: Usar antes de cada commit que toque web/ o el diseño de PAGO FÁCIL.
---

# Verificar

**NO NEGOCIABLE (NN-01):** ningún QR que no sea de un cobro real, tampoco en capturas ni en datos simulados. El servidor simulado de las pruebas entrega como QR una imagen de 1 × 1 que no es un QR. El script detecta los casos obvios; las capturas se miran igual.

**NO NEGOCIABLE (NN-02):** ningún texto sin traducción. `web/tests/test_textos_traducidos.py` lo revisa en el paso 2; si falla, se traduce el texto, no se agrega una excepción sin decisión registrada.

Corre las puertas de `docs/frontend/FLUJO_DE_TRABAJO.md` §4:

1. `python3 .claude/skills/frontend-verificar/revisar_diseno.py web` (contraste de tokens, colores fuera de `tokens.css`, recursos externos, indicios de QR falsos).
2. `uv run --directory backend pytest ../web -q`
3. `uv run --directory backend ruff check --config pyproject.toml ../web`
4. `uv run --directory backend ruff format --check --config pyproject.toml ../web`
5. Capturas en 320, 390 y 1440 px de cada vista tocada. Revisa desplazamiento horizontal, textos cortados, composición de escritorio, consola sin errores y movimiento reducido. Las capturas no se suben al repositorio.
6. Recorre el flujo con teclado.

Informa cada paso con su resultado. Un paso que no se pudo correr se declara como no corrido.
