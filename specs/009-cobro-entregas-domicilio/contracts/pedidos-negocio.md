# Contratos del negocio — Pedidos a domicilio

Interfaz autenticada para que el dueño del negocio cree, consulte y cancele sus pedidos a domicilio.

**Requisitos:** `RF-001`, `RF-002`, `RF-003`, `RF-004` *(C2)*, `RF-005`, `RF-006`, `RF-007`, `RF-008` *(C2)*, `RF-009`, `RF-024`, `RF-026` *(C2)*.

---

## 1. `POST /api/entregas` — Crear pedido a domicilio

### Petición (`application/json`)

| Campo | Tipo | Obligatorio | Validación | Requisitos |
|---|---|---|---|---|
| `monto` | number \| string | Sí | Positivo, 2 decimales máx., dentro de los límites vigentes (`0.01` a `MONTO_MAXIMO`) | RF-001, RF-005 |
| `concepto` | string | Sí | 1–80 caracteres tras `trim` | RF-001, RF-005 |
| `cliente_nombre` | string | Sí | 1–80 caracteres tras `trim` | RF-005, RF-006 |
| `direccion_entrega` | string | Sí | 1–300 caracteres tras `trim` | RF-005, RF-006 |
| `referencia` | string \| null | No | Nulo o 1–200 caracteres tras `trim` | RF-005, RF-006 |
| `cliente_telefono` | string \| null | No | Nulo o exactamente 10 dígitos (`^[0-9]{10}$`) | RF-005, RF-006 |
| `duracion_segundos` | integer | No | Opciones válidas de la spec 004 (por defecto `EXPIRACION_SEGUNDOS`) | RF-001 |
| `modalidad` | string | No | `"puerta"` (por defecto, Corte 1) o `"distancia"` (*Corte 2*) | RF-004 |
| `solicitud_id` | string \| null | No | UUID de solicitud existente del mismo negocio (*Corte 2*) | RF-008 |

### Respuestas por código

- **`201 Created`** — Pedido y cobro creados:

| Campo | Tipo | Requisitos |
|---|---|---|
| `id` | string (UUID) | RF-001 |
| `negocio_nombre` | string | RF-011 |
| `monto` | string (`"150.00"`) | RF-001 |
| `concepto` | string | RF-001 |
| `cliente_nombre` | string | RF-006 |
| `direccion_entrega` | string | RF-006 |
| `referencia` | string \| null | RF-006 |
| `cliente_telefono` | string \| null | RF-006 |
| `estado_pago` | string (`"pendiente"`) | RF-002 |
| `estado_entrega` | string (`"pendiente_entrega"`) | RF-002 |
| `enlace_repartidor` | string (`"/repartidor.html?t=..."`) | RF-001, RF-009 |
| `creado_en` | string (ISO 8601) | RF-007 |
| `entregado_en` | null | RF-007 |
| `cancelado_en` | null | RF-024 |

- **`400` / `422`**: datos faltantes o fuera de límites (`{"detail": "Mensaje claro en español"}`).
- **`401`**: sin sesión autenticada.
- **`429`**: límite de cobros por IP alcanzado.
- **`502` / `503`**: falla de pey o de almacenamiento (no se crea pedido huérfano).

### Ejemplo

```json
// Petición
{
  "monto": "150.00",
  "concepto": "2 pizzas pepperoni y refresco",
  "cliente_nombre": "Ana López",
  "direccion_entrega": "Av. Juárez 45, Col. Centro",
  "referencia": "Portón negro",
  "cliente_telefono": "5512345678"
}

// Respuesta 201
{
  "id": "b7c2d9a0-3c41-4c9a-9e2a-1a2b3c4d5e6f",
  "negocio_nombre": "Pizzería El Horno",
  "monto": "150.00",
  "concepto": "2 pizzas pepperoni y refresco",
  "cliente_nombre": "Ana López",
  "direccion_entrega": "Av. Juárez 45, Col. Centro",
  "referencia": "Portón negro",
  "cliente_telefono": "5512345678",
  "estado_pago": "pendiente",
  "estado_entrega": "pendiente_entrega",
  "enlace_repartidor": "/repartidor.html?t=9fK2mP7xQ4vR8wL1nB6cT3yZ5hJ0dS4a",
  "creado_en": "2026-12-09T18:30:00Z",
  "entregado_en": null,
  "cancelado_en": null
}
```

---

## 2. `GET /api/entregas` — Listar pedidos del negocio

- **Respuestas:** `200 OK` con `{"pedidos": [ ... ]}` ordenados del más reciente al más antiguo (máx. 50), filtrados estrictamente por `negocio_id == cuenta.id` (`RF-003`, `RF-007`); `401` si no hay sesión; `503` si falla el almacén.

---

## 3. `POST /api/entregas/{pedido_id}/cancelar` — Cancelar pedido

- **Respuestas:**
  - `200 OK`: devuelve el pedido actualizado con `estado_entrega: "cancelado"`, `cancelado_en` y `estado_pago: "cancelado"` (si el cobro seguía pendiente).
  - `401`: sin sesión.
  - `404`: pedido inexistente o perteneciente a otro negocio (`RF-003`).
  - `409`: el pedido ya está *pagado* o ya fue *entregado* (`RF-024`, Principio VIII).

---

## 4. `POST /api/entregas/{pedido_id}/renovar-cobro` *(Corte 2)*

- **Propósito:** Permite al dueño generar un nuevo QR CoDi por el mismo monto cuando el cobro original venció (`RF-026`), manteniendo el mismo `enlace_repartidor`.
- **Respuestas:** `200 OK` con el pedido actualizado; `401`; `404`; `409` si el cobro no está vencido o el pedido ya cerró; `502`/`503` si falla pey/BD.

---

## Notas de seguridad
- Todas las rutas exigen cookie de sesión válida (`cuenta_autenticada`), aislamiento anti-IDOR (`negocio_id == cuenta.id` → `404`), validación `Origin` (`OrigenEnPosts`) y `TopeDeCuerpo` (16 KB).
- Nunca se exponen secretos de pey ni datos de otros negocios.
