---
tipo: ficha
estado: aprobada por Hugo el 2026-12-09, con el inglés del recibo ajustado en la revisión de Claude
actualizado: 2026-12-09
etiquetas: [frontend, spec-007, whatsapp]
---

# Ficha F6. WhatsApp en la web

## Encargo

```text
Tarea: Mostrar el aviso y la confirmación por WhatsApp en el cobro al celular (issue #48, spec 007, T053 a T055).
Criterios:
1. En «Enviar al celular», la casilla aparece marcada justo antes de «Enviar cobro». Marcada pide el aviso por WhatsApp junto con CoDi. Desmarcada solo pide CoDi.
2. En «Cobro en espera», el negocio ve si el aviso está pendiente, se envió o no llegó. Si el aviso falla, el cobro sigue vigente.
3. En «Pago recibido», el recibo muestra el estado de la confirmación por WhatsApp, incluso si el resultado llega después del pago. Si falla, dice «Pagado, sin confirmar al cliente».
4. El formulario presenta los dos mensajes del filtro de direcciones cuando corresponda y permite volver a intentar el envío.
Fuera de alcance: Cambios en el backend, pagos reales de F7, asistente de WhatsApp y vistas ajenas al cobro al celular.
Supuestos: El contrato de F5 da el estado de WhatsApp. El enlace de respaldo usa la misma elección de aviso. Los textos del filtro ya tienen traducción.
Preguntas: ¿Apruebas las tres fichas y los textos propuestos?
```

La web de cobro usa hojas blancas y texto en Host Grotesk para el negocio. El monto domina al esperar o recibir un pago. Energía 1, ritmo 2 y movimiento 2. El formulario y la espera comparten panel. El recibo se separa de la celebración en escritorio. La celebración señala el momento en que llega el dinero y el estado de WhatsApp se actualiza sin animación. [DESIGN](../../docs/frontend/DESIGN.md)

## Enviar al celular

### Propósito

| Campo | Detalle |
|---|---|
| Quién la usa | La persona que atiende el negocio. |
| Acción principal | Enviar cobro. |
| Dato clave | El celular al que se manda el cobro. |
| Issue o spec | #48, spec 007, E-3 y RF-019, RF-065 y RF-066. |
| `data-prueba` de la vista | `vista-celular` |

### Contenido en orden

1. Hoja con el título «Enviar al celular», el campo «Celular» y el espacio de aviso del formulario.
2. Casilla «Avisar también por WhatsApp», justo encima de «Enviar cobro». Se abre marcada en cada cobro nuevo. La etiqueta queda a la izquierda y la casilla nativa de 22 px a la derecha, con `accent-color: var(--tinta)`. Toda la fila de al menos 44 px responde al toque. Al abrir el formulario, el foco va a «Celular». Luego Tab lleva a la casilla, Espacio cambia su estado y el siguiente Tab lleva a «Enviar cobro».
3. Botón principal «Enviar cobro». Debajo, «Crear enlace de pago» cuando corresponda y «Volver al cobro».

### Composición

| Tamaño | Fondo | Cómo se acomoda |
|---|---|---|
| 390 px | Hoja `--hoja` bajo la barra `--negro` del flujo actual. | Una columna. La etiqueta puede ocupar dos renglones y la casilla queda visible a la derecha. |
| 1440 px | `--aurora` | Panel centrado de 480 px. La casilla ocupa el ancho del formulario y queda junto al botón que envía. |

### Estados

| Estado | Qué se ve | Cómo se sale |
|---|---|---|
| Carga | «Enviando…» o «Creando enlace…». La casilla y los botones del formulario quedan desactivados mientras se procesa la solicitud. | Si se crea el cobro, abre «Cobro en espera». Si falla, se puede volver a editar y conserva la elección de la casilla. |
| Vacío | Campo de celular vacío y casilla marcada al empezar. | Escribir el celular. |
| Error | El texto del servidor aparece en el aviso del formulario. Los dos 422 del filtro usan sus traducciones existentes. | Si el filtro señala el concepto, volver a Cobrar y corregirlo. Si señala el nombre del negocio, desmarcar la casilla. Con cualquiera de los dos mensajes, desmarcar permite volver a enviar el cobro solo por CoDi. |
| Sin conexión | Aviso global. Al intentar el envío aparece «Sin conexión. Revisa tu internet.» | Al volver la red, el negocio puede reintentar con la misma elección. |
| Sin sesión | Acceso de PAGO FÁCIL. | Iniciar sesión y abrir el flujo de cobro. |

## Cobro en espera

### Propósito

| Campo | Detalle |
|---|---|
| Quién la usa | La persona que envió el cobro. |
| Acción principal | Esperar el pago. |
| Dato clave | El monto y los últimos cuatro dígitos del celular. |
| Issue o spec | #48, spec 007, RF-019 y RF-023. |
| `data-prueba` de la vista | `vista-espera-celular` |

### Contenido en orden

1. Hoja con «Cobro en espera», monto, concepto, últimos cuatro dígitos y cuenta regresiva.
2. Estado del aviso por WhatsApp justo debajo de la cuenta y antes de las acciones. Pendiente y enviado van como texto secundario; «no llegó» usa el aviso amarillo del catálogo. Se anuncia al cambiar, sin mover el foco.
3. Acciones existentes. «Crear enlace de pago» cuando esté disponible, «Copiar enlace» y «Compartir enlace» una vez creado, «Cancelar cobro» y «Nuevo cobro» según el estado del cobro. Si se pidió el aviso, el estado refleja también el envío por WhatsApp del enlace de respaldo.

### Composición

| Tamaño | Fondo | Cómo se acomoda |
|---|---|---|
| 390 px | Hoja `--hoja` bajo la barra `--negro` del flujo actual. | El monto domina la columna. La línea de WhatsApp puede ocupar varios renglones dentro de la hoja. |
| 1440 px | `--aurora` | Panel centrado de 480 px. El estado se lee con los datos del cobro antes de las acciones del enlace. |

### Estados

| Estado | Qué se ve | Cómo se sale |
|---|---|---|
| Carga del aviso (`pendiente`) | «Aviso por WhatsApp pendiente». | El servidor actualiza el aviso. La espera del pago sigue. |
| Aviso enviado (`enviado`) | «Aviso enviado por WhatsApp». | Esperar el pago o usar las acciones del cobro. |
| Aviso fallido (`no_llego`) | «El aviso de WhatsApp no llegó. Avisa al cliente por otro medio.», en el aviso amarillo (`--aviso-fondo`). | El cobro sigue vigente. El negocio puede avisar por otro medio y usar el enlace de respaldo cuando corresponda. |
| Vacío (`whatsapp: null`) | La hoja muestra los datos del cobro al celular, sin línea de WhatsApp. | Esperar el pago o usar las acciones del cobro. |
| Error del cobro | La acción conserva su aviso existente. Si el cobro ya no está disponible, se muestra «Error de cobro». | Reintentar la acción, consultar el mismo cobro o iniciar otro, según el error. |
| Sin conexión | Aviso global y «Reconectando…» cuando se corta el canal. Se conserva el último estado del aviso recibido. | Al volver la conexión, la web recupera el estado del cobro. |
| Sin sesión | Acceso de PAGO FÁCIL. | Iniciar sesión. |

## Pago recibido de un cobro al celular

### Propósito

| Campo | Detalle |
|---|---|
| Quién la usa | La persona que cobró. |
| Acción principal | Nuevo cobro. |
| Dato clave | El monto recibido. |
| Issue o spec | #48, spec 007, RF-025. |
| `data-prueba` de la vista | `vista-pagado` |

### Contenido en orden

1. Sello de pago, título «Pago recibido» y monto recibido.
2. Recibo con concepto y detalles del cobro al celular. El estado de la confirmación por WhatsApp va debajo de esos detalles, antes de los demás datos del pago y de «Nuevo cobro».
3. Si la confirmación cambia con el recibo abierto, se actualiza y se anuncia solo esa línea. El monto sigue siendo lo más visible.

### Composición

| Tamaño | Fondo | Cómo se acomoda |
|---|---|---|
| 390 px | `--cielo` | Celebración arriba y recibo en hoja abajo. El texto de la confirmación se ajusta al ancho del recibo. |
| 1440 px | `--cielo` | Celebración a la izquierda y recibo de 440 px a la derecha, con las luces `--cian` del recibo actual. |

### Estados

| Estado | Qué se ve | Cómo se sale |
|---|---|---|
| Carga de la confirmación (`confirmacion: null` con objeto `whatsapp`) | «Pago recibido», monto y «Confirmación por WhatsApp pendiente». | Esperar la actualización del servidor o hacer un nuevo cobro. |
| Confirmación enviada (`enviado`) | «Confirmación enviada por WhatsApp» en el recibo. | Nuevo cobro. |
| Error de confirmación (`no_llego`) | «Pagado, sin confirmar al cliente» en el aviso amarillo del recibo (`--aviso-fondo`), incluso si el aviso llega después del evento de pago. | El cobro sigue pagado y «Nuevo cobro» está disponible. |
| Vacío (`whatsapp: null`) | Recibo del cobro sin línea de WhatsApp. | Nuevo cobro. |
| Sin conexión | Aviso global y último estado de confirmación recibido. | Al reconectar, la web puede actualizar la confirmación del cobro. |
| Sin sesión | Acceso de PAGO FÁCIL. | Iniciar sesión. |

## Piezas, tokens, iconos y reglas nuevos

Ninguna pieza ni token nuevo. Se usa la [Casilla del catálogo](../../docs/frontend/COMPONENTES.md#casilla) porque el aviso es una opción del envío. El estado se integra como texto secundario en la hoja o el recibo. Cambio aprobado por Hugo el 2026-12-09, después de ver las capturas de T055: los dos «no llegó» usan el aviso de «Monto distinto al pedido» ([Avisos sobre la vista](../../docs/frontend/COMPONENTES.md#avisos-sobre-la-vista)), porque son el único estado que pide actuar y en gris se pasaba por alto. Así queda cerca del dato al que se refiere y se distingue por su texto. El anillo de foco del catálogo indica cuándo se puede cambiar la casilla con el teclado.

## Textos nuevos

| Lugar | Español | Inglés |
|---|---|---|
| Casilla (RF-065) | Avisar también por WhatsApp | Also notify via WhatsApp |
| Espera · pendiente | Aviso por WhatsApp pendiente | WhatsApp notice pending |
| Espera · enviado | Aviso enviado por WhatsApp | Notice sent via WhatsApp |
| Espera · no llegó | El aviso de WhatsApp no llegó. Avisa al cliente por otro medio. | The WhatsApp notice didn't arrive. Let your customer know another way. |
| Recibo · pendiente | Confirmación por WhatsApp pendiente | WhatsApp confirmation pending |
| Recibo · enviada | Confirmación enviada por WhatsApp | Confirmation sent via WhatsApp |
| Recibo · no llegó (RF-025) | Pagado, sin confirmar al cliente | Paid, not confirmed to the customer |

La etiqueta visible de la casilla también es su nombre accesible. Los dos mensajes 422 del [contrato de creación](contracts/crear-cobro-celular.md#5-respuestas) reutilizan su inglés de F5 (TK-19).

## Comprobación

- [x] Aprobación de la ficha y sus textos por Hugo.
- [x] Pruebas de F6 escritas y vistas fallar antes de implementar. Incluir el orden pago → cambio de confirmación por WhatsApp y conservar el recorrido de T030.
- [ ] Cumple [REGLAS](../../docs/frontend/REGLAS.md), [IDIOMAS](../../docs/frontend/IDIOMAS.md) y la [lista de revisión](../../docs/frontend/LISTA_DE_REVISION.md). Revisar capturas en 320, 390 y 1440 px en ambos idiomas y recorrer la casilla y «Enviar cobro» con teclado.
