# Matriz de estados web (#41)

Alcance: `web/` (PWA de cobro). Describe el manejo implementado; el copy de desconexión/reconexión y la política ante desconexiones prolongadas quedaron aprobados para esta implementación. La validación con personas/lectores de pantalla sigue pendiente.

## Flujo: Teclado / crear cobro

| Estado | Disparador | UI actual | Reintento / salida | Notas |
|---|---|---|---|---|
| Vacío | Inicio, Nuevo cobro, cancelar exitoso | Vista teclado, monto `$`, Cobrar/Monto libre según regla | Usuario teclea | `mostrar_teclado` |
| Ingreso válido | Dígitos/operadores | Monto/expresión actualizados | Cobrar | Teclado táctil y físico (#162) |
| Sin conexión (todas las vistas) | Evento `offline` | Banner global con `role=status` y anuncio cortés: “Sin conexión. La página intentará reconectarse cuando vuelva internet.” | Se oculta al volver `online`; la página conserva la vista actual | #41 implementado en web |
| Cargando / generando | Cobrar / Monto libre | Región `Generando QR` con mensaje `status` y foco | Espera respuesta; vuelve al teclado con mensaje si falla | `accion_en_curso="creando"` |
| Error crear cobro (timeout/red/502/503/422/429) | `crear_cobro` devuelve mensaje | Regresa a teclado, conserva expresión/concepto, muestra `mensaje` | Usuario corrige/reintenta Cobrar | Mensajes vienen del servidor o fallback |
| Offline antes de crear | Cobrar/Monto libre sin red | No cambia a generando; mantiene banner y muestra el error de la acción | Usuario reintenta al volver red | Guardia en `pedir_cobro` |

## Flujo: QR activo

| Estado | Disparador | UI actual | Reintento / salida | Notas |
|---|---|---|---|---|
| QR pendiente | Cobro creado/recuperado pendiente | Imagen QR, monto, concepto, indicación CoDi, cuenta/tiempo, Cancelar, Descargar | Espera pago; Cancelar; Nuevo cobro | `mostrar_qr` |
| Reconectando | SSE/canal pierde conexión | Aviso `Reconectando…` con `role=status`; el QR permanece visible | El navegador reintenta el canal SSE y se consulta periódicamente el mismo ID; al volver la red se recupera el estado sin crear otro cobro | `mostrar_reconectando`; política aprobada para desconexión prolongada |
| Sin conexión al cancelar | Cancelar sin red | Banner global y mensaje de acción en `mensaje-cancelar` con `role=alert` | Usuario reintenta | Guardia en `al_cancelar` |
| Cancelando | POST cancelar en curso | Botón `Cancelando…` | Respuesta éxito/error | evita doble envío |
| Cancelar error 404/409/red | Respuesta no exitosa | Mensaje de acción en `mensaje-cancelar` con `role=alert` | Usuario reintenta | `cancelar_cobro` |
| Vencido con espera | `expira_en` alcanzado sin pagos | Región `QR vencido`, monto/concepto y espera anunciada como `status` | Puede llegar pago tardío; Nuevo cobro | `mostrar_vencido(..., true)` |
| Vencido sin espera | Fin de ventana/condición aplicable | Oculta espera | Nuevo cobro | `ocultar_espera` |
| Fin escucha QR sin vencimiento | 24h de avisos vivos | QR sigue visible, aviso fin de escucha, sin Cancelar pendiente | Nuevo cobro / descarga | #41/#33 relacionados |

## Flujo: Pago recibido

| Estado | Disparador | UI actual | Reintento / salida | Notas |
|---|---|---|---|---|
| Pago recibido | Evento pago | Región `Pago recibido`, foco y anuncio vivo del monto | Nuevo cobro; Mostrar QR otra vez si vigente | animación + sonido/vibración; respeta movimiento reducido |
| Pago distinto al pedido | `monto_distinto` | Mensaje “Pediste…, recibiste…” | Igual | |
| Pagos acumulados | `numero >= 2` | “Pago n” y total recibido | Igual | |
| Mostrar QR otra vez | Usuario toca botón y QR vigente | Vuelve a vista QR | Espera más pagos | `puede_reabrir_qr` |

## Flujo: Recuperación / errores globales

| Estado | Disparador | UI actual | Reintento / salida | Notas |
|---|---|---|---|---|
| Recuperando | Apertura con cobro guardado | Vista vacía + Reconectando | Consulta cobro | `mostrar_recuperando` |
| Error del cobro en pantalla | Canal informa que ya no existe | Región `Error de cobro`, alerta y foco | `Reintentar` consulta el mismo ID; `Nuevo cobro` vuelve al teclado | #41; no crea un cobro nuevo |
| Sin conexión navegación | Service worker fallback navegación | `sin_conexion.html` | Enlace `Reintentar` | offline shell |

## Acuerdos aprobados para el cierre de #41

- Copy de conexión: “Sin conexión. La página intentará reconectarse cuando vuelva internet.” y “Reconectando…”.
- Ante desconexión prolongada, conservar el QR/cobro actual, reintentar conexión y consulta automática del mismo ID, y no crear un cobro nuevo automáticamente.

## Huecos / siguientes AC

- Estados de carga/skeleton para futuras pantallas (historial, cuentas, cupones, premium, chatbot).
- Criterio visual QA para desktop/mobile en cada estado (mockups/AC).