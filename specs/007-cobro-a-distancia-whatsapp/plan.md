# Plan: Spec 007 — Cobro a distancia y asistente de WhatsApp para los clientes del negocio

- **Rama**: `feature/135-spec-007-cobro-a-distancia-whatsapp` (documentos); el código va en una rama por issue (§8.1)
- **Fecha**: 2026-12-06
- **Spec**: [spec.md](spec.md), estado: Aprobada el 2026-12-06, con el cambio C-19 aplicado (QP-5); sin cambios C-n a otras specs
- **Estado del plan**: `Aprobado`. Lo redactó Claude el 2026-12-06. La conexión con WhatsApp la decidió Hugo el mismo día (§9.2). La QA del plan (QP-1 a QP-9, §9.3) se decidió y se aplicó el mismo día, y Hugo lo aprobó. Aprobar no autoriza `tasks.md`: se espera a que Hugo lo pida. **Cerrado** el 2026-12-13 con los cortes 1 y 2 entregados y el 3 como limitación aceptada (TK-31).
- **Entrada**: la spec de `specs/007-cobro-a-distancia-whatsapp/spec.md` y las restricciones de Hugo: C1 y C2 primero y C3 en su propia fase al final, sin condicionarlos; stack actual (FastAPI, Python 3.11+, uv, PostgreSQL en Supabase o memoria, pey con `httpx`, web estática sin framework servida por el backend, demo por Tailscale Funnel sin dominio); pruebas primero con pey y Meta simulados y reloj controlado; ningún secreto fuera de `backend/.env`; comparativa de WhatsApp Cloud API (principio IX); entrega el 12 dic.

> **Notas para los comandos de spec-kit.**
> - `[NECESITA ACLARACIÓN: …]` equivale a *NEEDS CLARIFICATION*.
> - Los títulos marcados entre paréntesis (*Technical Context*, *Constitution Check*, *Project Structure*, *Complexity Tracking*) son las secciones que espera `/speckit-plan`.
> - El plan se escribe en español.
> - El plan dice **CÓMO**. Cada pieza cita los RF de la spec que cumple.

---

## 0. Resumen

La spec pide cobrar sin QR en tres cortes. Este plan detalla **C1 y C2**; **C3** queda como una fase final que se planea cuando C2 cierre (§8, DP-12).

**C1 · Cobro a distancia (backend y web):**
- Un endpoint nuevo, `POST /api/cobros/celular`, crea el cobro en el almacén y le pide a pey un push CoDi (`POST /codi/pn`). El cobro guarda `canal = 'celular'`, el celular completo (solo para su uso, QA-6), el `transactionId` del push y el dispositivo del dueño para la notificación (QP-3). Si pey rechaza el push, el cobro se descarta y se ofrece el enlace; si la respuesta es dudosa, el cobro queda *cancelado* para no perder un pago (DP-2, QP-1).
- `POST /api/cobros/{id}/enlace` crea el enlace de respaldo (`POST /payment-link/create`) mientras el cobro está vigente, sin propina y con dos páginas estáticas de regreso.
- El mismo `POST /webhooks/pey` aprende dos eventos más: `codi.pn.payment_received` y `payment_link.status_updated` (solo `PAID`). Todo pago sigue entrando por `RepositorioCobros.registrar_pago`, que ya deduplica por `transactionId` y avisa a la web, la notificación y la bocina.
- La consulta de respaldo y la conciliación eligen la consulta de pey según el canal del cobro.
- Topes diarios (QA-2): 5 cobros a distancia por cuenta gratuita y 3 por celular, contados en la base con un candado en el proceso (DP-15); 3 cuentas nuevas por IP, en memoria. Las cuentas Premium no tienen el primero.
- En la web, "Enviar al celular" vive en la pantalla de cobro junto a "Cobrar". El cobro en espera ocupa el lugar del QR, con su enlace de respaldo, cancelar y nuevo cobro.

**C2 · Cobro por WhatsApp:**
- Un cliente de WhatsApp Cloud API con `httpx` (decisión de Hugo, R-1) manda texto libre o una de tres plantillas según la ventana de 24 horas, con el token permanente de un usuario del sistema de Meta (QP-7).
- Si el cobro lleva aviso por WhatsApp, el concepto y el nombre del negocio no pueden parecer direcciones de internet (DP-16).
- `GET/POST /webhooks/whatsapp` verifica el token y la firma, deduplica por id del mensaje, guarda la hora del último mensaje del cliente y contesta el mensaje fijo.
- Un oyente de `registrar_pago` manda la confirmación por WhatsApp en la transición de pendiente a pagado.
- En la web, la casilla "Avisar también por WhatsApp" y el estado del aviso y de la confirmación.

### 0.1 Hechos del código y de las fuentes

| # | Hecho | Evidencia |
|---|---|---|
| H-1 | Todo pago nuevo pasa por `RepositorioCobros.registrar_pago`: deduplica por `transaccion_id` con un candado por cobro y, después, llama a los oyentes (hoy, el notificador de la spec 005) | `backend/app/cobros.py:307-365`, `backend/app/main.py:335` |
| H-2 | El webhook de pey solo procesa `codi.qr.payment_received` y busca el cobro por `codiQrId`. Cualquier otro tipo se ignora y su `webhook-id` queda marcado como visto | `backend/app/main.py:754-777` |
| H-3 | La consulta de respaldo y la conciliación consultan pey solo con `pagos_del_qr(cobro.codi_qr_id)` | `backend/app/respaldo.py:70-90`, `backend/app/tareas.py:163-171` |
| H-4 | `cobros.codi_qr_id` admite vacío y es único; `expira_en` admite vacío desde la 0004 | `supabase/migraciones/0001_esquema_inicial.sql:63`, `0004_cobros_sin_vencimiento.sql` |
| H-5 | La vista `cobros_con_estado` usa `c.*`: una columna nueva no aparece hasta que la vista se vuelve a crear, como hicieron la 0004 y la 0005 | `supabase/migraciones/0005_notificaciones.sql:70` |
| H-6 | `pagos.transaccion_id` es único en todo el sistema; `Pago.monto_distinto` ya compara el monto base cuando pey lo manda | `0001_esquema_inicial.sql:86`, `backend/app/cobros.py:46-52` |
| H-7 | La cuenta (`Cuenta`) no tiene plan en el código, aunque `negocios.plan` existe en la base con `gratis` por defecto | `backend/app/almacen.py:143-151`, `0006_cuentas_y_sesiones.sql:9` |
| H-8 | El registro y el inicio de sesión comparten un límite de 12 intentos por minuto por IP; no hay tope diario | `backend/app/main.py:396`, `backend/app/main.py:425-428`, `backend/app/main.py:519-542` |
| H-9 | La revisión de `Origin` cubre `POST /api/cobros`, la cancelación y los avisos; no cubriría `/api/cobros/celular` ni `/api/cobros/{id}/enlace` | `backend/app/origen.py:31-40` |
| H-10 | Monto máximo de la demo: $100; concepto: hasta 40 letras imprimibles; duración por defecto: 600 s | `backend/app/config.py:41-43`, `backend/app/main.py:60-61` |
| H-11 | El botón de cobro se llama "Cobrar" y el de monto libre "Monto libre"; la web habla con el backend desde `web/js/servidor.js` | `web/js/vistas.js:121-130`, `web/js/servidor.js:34` |
| H-12 | Las variables `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN` y `WHATSAPP_APP_SECRET` ya están vacías en la plantilla | `backend/.env.example:41-44` |
| H-13 | pey: una API key admite un solo webhook; `POST /codi/pn` exige 10 dígitos y `expiration` ≥ 360; el enlace no vence y su aviso trae `PROCESSING`, `PARTIAL` o `PAID` | research R-2 a R-4 |
| H-14 | La #169 pensaba usar la migración `0007` para las tablas del asistente | issue #169 |
| H-15 | Las pruebas del backend parten en verde: 330 pasan y 50 se omiten | `uv run --directory backend pytest -q` en 5da9236, 2026-12-06 |

---

## 1. Contexto técnico (Technical Context)

- **Lenguaje y versión**: Python 3.11+ en el backend; JavaScript de módulos, sin framework, en la web.
- **Dependencias principales**: FastAPI, `httpx` (pey y WhatsApp), `standardwebhooks` (firma de pey), `hmac` y `hashlib` de la biblioteca estándar (firma de Meta), `zoneinfo` (día de la Ciudad de México), psycopg. **Ninguna dependencia nueva** (R-1).
- **Almacenamiento**: PostgreSQL en Supabase con la migración nueva `0007_cobro_a_distancia.sql`; el almacén en memoria sigue para pruebas y desarrollo.
- **Pruebas**: pytest con pey y Meta simulados (`httpx.MockTransport`) y reloj controlado; Playwright para la web (Chromium y WebKit).
- **Plataforma de destino**: el backend corre en la computadora de la demo, expuesto por Tailscale Funnel (`*.ts.net`, HTTPS válido); la web la sirve el mismo backend.
- **Tipo de proyecto**: servicio web y PWA.
- **Metas de rendimiento**: aviso de pago en la web en menos de 3 s después de que pey confirma (CE-001); respuesta fija de WhatsApp en menos de 5 s (CE-003); confirmación por WhatsApp en menos de 10 s (CE-004).
- **Restricciones**: un solo proceso; llaves de pey y de Meta solo en `backend/.env`; un solo webhook de pey para todos los eventos; el número de prueba de Meta solo escribe a 5 teléfonos.
- **Escala**: un puñado de negocios de demo, decenas de cobros a distancia al día.

---

## 2. Verificación de la constitución (Constitution Check)

*Puerta de paso: se revisó antes de la investigación y otra vez después del diseño (2026-12-06). Sin excepciones.*

| Principio de la constitución | Cómo lo cumple este plan | Estado |
|---|---|---|
| I. El pago se confirma en el servidor | Solo el aviso firmado de pey o la consulta del servidor (`GET /transaction/{id}`, `GET /payment-link/{id}`) registran pagos. Las páginas de regreso del enlace no cambian nada (RF-077, RF-084) | Cumple |
| II. Una orden nunca se ejecuta dos veces | Todo pago entra por `registrar_pago`, que deduplica por `transactionId` (H-1); la confirmación por WhatsApp es un oyente de esa misma transición (RF-026). El `webhook-id` de pey y el id de cada mensaje de Meta son la primera barrera | Cumple |
| III. Los secretos nunca salen del backend | Las 4 llaves de Meta son `SecretStr` en la configuración; `/salud` solo dice si están; nunca van a registros ni respuestas (RF-053) | Cumple |
| IV. Alcance anclado y trabajo documentado | Solo los RF de C1 y C2; C3 se planea después (DP-12). Ningún C-n a otras specs | Cumple |
| V. Pruebas primero, en todo | Cada tarea tiene antes su prueba con pey y Meta simulados y reloj controlado (§7) | Cumple |
| VI. CoDi real, reacción real | Cierres de C1 y C2 con cobros reales de $0.01 por push y por enlace, con reacción en la web (CE-001, CE-002, CE-004) | Cumple |
| VII. Pensado para el mostrador | Todo en la pantalla de cobro, a 320 px, con estados de carga, error y éxito; mensajes para el dueño | Cumple |
| VIII. Un pago no prueba identidad ni entrega | Pago tardío del enlace y del push, monto distinto con monto base, "Pagado dos veces" y fallas de pey cubiertos (spec §4) | Cumple |
| IX. Lo más simple que gane la demo | Sin dependencias nuevas; comparativa de WhatsApp hecha (R-1) y decidida por Hugo; WhatsApp es Premium en el pitch, pero el núcleo ya funciona en la demo | Cumple |
| X. Si no se ve, no existe | Cada llamada a pey y a Meta deja registro con el id del cobro y el `requestId`, sin secretos, sin celular completo y sin texto de mensajes (RF-054) | Cumple |

---

## 3. Estructura del proyecto (Project Structure)

### 3.1 Documentación de esta funcionalidad

```text
specs/007-cobro-a-distancia-whatsapp/
├── spec.md               # Qué y por qué (entrevista y QA incluidas)
├── plan.md               # Este archivo
├── research.md           # R-1 a R-10
├── data-model.md         # Columnas, tablas, estados y validaciones
├── contracts/            # Un contrato por interfaz expuesta
├── quickstart.md         # Comprobación de punta a punta
├── tasks.md              # Lo genera /speckit-tasks
└── verification-guide.md # Se escribe al cerrar cada fase
```

### 3.2 Código fuente (raíz del repositorio)

```text
backend/
├── app/
│   ├── cobros.py            # Cobro: canal, celular, push, enlace, estado de WhatsApp (cambia)
│   ├── pey.py               # crear_push, crear_enlace, pagos_del_cobro (cambia)
│   ├── main.py              # rutas nuevas y webhook de pey con 3 eventos (cambia)
│   ├── a_distancia.py       # crear cobro al celular, enlace y topes (nuevo, C1)
│   ├── topes.py             # topes diarios por cuenta, celular e IP (nuevo, C1)
│   ├── whatsapp.py          # cliente, firma, webhook y mensajero (nuevo, C2)
│   ├── almacen.py           # métodos nuevos en memoria (cambia)
│   ├── almacen_postgres.py  # métodos nuevos en PostgreSQL (cambia)
│   ├── respaldo.py, tareas.py  # consulta según el canal (cambia)
│   ├── origen.py            # Origin en las rutas nuevas (cambia)
│   └── config.py            # variables de WhatsApp (cambia)
└── tests/                   # una prueba por comportamiento (§7)
supabase/migraciones/0007_cobro_a_distancia.sql   # nueva
web/
├── js/a_distancia.js        # celular, espera, enlace y casilla de WhatsApp (nuevo)
├── js/vistas.js, js/app.js, js/servidor.js       # cambian
├── pago-listo.html, pago-sin-completar.html      # páginas de regreso (nuevas)
├── privacidad.html          # política de privacidad para publicar la app de Meta (nueva, C-20)
└── tests/                   # Playwright
```

**Decisión de estructura**: lo nuevo va en módulos propios (`a_distancia.py`, `topes.py`, `whatsapp.py`, `a_distancia.js`) para no crecer `main.py` ni `app.js`, que ya son los más grandes. Solo se tocan los módulos existentes donde el cobro y el pago ya viven.

---

## 4. Módulos y piezas con comportamiento

| Pieza | Responsabilidad | Requisitos |
|---|---|---|
| `0007_cobro_a_distancia.sql` | Columnas nuevas en `cobros` y `pagos`, tabla `contactos_whatsapp`, índices de los topes y la vista `cobros_con_estado` recreada (data-model.md) | RF-005, RF-016, RF-060, RF-082 |
| `Cobro` (cambia) | Campos `canal`, `celular`, `pn_transaccion_id`, `enlace_id`, `enlace_url`, `avisar_whatsapp`, `whatsapp_aviso`, `whatsapp_confirmacion` y los ids de Meta de esos dos mensajes. `publico()` agrega `canal`, `celular_ultimos4`, `enlace_url`, `pagado_dos_veces` y `whatsapp`, **nunca** el celular completo | RF-009, RF-010, RF-061, RF-080, RF-083 |
| `Pago` (cambia) | Campo `metodo` (`CODI` o `CARD`), en `publico()` | RF-060 |
| `Cuenta` (cambia) | Campo `plan`, leído de `negocios.plan`; toda cuenta nueva es `gratis` | RF-070, RF-071 |
| `ClientePey.crear_push` | `POST /codi/pn` con monto, 10 dígitos, concepto, duración, `numRef` y `metadata.cobro_id`. Distingue el rechazo seguro (400) de la respuesta dudosa (tiempo agotado o 500) | RF-001, RF-008, RF-058 |
| `ClientePey.crear_enlace` | `POST /payment-link/create` sin propina, sin pagos parciales, con `clientReferenceId`, `metadata` con el id y el concepto del cobro (pey no tiene campo de concepto, C-19) y páginas de regreso (R-9) | RF-002, RF-059, RF-077, RF-084 |
| `ClientePey.pagos_del_cobro` | Elige la consulta según el canal: `pagos_del_qr` para QR; `GET /transaction/{pn}` y, si hay enlace, `GET /payment-link/{id}` para celular. Devuelve solo pagos `PAID` con monto base y método | RF-007, RF-074, RF-075, RF-076 |
| `a_distancia.py` · `crear_cobro_al_celular` | Valida (monto fijo, 10 dígitos, duración finita, `dispositivo` como `POST /api/cobros`) y, en C2 con `avisar_whatsapp`, que el concepto y el nombre del negocio no parezcan direcciones (DP-16). Con el candado de los topes tomado, cuenta y guarda el cobro (DP-15). Pide el push: si pey lo rechaza (400), descarta el cobro y responde 502 con `puede_usar_enlace: true`; si la respuesta es dudosa, deja el cobro *cancelado* y responde 502 con `puede_usar_enlace: false` (DP-2). Con `respaldo = "enlace"` crea el cobro con su enlace, sin push (DP-13). En C2, si viene `avisar_whatsapp` y el push salió, llama al mensajero | RF-001, RF-003, RF-004, RF-006, RF-008, RF-019, RF-027, RF-062, RF-064, RF-066, RF-067, RF-081 |
| `a_distancia.py` · `crear_enlace` | Solo si el cobro es del negocio, `canal = 'celular'`, vigente y sin enlace (si ya hay, devuelve el mismo). En C2, si el cobro tiene aviso por WhatsApp, manda también el enlace | RF-002, RF-062, RF-063, RF-073 |
| `topes.py` | `TopesDiarios`: cuenta en el almacén los cobros a distancia de hoy (zona `America/Mexico_City`) por cuenta y por celular, con un candado `asyncio.Lock` por celular y después otro por cuenta, ambos tomados al contar y guardar (DP-15); `LimiteDiarioPorIp` en memoria para registros | RF-056, RF-068, RF-069, RF-071, RF-072 |
| Webhook de pey (cambia) | Además de QR: `codi.pn.payment_received` busca el cobro por `transactionId` y, si no aparece, por `metadata.externalMetadata.cobro_id` (DP-14), lo que también encuentra un cobro que quedó *cancelado* por una respuesta dudosa (DP-2); `payment_link.status_updated` busca por `paymentLinkId` o `clientReferenceId` y registra cada transacción solo con `status = PAID`, con `pagado_en` de `transactions[].datePaid`. Los demás estados se anotan sin cambiar nada. La cola de reintentos de la spec 003 guarda el tipo de evento para reintentar los tres | RF-006, RF-007, RF-074, RF-075, RF-076 |
| `respaldo.py`, `tareas.py` (cambian) | Usan `pagos_del_cobro` en vez de `pagos_del_qr` | RF-007 |
| Registro (cambia) | `POST /api/auth/registro` aplica `LimiteDiarioPorIp(3)` además del límite por minuto | RF-069 |
| `origen.py` (cambia) | La revisión de `Origin` cubre `/api/cobros/celular` y `/api/cobros/{id}/enlace` | Seguridad (§10) |
| `whatsapp.py` · `ClienteWhatsApp` | `POST {base}/{phone_number_id}/messages` con texto o plantilla; errores de Meta como `ErrorWhatsApp` con su código, sin el token | RF-019 a RF-025, RF-053 |
| `whatsapp.py` · firma y webhook | Verificación con token en tiempo constante; HMAC-SHA256 del cuerpo crudo; dedupe por id del mensaje en `avisos_webhook`; `contactos_whatsapp` con la hora del último mensaje; tope de 20 mensajes por minuto por teléfono; recorte a 1 000 caracteres; respuesta fija | RF-011 a RF-018 |
| `whatsapp.py` · `MensajeroWhatsApp` | Elige texto libre o plantilla según la ventana de 24 h (`aviso_de_cobro`, `enlace_de_pago` o `pago_confirmado`); marca `whatsapp_aviso` y `whatsapp_confirmacion` (`enviado`, `no_llego`); oyente de `registrar_pago` que confirma solo en el primer pago del cobro. Un error 190 de Meta (token vencido) se registra como error de configuración | RF-020 a RF-026, RF-063 |
| `/salud` (cambia) | Agrega `whatsapp_configurado` (las 4 variables con valor), sin valores | RF-055 |
| `web/js/a_distancia.js` | "Enviar al celular" (desactivado con monto vacío o 0, o con *sin vencimiento*), campo de celular, vista de espera, enlace con copiar y compartir, cancelar, nuevo cobro, mensajes de tope; en C2, la casilla y el estado de WhatsApp | RF-009, RF-057, RF-065, RF-067, RF-078 a RF-081 |
| `web/js/vistas.js`, `app.js` (cambian) | Botón junto a "Cobrar"; "al celular", "Pagado dos veces" y método de pago en cobros anteriores y en la vista pagada | RF-057, RF-060, RF-061, RF-080 |
| `pago-listo.html`, `pago-sin-completar.html` | Páginas estáticas, sin JavaScript, con el texto de RF-077 y RF-084 | RF-077, RF-084 |
| `privacidad.html` | Página estática, sin JavaScript, con la política de privacidad que pide Meta para publicar la app (C-20), en español y debajo en inglés (DF-29, TK-19) | RF-085 |

---

## 5. Contratos

| Contrato | Archivo | Requisitos |
|---|---|---|
| `POST /api/cobros/celular` y campos nuevos del objeto cobro | [contracts/crear-cobro-celular.md](contracts/crear-cobro-celular.md) | RF-001 a RF-010, RF-019, RF-056 a RF-072, RF-080 a RF-083 |
| `POST /api/cobros/{id}/enlace` | [contracts/enlace-de-respaldo.md](contracts/enlace-de-respaldo.md) | RF-002, RF-059, RF-062, RF-063, RF-073 |
| Avisos de pey nuevos en `POST /webhooks/pey` | [contracts/webhook-pey-007.md](contracts/webhook-pey-007.md) | RF-006, RF-007, RF-060, RF-061, RF-074 a RF-076 |
| Páginas de regreso del enlace | [contracts/paginas-de-regreso.md](contracts/paginas-de-regreso.md) | RF-077, RF-084 |
| Tope diario de registros por IP | [contracts/registro-tope-ip.md](contracts/registro-tope-ip.md) | RF-069, RF-070, RF-072 |
| `GET/POST /webhooks/whatsapp` y mensajes salientes | [contracts/webhook-whatsapp.md](contracts/webhook-whatsapp.md) | RF-011 a RF-027, RF-053, RF-055, RF-063 |

---

## 6. Modelo de datos

El detalle va en [data-model.md](data-model.md). Resumen: una sola migración `0007` para C1 y C2 (DP-3) con 10 columnas nuevas en `cobros`, `pagos.metodo`, la tabla `contactos_whatsapp`, dos índices para los topes y la vista recreada. El estado del cobro se sigue calculando igual; "Pagado dos veces" es un cobro al celular con 2 pagos.

---

## 7. Estrategia de pruebas

- **Pruebas primero**: cada tarea tiene antes su prueba, que se ve fallar y después pasa.
- **Pruebas automáticas**: pey y Meta simulados con `httpx.MockTransport`; reloj controlado para vigencias, ventanas de 24 h y cambios de día. Nunca llaman a pey ni a Meta reales.
- **Pruebas reales**: solo con $0.01, con celulares del equipo y con autorización de Hugo en ese momento.
- **Nombres** en español, como el comportamiento.

| Requisito | Prueba | Tipo |
|---|---|---|
| RF-001, RF-058 | `test_un_cobro_al_celular_pide_el_push_a_pey_con_la_duracion_elegida` | Integración |
| RF-003, RF-067 | `test_un_cobro_al_celular_sin_monto_se_rechaza`, `test_enviar_al_celular_se_desactiva_con_monto_vacio` | Integración · web |
| RF-004 | `test_un_celular_que_no_tiene_10_digitos_se_rechaza_sin_llamar_a_pey` | Integración |
| RF-005, RF-083 | `test_otra_cuenta_no_ve_el_cobro_al_celular`, `test_ninguna_respuesta_trae_el_celular_completo` | Integración |
| RF-006, RF-007 | `test_el_aviso_de_un_push_pagado_registra_el_pago_una_vez`, `test_un_aviso_de_push_que_llega_antes_que_la_respuesta_encuentra_el_cobro` (con el ejemplo exacto de la documentación de pey, `metadata.externalMetadata`), `test_el_pago_del_enlace_toma_la_hora_de_la_transaccion`, `test_el_pago_de_un_push_avisa_al_dispositivo_del_dueno`, `test_la_consulta_de_respaldo_encuentra_el_push_pagado`, `test_un_aviso_de_push_con_la_base_caida_se_reintenta` | Integración |
| RF-008, RF-062 | `test_si_pey_rechaza_el_push_no_queda_cobro_y_se_ofrece_el_enlace`, `test_el_respaldo_con_enlace_crea_el_cobro_sin_push`, `test_si_pey_no_contesta_el_push_el_cobro_queda_cancelado_sin_enlace`, `test_el_pago_de_un_push_dudoso_entra_como_pago_tardio` | Integración |
| RF-009, RF-078 a RF-081 | `test_la_vista_de_espera_muestra_monto_y_ultimos_4`, `test_un_cobro_al_celular_vencido_muestra_vencido`, `test_cancelar_un_cobro_al_celular_sigue_registrando_pagos`, `test_cobros_anteriores_marca_al_celular`, `test_sin_vencimiento_desactiva_enviar_al_celular` | Web · integración |
| RF-010, RF-054 | `test_los_registros_no_traen_el_celular_completo` | Unitaria |
| RF-002, RF-059, RF-073 | `test_el_enlace_se_crea_sin_propina_por_el_mismo_monto`, `test_no_se_crea_enlace_de_un_cobro_vencido`, `test_pedir_el_enlace_dos_veces_devuelve_el_mismo` | Integración |
| RF-060 | `test_un_pago_con_tarjeta_guarda_y_muestra_el_metodo` | Integración · web |
| RF-061 | `test_pagar_push_y_enlace_marca_pagado_dos_veces` | Integración · web |
| RF-074 | `test_un_pago_del_enlace_despues_de_vencer_se_registra_como_tardio` | Integración |
| RF-075 | `test_el_aviso_del_enlace_en_proceso_no_cambia_el_cobro` | Integración |
| RF-076 | `test_el_pago_con_comision_se_compara_con_el_monto_base` | Unitaria |
| RF-077, RF-084 | `test_las_paginas_de_regreso_no_cambian_el_cobro` | Integración |
| RF-056, RF-071, RF-072 | `test_el_sexto_cobro_del_dia_de_una_cuenta_gratuita_se_rechaza`, `test_dos_peticiones_simultaneas_al_quinto_cobro_dejan_solo_cinco`, `test_una_cuenta_premium_pasa_del_quinto`, `test_el_tope_se_reinicia_a_medianoche_de_la_ciudad_de_mexico` | Integración |
| RF-068 | `test_el_cuarto_cobro_del_dia_al_mismo_celular_se_rechaza_aunque_sea_otra_cuenta` | Integración |
| RF-069, RF-070 | `test_la_cuarta_cuenta_del_dia_desde_una_ip_se_rechaza`, `test_una_cuenta_nueva_es_gratuita` | Integración |
| RF-011, RF-012 | `test_meta_verifica_el_webhook_con_el_token_correcto`, `test_un_token_incorrecto_se_rechaza` | Integración |
| RF-013 | `test_un_aviso_de_whatsapp_sin_firma_se_rechaza_sin_leerlo` | Integración |
| RF-014 | `test_un_mensaje_reenviado_se_contesta_una_vez` | Integración |
| RF-015, RF-016 | `test_un_mensaje_recibe_la_respuesta_fija`, `test_se_guarda_la_hora_del_ultimo_mensaje` | Integración |
| RF-017, RF-018 | `test_el_mensaje_21_del_minuto_no_se_contesta`, `test_un_mensaje_largo_se_recorta_a_1000` | Unitaria |
| RF-019, RF-065, RF-066 | `test_con_la_casilla_marcada_salen_push_y_aviso`, `test_con_aviso_por_whatsapp_se_rechaza_un_concepto_con_direccion`, `test_con_aviso_por_whatsapp_se_rechaza_un_negocio_con_direccion`, `test_sin_aviso_por_whatsapp_el_concepto_con_punto_se_acepta`, `test_con_la_casilla_desmarcada_solo_sale_el_push`, `test_la_casilla_viene_marcada` | Integración · web |
| RF-020, RF-021, RF-022 | `test_dentro_de_24_horas_el_aviso_es_texto_libre`, `test_fuera_de_24_horas_el_aviso_usa_la_plantilla`, `test_el_mensaje_dice_el_negocio` | Unitaria |
| RF-023 | `test_si_meta_rechaza_el_aviso_el_push_sigue_y_la_web_lo_dice`, `test_un_estado_failed_de_meta_marca_el_aviso_como_no_llego` | Integración · web |
| RF-024, RF-026 | `test_al_pagar_sale_una_sola_confirmacion` | Integración |
| RF-025 | `test_si_la_confirmacion_falla_el_cobro_sigue_pagado_y_se_marca` | Integración |
| RF-027, RF-063 | `test_sin_push_no_sale_aviso_hasta_crear_el_enlace`, `test_el_enlace_de_un_cobro_con_whatsapp_se_manda_por_whatsapp`, `test_fuera_de_24_horas_el_enlace_usa_la_plantilla_enlace_de_pago` | Integración |
| RF-053, RF-055 | `test_salud_dice_si_whatsapp_esta_configurado_sin_valores`, `test_un_token_vencido_de_meta_se_registra_sin_el_token` | Integración |
| CE-001, CE-002, CE-004 | Cobros reales de $0.01 por push, por enlace y con WhatsApp | Manual (cierres F4 y F7) |
| CE-003 | "hola" desde un teléfono registrado, 10 veces | Manual (F7) |

Los RF-028 a RF-052 (C3) no tienen pruebas en este plan: se planean con su fase (DP-12).

---

## 8. Plan de implementación

Implementa Grok por defecto; cualquier agente puede tomar una fase si Hugo lo decide. Claude revisa cada fase. Dueños humanos: Hugo en el servidor y los trámites con pey y Meta, Miguel en la pantalla de cobro (con Leonel de respaldo), Juan como revisor de la migración.

**Fechas que mandan** (QP-8): el desarrollo termina el jueves 10 y el 11 y el 12 son solo para ajustes ([flujo-de-trabajo.md](../../flujo-de-trabajo.md)); la entrega cierra el 12 de diciembre a las 23:59. El viernes 11 queda para el video (#54) y los ajustes. **C1 cierra el miércoles 9 en la mañana y C2 el jueves 10 en la noche.** Si C2 no cierra el jueves, el video muestra C1 y C2 queda escrito como limitación.

| Fase | Corte | Fecha meta | Dueño | Qué | Depende de |
|---|---|---|---|---|---|
| F0 | C2 | dom 6 – lun 7 dic | Hugo (trámites) | App de Meta, número de prueba, teléfonos del equipo registrados, las **tres** plantillas pedidas a Meta (`aviso_de_cobro`, `enlace_de_pago`, `pago_confirmado`, QP-6) y el **token permanente** de un usuario del sistema del portafolio comercial con `whatsapp_business_messaging` (QP-7). Confirmar que un celular del equipo recibe push CoDi de su banco. La prueba de humo del webhook de Meta y del formato del `wa_id` (R-5, R-7) pasó a F5, en el puerto 8443 del Funnel (TK-1) | — (en paralelo con todo) |
| F1 | C1 | lun 7 dic | Hugo · Juan (migración) | Migración `0007`; `Cobro`, `Pago` y `Cuenta` con sus campos; almacén en memoria y en PostgreSQL; `crear_push`, `crear_enlace` y `pagos_del_cobro` en el cliente de pey; webhook de pey con los dos eventos nuevos; consulta de respaldo y conciliación por canal | — |
| F2 | C1 | lun 7 – mar 8 dic | Hugo | `a_distancia.py` y `topes.py` con su candado; `POST /api/cobros/celular` (con `dispositivo`) y `POST /api/cobros/{id}/enlace`; tope de registros por IP; `Origin` en las rutas nuevas; páginas de regreso | F1 |
| F3 | C1 | lun 7 – mar 8 dic | Miguel (Leonel de respaldo) | `a_distancia.js`: botón, celular, vista de espera, enlace, cancelar, mensajes de tope y de push dudoso; marcas en cobros anteriores y en la vista pagada | Contratos de F2 (en paralelo) |
| F4 | C1 | mié 9 dic, mañana | Hugo · Juan (QA) | Cierre de C1: migración en la demo, push real de $0.01 a un celular propio y enlace de respaldo real de $0.01, guía de verificación y PR | F1 a F3 |
| F5 | C2 | mié 9 – jue 10 dic | Hugo | `whatsapp.py` (cliente, firma, webhook, contactos, mensajero y oyente), filtro de direcciones (DP-16), variables nuevas y `/salud` | F0, F4 |
| F6 | C2 | mié 9 – jue 10 dic | Miguel (Leonel de respaldo) | Casilla "Avisar también por WhatsApp", estado del aviso y de la confirmación, "Pagado, sin confirmar al cliente", mensaje del filtro de direcciones | Contrato de F5 (en paralelo) |
| F7 | C2 | jue 10 dic, noche | Hugo · Juan (QA) | Cierre de C2: cobro real de $0.01 con aviso y confirmación por WhatsApp a un teléfono registrado, CE-003, guía y PR | F5, F6 |
| FN | — | vie 11 – sáb 12 dic | Hugo | Viernes 11: video (#54) y ajustes. Sábado 12: cierre de la spec con C1 y C2 (CE comprobados, revisión de seguridad, C3 escrito como limitación aceptada si no entra) | F7 |
| F8+ | C3 | Solo si F7 cerró | Por decidir | Antes de empezar: contestar las 2 dudas del corte 3 como C-n, decidir la IA (R-10), coordinar la migración de #169 (`0008`) y agregar sus fases a este plan con su QA | F7 cerrada |

### 8.1 Ramas y PRs por issue

Una rama por issue, `feature/<número>-<descripcion>`, con `Closes #<número>`:
- `feature/36-cobro-a-distancia`: F1, F2 y F3 (C1). La migración `0007` va aquí, con Juan como revisor.
- `feature/46-canal-whatsapp`: F5 y F6 (C2), con `Refs #48` para la parte del cobro por WhatsApp.

Cada quien une su PR, y Juan y Leonel revisan lo unido.

---

## 9. Decisiones

### 9.1 Decisiones del plan

| # | Decisión | Por qué | Alternativas descartadas |
|---|---|---|---|
| DP-1 | Ruta nueva `POST /api/cobros/celular`, aparte de `POST /api/cobros` | El cobro con QR no se toca; sus pruebas siguen igual. La validación de monto y concepto se reusa | Un campo `canal` en `POST /api/cobros`: mezcla dos flujos y arriesga el que ya funciona |
| DP-2 | El cobro se guarda antes de pedir el push. Si pey lo rechaza (400), se descarta como hoy con el QR (`guardar_nuevo` y `descartar`). Si la respuesta es dudosa (tiempo agotado o 500), el cobro se guarda como *cancelado*: la web dice "Intenta de nuevo" (RF-008), cuenta para los topes y no se ofrece el enlace (QP-1) | Si el aviso de pey llega antes de que termine la respuesta del push, el cobro ya existe. Con una respuesta dudosa el push pudo llegar al cliente: si paga, el pago entra como pago tardío en vez de perderse (principio VIII). Sin enlace, no se abre un segundo cobro pagable | Pedir el push primero: un aviso rápido no encontraría el cobro. Borrar siempre: un pago real quedaría fuera del sistema (QP-1) |
| DP-3 | Una sola migración `0007` para C1 y C2 | Las columnas de WhatsApp no estorban si C2 no llega, y se evita otra migración en la recta final | Una migración por corte: más pasos en la demo sin beneficio |
| DP-4 | La migración `0007` es de esta spec; la #169 pasa a `0008` o la siguiente libre | C1 la necesita esta semana; #169 es del corte 3 (H-14) | Esperar a #169: bloquearía C1 |
| DP-5 | "Pagado dos veces" = cobro al celular con 2 pagos | El push y el enlace (sin pagos parciales) se pagan cada uno una sola vez; dos pagos solo ocurren si se pagaron los dos | Guardar de qué medio vino cada pago: más columnas por un caso raro |
| DP-6 | El webhook de pey cambia en F1, antes del primer push real | Hoy un aviso de push se marcaría como visto y se perdería (H-2, R-4) | — |
| DP-7 | Los topes por cuenta y por celular se cuentan en la base; el de IP, en memoria (R-8) | Los dos primeros protegen dinero y a terceros; guardar IPs sería un dato personal más | Todo en memoria: un reinicio borraría los topes |
| DP-8 | La confirmación por WhatsApp sale solo en el primer pago del cobro | Es la transición de pendiente a pagado (RF-026). Un segundo pago ("Pagado dos veces") no manda otra confirmación | Una confirmación por pago: el cliente recibiría dos |
| DP-9 | El id de cada mensaje de Meta se guarda en `avisos_webhook` con tipo `whatsapp.mensaje` | Es la misma barrera de reenvíos que pey, sin tabla nueva | Una tabla aparte: duplica lógica |
| DP-10 | Las páginas de regreso son HTML estático sin JavaScript en `web/` | No necesitan datos ni sesión; la CSP no cambia | Una ruta del backend: más código por un texto fijo |
| DP-11 | El celular completo vive en `cobros.celular` y en `contactos_whatsapp`; `publico()` solo da los últimos 4 | Cumple QA-6; el celular hace falta para la confirmación y la ventana | Cifrarlo en la base: más trabajo y la llave viviría en el mismo servidor |
| DP-12 | C3 no se detalla en este plan: se agrega como fases nuevas cuando C2 cierre, después de contestar sus dudas (spec E-5) y decidir la IA (R-10) | Hugo pidió que C3 no condicione a C1 y C2 | Planearlo hoy: decisiones sobre algo que quizá no se construya |
| DP-13 | Si pey **rechaza** el push (400), el cobro se descarta (RF-008) y la web ofrece el enlace: vuelve a llamar a `POST /api/cobros/celular` con los mismos datos y `respaldo = "enlace"`, que crea el cobro con su enlace y sin push. Con una respuesta dudosa no se ofrece (DP-2) | Cumple RF-008 (no queda un cobro a medias) y RF-062 (enlace por el mismo monto). Los topes se aplican igual. La web solo lo ofrece después del 502 con `puede_usar_enlace: true`, así el push siempre va primero (RF-064) | Dejar el cobro guardado sin push para pedirle el enlace después: contradice RF-008. Una ficha temporal que pruebe el push fallido: más estado por un abuso que los topes ya limitan |
| DP-14 | El aviso de push se busca por `transactionId` y, si no aparece, por `metadata.externalMetadata.cobro_id`: pey devuelve ahí la `metadata` que le mandamos (QP-2) | El cobro se guarda antes de pedir el push (DP-2), pero su `transactionId` llega con la respuesta de pey; un aviso muy rápido, o el de un push dudoso, no lo encontraría | Solo por `transactionId`: el aviso se marcaría como visto y el pago quedaría fuera |
| DP-15 | Los topes por cuenta y por celular se revisan dentro de un candado `asyncio.Lock` por celular y otro por cuenta, tomados siempre en ese orden, que cubre contar y guardar (QP-4) | El servidor es un solo proceso (§1): un candado en memoria basta para que dos peticiones simultáneas no pasen las dos el quinto cobro | Candado en la base: aguanta varios procesos, pero repite la lógica en el almacén en memoria y lleva más trabajo |
| DP-16 | Si el cobro lleva `avisar_whatsapp`, se rechaza con 422 el concepto o el nombre del negocio que coincida, sin distinguir mayúsculas, con `https?://`, `www\.` o `\b[a-z0-9-]+\.[a-z]{2,}\b` (un dominio como `algo.com` o `bit.ly`) (QP-9, decisión de Hugo) | Evita que alguien use el número de PAGO FÁCIL para mandar direcciones de pesca. "1.5 kg" o "S.A." no coinciden porque después del punto no hay dos letras | Aceptarlo como limitación de la demo: Hugo prefirió filtrar ya. Filtrar siempre, también sin WhatsApp: el QR no manda texto a nadie |

### 9.2 Decisiones de Hugo

- **2026-12-06 · Conexión con WhatsApp (R-1):** WhatsApp Cloud API directa con `httpx`, frente a Twilio y a librerías no oficiales.

### 9.3 Revisión QA del plan

QA en una sola pasada del 2026-12-06 (Claude), con los 9 hallazgos decididos por Hugo el mismo día (8 aceptados y QP-9 cambiado). **Aplicados el 2026-12-06** al plan, a sus anexos y, por C-19, a la spec. Lo que aparezca después va como DP-n o TK-n.

| # | Tipo | Hallazgo | Requisitos | Recomendación | Decisión |
|---|---|---|---|---|---|
| QP-1 | Caso límite | Si `POST /codi/pn` se agota por tiempo o responde 500, no se sabe si el push salió. DP-2 descarta el cobro; si el push sí llegó y el cliente lo paga, el aviso no encuentra cobro, se marca como visto y responde 200 (`backend/app/main.py:774-777`): **el pago queda fuera del sistema**. Con el QR no pasa porque el cliente nunca ve un QR que no se mostró; el push sí le llega al teléfono | RF-006, RF-008, RF-062, principio VIII | Separar la falla segura de la dudosa. **400 de pey** (rechazo seguro): se descarta como hoy. **Tiempo agotado o 500**: el cobro se guarda como *cancelado* (no se muestra en espera, la web dice "Intenta de nuevo" como pide RF-008) y cuenta para los topes; si el pago llega, el aviso lo encuentra por su `cobro_id` (QP-2) y entra como pago tardío con notificación. En ese caso no se ofrece el enlace (`puede_usar_enlace: false`), para no abrir un segundo cobro pagable | **Aceptada** (Hugo, 2026-12-06): con 400 de pey se descarta; con tiempo agotado o 500 se guarda como *cancelado*, cuenta para los topes y no se ofrece el enlace. |
| QP-2 | API de pey | En los avisos de pey, `metadata` trae datos de pey (`clabe`, `trackingKey`…) y lo que nosotros mandamos vuelve en **`metadata.externalMetadata`** ([codi/pn](https://docs.pey.mx/en/docs/webhooks/codi/pn/), [status-update](https://docs.pey.mx/en/docs/webhooks/payment-link/status-update/)). DP-14 y [webhook-pey-007.md](contracts/webhook-pey-007.md) buscan `metadata.cobro_id`, que nunca llega. Además, el contrato no dice de dónde sale la hora de un pago del enlace: viene en `transactions[].datePaid` | DP-14, RF-006, RF-007 | Corregir DP-14, R-2 y el contrato: buscar `metadata.externalMetadata.cobro_id`, y tomar `pagado_en` de `transactions[].datePaid`. Una prueba con el ejemplo exacto de la documentación de pey | **Aceptada** (Hugo, 2026-12-06): `metadata.externalMetadata.cobro_id` y `transactions[].datePaid`, con prueba sobre el ejemplo de pey. |
| QP-3 | Hueco | `POST /api/cobros` recibe `dispositivo` y guarda su hash, y la notificación de la spec 005 solo sale si el cobro tiene `dispositivo_hash` (`backend/app/main.py:597-612`, `backend/app/notificaciones.py:171`). El contrato de `POST /api/cobros/celular` no lo recibe: un cobro al celular pagado **no mandaría la notificación ni la bocina** al teléfono del dueño | RF-006, spec 005 | Agregar `dispositivo` al contrato de `POST /api/cobros/celular` con la misma validación y hash que `POST /api/cobros`, y una prueba de que el pago de un push manda la notificación | **Aceptada** (Hugo, 2026-12-06): `dispositivo` en `POST /api/cobros/celular`, igual que en `POST /api/cobros`. |
| QP-4 | Seguridad | Los topes cuentan y después guardan. Dos peticiones al mismo tiempo pueden contar 4 y guardar las dos, y la cuenta queda con 6 cobros en el día. Lo mismo con el tope por celular | RF-056, RF-068, CE-011 | Un candado en el proceso (el servidor es un solo proceso, §1) por cuenta y por celular, que cubra contar y guardar. Prueba con dos peticiones simultáneas al quinto cobro | **Aceptada** (Hugo, 2026-12-06): candado en el proceso por cuenta y por celular. |
| QP-5 | API de pey | `POST /payment-link/create` **no tiene campo de concepto** (openapi: `amount`, `successUrl`, `backUrl`, `hasTip`, `clientReferenceId`, `metadata`, `isMultiplePayments`). RF-002, RF-062 y la Historia 1 (escenario 3) prometen un enlace "por el mismo monto y concepto"; la página de pey solo mostrará el monto | RF-002, RF-062 | Cambio **C-19** a esta spec: el enlace es por el mismo monto; el concepto se muestra en la web y en el mensaje de WhatsApp, y viaja en `metadata` para el registro. RF-002, RF-062 y la Historia 1 escenario 3 se reescriben así | **Aceptada** (Hugo, 2026-12-06): cambio C-19 a esta spec, *Aprobado · sin aplicar*. |
| QP-6 | Hueco | Fuera de la ventana de 24 horas, el enlace se manda con la plantilla `aviso_de_cobro` ([webhook-whatsapp.md](contracts/webhook-whatsapp.md) §5.2), cuyo texto fijo dice "Acéptalo en la app de tu banco, en CoDi". El cliente leería que acepte un push que nunca le llegó | RF-063, RF-022 | Una tercera plantilla de utilidad, `enlace_de_pago` («{{1}} te envió un enlace para pagar {{2}} por {{3}}: {{4}}»), pedida en F0 junto con las otras dos. Si Meta no la aprueba a tiempo, el enlace por WhatsApp solo sale dentro de la ventana y la web dice que no llegó | **Aceptada** (Hugo, 2026-12-06): tercera plantilla `enlace_de_pago` en F0; si no se aprueba, el enlace solo sale dentro de la ventana. |
| QP-7 | Dependencia externa | El token de acceso que da la pantalla de prueba de WhatsApp en Meta **vence a las 24 horas**. Si `WHATSAPP_TOKEN` es ese, C2 deja de funcionar a mitad de la evaluación (12 a 14 dic) y nada lo avisa: `/salud` solo dice si la variable tiene valor | RF-053, RF-055, CE-004 | En F0, Hugo crea un usuario del sistema en el portafolio comercial de Meta con permiso `whatsapp_business_messaging` y usa su token permanente. Si Meta responde token vencido (código 190), se registra como error de configuración | **Aceptada** (Hugo, 2026-12-06), después de aclarar que no hace falta WhatsApp Business ni verificar la empresa: token permanente de un usuario del sistema en F0; si Meta no lo permite sin verificar, se renueva a mano y queda como riesgo. |
| QP-8 | Construibilidad | El calendario del equipo dice que **el desarrollo termina el jueves 10** y el 11 y el 12 son solo para ajustes ([flujo-de-trabajo.md:16](../../flujo-de-trabajo.md)), y Hugo también tiene en S4 la revisión de seguridad (#52), la descripción (#53), el video (#54) y la postulación (#56). El plan cierra C2 el viernes 11 (F7) y no deja hueco para el video, que debe mostrar el flujo completo. Además, §8 dice que C1 cierra antes del 10 "por la postulación", pero la postulación es de integrantes (#56), no de código | §8, CE-001 a CE-005 | Recorrer las fechas: C1 de F1 a F3 lun 7–mar 8 y F4 mié 9 en la mañana; C2 F5 y F6 mié 9–jue 10 y F7 jue 10 en la noche. Viernes 11: video (#54) y ajustes. Sábado 12: FN. Si C2 no cierra el jueves, el video muestra C1 y C2 queda como limitación | **Aceptada** (Hugo, 2026-12-06): C1 cierra el miércoles 9 en la mañana, C2 el jueves 10 en la noche; viernes 11 video y ajustes; sábado 12 FN. |
| QP-9 | Seguridad | El concepto (40 letras) y el nombre del negocio (80) van tal cual en los mensajes que salen del número de PAGO FÁCIL. Cualquiera que abra una cuenta podría escribir una dirección ("paga en bit.ly/…") y usar nuestro número para pescar datos. En la demo solo llega a los 5 teléfonos registrados | RF-019, RF-020, §10 | Limitación aceptada para la demo, escrita en §10 y §11: con el número de prueba solo llega a teléfonos del equipo. Antes de un número real, se filtran direcciones en el concepto y el nombre | **Cambiada** (Hugo, 2026-12-06): filtrar ya. Si el cobro lleva aviso por WhatsApp, se rechazan el concepto y el nombre del negocio que parezcan direcciones (`http`, `www`, `bit.ly` o un dominio como `algo.com`), con un mensaje para el dueño. El detalle de la regla va como DP al aplicar. |

**Bloques de la pasada:**

1. **Coherencia interna**: los 59 RF de C1 y C2 tienen pieza, contrato o prueba (comprobado con un script); los RF-028 a RF-052 quedan para la fase del C3 (DP-12). Los DP-1 a DP-14, R-1 a R-10, H-1 a H-15, E y QA citados existen. La verificación de la constitución está completa y usa los nombres de sus 10 principios. Sin `[NECESITA ACLARACIÓN]` en C1 y C2. Siguiente `C-n` libre: C-19 (QP-5).
2. **Otras specs, el plan del hackathon y las reglas**: spec 001 (monto, concepto, cancelación, monto distinto), 002 (cobros anteriores), 004 (duración) y 005 (dispositivo: QP-3). "Spec 006" no existe: las cuentas son de #24, PR #167 (errata). Calendario y entregables: QP-8. Reglas: cobro CoDi real con reacción (F4), llave solo en el servidor, sin reventa. Issues: #36 (enlace y push con reacción) y #46 (hola, respuesta, firma, tokens) quedan cubiertos por CE-001 a CE-005; #48 es casi todo del C3.
3. **Código**: rutas, módulos y líneas de §0.1 comprobados en `main` (c2c6bed). La notificación depende de `dispositivo_hash` (QP-3); un aviso de cobro desconocido se marca como visto (QP-1); no hay ruta que liste cobros: la web guarda su lista y pide cada cobro (errata). El comando de migraciones lee la carpeta, así que la `0007` entra sola. Pruebas: 330 pasan y 50 se omiten.
4. **API de pey**: `POST /codi/pn` sí tiene `concept`, `numRef` de hasta 7 dígitos, `expiration` desde 360 y `bankAccountId` (no se usa); el enlace no tiene concepto (QP-5) y devuelve `id` y `url`; los avisos traen los campos en la raíz y nuestra `metadata` en `externalMetadata` (QP-2); `GET /transaction/{id}` y `GET /payment-link/{id}` sirven de respaldo. Un 429 de pey en el push no tiene mensaje en el contrato (errata).
5. **Fuentes y dependencias externas**: F0 tiene dueño (Hugo) para el celular con CoDi, la app de Meta, el número, los teléfonos y las plantillas; faltaban la tercera plantilla (QP-6) y el token permanente (QP-7). Con pey caído o en mantenimiento aplica RF-008; con el webhook caído, la consulta de respaldo.
6. **Ambigüedades y casos límite**: monto vacío, 0 y máximo; celular con espacios, guiones o `+52`; aviso repetido, tardío, de cobro desconocido y antes de la respuesta (DP-14, QP-1, QP-2); falla dudosa de pey (QP-1); dos peticiones a la vez (QP-4); reinicio del servidor (topes en la base; el de IP se pierde, aceptado en R-8); 320 px, zoom y lector de pantalla se heredan de la spec 002 y entran en F3.
7. **Seguridad y rendimiento**: secretos como `SecretStr` y fuera de `/salud`; firmas de pey y de Meta en tiempo constante; entradas acotadas; topes (QP-4); el texto del dueño en WhatsApp (QP-9). Tiempos medibles en CE-001, CE-003 y CE-004.
8. **Construibilidad y reparto**: con 6 días, C1 y C2 caben si se recorren las fechas (QP-8). Dependencias: F3 y F6 en paralelo con su contrato; F5 depende de F0. Reparto: Hugo (servidor y trámites), Miguel con Leonel de respaldo (web), Juan (migración y QA); Grok implementa por defecto.

**Erratas (sin efecto en el comportamiento; corregidas el 2026-12-06):**

1. Los contratos citan una "spec 006" que no existe: son las cuentas de negocio de #24 (PR #167).
2. [crear-cobro-celular.md](contracts/crear-cobro-celular.md) §6 dice que "la lista de cobros anteriores" devuelve el objeto: no hay ruta de lista; la web guarda sus cobros y pide cada uno con `GET /api/cobros/{id}`.
3. La confirmación por WhatsApp de [webhook-whatsapp.md](contracts/webhook-whatsapp.md) §5.2 no lleva el "✅" de la Historia 3.
4. Falta en [crear-cobro-celular.md](contracts/crear-cobro-celular.md) §5 el 429 de pey en el push: "pey está ocupado. Intenta de nuevo en un minuto.", con `puede_usar_enlace: false`.
5. [data-model.md](data-model.md) no tiene índice para buscar `whatsapp_aviso_id` y `whatsapp_confirmacion_id` cuando llega un estado `failed` de Meta.

---

## 10. Seguridad

- **Secretos**: `WHATSAPP_TOKEN`, `WHATSAPP_APP_SECRET` y `WHATSAPP_VERIFY_TOKEN` son `SecretStr`; `WHATSAPP_PHONE_NUMBER_ID` no es secreto, pero tampoco se devuelve. `/salud` solo dice `whatsapp_configurado`. Una prueba revisa que ningún registro ni respuesta contenga esos valores.
- **Firma de webhooks**: pey con Standard Webhooks (sin cambios). Meta con HMAC-SHA256 del cuerpo crudo y `hmac.compare_digest`; sin firma válida, 401 antes de leer el JSON. La verificación del token también es de tiempo constante.
- **Entradas**: monto fijo mayor que 0 y hasta el máximo de la demo; concepto de la spec 001; celular de exactamente 10 dígitos (se quitan espacios y guiones, no se acepta `+52`); duración entre 360 y 86 400 s; `dispositivo` con la validación de la spec 005; mensajes de WhatsApp recortados a 1 000 caracteres y tratados como texto.
- **Texto del dueño en WhatsApp**: con aviso por WhatsApp, el concepto y el nombre del negocio no pueden parecer direcciones de internet (DP-16, QP-9).
- **Token de Meta**: permanente, de un usuario del sistema (QP-7); un token vencido (código 190) se registra como error de configuración, sin el token.
- **Abuso de la demo pública**: sesión obligatoria en las rutas nuevas; `Origin` revisado; topes diarios de QA-2 además del límite por IP de la spec 001; 20 mensajes de WhatsApp por minuto por teléfono; el número de prueba de Meta solo escribe a 5 teléfonos.
- **Datos personales**: celular completo solo para su cobro (QA-6), nunca en registros (se registran los últimos 4); el texto de los mensajes de los clientes no se guarda ni se registra.

---

## 11. Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Llega un aviso de push al código de hoy | Se marca como visto y el pago se pierde (H-2) | DP-6: el webhook cambia en F1, antes de cualquier push real |
| El celular de prueba no tiene activados los cobros por notificación de CoDi | No se puede cerrar C1 (CE-001) | F0 lo confirma el lunes 7; si falla, se prueba con otro banco del equipo |
| Meta tarda en aprobar las plantillas | El aviso o el enlace fuera de la ventana no salen | Plan B de la spec §7: el cliente escribe "hola" primero y todo va como texto libre |
| El Funnel no entrega los avisos de Meta o el `wa_id` viene en otro formato | C2 no funciona | F0 lo prueba antes de escribir código de C2 |
| Se acaba el tiempo | C2 no llega | C1 cierra el 9 en la mañana y C2 el 10 en la noche (QP-8); si C2 no llega, el video muestra C1. C3 ya está fuera del camino crítico |
| El token de Meta vence | C2 deja de funcionar durante la evaluación | Token permanente de un usuario del sistema (QP-7); si Meta no lo deja crear sin verificar la empresa, Hugo lo renueva a mano cada día del 10 al 14 |
| pey no contesta al crear el push | El push pudo salir sin cobro guardado | DP-2: el cobro queda *cancelado* y un pago posterior entra como pago tardío (QP-1) |
| pey responde 503 (mantenimiento) en `/codi/pn` | No sale el push | RF-008: mensaje "Intenta de nuevo"; el dueño puede cobrar con QR |
| Choque de migraciones con #169 | Dos `0007` | DP-4: avisar a jesusvasquezjr3 que use `0008` |

---

## 12. Seguimiento de complejidad (Complexity Tracking)

Sin excepciones a la constitución.

---

## 13. Aprobación

- [x] Plan revisado con `/qa-spec 007 plan` y todos los hallazgos QP decididos (QP-1 a QP-9) y aplicados, con sus erratas.
- [x] Aprobado por Hugo el 2026-12-06. Aprobar no autoriza a empezar `tasks.md`: se espera a que Hugo lo pida.

---

## 14. Registro de implementación

| # | Fecha | Qué | Por qué | Afecta |
|---|---|---|---|---|
| TK-1 | 2026-12-06 | La prueba de humo real con Meta pasa de F0 a F5 (T051) y corre en el puerto 8443 del mismo Funnel, con el servidor de desarrollo; en F7 el webhook de Meta vuelve a la demo (T056) | En F0 todavía no existe el webhook de WhatsApp, y la demo pública del 443 no debe servir código sin unir (QT-3 de la QA de tasks) | §8 (F0 y F5), `tasks.md` T051 y T056 |
| TK-2 | 2026-12-06 | La ruta de creación de QR pide a `Cobro.publico()` el objeto con los campos originales | La ruta ya comparte el serializador. La prueba del contrato detectó que ampliar el objeto también cambiaba la respuesta de `POST /api/cobros`, que debe conservar sus campos según DP-1 | §4 (`Cobro`), T012 y `contracts/crear-cobro-celular.md` §6 |
| TK-3 | 2026-12-06 | Las plantillas `aviso_de_cobro` y `enlace_de_pago` empiezan con «Hola,» y `enlace_de_pago` termina con «¡Gracias!» (R-6 y T002). `pago_confirmado` queda igual. Las tres se enviaron a revisión de Meta en `es_MX`, categoría de utilidad | Meta rechaza una plantilla que empiece o termine con una variable («Las variables no pueden estar al principio ni al final de la plantilla»). Los parámetros y su orden no cambian, así que el código de F5 tampoco | `research.md` R-6, `tasks.md` T002. Los textos libres de `contracts/webhook-whatsapp.md` §5 no cambian |
| TK-4 | 2026-12-06 | Tres pruebas más en T009 (`backend/tests/test_aviso_pey_a_distancia.py`): monto inválido en una transacción del enlace; la búsqueda por `metadata.externalMetadata.cobro_id` no encuentra un cobro QR ni uno con otro push; una referencia que no coincide con el cobro encontrado por el id de pey deja una advertencia y el pago se registra igual | La revisión de F1 encontró tres reglas del contrato sin prueba, y T015 se implementa guiado por esas pruebas | `tasks.md` T009, `contracts/webhook-pey-007.md` §3 |
| TK-5 | 2026-12-06 | T016 conecta el respaldo y la conciliación por canal en F1. La selección del almacén incluye los cobros al celular con push o enlace vinculado | El latido filtraba por `codi_qr_id`. Sin ampliar la selección en memoria y en PostgreSQL, el cambio de cliente nunca llegaba a consultar cobros al celular | §8 (F1 y F2), T016, contrato `webhook-pey-007.md` §5 |
| TK-6 | 2026-12-06 | Se toma el candado del celular y después el de la cuenta. Los dos protegen el conteo y el guardado | T023 y el contrato fijan ese orden. La tabla de módulos y DP-15 lo tenían invertido | §4 (`topes.py`), DP-15, T023, `contracts/crear-cobro-celular.md` §4 |
| TK-7 | 2026-12-06 | Un push rechazado con 4xx se descarta y no cuenta para los topes. Solo un rechazo del push (400 y los demás 4xx) responde 502 con `puede_usar_enlace: true`. Con la llave rechazada (401, 403) o pey ocupado (429) responde `false`, con sus mensajes, como dice el contrato. El 503 de mantenimiento descarta el cobro y conserva su mensaje | Codex ofrecía el enlace en todos los 4xx porque así lo pedía el prompt de F2. La revisión de Claude (2026-12-07) lo corrigió al contrato: con la llave rechazada o pey ocupado, el enlace fallaría igual | DP-2, QP-1, T018, T024, `contracts/crear-cobro-celular.md` §5 |
| TK-8 | 2026-12-06 | Los dos POST nuevos pasan por el filtro común de `Origin` (`OrigenEnPosts`, 403) y después revisan la sesión (401), los dos antes de leer el cuerpo. El POST de enlace verifica que el cobro siga pendiente antes de devolver un enlace que ya existe | Codex revisaba primero la sesión porque así lo pedía el prompt de F2, y eso sacaba las dos rutas del filtro común. La revisión de Claude (2026-12-07) devolvió el orden del contrato §4. Revisar el estado antes del enlace existente aplica RF-073: pasada la espera ya no se entrega enlace | RF-073, T020, T022, T025, `contracts/crear-cobro-celular.md` §4 y `contracts/enlace-de-respaldo.md` §4 |
| TK-9 | 2026-12-06 | `validacion_cobros.py` reúne los validadores compartidos de QR y celular. El registro aplica los dos límites antes de leer el cuerpo y reutiliza el esquema de `RegistroEntrada` | El módulo de celular necesita las mismas reglas de concepto, monto, duración y dispositivo. FastAPI validaba el registro antes de entrar a la función que aplica el límite por minuto | DP-1, QP-3, T024 a T026, `contracts/registro-tope-ip.md` §3 |
| TK-10 | 2026-12-07 | Textos nuevos de F3, aprobados por Hugo el 2026-12-07. El formulario muestra «Celular», «Enviar cobro» y «Enviando…». En la espera aparecen «Cobro en espera» y «Celular terminado en {últimos 4}». El respaldo usa «Creando enlace…», «Enlace de pago», «Copiar enlace», «Compartir enlace», «Enlace copiado.» y «Copia el enlace seleccionado.». El vencimiento se titula «Cobro vencido» y los métodos dicen «CoDi» y «Tarjeta». | Nombran los controles, estados y métodos donde la spec no fija un texto. «Crear enlace de pago» sigue [quickstart.md](quickstart.md) §3.2. Los dos POST nuevos muestran el `detail` del servidor. | RF-002, RF-009, RF-057, RF-060, RF-062, RF-078, T032, T033 |
| TK-11 | 2026-12-07 | `web/index.html` precarga `js/a_distancia.js` como módulo externo. | La suite completa detectó que el módulo nuevo faltaba en la lista de precarga. Se conserva la carga en una sola vuelta que verifica `test_la_pagina_precarga_todos_sus_modulos_en_una_sola_vuelta`. | T033, T034 |
| TK-12 | 2026-12-07 | Tres intentos de T037 en la demo, el mismo día y con autorización de Hugo. En el primero: pey aceptó el push de $0.01 a un celular BBVA del equipo (`POST /codi/pn` 201) y `GET /transaction/{id}` lo dejó en `PENDING`, pero a BBVA no le llegó la solicitud de cobro. El cobro venció sin pago y sin aviso de pey. Los otros dos dieron lo mismo y ese celular llegó al tope diario. Siguiente paso: repetir el push con el banco de otra persona del equipo | Es el riesgo de §11 "El celular de prueba no tiene activados los cobros por notificación de CoDi". pey solo dice `PENDING`: no informa si el banco entregó la solicitud | T003, T037, CE-001, §11 |
| TK-13 | 2026-12-07 | T039 deja pendientes en la demo los casos de cancelar y vencer un cobro al celular, el pago tardío y la notificación con la web cerrada. pey rechazó el push al celular ficticio `0000004321` y el celular de Hugo llegó al tope diario | Sin un celular que reciba el push no se puede crear un cobro al celular que quede en espera. La lógica es la del QR y la cubren T018 y T030 | T039, T037, RF-078, RF-079 |
| TK-14 | 2026-12-08 | C1 se cierra sin CE-001 ni CE-002 comprobados con dinero real. T037 y T038 quedan abiertas como límite de pey y se reintentan con otro banco en F7 (T057) | Cinco push en dos días y un enlace pagado con CoDi: pey los aceptó y los dejó en `PENDING`, pero ninguno llegó a BBVA (TK-12). Todo lo de nuestro lado está probado en la demo y en las pruebas automáticas. Hugo decidió no frenar C2 (QT-4) | T037, T038, T041, CE-001, CE-002, QT-4 |
| TK-15 | 2026-12-08 | El tope de WhatsApp cuenta cada mensaje válido y nuevo antes del intento de respuesta. Un intento que falla también ocupa uno de los 20 lugares del minuto | RF-017 fija el tope a partir de los mensajes que manda el cliente. El contrato §4.2 lo expresa como respuestas recibidas. Se aplicó RF-017 como fuente prioritaria | T049, RF-017, `contracts/webhook-whatsapp.md` §4.2 |
| TK-16 | 2026-12-08 | La llamada a Meta tiene un límite total de 3 s (`ESPERA_META_SEGUNDOS`), que cubre la petición completa y no cada fase de httpx. Si se pasa, el mensaje queda en `no_llego` como cualquier otra falla de Meta | El aviso se manda antes de responder el cobro (contrato `crear-cobro-celular.md` §4, punto 6). Con los 10 s de pey y los 5 s por fase que tenía Meta, la respuesta podía pasar de los 15 s que espera la web: la web daba error aunque el push sí había salido, y el dueño podía reintentar y mandar otro push. Lo encontró la revisión de Claude de F5; Hugo pidió corregirlo | T048, T050, RF-023, `contracts/webhook-whatsapp.md` §5.3 |
| TK-17 | 2026-12-08 | T051 queda a medias. Meta verificó el webhook por el Funnel en el puerto 8443 (`GET` 200) y suscribió la app al campo `messages`. El aviso de prueba que se manda desde el panel llegó con la firma válida (`POST` 200); su remitente de muestra no es mexicano y el servidor lo saltó, como dice R-7. El «hola» real desde el celular de Hugo no llegó: Meta no entrega mensajes reales a una app sin publicar, ni siquiera los de sus administradores. Además, el número de prueba no aparece en WhatsApp hasta que Meta le escribe primero al cliente (plantilla `hello_world` desde el panel) | El supuesto de la spec §7 («La app de Meta se queda en modo desarrollo») no se sostiene: sin mensajes entrantes no hay respuesta fija real (RF-015, CE-003), la ventana de 24 h nunca se abre (RF-016, RF-021) y el plan B de las plantillas no funciona. Hugo eligió publicar la app con una política de privacidad: `C-20`, aprobado y aplicado el 2026-12-08 (T063 y T064) | T051, T056, RF-011 a RF-018, RF-021, CE-003, spec §7 |
| TK-18 | 2026-12-08 | Con la app ya publicada, el «hola» real tampoco llegó. La cuenta de WhatsApp Business (`GET /{cuenta}/subscribed_apps`) solo tenía suscrita una app interna de Meta, no PAGO FÁCIL: verificar el webhook en el panel no suscribe la cuenta a la app. Claude la suscribió con `POST /{cuenta}/subscribed_apps` desde el Explorador de la API Graph, con el token de usuario de Hugo y con su permiso (`success: true`). El siguiente «hola» llegó: el servidor guardó el contacto normalizado a diez dígitos y Meta mandó los estados de la respuesta fija | Paso más de la preparación de Meta, sin cambio de código ni de spec. Al pasar a la demo (F7) o a otro número hay que comprobar `subscribed_apps` y, con el número de prueba, mandar antes `hello_world` (TK-17) | T051, T056, T001, RF-011, RF-015 |
| TK-19 | 2026-12-09 | Al unir `main` en la rama de #46 entró el rediseño en español e inglés (#194), que exige el inglés de todo texto de la web (NN-02). F5 se escribió antes: dos mensajes 422 del aviso por WhatsApp no tenían inglés, la respuesta fija de WhatsApp contaba como texto de pantalla y `privacidad.html` no era bilingüe ni usaba el diseño nuevo | Sin cambio de comportamiento ni de spec. Inglés de los dos mensajes en `textos_en.js`; la respuesta fija se excluye de la revisión porque va al chat; `privacidad.html` pasa a página de texto largo bilingüe sin scripts (DF-29), con diseño y texto en inglés aprobados por Hugo el 2026-12-09; la prueba de traducciones salta los correos. Las fallas que `main` trae en `test_migraciones_postgres.py` y `test_cupones.py` no son de esta rama y van a un issue | T063, RF-085, RF-077, RF-084 |
| TK-20 | 2026-12-09 | El CI de #195 falló en `web`: #192 (entregas a domicilio, spec 009) entró a `main` después de la unión revisada en TK-19 y trajo 7 mensajes de `backend/app/entregas.py` sin inglés. `main` ya estaba en rojo por eso y la regla de la rama no deja unir con el check en rojo | Hugo eligió traducirlos en esta rama: los 7 ingleses van en `web/js/textos_en.js`, en su propia sección de la spec 009. No cambia código de la spec 007 | NN-02, #195 |
| TK-21 | 2026-12-09 | F6 se trabaja en `feature/48-whatsapp-web`, la rama del issue #48 | El PR #195 terminó F5 y cerró el issue #46 | §8.1, T053 a T055 |
| TK-22 | 2026-12-09 | T054 también toca `web/js/app.js` y `web/js/escucha.js` | `app.js` lleva la elección entre el formulario y el servidor. La escucha recibe `whatsapp` y actualiza el estado del cobro visible. La confirmación puede llegar después del pago, por el canal que ya permanece abierto. | T054, RF-019, RF-023, RF-025, RF-066 |
| TK-23 | 2026-12-09 | La prueba de T030 que comprueba el dispositivo ahora espera `avisar_whatsapp: true` al enviar con la casilla marcada por defecto | La prueba de F3 pedía omitir el campo. F6 envía la elección al servidor y T053 comprueba también el envío con `false`. | T030, T053, T054, RF-065, RF-066 |
| TK-24 | 2026-12-09 | En el recibo móvil con confirmación de WhatsApp, el fondo `--cielo` se aplica al bloque de celebración | La línea de confirmación aumenta la altura del recibo y el título y el monto podían quedar sobre la parte clara del degradado. Las pruebas nuevas comprobaron el problema a 320 y 390 px en ambos navegadores. | T055, FE-09, `web/estilos.css`, `web/tests/test_whatsapp_web.py` |
| TK-25 | 2026-12-09 | Los dos «no llegó» de WhatsApp (aviso en la espera y confirmación en el recibo) usan el aviso amarillo del catálogo (`--aviso-fondo`, `--aviso-texto`), el mismo de «Monto distinto al pedido». La ficha los tenía como texto secundario en gris | Al revisar las capturas de T055, el fallo del aviso, que pide avisar al cliente por otro medio, se veía igual que los estados que van bien. Hugo aprobó el cambio el 2026-12-09, en los dos «no llegó». Sin pieza ni token nuevos: los nodos llevan `data-estado` y la regla del aviso pasa después del gris de los estados para ganarle | RF-023, RF-025, T055, `ficha-f6.md`, COMPONENTES |
| TK-26 | 2026-12-11 | El PR de F7 lleva `Refs #46` y `Refs #48`, sin cerrar ninguno | El PR #195 ya cerró el #46 al terminar F5 (TK-21). Hugo eligió no reabrir el #46 y dejar el #48 solo referido; su cierre se decide aparte | T059 |
| TK-27 | 2026-12-11 | F7 se trabaja en la rama `docs/48-cierre-f7`, que sale de `main` después de unir el #198 | Las ramas de #46 (PR #195) y de #48 (PR #198) ya se unieron y F7 solo cambia documentos. Hugo eligió el prefijo `docs/`, como la rama del PR #197. La demo corre desde `main` | §8.1, T056 a T059 |
| TK-28 | 2026-12-11 | T057 se cierra sin el pago real: CE-004 queda comprobado solo en su mitad del aviso | Con autorización de Hugo, un cobro de $0.01 al celular del equipo terminado en 8304: pey aceptó el push y el aviso por WhatsApp llegó con negocio, monto y concepto, pero el push no llegó a la app de BBVA, donde ese celular tiene registrado CoDi (lo mismo que TK-12). Sin pago no hay confirmación real. Hugo eligió anotarlo como límite de pey en vez de reintentar con otro banco, como preveía TK-14. La confirmación por WhatsApp queda probada con las pruebas automáticas y el simulado. CE-001, CE-002 y la parte de pago de CE-004 pasan a FN como limitación | T057, T037, T038, TK-12, TK-14, CE-004, T061 |
| TK-29 | 2026-12-13 | T058 se cierra con dos variantes probadas solo con pruebas automáticas | Sin la casilla, el concepto con dirección no se probó en la demo porque el 8304 ya estaba en el tope de 3 cobros por día y repetirlo creaba un cobro real; lo cubre `test_sin_aviso_por_whatsapp_el_concepto_con_punto_se_acepta`. El teléfono no registrado se probó por la vía del enlace porque pey rechazó el push al otro celular del equipo, que además no tiene WhatsApp; la variante con push aceptado y aviso fallido la cubren las pruebas de `test_cobro_por_whatsapp.py`. El caso fuera de 24 h se probó el 2026-12-13 con el 8304 y las dos plantillas llegaron | T058, quickstart §4.3 |
| TK-30 | 2026-12-13 | `backend/.env.demo.example` lleva las variables de WhatsApp | Al escribir la sección de WhatsApp de `docs/operacion-demo.md` (QT-5) faltaban en la plantilla, y esa guía pide actualizarla con cada variable nueva. Hugo aprobó agregarlas: los cuatro valores obligatorios vacíos y las plantillas, el idioma y la URL de la API con sus valores por defecto | T059, QT-5 |
| TK-31 | 2026-12-13 | La spec se cierra con C1 y C2 entregados y C3 como limitación aceptada | F7 cerró con el PR #201. CE-003, CE-005 y CE-011 se cumplen; CE-001, CE-002 y el pago de CE-004 quedan como límite de pey (TK-14, TK-28). C3 no empezó (F8+ pedía F7 cerrada) y queda con #47 y #169 (spec §1.2). La revisión de seguridad (T060) no dejó hallazgos | T060, T061, spec §9 |
