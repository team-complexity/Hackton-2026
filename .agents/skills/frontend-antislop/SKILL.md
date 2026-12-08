---
name: frontend-antislop
description: Usar para revisar diseño y textos de PAGO FÁCIL antes de entregar, después de aplicar las skills antislop.
---

# Revisión propia de PAGO FÁCIL

Primero aplica `antislop` con `antislop-ui`, `antislop-human`, `antislop-layoutmobile` y `antislop-copywriting`. En lo que choquen, manda `docs/frontend/` (ver `docs/frontend/skills.md`).

Después mira las capturas y corrige cada «sí»:

- **¿Se ve un QR que no es de un cobro real?** Es NO NEGOCIABLE (NN-01): no se entrega así.
- ¿Hay brillos neón, bordes luminosos o vidrio esmerilado? Son del diseño anterior.
- ¿Aparece un degradado o textura que no está en el sistema visual?
- ¿Hay dos botones principales, cajas dentro de cajas o encabezados repetidos?
- ¿El monto compite con otro texto?
- ¿Falta el aviso de pagar en la app del banco, opción CoDi?
- ¿Hay números de issue, «demo (#118)» o palabras de programador?
- ¿Algún control no hace nada o algún dato de ejemplo no está marcado?

Termina con `docs/frontend/lista-de-revision.md`.
