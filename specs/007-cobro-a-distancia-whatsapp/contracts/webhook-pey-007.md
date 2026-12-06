# Contrato: avisos nuevos de pey en `POST /webhooks/pey`

> Amplía [specs/001-backend-mvp/contracts/aviso-pey.md](../../001-backend-mvp/contracts/aviso-pey.md). La firma (Standard Webhooks), la barrera por `webhook-id` y la respuesta a `codi.qr.payment_received` no cambian.

## 1. Propósito

pey admite un solo webhook por API key (R-4). El mismo endpoint procesa ahora tres tipos de evento. **Este cambio va en F1, antes del primer push real** (DP-6): con el código de hoy, un aviso de push se marcaría como visto y se perdería (H-2).

## 2. Requisitos

RF-006, RF-007, RF-054, RF-060, RF-061, RF-074, RF-075, RF-076.

## 3. Eventos

Los campos van en la raíz del cuerpo, como en el aviso de QR de hoy (`backend/app/main.py:771`).

| `type` | Cómo se encuentra el cobro | Qué se registra |
|---|---|---|
| `codi.qr.payment_received` | `codiQrId` = `cobros.codi_qr_id` | Sin cambios |
| `codi.pn.payment_received` | `transactionId` = `cobros.pn_transaccion_id`; si no aparece, `metadata.externalMetadata.cobro_id` de un cobro al celular sin `transactionId` guardado: el aviso llegó antes que la respuesta del push, o el cobro quedó *cancelado* por una respuesta dudosa (DP-2, DP-14) | Un pago con `transaccion_id = transactionId`, `monto_recibido = amount`, `pagado_en = datePaid`, `metodo = "CODI"` |
| `payment_link.status_updated` con `status = "PAID"` | `paymentLinkId` = `cobros.enlace_id`; si no aparece, `clientReferenceId` = id del cobro | Un pago por cada elemento de `transactions[]`: `transaccion_id = transactionId`, `monto_recibido = amount`, `monto_base = amountBreakdown.base`, `pagado_en = datePaid`, `metodo = paymentMethod` |
| `payment_link.status_updated` con `PROCESSING` o `PARTIAL` | — | Nada; se registra el aviso y se responde 200 (RF-075) |
| Cualquier otro | — | Nada; se registra y se responde 200, como hoy |

- Todo pago entra por `RepositorioCobros.registrar_pago`, que deduplica por `transaccion_id` (H-1). Un pago que ya llegó por la consulta de respaldo no se cuenta dos veces.
- Un pago después del vencimiento o de la cancelación se registra igual (RF-074, RF-079).
- "Monto distinto" compara `monto_base` cuando existe; si no, `monto_recibido` (RF-076).
- pey devuelve nuestra `metadata` dentro de `metadata.externalMetadata`; el resto de `metadata` son datos de pey (`clabe`, `trackingKey`…) y no se guardan (QP-2). La prueba usa el ejemplo exacto de la documentación de pey.
- Si `metadata.externalMetadata.cobro_id` o `clientReferenceId` no coinciden con el cobro encontrado por el id de pey, se registra una advertencia y el pago se registra igual en ese cobro.
- Un aviso de pago que no se puede leer (sin `transactionId` o con `amount` no válido) se rechaza con 400, como hoy el de QR.
- Si el almacén falla, la cola de reintentos de la spec 003 guarda también el tipo de evento y el id con que se busca el cobro, para reintentar los tres tipos.

## 4. Respuestas

| Código | Cuándo |
|---|---|
| 200 | Aviso procesado, repetido, de un tipo que no cambia nada o de un cobro que no existe (se registra una advertencia y se marca como visto, igual que hoy, `backend/app/main.py:774-777`) |
| 400 | Aviso de pago que no se puede leer |
| 401 | Firma no válida (sin cambios) |
| 503 | Falla del almacén; el `webhook-id` no se marca como visto y el pago queda en la cola de reintentos |

## 5. Consulta de respaldo y conciliación

Cuando el aviso no llega, `ClientePey.pagos_del_cobro(cobro)` consulta según el canal:

| Canal | Consulta | Pagos que devuelve |
|---|---|---|
| `qr` | `pagos_del_qr(codi_qr_id)` (sin cambios) | Los de hoy |
| `celular` con push | `GET /transaction/{pn_transaccion_id}` | Uno, si `status = "PAID"` |
| `celular` con enlace | `GET /payment-link/{enlace_id}` | Los de `transactions[]`, si `status = "PAID"` |

Un cobro con push y enlace consulta los dos. Los usan `respaldo.py` y la conciliación de `tareas.py` (H-3).

## 6. Registros

Cada aviso deja una línea con `type`, el id del cobro, el `transactionId` y el `requestId` cuando pey lo manda. Nunca el celular completo ni secretos (RF-054).
