# Modelo de datos — Spec 006: Cuenta del negocio e historial

**Fecha:** 2026-12-09 · **Spec:** [spec.md](spec.md) · **Sin migraciones nuevas** (usa `0001`, `0006` y `0008`).

---

## 1. Tablas y vistas existentes reutilizadas

- `negocios` (`0001_esquema_inicial.sql:14-24`): `id`, `nombre`, `correo` (único insensible a mayúsculas), `contrasena_hash`, `plan`, `creado_en`.
- `sesiones_autenticacion` (`0006_cuentas_y_sesiones.sql`): `token_hash`, `negocio_id`, `expira_en`, `creada_en`.
- `historial_transacciones` (`0008_asistente_e_historial.sql:67-84`): `negocio_id`, `cobro_id`, `fecha`, `monto`, `estado`, `concepto`, `uso_cupon`, `canal` (`qr` | `celular` | `whatsapp`), `solicitud_id`.
- `pagos` (`0001_esquema_inicial.sql:83-95`): fuente de verdad para `total_cobrado` y `numero_de_pagos` del corte del día (`RF-012`, `RF-013`).

---

## 2. Proyecciones de lectura

### Registro de historial
| Campo | Tipo | Fuente | Requisitos |
|---|---|---|---|
| `cobro_id` | string | `historial_transacciones.cobro_id` | RF-007 |
| `fecha` | string (ISO 8601) | `historial_transacciones.fecha` | RF-007, RF-008 |
| `monto` | string (`"150.00"`) | `coalesce(monto, total_recibido)` | RF-007 |
| `estado` | string (`pagado`\|`pendiente`\|`vencido`\|`cancelado`) | `historial_transacciones.estado` | RF-007 |
| `concepto` | string | `historial_transacciones.concepto` | RF-007 |
| `canal` | string (`qr`\|`celular`\|`whatsapp`) | `historial_transacciones.canal` | RF-007 |
| `uso_cupon` | boolean | `historial_transacciones.uso_cupon` | RF-007 |

### Corte del día (`America/Mexico_City`)
| Campo | Tipo | Regla de cálculo | Requisitos |
|---|---|---|---|
| `fecha` | string (`AAAA-MM-DD`) | Día consultado en `America/Mexico_City` | RF-008, RF-011 |
| `zona_horaria` | string | `"America/Mexico_City"` | RF-011 |
| `total_cobrado` | string (`"150.00"`) | `SUM(pagos.monto_recibido)` de pagos reales del negocio en el día | RF-011, RF-012, RF-013 |
| `numero_de_pagos` | integer | `COUNT(pagos.id)` del negocio en el día | RF-011 |
| `pendientes` | integer | Cobros del día en estado `pendiente` | RF-011 |
| `vencidos` | integer | Cobros del día en estado `vencido` | RF-011 |
| `cancelados` | integer | Cobros del día en estado `cancelado` | RF-011 |
| `ahorro_estimado` | string (`"5.25"`) | `(total_cobrado * 0.035).quantize(0.01, ROUND_HALF_UP)` | RF-011 |
