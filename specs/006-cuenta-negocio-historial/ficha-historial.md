---
tipo: ficha-pantalla
estado: aprobada
actualizado: 2026-12-09
etiquetas: [spec-006, historial, frontend]
---

# Ficha de pantalla: Historial y corte del día

Ficha de #39 aprobada por Hugo o Leonel (confirmado por el solicitante el 2026-12-09).

## Propósito

| | |
|---|---|
| Quién la usa | Dueño del negocio con sesión iniciada |
| Acción principal | Consultar los cobros y filtrar por fecha o estado |
| Dato clave | Corte del día: total cobrado real, número de pagos, conteos por estado y ahorro estimado |
| Issue o spec | #39, Spec 006 |
| `data-prueba` de la vista | `vista-historial` |

## Contenido en orden

1. Cabecera de sección Historial.
2. Corte de la fecha elegida, con el total cobrado como dato destacado y el ahorro estimado del 3.5 %.
3. Conteos de pagos recibidos, pendientes, vencidos y cancelados.
4. Selector de fecha y filtro por estado.
5. Cobros ordenados del más reciente al más antiguo, con fecha, monto, concepto, estado, canal y uso de cupón.
6. Descarga CSV solo si el endpoint opcional está disponible.

## Composición

| Tamaño | Fondo | Cómo se acomoda |
|---|---|---|
| 390 px | Fondo de sección ya definido para Historial | Cabecera y una hoja blanca en una columna. El corte aparece antes de filtros y movimientos. |
| 1440 px | `--aurora` | Hoja centrada con el ancho máximo ya establecido para secciones; el corte conserva prioridad y los movimientos usan la composición de escritorio existente. |

## Lectura visual

Vista operativa para un negocio que necesita revisar cobros rápidamente. Diales propuestos: ENERGY 1, RHYTHM 2, MOTION 1. El contraste entre la cabecera de sección y la hoja separa contexto y datos; el movimiento se reserva para estados de carga y cambios reales.

## Estados

| Estado | Qué se ve | Cómo se sale |
|---|---|---|
| Carga | Mensaje de carga accesible para el corte y los movimientos | Esperar respuesta |
| Vacío | Indicación de que no hay cobros para la fecha o filtros elegidos | Cambiar fecha o estado |
| Error | Qué consulta falló y una acción para reintentar | Reintentar la consulta |
| Sin conexión | Banner global; conservar la última respuesta en solo lectura y avisar que puede estar desactualizada | Recuperar conexión y reintentar |
| Sin sesión | Usar el flujo de sesión existente y volver al acceso | Iniciar sesión |

## Piezas, tokens o iconos nuevos

Ninguno propuesto. Reutilizar piezas, tokens, fondos e iconos aprobados.

## Textos

Los textos nuevos se presentan para aprobación antes de implementarlos. Cada texto visible y cada nombre accesible tendrá su traducción en `web/js/textos_en.js` en el mismo cambio, conforme a NN-02.

## Comprobación prevista

- Pruebas Playwright desde 320 px: corte, filtros, orden, actualización al recibir un pago, estados de carga, error y vacío, según T007.
- Revisar sesión, conexión, traducciones, teclado y composición en 390 y 1440 px.
- La prueba con tres cobros reales de $0.01 requiere autorización de Hugo, según `quickstart.md`.

## Aprobación

- [X] Aprobada por Hugo o Leonel, dueños de la web de cobro (confirmado por el solicitante el 2026-12-09).
- [X] Definida la política para mostrar datos ya cargados cuando se pierde la conexión: conservar la última respuesta en solo lectura y avisar que puede estar desactualizada.