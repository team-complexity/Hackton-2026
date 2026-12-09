# Contrato de tiempo real — Canal SSE del repartidor

**Método y ruta:** `GET /api/entregas/repartidor/{token}/avisos`  
**Propósito:** Entregar en tiempo real (< 3 s) al celular del repartidor los cambios de pago y de entrega de su pedido sin exponer rutas autenticadas del negocio.

**Requisitos:** `RF-016`, `RF-017`, `RF-019`, `RF-020`, `RF-024`, `RF-025`, `RF-026` *(C2)*, `RF-027`, `RF-028`, `CE-002`.

---

## Petición
- Parámetro de ruta `token`: identificador único del enlace del repartidor.
- Respuesta HTTP `200 OK` con `Content-Type: text/event-stream`, `Cache-Control: no-cache`, `X-Accel-Buffering: no`.
- Si el `token` no existe: `404 Not Found`.
- Si la IP excede el límite de canales simultáneos (`3` por IP): `429 Too Many Requests`.

## Eventos emitidos

Cada evento envía en `data` el mismo objeto público de `GET /api/entregas/repartidor/{token}` (respetando el ocultamiento de PII en `RF-027`).

| Evento | Cuándo se emite | Comportamiento esperado en la vista del repartidor |
|---|---|---|
| `estado` | Al abrir el canal (estado inicial) | Sincroniza pantalla, cuenta regresiva y oculta QR si ya está pagado/vencido/cerrado |
| `pago` | En la única transición de *pendiente* a *pagado* (o nuevo pago tardío/distinto) | Reproduce sonido (si desbloqueado), muestra «Pagado: entrega el pedido», oculta QR y habilita botón «Entregado» (RF-017, RF-019, RF-020) |
| `vencido` | Cuando el cobro pasa a vencido | Oculta QR vencido y muestra aviso de pedir renovación al negocio (RF-025) |
| `cancelado` | Cuando el dueño cancela el pedido | Oculta QR y PII, muestra estado «Pedido cancelado» (RF-024, RF-027) |
| `entregado` | Cuando se marca «Entregado» | Oculta PII, deshabilita botón y muestra comprobante de entrega (RF-021, RF-027) |
| `cobro_renovado` *(C2)* | Cuando el dueño renueva un QR vencido | Muestra el nuevo QR y reinicia la cuenta regresiva (RF-026) |
| `fin` | Cuando el pedido queda `entregado`, `cancelado` o termina la ventana de gracia | Cierra el canal limpiamente |

## Ejemplo de trama SSE

```text
event: estado
data: {"negocio_nombre":"Pizzería El Horno","monto":"150.00","estado_pago":"pendiente","estado_entrega":"pendiente_entrega",...}

event: pago
data: {"negocio_nombre":"Pizzería El Horno","monto":"150.00","estado_pago":"pagado","estado_entrega":"pendiente_entrega","qr_imagen":null,...}

event: fin
data: {"motivo":"entregado"}
```

## Notas de seguridad y resiliencia
- El canal se suscribe internamente al cobro asociado en `RepositorioCobros` y hereda su verificación de firma de webhooks y deduplicación por `transactionId` / `webhook-id` (Principios I y II).
- Si la conexión SSE se corta o tarda en abrir, `web/js/repartidor.js` consulta `GET /api/entregas/repartidor/{token}` cada 3 s como respaldo (respetando la lección de `ARQ-15`).
