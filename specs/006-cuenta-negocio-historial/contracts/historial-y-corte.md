# Contratos — Historial de cobros y corte del día (#38, #39)

Todas las rutas requieren cookie de sesión válida (`cuenta_autenticada`), filtran estrictamente por `negocio_id == cuenta.id` (`RF-005`) y responden con `Cache-Control: no-store`.

**Requisitos:** `RF-005`, `RF-007`–`RF-013`, `RF-017`, `RF-018`.

---

## 1. `GET /api/historial` — Lista de cobros del negocio

### Parámetros de consulta (query)
| Parámetro | Tipo | Obligatorio | Validación | Requisitos |
|---|---|---|---|---|
| `fecha` | string | No | `AAAA-MM-DD` (por defecto hoy en `America/Mexico_City`) | RF-008, RF-009 |
| `estado` | string | No | `pagado`, `pendiente`, `vencido` o `cancelado` | RF-008, RF-009 |
| `limite` | integer | No | 1 a 100 (default `50`) | RF-010 |

### Respuestas
- **`200 OK`:** `{"fecha": "2026-12-09", "cobros": [{cobro_id, fecha, monto, estado, concepto, canal, uso_cupon}]}`
- **`401`:** sin sesión · **`422`:** `fecha` o `estado` inválido · **`429`:** límite por IP · **`503`:** falla de almacén.

---

## 2. `GET /api/historial/corte` — Corte del día

### Parámetros de consulta (query)
- `fecha` (opcional): `AAAA-MM-DD` (por defecto hoy en `America/Mexico_City`).

### Respuestas
- **`200 OK`:**
```json
{
  "fecha": "2026-12-09",
  "zona_horaria": "America/Mexico_City",
  "total_cobrado": "150.00",
  "numero_de_pagos": 2,
  "pendientes": 1,
  "vencidos": 0,
  "cancelados": 0,
  "ahorro_estimado": "5.25"
}
```
- **`401`:** sin sesión · **`422`:** fecha inválida · **`429`:** límite por IP · **`503`:** falla de almacén.

---

## 3. `GET /api/historial/exportar.csv` *(opcional)*

- Mismos filtros `fecha` y `estado` que `GET /api/historial`.
- Responde `200 OK` con `Content-Type: text/csv; charset=utf-8` y `Content-Disposition: attachment; filename="corte-AAAA-MM-DD.csv"`.
- Protege todas las celdas contra inyección de fórmulas (`RF-017`).

---

## Notas de seguridad
- Nunca se exponen datos de otros negocios ni contraseñas/secretos (`RF-005`, `RF-006`).
- Límite por IP: 60 consultas/minuto en rutas de historial (`RF-018`).
