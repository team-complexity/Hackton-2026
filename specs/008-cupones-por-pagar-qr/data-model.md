# Modelo de datos — Spec 008: Cupones por pagar con QR

**Fecha:** 2026-12-09 · **Spec:** [spec.md](spec.md) · **Migraciones:** `0001_esquema_inicial.sql` (base) + `0009_cupones_por_pago.sql` (extensión)

---

## 1. Entidad `promociones_cupon` (nueva en `0009`)

Una fila por negocio que define la emisión automática tras cobrar con QR (`RF-001`, `RF-002`).

| Campo | Tipo SQL | Obligatorio | Restricción | Requisitos |
|---|---|---|---|---|
| `negocio_id` | `uuid` (PK, FK → `negocios.id`) | Sí | 1 promoción por negocio, `ON DELETE CASCADE` | RF-001, RF-003 |
| `activa` | `boolean` | Sí | Default `false` | RF-001, RF-006 |
| `tipo` | `text` | Sí | `'porcentaje'` o `'monto'` | RF-001, RF-002 |
| `valor` | `numeric(12, 2)` | Sí | `> 0`; si `tipo = 'porcentaje'`, `<= 100` | RF-001, RF-002 |
| `vigencia_dias` | `int` | Sí | `between 1 and 365`, default `7` | RF-001, RF-002 |
| `monto_minimo` | `numeric(12, 2)` | Sí | `>= 0`, default `0` | RF-001, RF-006 |
| `mensaje` | `text` | No | Nulo o 1–120 caracteres (trim) | RF-001, RF-002 |
| `actualizada_en` | `timestamptz` | Sí | Escrito desde `Reloj.ahora()` | RF-001 |

RLS habilitado + `REVOKE ALL FROM anon, authenticated`.

---

## 2. Entidad `cupones` (`0001` + columnas aditivas de `0009`)

| Campo | Tipo SQL | Obligatorio | Restricción | Requisitos |
|---|---|---|---|---|
| `id` | `uuid` (PK) | Sí | `gen_random_uuid()` | RF-004, RF-020 |
| `negocio_id` | `uuid` (FK → `negocios.id`) | Sí | Aislamiento por cuenta | RF-003 |
| `codigo` | `text` | Sí | `^[A-Z0-9_-]{3,20}$`, único por `(negocio_id, codigo)` | RF-004, RF-020 |
| `tipo` | `text` | Sí | `'porcentaje'` o `'monto'` | RF-004, RF-013 |
| `valor` | `numeric(12, 2)` | Sí | `> 0`; si `'porcentaje'`, `<= 100` | RF-004, RF-013 |
| `vigente_desde` | `timestamptz` | Sí | Instante de inicio (`Reloj.ahora()`) | RF-004 |
| `vigente_hasta` | `timestamptz` | No | `> vigente_desde` (obligatorio en emitidos) | RF-004, RF-014 |
| `usos_maximos` | `int` | No | `> 0` (`1` en cupones emitidos al pagar) | RF-004, RF-018 |
| `usos` | `int` | Sí | Default `0`, `>= 0` y `<= usos_maximos` | RF-017, RF-018 |
| `activo` | `boolean` | Sí | Default `true` | RF-014 |
| `creado_en` | `timestamptz` | Sí | Escrito desde `Reloj.ahora()` | RF-019 |
| `cobro_origen_id` *(0009)* | `text` (FK → `cobros.id`) | No | Índice único parcial `WHERE cobro_origen_id IS NOT NULL` | RF-005 |
| `token_publico` *(0009)* | `text` | No | 32 chars URL-safe, índice único parcial `WHERE token_publico IS NOT NULL` | RF-009, RF-010 |

---

## 3. Relación con `cobros` (ya existente en `0001`)

- `cobros.monto_original numeric(12, 2)` — monto antes de aplicar el cupón (`RF-013`).
- `cobros.cupon_id uuid references cupones (id)` — cupón aplicado a ese cobro (`RF-013`, `RF-017`).
- Constraint existente en `0001`: `check (cupon_id is null or (monto is not null and monto_original is not null))` (garantiza `RF-015`: los cupones requieren monto fijo).

---

## 4. Estados calculados de un cupón

```text
activo == false  OR  (usos_maximos != null AND usos >= usos_maximos)  ──► usado
ahora >= vigente_hasta                                                 ──► vencido
en otro caso                                                           ──► vigente
```

- **Regla de no encadenamiento (`RF-008` / `E-1`):** si un cobro tiene `cupon_id != null`, al pagarse consume 1 uso de `cupon_id` y **no** emite un cupón nuevo.
- **Regla de monto insuficiente (`RF-016` / `E-2`):** si `monto_original - descuento <= 0.00`, el canje se rechaza con `422` antes de llamar a pey.
