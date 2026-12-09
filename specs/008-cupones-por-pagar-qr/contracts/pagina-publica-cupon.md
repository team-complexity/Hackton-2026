# Contrato público — Página y consulta del cupón del cliente

Interfaz anónima (sin sesión) que el cliente abre con la cámara normal de su celular al escanear el QR del cupón.

**Requisitos:** `RF-007`, `RF-009`, `RF-010`, `RF-011`, `RF-012`.

---

## 1. `GET /api/cupones/publico/{token}` (JSON)

- **Petición:** `token` URL-safe (`^[A-Za-z0-9_-]{16,64}$`).
- **`200 OK`:**

| Campo | Tipo | Requisitos |
|---|---|---|
| `negocio_nombre` | string | RF-010 |
| `codigo` | string | RF-010 |
| `tipo` | string | RF-010 |
| `valor` | string | RF-010 |
| `beneficio` | string (`"15 % de descuento"`) | RF-010 |
| `estado` | string (`"vigente"` \| `"usado"` \| `"vencido"`) | RF-010 |
| `vigente_hasta` | string (ISO 8601) | RF-010 |
| `mensaje` | string \| null | RF-010 |

- **`404 Not Found`:** `{"detail": "Este cupón no está disponible."}` (`RF-011`).
- **`429 Too Many Requests`:** límite de 30 consultas/min por IP (`RF-012`).
- **`503 Service Unavailable`:** falla de almacén.

---

## 2. `GET /cupon/{token}` (HTML público)

- Devuelve `200 OK` (`text/html; charset=utf-8`), diseño responsivo desde 320 px con negocio, beneficio, código en grande, vigencia y estado.
- Encabezados de seguridad obligatorios:
  - `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'`
  - `Cache-Control: no-store`
- Todos los campos dinámicos se escapan con `html.escape` (`RF-012`).
- Nunca incluye `negocio_id`, `cobro_origen_id` ni datos personales (`RF-007`).
