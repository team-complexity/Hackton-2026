# Contrato: `POST /api/cobros` con el dispositivo del cobro

- **Amplía**: [specs/001-backend-mvp/contracts/crear-cobro.md](../../001-backend-mvp/contracts/crear-cobro.md) y [specs/004-cobro-rapido/contracts/crear-cobro-duracion.md](../../004-cobro-rapido/contracts/crear-cobro-duracion.md).
- **Requisitos**: RF-018, RF-051 a RF-053 (spec 005); RF-044 a RF-046 (spec 001, `C-15`).
- Todo lo demás del contrato (monto, concepto, duración, respuestas, límites y `Origin`) queda **igual**.

## Campo nuevo en la petición

| Campo | Tipo | Obligatorio | Validación | Requisitos |
|---|---|---|---|---|
| `dispositivo` | string | No | Si viene: `^[A-Za-z0-9_-]{43}$`. Si no viene o es `null`, el cobro queda sin dispositivo y sus pagos no se notifican | RF-018, RF-051 |

## Respuestas que cambian

| Código | Cuándo | Cuerpo |
|---|---|---|
| 422 | `dispositivo` viene, pero no es un string de 43 caracteres base64url | `{"detail": "No se pudo identificar este dispositivo. Recarga la página."}` |

Se rechaza **antes** de contar el límite por IP y de llamar a pey o al almacén, en el mismo punto donde hoy se validan el monto, el concepto y la duración.

## Lo que no cambia en la respuesta 201

El objeto cobro (spec 001, RF-008) **no** suma ningún campo: ni `dispositivo` ni su hash. Lo mismo vale para `GET /api/cobros/{id}`, `POST /api/cobros/{id}/cancelar` y los eventos del canal (RF-052).

## Ejemplo (datos ficticios)

```json
{"monto": 25.5, "concepto": "Tacos", "duracion_segundos": 600,
 "dispositivo": "q3Zr0x1Yw9b8n7m6l5k4j3h2g1f0e9d8c7b6a5Z4Y3X"}
```

## Seguridad

- El servidor guarda solo `sha256(dispositivo)` en `cobros.dispositivo_hash`, que no cambia después (RF-053).
- El valor no se escribe en los registros.
