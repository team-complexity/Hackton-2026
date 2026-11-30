# Contrato: rutas de avisos (`/api/avisos/*`)

- **Spec**: 005 · **Plan**: §4 y §10 · **Modelo**: [data-model.md](../data-model.md)
- Las tres rutas responden JSON. Los errores siguen el formato del servidor: `{"detail": "<mensaje en español para el dueño>"}`.
- Los dos POST pasan por la revisión de `Origin` de `C-11` (plan DP-15). Una petición sin `Origin` sigue, igual que en `C-11`.
- Los dos POST aceptan como máximo 4 KB de cuerpo: un middleware rechaza lo que pase con 422 y el mensaje de la ruta (plan DP-17).
- Se validan con modelos de pydantic. Los campos extra se ignoran. El manejador de validación del servidor responde con el mensaje de cada ruta, y el de las rutas de cobros no cambia (plan DP-17).

---

## 1. `GET /api/avisos/llave`

**Propósito:** darle a la web la llave pública VAPID para suscribirse. **Requisitos:** RF-008, RF-047.

| Código | Cuándo | Cuerpo |
|---|---|---|
| 200 | Las tres variables VAPID están configuradas | `{"llave_publica": "<base64url, 87 caracteres>"}` |
| 503 | Falta alguna variable VAPID, o `VAPID_CONTACTO` no empieza con `mailto:` o `https:` (QP-8) | `{"detail": "Los avisos de pago no están configurados en el servidor"}` |

**Seguridad:** nunca devuelve la llave privada ni el contacto.

---

## 2. `POST /api/avisos/suscripcion`

**Propósito:** registrar o confirmar la suscripción del dispositivo. **Requisitos:** RF-008, RF-012, RF-048, RF-049, RF-051.

**Petición:**

| Campo | Tipo | Obligatorio | Validación | Requisitos |
|---|---|---|---|---|
| `dispositivo` | string | Sí | `^[A-Za-z0-9_-]{43}$` (32 bytes base64url) | RF-051 |
| `suscripcion.endpoint` | string | Sí | `https://`, máximo 2048, anfitrión permitido: `fcm.googleapis.com`, `*.push.apple.com`, `updates.push.services.mozilla.com` o `*.notify.windows.com` | RF-048 |
| `suscripcion.keys.p256dh` | string | Sí | `^[A-Za-z0-9_-]{87}$` | RF-048 |
| `suscripcion.keys.auth` | string | Sí | `^[A-Za-z0-9_-]{22}$` | RF-048 |

Si llegan campos extra, se ignoran (por ejemplo, `expirationTime`, que manda el navegador).

**Respuestas:**

| Código | Cuándo | Cuerpo |
|---|---|---|
| 200 | Alta, confirmación o reactivación de una retirada. Se guarda por `sha256(dispositivo)` y se actualiza `confirmado_en` | `{"activo": true}` |
| 403 | `Origin` no permitido (`C-11`) | `{"detail": "Origen no permitido"}` |
| 422 | El cuerpo no es JSON, pasa de 4 KB o algún campo no cumple su validación (QP-4) | `{"detail": "La suscripción no es válida"}` |
| 429 | Más de 10 suscripciones por minuto desde la misma IP | `{"detail": "Demasiados intentos. Espera un minuto."}` |
| 503 | Faltan las llaves VAPID, o la base de datos no responde | `{"detail": "No se pudieron activar los avisos. Intenta de nuevo."}` |

**Ejemplo (datos ficticios):**

```json
{
  "dispositivo": "q3Zr0x1Yw9b8n7m6l5k4j3h2g1f0e9d8c7b6a5Z4Y3X",
  "suscripcion": {
    "endpoint": "https://fcm.googleapis.com/fcm/send/ejemplo-ficticio",
    "keys": {
      "p256dh": "BExampleFicticioDeOchentaYSieteCaracteresBase64urlParaLaLlavePublicaDelNavegador00000",
      "auth": "EjemploFicticio0000000"
    }
  }
}
```

```json
{"activo": true}
```

**Seguridad:**
- Ni el identificador ni el hash vuelven en la respuesta (RF-052).
- La lista de anfitriones evita que el servidor mande peticiones a cualquier dirección (SSRF, plan DP-5).
- Los registros llevan solo «Suscripción registrada» o «Suscripción rechazada motivo=<campo>», sin `endpoint` ni llaves.

---

## 3. `POST /api/avisos/prueba`

**Propósito:** mandar el aviso de prueba solo al dispositivo que lo pide. **Requisitos:** RF-013 a RF-016, RF-054.

**Petición:**

| Campo | Tipo | Obligatorio | Validación | Requisitos |
|---|---|---|---|---|
| `dispositivo` | string | Sí | `^[A-Za-z0-9_-]{43}$` | RF-051 |

**Respuestas:**

| Código | Cuándo | Cuerpo |
|---|---|---|
| 202 | El dispositivo tiene suscripción vigente; el envío se programa (mensaje `prueba` de [mensaje-push.md](mensaje-push.md)) | `{"enviado": true}` |
| 403 | `Origin` no permitido | `{"detail": "Origen no permitido"}` |
| 404 | El dispositivo no tiene suscripción vigente | `{"detail": "Activa los avisos de pago antes de probar"}` |
| 422 | El cuerpo no es JSON, pasa de 4 KB o `dispositivo` está mal formado (QP-4) | `{"detail": "La solicitud no es válida"}` |
| 429 | Más de 3 por minuto del mismo dispositivo, o más de 10 por minuto de la misma IP | `{"detail": "Espera un minuto para volver a probar"}` |
| 503 | Faltan las llaves VAPID | `{"detail": "Los avisos de pago no están configurados en el servidor"}` |
| 503 | Falló la consulta de la suscripción vigente en la base de datos (TK-6) | `{"detail": "No se pudo mandar el aviso de prueba. Intenta de nuevo."}` |

**Seguridad:**
- El 404 no dice si el dispositivo existió alguna vez.
- El aviso de prueba no se guarda en `notificaciones` ni se reintenta.
- Si el servicio de notificaciones responde 404 o 410 al aviso de prueba, la suscripción se retira, igual que con un pago (RF-024, QP-7).
- El límite por dispositivo se aplica sobre el hash; el límite por IP cubre a quien cambia de identificador (QA-5).
