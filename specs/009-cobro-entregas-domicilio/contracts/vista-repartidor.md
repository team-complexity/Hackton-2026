# Contratos del repartidor — Consulta y confirmación de entrega

Interfaz pública acotada por `token_repartidor` (sin inicio de sesión) para que el repartidor consulte un único pedido y marque «Entregado».

**Requisitos:** `RF-009`, `RF-010`, `RF-011`, `RF-012`, `RF-013` *(C2)*, `RF-014`, `RF-015`, `RF-016`, `RF-020`, `RF-021`, `RF-022`, `RF-023`, `RF-025`, `RF-027`, `RF-028`.

---

## 1. `GET /api/entregas/repartidor/{token}` — Consultar pedido

### Petición
- Parámetro de ruta `token`: cadena URL-safe de 32 caracteres (validada por formato antes de consultar BD).

### Respuestas por código

- **`200 OK`** — Cuando `estado_entrega == "pendiente_entrega"`:

| Campo | Tipo | Requisitos |
|---|---|---|
| `negocio_nombre` | string | RF-011 |
| `monto` | string | RF-011 |
| `concepto` | string | RF-011 |
| `cliente_nombre` | string \| null | RF-011 (nulo si entregado/cancelado, RF-027) |
| `direccion_entrega` | string \| null | RF-011 (nulo si entregado/cancelado, RF-027) |
| `referencia` | string \| null | RF-011 (nulo si entregado/cancelado, RF-027) |
| `cliente_telefono` | string \| null | RF-011 (nulo si entregado/cancelado, RF-027) |
| `modalidad` | string (`"puerta"` \| `"distancia"`) | RF-012, RF-013 |
| `estado_pago` | string (`"pendiente"` \| `"pagado"` \| `"vencido"` \| `"cancelado"`) | RF-002, RF-016 |
| `estado_entrega` | string (`"pendiente_entrega"` \| `"entregado"` \| `"cancelado"`) | RF-002 |
| `qr_imagen` | string (data URL PNG) \| null | Solo presente si `modalidad == "puerta"` y `estado_pago == "pendiente"` y `estado_entrega == "pendiente_entrega"` (RF-012, RF-020, RF-025) |
| `expira_en` | string (ISO 8601) \| null | Cuenta regresiva del QR |
| `hora_servidor` | string (ISO 8601) | Sincronización de reloj |
| `pagos` | array (`[{monto_recibido, monto_distinto, tardio, pagado_en}]`) | RF-016, §4 |
| `entregado_en` | string (ISO 8601) \| null | RF-021, RF-027 |
| `cancelado_en` | string (ISO 8601) \| null | RF-024, RF-027 |

- **`404 Not Found`**: token inválido o inexistente (`{"detail": "Este pedido no está disponible."}`). Nunca distingue si el token existió o no (`RF-014`).
- **`429 Too Many Requests`**: exceso de consultas por IP (`RF-028`).
- **`503 Service Unavailable`**: falla temporal de almacén (`{"detail": "No pudimos consultar el pedido. Intenta de nuevo."}`).

### Ejemplo de respuesta `200` tras entregar (`RF-027`)

```json
{
  "negocio_nombre": "Pizzería El Horno",
  "monto": "150.00",
  "concepto": "2 pizzas pepperoni y refresco",
  "cliente_nombre": null,
  "direccion_entrega": null,
  "referencia": null,
  "cliente_telefono": null,
  "modalidad": "puerta",
  "estado_pago": "pagado",
  "estado_entrega": "entregado",
  "qr_imagen": null,
  "expira_en": null,
  "hora_servidor": "2026-12-09T19:02:10Z",
  "pagos": [
    {
      "monto_recibido": "150.00",
      "monto_distinto": false,
      "tardio": false,
      "pagado_en": "2026-12-09T18:55:12Z"
    }
  ],
  "entregado_en": "2026-12-09T19:02:00Z",
  "cancelado_en": null
}
```

---

## 2. `POST /api/entregas/repartidor/{token}/entregar` — Marcar «Entregado»

### Petición
- Sin cuerpo obligatorio. Protegido por `OrigenEnPosts` y `LimitePorIp` (10 req/min por IP).

### Respuestas por código
- **`200 OK`**: devuelve el mismo objeto público del pedido con `estado_entrega: "entregado"`, `entregado_en` fijado y datos personales del cliente en `null` (`RF-021`, `RF-027`). Si ya estaba `"entregado"`, responde `200 OK` idempotente sin modificar `entregado_en` (`RF-023`).
- **`404 Not Found`**: token inválido o inexistente.
- **`409 Conflict`**:
  - Si `estado_pago != "pagado"`: `{"detail": "El pago aún no se confirma. Espera la confirmación antes de entregar."}` (`RF-022`).
  - Si `estado_entrega == "cancelado"`: `{"detail": "Este pedido fue cancelado."}` (`RF-023`).
- **`429 Too Many Requests`**: límite por IP alcanzado.

---

## Notas de seguridad
- El repartidor **nunca** recibe `negocio_id`, `cobro_id`, `token_repartidor` de otros pedidos ni cookies de sesión (`RF-015`).
- Ninguna llamada del repartidor puede alterar `estado_pago` (Principio I).
- `GET /api/entregas/repartidor/{token}` ejecuta consulta de respaldo a pey si el cobro está pendiente/en gracia (tolerando fallas sin responder `5xx`, igual que `ver-cobro.md`).
