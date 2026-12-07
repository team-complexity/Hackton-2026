# Guía de verificación: 007 Cobro a distancia y WhatsApp

## F0 Trámites con Meta y CoDi

Fecha: 2026-12-06. Hugo la hizo en Meta, con Claude en Chrome para los pasos que no piden contraseña ni secretos. Corresponde al issue `#46`, corte 2.

Esta sección no tiene secretos ni celulares completos. Los valores de `WHATSAPP_TOKEN`, `WHATSAPP_APP_SECRET` y `WHATSAPP_VERIFY_TOKEN` solo están en `backend/.env`. El `WHATSAPP_PHONE_NUMBER_ID` no es secreto, pero tampoco se devuelve en `/salud` (plan §10).

### T001 App de Meta, número de prueba, teléfonos y variables

| Qué | Estado |
|---|---|
| App de Meta | **PAGO FÁCIL**, en modo de desarrollo, dentro del portafolio comercial gratuito *Golden Choice.*. Tiene el caso de uso "Conecta con los clientes a través de WhatsApp". Condiciones de WhatsApp Business y de la Cloud API aceptadas por Hugo el 2026-12-06 |
| Número de prueba | +1 555 639 8764, *Test Number*. `WHATSAPP_PHONE_NUMBER_ID` = `1580116638508240` |
| Cuenta de WhatsApp Business | *Test WhatsApp Account*, identificador `1674340230891445` |
| Destinatarios de prueba | 1 de 5: solo el celular de Hugo, registrado y confirmado por él |
| Usuario del sistema | `pago-facil-bot`, rol Admin, con acceso total a la app y a la cuenta de WhatsApp. Hugo aceptó la política de no discriminación de Meta para crearlo |
| Token | Permanente, del usuario del sistema. No hizo falta verificar la empresa (QP-7) |
| `backend/.env` | Las 4 variables tienen valor: `WHATSAPP_TOKEN` (198 caracteres), `WHATSAPP_PHONE_NUMBER_ID` (16), `WHATSAPP_VERIFY_TOKEN` (64, aleatorio con `openssl rand -hex 32`) y `WHATSAPP_APP_SECRET` (32) |
| `backend/.env.demo` | Las mismas 4 variables, con los mismos valores que `backend/.env` (comparado sin imprimirlos) |

Comprobación del token con Meta, el 2026-12-06. El script lee `backend/.env` sin imprimir el token y muestra solo lo que dice Meta:

- `GET /debug_token`: `is_valid: true`, `type: SYSTEM_USER`, `application: PAGO FÁCIL`, `expires_at: 0` (no vence), `data_access_expires_at: 0`, `scopes: ["whatsapp_business_messaging", "public_profile"]`.
- `GET /1580116638508240?fields=verified_name,display_phone_number,quality_rating`: `Test Number`, `+1 555-639-8764`, `quality_rating: UNKNOWN`. El token ya puede leer el número.

### T002 Plantillas

Las tres se enviaron el 2026-12-06 en `es_MX`, categoría *Servicio* (utilidad), con muestras ficticias. Estado: **En revisión**.

| Plantilla | Texto | Parámetros |
|---|---|---|
| `aviso_de_cobro` | «Hola, {{1}} te envió un cobro de {{2}} por {{3}}. Acéptalo en la app de tu banco, en CoDi.» | negocio, monto, concepto |
| `enlace_de_pago` | «Hola, {{1}} te envió un enlace para pagar {{2}} por {{3}}: {{4}} ¡Gracias!» | negocio, monto, concepto, enlace |
| `pago_confirmado` | «✅ Recibimos tu pago de {{1}} en {{2}}. ¡Gracias!» | monto, negocio |

Meta no acepta una plantilla que empiece o termine con una variable. Por eso dos textos cambiaron respecto de R-6 (TK-3 en `plan.md §14`). Los parámetros y su orden no cambian.

Dónde se ve: Administrador de WhatsApp → Plantillas de mensajes → Administrar plantillas. Si Meta rechaza alguna, aplica el plan B de la spec §7: el cliente escribe "hola" primero y todo va como texto libre.

### T003 CoDi en el celular de prueba

| Qué | Estado |
|---|---|
| Banco | BBVA |
| Celular | El de Hugo, terminado en 8304 |
| CoDi | Hugo confirmó el 2026-12-06 que está activo en la app de BBVA |

Hasta CE-001 (cierre de C1) no se sabe si el push de pey (`POST /codi/pn`) le llega a BBVA como cobro por notificación. Si no llega, se prueba con el banco de otra persona del equipo (`plan.md §11`).

### Prueba de humo del webhook de Meta

No va en F0. Se hace en T051 (F5), en el puerto 8443 del Funnel, cuando exista la ruta `GET/POST /webhooks/whatsapp` (TK-1). Ahí se confirma también el formato del `wa_id` (R-7).

### Revisión

Hugo revisó y aprobó esta sección el 2026-12-06 (T004). F0 queda cerrada. Lo único pendiente es anotar aquí la respuesta de Meta a las tres plantillas.
