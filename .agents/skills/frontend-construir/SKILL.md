---
name: frontend-construir
description: Usar al crear o cambiar cualquier pantalla o estilo de web/ en PAGO FÁCIL.
---

# Construir una pantalla

**NO NEGOCIABLE (NN-01):** solo se muestra un QR si es el de un cobro real. Nada de QR de ejemplo, de relleno o decorativo; usa la composición de cobro o un icono.

1. Lee `.specify/memory/constitution.md`, `docs/frontend/sistema-visual.md` y `docs/frontend/reglas.md`.
2. Escribe en tres líneas: quién usa la pantalla, su única acción principal y el dato más importante.
3. Enumera sus estados (carga, vacío, error, sin conexión, sin sesión) con `web/ESTADOS.md`.
4. Diseña primero en 390 px y después en 1440 px. En escritorio se reorganiza; no se estira la columna del celular.
5. Usa las piezas del sistema visual. Si falta una, propónla y espera aprobación antes de crearla.
6. Conserva los `data-prueba` y la lógica de `web/js/`. Un rediseño no cambia el comportamiento.
7. Si cambia un comportamiento, escribe la prueba y hazla fallar antes.
8. Termina con `frontend-antislop` y `frontend-verificar`.

Si una referencia visual muestra algo que el producto no hace (varias monedas, tarjetas, contactos), toma su forma, no su función.
