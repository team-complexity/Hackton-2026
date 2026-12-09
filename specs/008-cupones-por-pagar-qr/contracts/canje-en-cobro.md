# Contrato de canje — Aplicar cupón en `POST /api/cobros` (#37)

Extensión aditiva y retrocompatible de `POST /api/cobros` (`specs/001-backend-mvp/contracts/crear-cobro.md`) para aplicar un cupón vigente antes de crear el QR CoDi.

**Requisitos:** `RF-003`, `RF-008`, `RF-013`, `RF-014`, `RF-015`, `RF-016`, `RF-017`, `RF-018`.

---

## Petición (`POST /api/cobros`)

Campo opcional nuevo en el JSON de entrada:

| Campo | Tipo | Obligatorio | Validación | Requisitos |
|---|---|---|---|---|
| `cupon_codigo` | string \| null | No | Si se envía: `trim().upper()`, debe existir en el negocio autenticado, estar `activo`, vigente (`vigente_desde <= ahora < vigente_hasta`) y con usos disponibles (`usos_maximos is null or usos < usos_maximos`). Requiere `monto` fijo (`RF-015`). | RF-013, RF-014, RF-015 |

## Cálculo del descuento en el servidor

- `porcentaje`: `descuento = (monto_original * valor / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)`
- `monto`: `descuento = valor`
- `monto_final = monto_original - descuento`
- Si `monto_final <= Decimal("0.00")` → `422 Unprocessable Entity`: `{"detail": "El monto de la compra debe ser mayor al descuento del cupón."}` (`RF-016`, `E-2`).

## Respuestas por código

- **`201 Created`**: mismo objeto `cobro` de `crear-cobro.md`, con `monto` igual a `monto_final` y campos informativos `monto_original` y `cupon_codigo` (nulos cuando no se usó cupón). El QR de pey se genera por `monto_final`.
- **`422 Unprocessable Entity`**:
  - Cupón inexistente o de otro negocio: `"Ese código de cupón no existe."`
  - Cupón vencido: `"Ese cupón ya venció."`
  - Cupón agotado o inactivo: `"Ese cupón ya fue utilizado."`
  - Cobro de monto libre: `"Los cupones solo se aplican a cobros con monto fijo."`
  - Descuento >= monto: `"El monto de la compra debe ser mayor al descuento del cupón."`

## Transición al pagar (Principio II)

- Crear o cancelar el cobro **no** incrementa `cupones.usos`.
- Cuando el cobro pasa por única vez de *pendiente* a *pagado* (`pago.numero == 1`), el servidor incrementa `cupones.usos` en 1 (acotado por `usos_maximos`, `RF-017`, `RF-018`) y **no** emite un cupón nuevo en cadena (`RF-008`, `E-1`).
