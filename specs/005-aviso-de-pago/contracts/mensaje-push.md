# Contrato: mensaje del servidor al trabajador de la web

- **Spec**: 005 · **Plan**: DP-2, DP-6, DP-8, DP-11, DP-16; QP-1, QP-7 · **Investigación**: R-2, R-6, R-8
- **Requisitos**: RF-014, RF-015, RF-017, RF-020, RF-023, RF-026 a RF-030.

El servidor manda una petición `POST` al `endpoint` de la suscripción. El cuerpo es un JSON en UTF-8 **cifrado** con `aes128gcm` (RFC 8188) para las llaves `p256dh` y `auth` del navegador. Solo el trabajador del dispositivo lo puede leer.

## Encabezados de la petición

| Encabezado | Valor |
|---|---|
| `Content-Encoding` | `aes128gcm` |
| `TTL` | `86400` |
| `Urgency` | `high` |
| `Authorization` | `vapid t=<JWT firmado con la llave privada>, k=<llave pública>`; el JWT lleva `aud` (origen del `endpoint`), `exp` (12 h como máximo) y `sub` (`VAPID_CONTACTO`) |

## Cuerpo antes de cifrar

### Tipo `pago`

| Campo | Tipo | Ejemplo | Requisitos |
|---|---|---|---|
| `tipo` | string | `"pago"` | RF-017 |
| `titulo` | string | `"PAGO FÁCIL"` | RF-026 |
| `cuerpo` | string | `"Recibiste $1,250.50 · Tacos · 29 nov · 12:41"`; con monto distinto: `"Recibiste $20.00 · Refresco · 29 nov · 12:41 · Pediste $25.50"` | RF-026, RF-028, RF-030 |
| `cobro_id` | string | id del cobro (es público, igual que en la spec 001) | RF-032 a RF-034 |
| `numero` | entero | `2`: el número del pago dentro del cobro, el mismo `numero` del pago público (spec 001) | RF-033 a RF-035; QP-1 |

### Tipo `prueba`

| Campo | Tipo | Valor |
|---|---|---|
| `tipo` | string | `"prueba"` |
| `titulo` | string | `"PAGO FÁCIL"` |
| `cuerpo` | string | `"Aviso de prueba: así te avisaremos cuando te paguen"` |

El tipo `prueba` no trae monto, `cobro_id` ni `numero`, y nunca dice «Recibiste» (RF-015).

## Lo que nunca va en el mensaje

- Datos de quien paga, ni nada de `metadata` de pey (RF-029).
- El `transaccion_id` de pey, que no sale del servidor (contrato de la spec 001, `crear-cobro.md`; QP-1).
- El identificador del dispositivo ni su hash.
- La llave privada.

## Respuesta del servicio de notificaciones y qué hace el servidor

| Respuesta | Clase | Acción |
|---|---|---|
| 201 o 200 | mandada | `notificaciones.estado = mandada` |
| 404 o 410 | vencida | `estado = vencida` y `dispositivos.retirado_en = ahora` (RF-024). En el aviso de prueba, solo el retiro (QP-7) |
| 429, 500 a 599, o 10 s sin respuesta | temporal | Reintento a los 5, 20 y 60 s desde el primer intento, sin empezar antes de que termine el anterior (RF-023, plan DP-16). El aviso de prueba no se reintenta |
| Otro 4xx | rechazada | `estado = fallida`, sin reintento |

Cada resultado deja un registro: «Notificación cobro=<id> resultado=<clase> intentos=<n>», sin el `endpoint` (RF-025).
