# Contratos del negocio — Promoción y gestión de cupones

Interfaz autenticada para configurar la promoción automática del negocio, consultar cupones emitidos y crear cupones manuales.

**Requisitos:** `RF-001`, `RF-002`, `RF-003`, `RF-004`, `RF-005`, `RF-019`, `RF-020`.

---

## 1. `GET /api/cupones/promocion` y `PUT /api/cupones/promocion`

### Petición `PUT` (`application/json`)

| Campo | Tipo | Obligatorio | Validación | Requisitos |
|---|---|---|---|---|
| `activa` | boolean | Sí | `true` o `false` | RF-001 |
| `tipo` | string | Sí | `"porcentaje"` o `"monto"` | RF-001, RF-002 |
| `valor` | number \| string | Sí | `> 0`; si `"porcentaje"`, `<= 100` | RF-001, RF-002 |
| `vigencia_dias` | integer | No | 1 a 365 (default `7`) | RF-001, RF-002 |
| `monto_minimo` | number \| string | No | `>= 0` (default `"0.00"`) | RF-001, RF-002 |
| `mensaje` | string \| null | No | Nulo o 1–120 caracteres tras `trim` | RF-001, RF-002 |

### Respuestas
- `200 OK`: `{activa, tipo, valor, vigencia_dias, monto_minimo, mensaje, actualizada_en}`.
- `401`: sin sesión · `403`: origen no permitido (`OrigenEnPosts`) · `422`: validación inválida · `503`: falla de almacén.

---

## 2. `GET /api/cobros/{cobro_id}/cupon`

- Devuelve el cupón emitido para ese cobro (solo si pertenece a la cuenta autenticada, `RF-003`).
- `200 OK`: `{id, cobro_origen_id, codigo, tipo, valor, beneficio, usos_maximos, usos, estado, vigente_desde, vigente_hasta, mensaje, url_publica, creado_en}`.
- `401` sin sesión · `404` si no existe o pertenece a otro negocio.

---

## 3. `GET /api/cupones` y `POST /api/cupones` *(cupones manuales, #37)*

- `GET /api/cupones`: `200 OK` con `{"cupones": [...]}` del negocio autenticado (emitidos y manuales).
- `POST /api/cupones`: crea un cupón manual con `codigo` (`^[A-Z0-9_-]{3,20}$`, normalizado a mayúsculas), `tipo`, `valor`, `vigencia_dias` opcional y `usos_maximos` opcional (`201 Created`, `409 Conflict` si el código ya existe en el negocio, `422` si datos inválidos).

## Notas de seguridad
- Todas las rutas exigen `cuenta_autenticada` y filtran estrictamente por `negocio_id == cuenta.id`.
- `PUT /api/cupones/promocion` y `POST /api/cupones` están protegidos por `OrigenEnPosts`.
