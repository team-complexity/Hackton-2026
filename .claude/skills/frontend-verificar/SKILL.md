---
name: frontend-verificar
description: Usar antes de cada commit que toque web/ o el diseño de PAGO FÁCIL.
---

# Verificar

**NO NEGOCIABLE (NN-01):** ningún QR que no sea de un cobro real, tampoco en capturas ni en datos simulados. El servidor simulado de las capturas entrega la composición de cobro como imagen, nunca un patrón de QR. El script detecta los casos obvios; las capturas se miran igual.

1. `python3 .claude/skills/frontend-verificar/revisar_diseno.py web` (contraste de tokens, colores fuera de `tokens.css`, recursos externos).
2. `uv run --directory backend pytest ../web`
3. `uv run --directory backend ruff check --config pyproject.toml ../web`
4. Capturas en 320, 390 y 1440 px. Revisa desplazamiento horizontal, textos cortados, consola sin errores y movimiento reducido.
5. Recorre el flujo con teclado.

Informa cada paso con su resultado. Un paso que no se pudo correr se declara como no corrido.
