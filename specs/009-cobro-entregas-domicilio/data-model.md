# Modelo de datos — Spec 009: Cobro en entregas a domicilio

**Fecha:** 2026-12-09 · **Spec:** [spec.md](spec.md) · **Migración prevista:** `supabase/migraciones/0009_entregas_a_domicilio.sql`

---

## 1. Entidad principal: `pedidos_entrega`

Un pedido a domicilio vincula a un negocio (`negocios.id`) con su cobro CoDi (`cobros.id`) y gestiona el ciclo de entrega de forma independiente del estado de pago (`RF-002`).

| Campo | Tipo lógico / SQL | Obligatorio | Restricción / Validación | Requisitos |
|---|---|---|---|---|
| `id` | `uuid` (PK, `gen_random_uuid()`) | Sí | Identificador interno del pedido | RF-001 |
| `negocio_id` | `uuid` (FK → `negocios.id`) | Sí | Solo visible y editable por la cuenta dueña | RF-003 |
| `cobro_id` | `text` (FK → `cobros.id`) | Sí | Cobro CoDi activo asociado al pedido | RF-001, RF-016 |
| `token_repartidor` | `text` (`UNIQUE`) | Sí | 32 caracteres URL-safe (`secrets.token_urlsafe(24)`), no enumerable | RF-009, RF-010 |
| `concepto` | `text` | Sí | Resumen de lo pedido (1–80 caracteres, trim) | RF-001, RF-005 |
| `cliente_nombre` | `text` | Sí | 1–80 caracteres (trim), alineado con `0008` | RF-005, RF-006 |
| `direccion_entrega` | `text` | Sí | 1–300 caracteres (trim), alineado con `0008` | RF-005, RF-006 |
| `referencia` | `text` | No | Nulo o 1–200 caracteres (trim) | RF-005, RF-006 |
| `cliente_telefono` | `char(10)` | No | Nulo o exactamente 10 dígitos (`^[0-9]{10}$`) | RF-005, RF-006 |
| `estado_entrega` | `text` | Sí | `'pendiente_entrega'`, `'entregado'`, `'cancelado'` (default `'pendiente_entrega'`) | RF-002, RF-021, RF-024 |
| `solicitud_id` | `uuid` (FK → `solicitudes.id`) | No | Opcional (*Corte 2*), `UNIQUE` parcial `WHERE solicitud_id IS NOT NULL` | RF-008 |
| `creado_en` | `timestamptz` | Sí | Escrito desde `Reloj.ahora()` (DP-10) | RF-007 |
| `entregado_en` | `timestamptz` | No | Nulo mientras no sea `'entregado'`; obligatorio cuando `estado_entrega = 'entregado'` | RF-021 |
| `cancelado_en` | `timestamptz` | No | Nulo mientras no sea `'cancelado'`; obligatorio cuando `estado_entrega = 'cancelado'` | RF-024 |

### Seguridad de tabla en Supabase
- `ALTER TABLE pedidos_entrega ENABLE ROW LEVEL SECURITY;` (sin políticas públicas)
- `REVOKE ALL ON pedidos_entrega FROM anon, authenticated;`
- Índices:
  - `pedidos_entrega_negocio_creado_idx` en `(negocio_id, creado_en DESC)` para el listado del dueño (`RF-007`).
  - `pedidos_entrega_cobro_idx` en `(cobro_id)` para sincronizar eventos desde el cobro.
  - Índice único en `token_repartidor` para búsqueda directa del repartidor (`RF-010`).

---

## 2. Estados y transiciones

### 2.1 Estado de entrega (independiente del estado de pago)

```text
                       ┌──(dueño cancela, solo si pago != pagado)──► cancelado
                       │
[creado] ──► pendiente_entrega
                       │
                       └──(repartidor pulsa «Entregado», solo si pago == pagado)──► entregado
```

| Estado actual | Acción | Condición | Estado siguiente | Idempotencia / Error |
|---|---|---|---|---|
| `pendiente_entrega` | Repartidor marca «Entregado» | `cobro.estado == 'pagado'` | `entregado` (`entregado_en = ahora`) | Si `cobro.estado != 'pagado'` → `409 Conflict` (`RF-022`) |
| `entregado` | Repartidor marca «Entregado» | — | `entregado` (sin cambios) | Idempotente: devuelve `200` con estado actual (`RF-023`) |
| `cancelado` | Repartidor marca «Entregado» | — | `cancelado` (sin cambios) | `409 Conflict` con mensaje claro (`RF-023`) |
| `pendiente_entrega` | Dueño cancela pedido | `cobro.estado != 'pagado'` | `cancelado` (`cancelado_en = ahora`, cancela cobro si pendiente) | Si `cobro.estado == 'pagado'` → `409 Conflict` (`RF-024`) |
| `pendiente_entrega` | Dueño renueva QR (*Corte 2*) | `cobro.estado == 'vencido'` | `pendiente_entrega` (nuevo `cobro_id` por el mismo monto) | Si no está vencido → `409 Conflict` (`RF-026`) |

### 2.2 Proyección de privacidad en el enlace del repartidor (`RF-027`)

| `estado_entrega` | Campos visibles para el repartidor | Campos ocultos (omitidos / `null`) |
|---|---|---|
| `pendiente_entrega` | `negocio_nombre`, `monto`, `concepto`, `cliente_nombre`, `direccion_entrega`, `referencia`, `cliente_telefono`, `estado_pago`, `estado_entrega`, `qr_imagen` (solo si pago pendiente y canal QR), `expira_en`, `pagos` (solo monto y hora) | `negocio_id`, `cobro_id` interno, datos de otros pedidos |
| `entregado` o `cancelado` | `negocio_nombre`, `monto`, `concepto`, `estado_pago`, `estado_entrega`, `entregado_en` / `cancelado_en` | **`cliente_nombre`, `direccion_entrega`, `referencia`, `cliente_telefono`, `qr_imagen`** |
