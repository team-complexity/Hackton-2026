# Contrato: webhook de WhatsApp y mensajes salientes (C2)

## 1. Propósito

Recibir los mensajes de los clientes en el número de prueba de PAGO FÁCIL, contestarles un mensaje fijo y mandarles el aviso de cobro y la confirmación de pago. Conexión con WhatsApp Cloud API directa con `httpx` (R-1, decisión de Hugo).

## 2. Requisitos

RF-011 a RF-027, RF-053, RF-055, RF-063.

## 3. Configuración (`backend/.env`)

| Variable | Tipo | Para qué |
|---|---|---|
| `WHATSAPP_TOKEN` | secreto | Token **permanente** de un usuario del sistema del portafolio comercial de Meta, con `whatsapp_business_messaging` (QP-7). No el token temporal de la pantalla de prueba, que vence a las 24 horas |
| `WHATSAPP_PHONE_NUMBER_ID` | texto | Id del número que envía |
| `WHATSAPP_VERIFY_TOKEN` | secreto | Token de verificación del webhook |
| `WHATSAPP_APP_SECRET` | secreto | Secreto de la app, para la firma |
| `WHATSAPP_API_BASE_URL` | texto | Por defecto `https://graph.facebook.com/v23.0`; la versión se cambia aquí |
| `WHATSAPP_PLANTILLA_AVISO` | texto | Por defecto `aviso_de_cobro` |
| `WHATSAPP_PLANTILLA_ENLACE` | texto | Por defecto `enlace_de_pago` (QP-6) |
| `WHATSAPP_PLANTILLA_CONFIRMACION` | texto | Por defecto `pago_confirmado` |
| `WHATSAPP_IDIOMA` | texto | Por defecto `es_MX` |

Si falta alguna de las 4 primeras, WhatsApp queda apagado: los cobros al celular siguen funcionando y `whatsapp.aviso` queda en `"no_llego"`. Ninguna se imprime ni se devuelve (RF-053).

## 4. Webhook

### 4.1 `GET /webhooks/whatsapp` (verificación)

| Parámetros | Respuesta |
|---|---|
| `hub.mode=subscribe` y `hub.verify_token` igual al configurado (comparación de tiempo constante) | 200, `text/plain`, el valor de `hub.challenge` (RF-011) |
| Cualquier otro caso, o token sin configurar | 403, sin cuerpo (RF-012) |

### 4.2 `POST /webhooks/whatsapp` (avisos)

1. Se lee el cuerpo crudo. Si `X-Hub-Signature-256` no es `sha256=` + HMAC-SHA256 del cuerpo con `WHATSAPP_APP_SECRET` (`hmac.compare_digest`), 401 sin leer el JSON (RF-013).
2. Por cada mensaje en `entry[].changes[].value.messages[]`:
   - si su `id` (`wamid…`) ya está en `avisos_webhook`, se salta (RF-014, DP-9);
   - el `from` se normaliza a 10 dígitos (R-7); si no se puede, se registra y se salta;
   - se actualiza `contactos_whatsapp.ultimo_mensaje_en` con el `timestamp` del mensaje (RF-016);
   - si ese teléfono ya recibió 20 respuestas en el último minuto, no se contesta (RF-017);
   - solo se miran los primeros 1 000 caracteres del texto (RF-018); el texto no se guarda ni se registra;
   - se contesta el mensaje fijo como texto libre (RF-015).
3. Por cada estado en `value.statuses[]`: si `status = "failed"` y el id del mensaje es un aviso o una confirmación de un cobro, ese campo pasa a `"no_llego"` y la web recibe el evento `whatsapp`. Los demás estados se ignoran.
4. Se responde 200 aunque un mensaje falle al contestarse, para que Meta no reenvíe todo el lote.

| Código | Cuándo |
|---|---|
| 200 | Firma válida (procesado, repetido o sin mensajes) |
| 401 | Firma ausente o no válida |
| 503 | Falla del almacén antes de marcar los mensajes como vistos (Meta reintenta) |

**Mensaje fijo** (RF-015): "Hola. Este número envía los cobros de los negocios que usan PAGO FÁCIL. Si tienes una duda sobre un cobro, escríbele directo al negocio."

## 5. Mensajes salientes

`POST {WHATSAPP_API_BASE_URL}/{WHATSAPP_PHONE_NUMBER_ID}/messages` con `Authorization: Bearer <token>` y `to = "52" + 10 dígitos` (R-7).

### 5.1 Texto libre o plantilla

| Último mensaje del cliente | Se manda | Requisitos |
|---|---|---|
| Hace menos de 24 horas | `type: "text"` | RF-021 |
| Hace 24 horas o más, o nunca escribió | `type: "template"` con la plantilla y el idioma configurados | RF-022 |

### 5.2 Mensajes

| Mensaje | Cuándo | Texto libre | Plantilla y parámetros | Requisitos |
|---|---|---|---|---|
| Aviso de cobro | Push aceptado y casilla marcada | "{negocio} te envió un cobro de {monto} por {concepto}. Acéptalo en la app de tu banco, en CoDi." | `aviso_de_cobro`: negocio, monto, concepto | RF-019, RF-020 |
| Aviso con enlace | Se crea el enlace de un cobro con aviso | "{negocio} te envió un enlace para pagar {monto} por {concepto}: {enlace_url}" | `enlace_de_pago`: negocio, monto, concepto, enlace (QP-6) | RF-027, RF-063 |
| Confirmación | Primer pago del cobro con aviso (DP-8) | "✅ Recibimos tu pago de {monto} en {negocio}. ¡Gracias!" | `pago_confirmado`: monto, negocio | RF-024, RF-026 |
| Respuesta fija | Mensaje entrante | §4.2 | — (siempre dentro de la ventana) | RF-015 |

- `{negocio}` es el nombre del negocio de la cuenta (#24, PR #167); `{monto}` va con formato `$1.50`.
- El concepto y el nombre del negocio ya pasaron el filtro de direcciones al crear el cobro (DP-16).
- Ningún parámetro lleva saltos de línea ni más de 4 espacios seguidos (R-6).

### 5.3 Resultados

| Respuesta de Meta | Aviso o confirmación | Requisitos |
|---|---|---|
| 200 con `messages[0].id` | `"enviado"`; se guarda el id para reconocer un `failed` posterior | — |
| Error, tiempo agotado o WhatsApp sin configurar | `"no_llego"`; el push y el cobro siguen igual | RF-023, RF-025 |
| Error 190 (token vencido o no válido) | `"no_llego"` y un registro de error de configuración, sin el token (QP-7) | RF-053 |

Cada cambio emite el evento `whatsapp` del canal del cobro. El registro lleva el id del cobro, el código de error de Meta y los últimos 4 dígitos; nunca el token ni el texto.

## 6. Salud

`GET /salud` agrega `"whatsapp_configurado": true | false`: `true` solo si las 4 variables de §3 tienen valor (RF-055). Nunca los valores.
