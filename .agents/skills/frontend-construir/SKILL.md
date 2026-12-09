---
name: frontend-construir
description: Usar al crear o cambiar cualquier pantalla, estilo, texto o icono de web/ en PAGO FÁCIL. Guía los pasos 3 a 6 de docs/frontend/FLUJO_DE_TRABAJO.md §3.
---

# Construir una pantalla

**NO NEGOCIABLE (NN-01):** solo se muestra un QR si es el de un cobro real. Nada de QR de ejemplo, de relleno o decorativo. Sin QR real no hay tarjeta del QR: la vista muestra el fondo de su estado y, si hace falta, un sello con un icono propio.

**NO NEGOCIABLE (NN-02):** ningún texto escrito a mano. Todo texto para la persona lleva `data-i18n` en HTML o pasa por `poner`, `atributo` o `t` en JavaScript, y tiene su inglés en `web/js/textos_en.js` en el mismo cambio (`docs/frontend/IDIOMAS.md`).

Úsala junto con `antislop` en modo **during** (con `antislop-ui`, `antislop-human`, `antislop-layoutmobile` y `antislop-copywriting`). Si `antislop` pregunta el modo, es during; si ofrece escribirse en `AGENTS.md` o `CLAUDE.md`, la respuesta es no. El flujo completo, con el paso en que va cada skill, está en `docs/frontend/FLUJO_DE_TRABAJO.md` §3.

## Antes de diseñar

1. Lee `.specify/memory/constitution.md` y `docs/frontend/REGLAS.md`. De `docs/frontend/DESIGN.md`, `COMPONENTES.md` y `PANTALLAS.md`, lo que toque la tarea.
2. Escribe el encargo de `FLUJO_DE_TRABAJO.md` §3 (tarea, criterios, fuera de alcance, supuestos, preguntas).
3. Si es una pantalla nueva, o cambia la acción principal, el dato clave o los estados de una que existe, llena `docs/frontend/plantillas/pantalla.md`: quién la usa, su única acción principal, el dato más importante, sus estados (carga, vacío, error, sin conexión, sin sesión, con `web/ESTADOS.md`) y su composición en 390 y 1440 px.
4. **Detente.** Muestra la ficha y toda pieza, token, icono o regla nueva que haga falta (registrada en `docs/frontend/DECISIONES.md`), y espera la aprobación del dueño de la web de cobro: Hugo, o Leonel si Hugo no está (`FLUJO_DE_TRABAJO.md` §3, paso 4; FE-28). Sin aprobación no se diseña ni se construye. En cuanto se apruebe, pide a Miguel la guía QA en el issue (paso 10).

## Construir

5. Si cambia un comportamiento, escribe la prueba en `web/tests/` y hazla fallar antes de implementarlo.
6. Diseña primero en 390 px y después en 1440 px. En escritorio la pantalla se recompone como dice `PANTALLAS.md`; no se estira la columna del celular.
7. Usa solo piezas de `COMPONENTES.md`, tokens de `web/tokens.css`, fondos con nombre de `DESIGN.md` e iconos de `web/js/iconos.js`. La tarjeta destacada (`.destacada`) solo marca el dato clave y nunca va en campos ni en el importe (FE-24). Los fondos son solo degradados con grano (FE-22).
8. Conecta la vista nueva como dice `docs/frontend/PANTALLAS.md` §5: navegación, `app.js`, `vistas.js`, acento, textos, pruebas y la lista de `capturar.py`.
9. Textos según `docs/frontend/BRANDING_MANUAL.md`: español de México, de tú, la misma acción con el mismo nombre en todo el flujo. Cada uno con su inglés (NN-02).
10. Conserva los `data-prueba` y la lógica de `web/js/`. Un rediseño no cambia el comportamiento.
11. Documenta en el mismo cambio la ficha resumida en `PANTALLAS.md`, sus estados en `web/ESTADOS.md`, su nombre en el código en `docs/frontend/GLOSARIO.md` y todo token, pieza, icono o regla nuevos.
12. Termina con `frontend-antislop` y después `frontend-verificar`.
