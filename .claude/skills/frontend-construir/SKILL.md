---
name: frontend-construir
description: Usar al crear o cambiar cualquier pantalla, estilo, texto o icono de web/ en PAGO FÁCIL.
---

# Construir una pantalla

**NO NEGOCIABLE (NN-01):** solo se muestra un QR si es el de un cobro real. Nada de QR de ejemplo, de relleno o decorativo. Sin QR real no hay tarjeta del QR: la vista muestra el fondo de su estado y, si hace falta, un sello con un icono propio.

**NO NEGOCIABLE (NN-02):** ningún texto escrito a mano. Todo texto para la persona lleva `data-i18n` en HTML o pasa por `poner`, `atributo` o `t` en JavaScript, y tiene su inglés en `web/js/textos_en.js` en el mismo cambio (`docs/frontend/IDIOMAS.md`).

1. Lee `.specify/memory/constitution.md` y `docs/frontend/REGLAS.md`. De `docs/frontend/DESIGN.md`, `COMPONENTES.md` y `PANTALLAS.md`, lo que toque la tarea.
2. Escribe en tres líneas: quién usa la pantalla, su única acción principal y el dato más importante. Si es una pantalla nueva, llena `docs/frontend/plantillas/pantalla.md`.
3. Enumera sus estados (carga, vacío, error, sin conexión, sin sesión) con `web/ESTADOS.md`.
4. Diseña primero en 390 px y después en 1440 px. En escritorio la pantalla se recompone como dice `PANTALLAS.md`; no se estira la columna del celular.
5. Usa solo piezas de `COMPONENTES.md`, tokens de `web/tokens.css`, fondos con nombre de `DESIGN.md` e iconos de `web/js/iconos.js`. Si falta algo, propónlo, regístralo en `docs/frontend/DECISIONES.md` y espera aprobación antes de crearlo (FE-28).
6. La tarjeta destacada (`.destacada`) solo marca el dato clave y nunca va en campos ni en el importe (FE-24). Los fondos son solo degradados con grano (FE-22).
7. Textos según `docs/frontend/BRANDING_MANUAL.md`: español de México, de tú, la misma acción con el mismo nombre en todo el flujo.
8. Conserva los `data-prueba` y la lógica de `web/js/`. Un rediseño no cambia el comportamiento.
9. Si cambia un comportamiento, escribe la prueba y hazla fallar antes.
10. Documenta en el mismo cambio todo token, pieza, icono, pantalla o regla nuevos.
11. Termina con `frontend-antislop` y `frontend-verificar`.
