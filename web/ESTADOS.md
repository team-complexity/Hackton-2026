---
actualizado: 2026-12-09
---

# Matriz de estados web (#41)

Alcance: `web/` (PWA de cobro). Describe el manejo implementado; la aprobación final del copy y la validación con personas/lectores de pantalla siguen pendientes.

## Flujo: Teclado / crear cobro

| Estado | Disparador | UI actual | Reintento / salida | Notas |
|---|---|---|---|---|
| Vacío | Inicio, Nuevo cobro, cancelar exitoso | Vista teclado, monto `$`, Cobrar/Monto libre según regla | Usuario teclea | `mostrar_teclado` |
| Ingreso válido | Dígitos/operadores | Monto/expresión actualizados | Cobrar | Teclado táctil y físico (#162) |
| Sin conexión (todas las vistas) | Evento `offline` | Banner global con `role=status` y anuncio cortés | Se oculta al volver `online`; la página conserva la vista actual | #41 implementado en web |
| Cargando / generando | Cobrar / Monto libre | Región `Generando QR` con mensaje `status` y foco | Espera respuesta; vuelve al teclado con mensaje si falla | `accion_en_curso="creando"` |
| Error crear cobro (timeout/red/502/503/422/429) | `crear_cobro` devuelve mensaje | Regresa a teclado, conserva expresión/concepto, muestra `mensaje` | Usuario corrige/reintenta Cobrar | Mensajes vienen del servidor o fallback |
| Offline antes de crear | Cobrar/Monto libre sin red | No cambia a generando; mantiene banner y muestra el error de la acción | Usuario reintenta al volver red | Guardia en `pedir_cobro` |

## Flujo: QR activo

| Estado | Disparador | UI actual | Reintento / salida | Notas |
|---|---|---|---|---|
| QR pendiente | Cobro creado/recuperado pendiente | Imagen QR, monto, concepto, indicación CoDi, cuenta/tiempo, Cancelar, Descargar | Espera pago; Cancelar; Nuevo cobro | `mostrar_qr` |
| Reconectando | SSE/canal pierde conexión | Aviso `Reconectando…` con `role=status` | Reconexión automática por escucha | `mostrar_reconectando` |
| Sin conexión al cancelar | Cancelar sin red | Banner global y mensaje de acción en `mensaje-cancelar` con `role=alert` | Usuario reintenta | Guardia en `al_cancelar` |
| Cancelando | POST cancelar en curso | Botón `Cancelando…` | Respuesta éxito/error | evita doble envío |
| Cancelar error 404/409/red | Respuesta no exitosa | Mensaje de acción en `mensaje-cancelar` con `role=alert` | Usuario reintenta | `cancelar_cobro` |
| Vencido con espera | `expira_en` alcanzado sin pagos | Región `QR vencido`, monto/concepto y espera anunciada como `status` | Puede llegar pago tardío; Nuevo cobro | `mostrar_vencido(..., true)` |
| Vencido sin espera | Fin de ventana/condición aplicable | Oculta espera | Nuevo cobro | `ocultar_espera` |
| Fin escucha QR sin vencimiento | 24h de avisos vivos | QR sigue visible, aviso fin de escucha, sin Cancelar pendiente | Nuevo cobro / descarga | #41/#33 relacionados |

## Flujo de cobro al celular

| Estado | Disparador | Qué se ve | Cómo se sale |
|---|---|---|---|
| Formulario vacío | Abrir «Enviar al celular» | Campo vacío con foco y casilla de WhatsApp marcada | Escribir el celular y elegir si avisar por WhatsApp |
| Envío en curso | Pulsar «Enviar cobro» o «Crear enlace de pago» en el formulario | «Enviando…» o «Creando enlace…». Casilla y botones desactivados | Esperar la respuesta |
| Error del filtro de direcciones | El concepto o nombre del negocio parece una dirección y se pidió WhatsApp | Mensaje 422 traducido. El formulario conserva la elección de la casilla. | Corregir el concepto en Cobrar o desmarcar y volver a enviar solo por CoDi |
| Cobro en espera | El servidor acepta el cobro | Monto, últimos cuatro dígitos y cuenta regresiva. Si se pidió WhatsApp, la línea dice si el aviso está pendiente, se envió o no llegó. | Esperar el pago o usar las acciones del cobro. Si el aviso falla, el cobro sigue vigente. |
| Sin conexión | Se pierde la red | Aviso global. La espera conserva el último estado del aviso. | La escucha recupera el estado al reconectar. Si falló una solicitud, se puede reintentar. |
| Sin sesión | La sesión no es válida | Acceso de PAGO FÁCIL | Iniciar sesión |

## Flujo: Pago recibido

| Estado | Disparador | UI actual | Reintento / salida | Notas |
|---|---|---|---|---|
| Pago recibido | Evento pago | Región `Pago recibido`, foco y anuncio vivo del monto | Nuevo cobro; Mostrar QR otra vez si vigente | animación + sonido/vibración; respeta movimiento reducido |
| Confirmación por WhatsApp | Cobro al celular pagado con aviso solicitado | El recibo muestra la confirmación pendiente, enviada o «Pagado, sin confirmar al cliente». | Nuevo cobro | El evento `whatsapp` actualiza la línea del recibo y conserva el foco. |
| Confirmación sin conexión | Se pierde la red con el recibo abierto | Aviso global y último estado de confirmación conocido | Esperar la reconexión o hacer un nuevo cobro | La confirmación se actualiza cuando la web vuelve a recibir el estado. |
| Pago distinto al pedido | `monto_distinto` | Mensaje “Pediste…, recibiste…” | Igual | |
| Pagos acumulados | `numero >= 2` | “Pago n” y total recibido | Igual | |
| Mostrar QR otra vez | Usuario toca botón y QR vigente | Vuelve a vista QR | Espera más pagos | `puede_reabrir_qr` |

## Flujo: Recuperación / errores globales

| Estado | Disparador | UI actual | Reintento / salida | Notas |
|---|---|---|---|---|
| Recuperando | Apertura con cobro guardado | Vista vacía + Reconectando | Consulta cobro | `mostrar_recuperando` |
| Error del cobro en pantalla | Canal informa que ya no existe | Región `Error de cobro`, alerta y foco | `Reintentar` consulta el mismo ID; `Nuevo cobro` vuelve al teclado | #41; no crea un cobro nuevo |
| Sin conexión navegación | Service worker fallback navegación | `sin_conexion.html` | Enlace `Reintentar` | offline shell |

## Flujo: Historial y corte del día (spec 006, #39)

| Estado | Disparador | UI actual | Reintento / salida | Notas |
|---|---|---|---|---|
| Cargando | Abrir Historial o cambiar fecha/filtro | `Cargando tu historial…` con `role=status` | Espera respuesta | `historial.js` |
| Con datos | 200 en corte e historial | Corte destacado (total, pagos, conteos, ahorro), lista, Descargar CSV | Cambiar fecha o filtro; llega un pago y se vuelve a consultar | `historial-corte-total`, `historial-movimiento` |
| Vacío | Sin cobros en fecha/filtros | `No hay cobros en esta fecha con estos filtros.` con `role=status` | Cambiar fecha o filtro | |
| Error sin datos | 503/422/red en la primera carga | Mensaje de error `role=alert` y botón Reintentar | Reintentar la consulta | |
| Sin conexión con datos | Falla la actualización habiendo datos | Conserva la última respuesta y avisa que puede estar desactualizada | Reintentar al volver la red (banner global) | Ficha de #39 |
| Sin sesión | 401 en la consulta | Recarga a la pantalla de acceso | Iniciar sesión | Evento `sesion-vencida` |

## Huecos / siguientes AC

- Aprobación de copy final y diseño por producto; los mensajes actuales son consistentes pero no sustituyen esa aprobación.
- Política de reintento automático vs manual en QR activo tras reconexión fallida prolongada.
- Estados de carga/skeleton para futuras pantallas (cuentas, cupones, premium, chatbot).
- Criterio visual QA para desktop/mobile en cada estado (mockups/AC).
