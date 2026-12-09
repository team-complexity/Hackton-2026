---
name: frontend-antislop
description: Usar para revisar diseño y textos de PAGO FÁCIL antes de entregar, después de aplicar las skills antislop.
---

# Revisión propia de PAGO FÁCIL

Va en el paso 7 de `docs/frontend/FLUJO_DE_TRABAJO.md` §3, después de construir con `frontend-construir` y `antislop` en modo during (con `antislop-ui`, `antislop-human`, `antislop-layoutmobile` y `antislop-copywriting`). En lo que choquen, manda `docs/frontend/` (ver `docs/frontend/SKILLS.md`).

Saca las capturas con `uv run --directory backend python ../.claude/skills/frontend-verificar/capturar.py` (fuera del repositorio).

Después mira las capturas y corrige cada «sí»:

- **¿Se ve un QR que no es de un cobro real?** Es NO NEGOCIABLE (NN-01): no se entrega así.
- **¿Con la web en inglés queda algún texto en español?** Es NO NEGOCIABLE (NN-02): se traduce antes de entregar.
- ¿Hay franjas, retículas, cuadrículas o figuras de fondo? Los fondos son solo degradados con grano (FE-22).
- ¿Aparece un degradado, color o sombra que no está en `docs/frontend/DESIGN.md`?
- ¿Algún control tiene otra forma: borde, contorno, otro radio u otra altura (FE-23)?
- ¿Hay una tarjeta destacada en un campo, en el importe o más de dos en la vista (FE-24)?
- ¿Algún icono no es del catálogo propio o le falta `aria-hidden` (FE-25)?
- ¿Una sección usa un acento que no es el suyo, o un acento en texto o botones (FE-26)?
- ¿Hay brillos neón, bordes luminosos o vidrio esmerilado?
- ¿Hay dos botones principales, cajas dentro de cajas o encabezados repetidos?
- ¿El monto compite con otro texto?
- ¿Falta el aviso de pagar en la app del banco, opción CoDi?
- ¿Hay mayúsculas fuera de sus tres usos (FE-27)?
- ¿Hay números de issue, «demo (#118)» o palabras de programador?
- ¿Algún control no hace nada o algún dato de ejemplo no está marcado?

Termina con `docs/frontend/LISTA_DE_REVISION.md`. Lo que no aplica a la pantalla se marca «no aplica» con su motivo.
