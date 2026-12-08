# Investigación: Spec 007 — Cobro a distancia y WhatsApp

- **Fecha**: 2026-12-06
- **Plan**: [plan.md](plan.md)
- **Fuentes**: [openapi.json de pey](https://docs.pey.mx/openapi.json), [índice de la documentación de pey](https://docs.pey.mx/llms.txt), el código de `main` (5da9236) y la documentación pública de WhatsApp Cloud API de Meta.

Cada sección sigue el formato de spec-kit: **Decisión**, **Por qué** y **Alternativas**.

---

## R-1. Cómo se conecta el backend a WhatsApp (comparativa del principio IX)

**Decisión**: **WhatsApp Cloud API de Meta, llamada directo con `httpx`**, sin SDK ni dependencia nueva. Decisión de Hugo del 2026-12-06 (§9.2 del plan).

| Criterio | A. Cloud API directa (elegida) | B. Twilio | C. Librería no oficial (Baileys u otra) |
|---|---|---|---|
| Costo en la demo | Gratis con el número de prueba | Crédito de prueba; después, cobro por mensaje además del de Meta | Gratis |
| Alta | App en Meta for Developers, número de prueba al instante | Cuenta de Twilio; en el sandbox cada teléfono manda primero "join <código>" | Escanear un QR con un teléfono propio |
| Dependencia nueva | Ninguna (`httpx` ya está) | SDK de Twilio | Librería en Node o Python, fuera del stack |
| Firma del webhook | HMAC-SHA256 del cuerpo con el secreto de la app (`X-Hub-Signature-256`) | Firma propia de Twilio | No hay |
| Plantillas | Las aprueba Meta | Las aprueba Meta, vía Twilio | No hacen falta |
| Términos de Meta | Oficial | Oficial | Prohibido: el número puede ser bloqueado |
| Curva de aprendizaje | Baja | Baja a media | Media, y sin soporte |

**Por qué**: es la opción oficial, sin costo, sin dependencias y con las variables `WHATSAPP_*` ya reservadas en `backend/.env.example:41-44` (#46). Su límite (5 teléfonos de prueba) ya está en la spec.

**Alternativas**: B agrega una cuenta, llaves y costo por un beneficio que no necesitamos. C va contra los términos de Meta y no sirve para un producto real.

---

## R-2. Push CoDi en pey

**Decisión**: `POST /codi/pn` con `amount`, `phoneNumber` (10 dígitos), `concept`, `expiration` (la duración del selector, al menos 360 s), `numRef` y `metadata` con `cobro_id`. Se guarda el `transactionId` que devuelve.

**Hechos** (openapi.json):
- `phoneNumber` tiene el patrón `^[0-9]{10}$`; `amount` es mayor que 0 y hasta 1 000 000; `expiration` tiene mínimo 360 y no tiene máximo documentado.
- La respuesta 200 trae `transactionId` (ULID) y `codiId` (folio de Banxico). Responde 400, 429, 500 y 503 (mantenimiento).
- El aviso `codi.pn.payment_received` trae en la raíz `transactionId`, `amount`, `concept`, `datePaid`, `numRef` y `metadata` ([codi/pn](https://docs.pey.mx/en/docs/webhooks/codi/pn/)). En el aviso, `metadata` lleva datos de pey (`clabe`, `trackingKey`…) y **la `metadata` que mandamos vuelve en `metadata.externalMetadata`** (QP-2).
- `GET /transaction/{id}` devuelve `status` (`PENDING` o `PAID`), `amount`, `amountBreakdown`, `paymentMethod` (`CARD` o `CODI`), `payableType` (`API_CODI_PN`, `PAYMENT_LINK` o `API_CODI_QR`) y `datePaid`.
- pey no documenta cómo cancelar un push ya enviado.

**Por qué**: el `transactionId` de la creación es el mismo del pago, así que sirve para encontrar el cobro cuando llega el aviso y para la consulta de respaldo con `GET /transaction/{id}`. Deduplicar por `transactionId` sigue el principio II sin cambios.

**Alternativas**: buscar el cobro solo por `metadata.externalMetadata.cobro_id`. Se usa como segunda búsqueda (DP-14): encuentra el cobro cuando el aviso llega antes que la respuesta del push o cuando la respuesta fue dudosa (DP-2).

---

## R-3. Enlace de pago de respaldo en pey

**Decisión**: `POST /payment-link/create` con `amount`, `hasTip: false`, `isMultiplePayments: false`, `clientReferenceId` igual al id del cobro, `metadata` con `cobro_id`, y `successUrl` y `backUrl` hacia dos páginas estáticas de PAGO FÁCIL. Solo cuenta el aviso con `status: PAID`.

**Hechos**:
- El enlace no tiene `expiration` ni forma de cerrarse; `POST /payment-link/update` solo cambia el monto mientras está `PENDING`.
- `POST /payment-link/create` **no tiene campo de concepto**: solo `amount`, `successUrl`, `backUrl`, `hasTip`, `clientReferenceId`, `metadata` e `isMultiplePayments`. La respuesta trae `id` y `url`. El concepto viaja en `metadata` y se muestra en la web y en WhatsApp (C-19, QP-5).
- El aviso `payment_link.status_updated` trae `paymentLinkId`, `status` (`PROCESSING`, `PARTIAL` o `PAID`), `clientReferenceId`, `remainingAmount` y `transactions[]` con `transactionId`, `paymentMethod`, `datePaid`, `amount`, `amountBreakdown` (`base`, `tip`, `fee`) y `metadata.externalMetadata` ([status-update](https://docs.pey.mx/en/docs/webhooks/payment-link/status-update/)).
- Con tarjeta, `amount` incluye la comisión: en el ejemplo de pey, base 100 + propina 50 + comisión 3.50 = 153.50.
- `successUrl` y `backUrl` deben usar HTTPS.
- `GET /payment-link/{id}` devuelve `status` y `transactions[]`: sirve de respaldo.

**Por qué**: cumple QA-3 (solo `PAID`, monto base, páginas de regreso) y RF-074 (un pago después del vencimiento es pago tardío). El `transactionId` de cada transacción entra en la misma deduplicación de pagos.

**Alternativas**: cerrar el enlace al vencer cambiándole el monto. Hugo la descartó en la QA (QA-3) por frágil.

---

## R-4. Un solo webhook de pey para los tres tipos de cobro

**Decisión**: el mismo `POST /webhooks/pey` procesa `codi.qr.payment_received` (sin cambios), `codi.pn.payment_received` y `payment_link.status_updated`.

**Hechos**: "An API key can only have one webhook" ([set-up-webhooks](https://docs.pey.mx/en/docs/tutorials/getting-started/set-up-webhooks/)). Hoy el webhook ignora todo evento que no sea de QR y marca su `webhook-id` como visto (`backend/app/main.py:766-769`).

**Por qué**: no hay otra dirección posible. Hay que cambiar el webhook **antes** de crear el primer push real: si llega un aviso de push al código de hoy, se marca como visto y se pierde (riesgo en §11 del plan).

---

## R-5. Firma, verificación y reenvíos del webhook de WhatsApp

**Decisión**:
- Verificación: `GET /webhooks/whatsapp` con `hub.mode=subscribe`, `hub.verify_token` y `hub.challenge`. Si el token coincide (comparación de tiempo constante), responde el `hub.challenge` en texto plano; si no, 403.
- Avisos: `POST /webhooks/whatsapp` solo con `X-Hub-Signature-256: sha256=<hex>` igual al HMAC-SHA256 del cuerpo crudo con `WHATSAPP_APP_SECRET`. Si no coincide, 401 sin leer el cuerpo.
- Reenvíos: cada mensaje entrante trae su id (`wamid…`). Se guarda en la tabla `avisos_webhook` que ya existe, con tipo `whatsapp.mensaje`, como primera barrera.
- Estados de los mensajes que mandamos (`sent`, `delivered`, `read`, `failed`): solo `failed` cambia algo (el aviso o la confirmación pasan a "no llegó").

**Por qué**: es el mecanismo documentado por Meta y se parece al de pey. Reusar `avisos_webhook` evita otra tabla.

**Se confirma en F0** (prueba con el número de prueba real): el formato exacto del cuerpo y que el Funnel de Tailscale entrega los avisos de Meta.

---

## R-6. Ventana de 24 horas y plantillas

**Decisión**:
- Tabla `contactos_whatsapp`: teléfono de 10 dígitos y hora del último mensaje del cliente.
- Al mandar un aviso o una confirmación: si el último mensaje del cliente fue hace menos de 24 horas, se manda texto libre; si no, o si nunca escribió, la plantilla.
- Tres plantillas de utilidad en `es_MX` (la tercera por QP-6):
  - `aviso_de_cobro`: «Hola, {{1}} te envió un cobro de {{2}} por {{3}}. Acéptalo en la app de tu banco, en CoDi.»
  - `enlace_de_pago`: «Hola, {{1}} te envió un enlace para pagar {{2}} por {{3}}: {{4}} ¡Gracias!»
  - `pago_confirmado`: «✅ Recibimos tu pago de {{1}} en {{2}}. ¡Gracias!»
- El token de acceso es el **permanente** de un usuario del sistema del portafolio comercial de Meta, con `whatsapp_business_messaging`. El token temporal de la pantalla de prueba vence a las 24 horas (QP-7). No hace falta la app WhatsApp Business ni verificar la empresa; si Meta no deja crear el usuario del sistema sin verificar, se renueva el temporal a mano (riesgo en §11 del plan).
- Meta no acepta una plantilla que empiece o termine con una variable; por eso `aviso_de_cobro` y `enlace_de_pago` llevan texto fijo antes de `{{1}}` y después de `{{4}}` (TK-3). El orden de los parámetros no cambia.
- Los parámetros de plantilla no aceptan saltos de línea ni más de 4 espacios seguidos. El concepto (40 letras imprimibles, spec 001) y el nombre del negocio (80 letras imprimibles, #167) ya cumplen.

**Por qué**: es la regla de WhatsApp para mensajes que inicia el negocio. Los nombres de plantilla quedan en configuración por si Meta pide cambiarlos.

**Alternativas**: mandar siempre la plantilla. Se descartó: si no se aprueba a tiempo, el plan B de la spec (§7) depende del texto libre dentro de la ventana.

---

## R-7. Formato del número de México en WhatsApp

**Decisión**: hacia Meta, `52` + los 10 dígitos. Al recibir, el `wa_id` puede venir como `52XXXXXXXXXX` o `521XXXXXXXXXX`; se normaliza a 10 dígitos quitando el `52` y, si sobra, el `1`.

**Por qué**: México eliminó el `1` de los celulares en 2019, pero WhatsApp todavía entrega algunos números con él.

**Se confirma en F0** con un teléfono del equipo.

---

## R-8. Topes diarios (QA-2)

**Decisión**:
- **Por cuenta gratuita (5 al día) y por celular (3 al día)**: se cuentan en la base, con los cobros `canal = 'celular'` creados desde el inicio del día en `America/Mexico_City` (`zoneinfo`). Sobreviven a un reinicio.
- **Cuentas por IP (3 al día)**: contador en memoria por IP y día. Se pierde al reiniciar el servidor. Se acepta, para no guardar IPs en la base.
- Una cuenta Premium (`negocios.plan = 'premium'`, ya en la 0006) no tiene el tope por cuenta.

**Por qué**: los dos primeros protegen dinero y a terceros, así que no se pueden reiniciar. Guardar IPs en la base sería un dato personal más, solo para un tope de registros.

**Alternativas**: tabla de IPs con hash. Se descartó: un hash de IPv4 se revierte probando todas las IPs.

---

## R-9. La dirección pública para las páginas de regreso

**Decisión**: `successUrl` y `backUrl` se arman con el primer origen de `WEB_ORIGIN` (`backend/app/config.py:34`), que en la demo es la dirección del túnel con HTTPS: `<origen>/pago-listo.html` y `<origen>/pago-sin-completar.html`. Si ese origen no es HTTPS, crear el enlace responde 503 con un mensaje para el dueño.

**Por qué**: no hace falta otra variable. La web ya la sirve el backend en ese origen (spec 003).

---

## R-10. IA local del corte 3

**Decisión**: **pendiente**. Se decide cuando C2 esté cerrado, junto con las dos dudas del corte 3 (spec, E-5), con su propia comparativa (por ejemplo Ollama frente a un servidor de llama.cpp o un proveedor en la nube). No condiciona C1 ni C2 (spec, §1.2).
