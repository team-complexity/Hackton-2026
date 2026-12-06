# Contrato: enlace de pago de respaldo

## 1. Método, ruta y propósito

`POST /api/cobros/{id}/enlace`: el dueño pide el enlace de pago de pey de un cobro al celular que sigue en espera, para compartirlo por otro medio. El enlace es por el mismo monto, sin propina y de un solo pago. La página de pey no muestra concepto (C-19): el concepto se ve en la web y en el mensaje de WhatsApp.

## 2. Requisitos

RF-002, RF-059, RF-062, RF-063, RF-073, RF-077, RF-084.

## 3. Petición

Sin cuerpo. Sesión obligatoria y `Origin` permitido (H-9).

## 4. Comportamiento

1. El cobro debe ser de la cuenta (si no, 404, igual que hoy).
2. Debe tener `canal = "celular"` (si no, 409).
3. Si ya tiene enlace, se devuelve el mismo, sin llamar a pey (idempotente).
4. Debe estar **pendiente**: ni vencido, ni cancelado, ni pagado (si no, 409). RF-073.
5. Se llama a `POST /payment-link/create` con:
   - `amount`: el monto del cobro;
   - `hasTip: false` (RF-059);
   - `isMultiplePayments: false`;
   - `clientReferenceId`: el id del cobro;
   - `metadata: {"cobro_id": …, "concepto": …}` (pey no tiene campo de concepto, C-19);
   - `successUrl`: `<primer origen de WEB_ORIGIN>/pago-listo.html`;
   - `backUrl`: `<primer origen de WEB_ORIGIN>/pago-sin-completar.html`.
6. Se guardan `enlace_id` y `enlace_url`. Dos peticiones al mismo tiempo crean un solo enlace (candado por cobro).
7. **[C2]** Si el cobro tiene `avisar_whatsapp`, se manda el enlace por WhatsApp (RF-063): como texto libre dentro de la ventana de 24 horas; fuera de ella, con la plantilla `enlace_de_pago` (QP-6). Si esa plantilla no está aprobada, el enlace no sale por WhatsApp y `whatsapp.aviso` queda en `"no_llego"`.

El mismo paso 5 (y el 7) se usa cuando `POST /api/cobros/celular` llega con `respaldo = "enlace"` (DP-13).

## 5. Respuestas

| Código | Cuándo | Cuerpo |
|---|---|---|
| 200 | Enlace creado o ya existente | Objeto cobro ampliado con `enlace_url` ([crear-cobro-celular.md](crear-cobro-celular.md) §6) |
| 401 | Sin sesión | `{"detail": "Inicia sesión para continuar"}` |
| 403 | `Origin` no permitido | `{"detail": "Origen no permitido"}` |
| 404 | No existe o es de otra cuenta | `{"detail": "Ese cobro no existe"}` |
| 409 | Cobro con QR | `{"detail": "Este cobro es con QR; no lleva enlace"}` |
| 409 | Cobro vencido, cancelado o pagado | `{"detail": "Este cobro ya no está en espera. Crea uno nuevo."}` |
| 502 | pey rechazó la creación del enlace | `{"detail": "No se pudo crear el enlace con pey. Intenta de nuevo."}` |
| 503 | `WEB_ORIGIN` no empieza con `https://` (R-9) | `{"detail": "El enlace necesita la dirección pública con HTTPS del servidor"}` |
| 503 | Sin llave, mantenimiento o falla del almacén | Mensajes de la spec 001 |

## 6. Después de crear el enlace

- El enlace de pey **no vence**: un pago después del vencimiento entra como pago tardío (RF-074).
- Si se pagan el push y el enlace, el cobro queda con `pagado_dos_veces: true` (RF-061).
- La confirmación del pago llega por [webhook-pey-007.md](webhook-pey-007.md); las páginas de regreso no cambian nada ([paginas-de-regreso.md](paginas-de-regreso.md)).
