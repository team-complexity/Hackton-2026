# Auditoría accesibilidad web (#42)

Alcance: revisión rápida de `web/` (HTML/CSS/JS) sin backend nuevo. No sustituye auditoría formal WCAG completa con usuarios/lectores de pantalla reales.

## Hallazgos atendidos

| Área | Hallazgo | Cambio | Estado |
|---|---|---|---|
| Foco teclado | El indicador debía verificarse en el teclado real | Outline de 3 px en `:focus-visible` y en la región enfocada; prueba Chromium | Corregido automáticamente |
| Regiones y títulos | Las pantallas de cobro no tenían nombre ni título navegable | Regiones con encabezado `h2` accesible y foco al cambiar de estado | Corregido automáticamente |
| Mensajes dinámicos | Carga, reconexión y pagos no siempre se anunciaban | `status` para carga/reconexión/pago y anuncio del monto recibido | Corregido automáticamente |
| Sin conexión | Solo se avisaba en el teclado | Banner global `status`, se mantiene la vista y se oculta al volver `online` | Corregido automáticamente |
| Input concepto | Sin nombre accesible visible | `aria-label="Concepto"` y `placeholder="Concepto (opcional)"` | Corregido |
| QR | Alt genérico | Alt cambiado a “Código QR para cobrar” | Corregido |
| Doble toque iOS | Zoom por doble toque en botones | `touch-action: manipulation` en `button` | Corregido (#161) |
| Teclado físico | Cobro dependía de puntero | Soporte keydown en vista teclado | Corregido (#162) |
| Error/reintento | El botón recargaba sin volver a consultar el cobro | Alerta anunciada y reintento del mismo ID mediante recuperación | Corregido (#41) |
| Cancelar/error | Error de una acción podía pasar inadvertido | `role="alert"` en error de cancelar y de recuperación | Corregido automáticamente |
| Contraste | Contraste no comprobado en las combinaciones principales | Prueba automatizada de texto base, secundario y banner offline | Verificado en combinaciones probadas; falta auditoría completa |

## Fortalezas actuales

- Botones con `min-height: 44px`.
- `viewport` permite zoom del usuario (no se usa `user-scalable=no`).
- `prefers-reduced-motion` desactiva animación de pago recibido (prueba automatizada).
- Texto con `overflow-wrap: anywhere` en varias áreas.
- Controles de duración usan `radiogroup`/`radio` + `aria-checked`.

## Pendientes recomendados

| Prioridad | Hallazgo | Recomendación |
|---|---|---|
| Alta | Contraste/color no auditado formalmente en todas las superficies | Verificar WCAG AA en estados normal, hover, focus, pago recibido (sobre degradado) y avisos. |
| Alta | Lectores de pantalla en flujo real | Probar con VoiceOver iOS, TalkBack Android y NVDA/Chrome. |
| Media | Monto grande (`aria-live`) | Evaluar anuncio no intrusivo del monto; evitar spam por tecla. |
| Media | Validación con tecnologías de asistencia | Probar nombres de región, encabezados, anuncios y foco con lector de pantalla real. |
| Baja | Texto/iconos | Revisar que estados no dependan solo de color (la palomita ya tiene texto “Pago recibido”). |

## Criterio sugerido para cierre

- WCAG 2.2 AA para flujos de cobro, QR, pago recibido, vencido, error y sin conexión.
- Pruebas en iPhone Safari, Android Chrome, desktop Chrome/Edge con teclado.
- Sin bloqueos de zoom; foco visible y estados anunciados en pruebas automatizadas y lectores de pantalla reales.