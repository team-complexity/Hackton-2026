# Plan: Spec 005 — Aviso de pago en todas partes: web instalable, notificación y bocina

- **Rama**: `feature/133-spec-005-aviso-de-pago` (documentos); el código va en una rama por issue (§8.1)
- **Fecha**: 2026-11-29
- **Spec**: [spec.md](spec.md), estado: Aprobada el 2026-11-29 (con `C-15`, `C-16` y `C-17` aplicados a las specs 001, 002 y 003)
- **Estado del plan**: `Aprobado`. Hugo lo aprobó el 2026-11-29. Lo redactó Claude el mismo día. La librería de notificaciones la decidió Hugo el mismo día (§9.2). QA del plan hecha el 2026-11-29: QP-1 a QP-8 decididos por Hugo y aplicados, con las 5 erratas (§9.3). Aprobar no autoriza a empezar `tasks.md`.
- **Entrada**: la spec de `specs/005-aviso-de-pago/spec.md` y las restricciones de Hugo: stack actual, librería nueva con comparativa, llaves solo en el servidor, pruebas sin servicios reales, gancho en las 4 vías de registro y cortes C1 y C2.

> **Notas para los comandos de spec-kit.**
> - `[NECESITA ACLARACIÓN: …]` equivale a *NEEDS CLARIFICATION*.
> - Los títulos marcados entre paréntesis (*Technical Context*, *Constitution Check*, *Project Structure*, *Complexity Tracking*) son las secciones que espera `/speckit-plan`.
> - El plan se escribe en español.
> - El plan dice **CÓMO**. Cada pieza cita los RF de la spec que cumple.

---

## 0. Resumen

La spec pide tres cosas, colgadas de la única transición de pendiente a pagado:
1. que la web de cobro se instale como app;
2. que el servidor mande una notificación del sistema al dispositivo que creó el cobro cada vez que registra un pago, sin límite de tiempo;
3. que el momento del pago tenga animación y, en el corte 2, voz.

**En el servidor:**
- Cada cobro guarda el hash de un identificador aleatorio del dispositivo.
- Se guardan las suscripciones y una constancia por pago notificado. Todo eso entra en la migración `0005`.
- Un `Notificador` escucha a `RepositorioCobros.registrar_pago`, el punto por el que pasan las 4 vías de registro, y manda el mensaje con `pywebpush` (solo cifrado y firma) y `httpx` (envío), con reintentos y retiro de suscripciones vencidas.

**En la web:**
- Se suman un manifiesto y un trabajador clásico (red primero, página sin conexión).
- Un módulo `avisos.js` se encarga del permiso, la suscripción y el aviso de prueba.
- El trabajador muestra la notificación, en silencio si la página está a la vista, y al tocarla abre el pago.
- La animación es CSS y respeta "reducir movimiento".
- En C2 llega `bocina.js`, con el monto hablado y una cola de anuncios.

### 0.1 Hechos del código y de las fuentes

| # | Hecho | Evidencia |
|---|---|---|
| H-1 | Todo pago nuevo pasa por `RepositorioCobros.registrar_pago`, que deduplica por `transaccion_id` con un candado por cobro y devuelve `None` si el pago ya existía | `backend/app/cobros.py:284-336` |
| H-2 | La conciliación registra pagos sin publicarlos en el canal | `backend/app/tareas.py:163-187` |
| H-3 | El aviso de pey registra pagos aunque haya pasado la ventana: busca el cobro en el almacén sin mirar la ventana | `backend/app/main.py:488-505`, `backend/app/cobros.py:256-268` |
| H-4 | La consulta de un cobro es pública y devuelve `Cobro.publico()` | `backend/app/main.py:399-403`, `backend/app/cobros.py:126-149` |
| H-5 | La web la sirve el propio servidor con `StaticFiles` en `/` | `backend/app/main.py:525-530` |
| H-6 | La CSP de la web es `default-src 'self'`, `media-src 'self' blob:` y `connect-src 'self'`. Admite manifiesto y trabajador del mismo origen | `web/index.html:6-9` |
| H-7 | El límite por IP ya existe (`LimitePorIp`), igual que la revisión de `Origin` en los POST de cobros (`OrigenEnPosts`, solo para `/api/cobros`) | `backend/app/eventos.py:30-52`, `backend/app/origen.py:31-40` |
| H-8 | La vista `cobros_con_estado` usa `c.*`. Una columna nueva en `cobros` no aparece en la vista hasta que esta se vuelve a crear, como hizo `0004` | `supabase/migraciones/0004_cobros_sin_vencimiento.sql` |
| H-9 | `pagos.transaccion_id` es único en todo el sistema | `supabase/migraciones/0001_esquema_inicial.sql:86` |
| H-10 | Las pruebas de la web inyectan dobles de `play()`, `vibrate`, `wakeLock` y `EventSource` antes de cada página | `web/tests/conftest.py:12-60` |
| H-11 | El sonido actual se genera en memoria (WAV de dos tonos) | `web/js/sonido.js:10-30` |
| H-12 | Safari exige mostrar cada notificación y retira la suscripción después de 3 envíos sin mostrar | research R-2 |
| H-13 | `datePaid` de pey viene en segundos Unix. pey no documenta reintentos de sus avisos | research R-8, spec QA-2 |
| H-14 | Las pruebas del backend parten en verde: 227 pasan y 35 se saltan | `uv run --directory backend pytest -q`, 2026-11-29 |
| H-15 | El pago público no trae el `transaccion_id` de pey, y la web lleva los pagos avisados por cobro y `numero` (QP-1) | `backend/app/cobros.py:53-60`, `specs/001-backend-mvp/contracts/crear-cobro.md:72`, `web/js/avisados.js:11-34` |

---

## 1. Contexto técnico (Technical Context)

- **Lenguaje y versión**: Python 3.11+ (backend); HTML, CSS y JS sin framework (web).
- **Dependencias principales**:
  - las actuales: FastAPI, httpx, standardwebhooks, psycopg y pydantic-settings;
  - **nueva**: `pywebpush` 2.x, solo `WebPusher.encode` y `py_vapid.Vapid` (R-1).
  - La web no suma librerías.
- **Almacenamiento**: PostgreSQL en Supabase (spec 003). La migración `0005` agrega la columna `cobros.dispositivo_hash` y las tablas `dispositivos` y `notificaciones`. `AlmacenEnMemoria` se usa en las pruebas.
- **Pruebas**:
  - Backend: pytest con pey simulado y servicio de notificaciones simulado (`httpx.MockTransport`), reloj controlado y almacén en memoria, más las pruebas de Postgres desechable.
  - Web: pytest + Playwright (Chromium y WebKit) con servidor simulado y dobles de las API de notificaciones y voz (R-10).
- **Plataforma de destino**:
  - demo por túnel con HTTPS (spec 003);
  - Android con Chrome, iPhone con iOS 16.4+ y la web instalada, y computadora con Chrome o Edge.
- **Tipo de proyecto**: servicio web y web instalable.
- **Metas de rendimiento**:
  - notificación en menos de 5 s en 9 de cada 10 intentos después de registrar el pago (CE-001);
  - abrir desde la notificación en menos de 3 s (CE-003);
  - el webhook responde a pey sin esperar el envío (R-5).
- **Restricciones**:
  - llaves VAPID solo en el servidor;
  - ninguna prueba llama a pey ni a un servicio de notificaciones real;
  - un solo proceso;
  - no cambiar el comportamiento de las specs 001 a 004 más allá de `C-15` a `C-17`.
- **Escala**: un negocio de demo, decenas de cobros al día y unos cuantos dispositivos suscritos.

---

## 2. Verificación de la constitución (Constitution Check)

*Revisada antes de la investigación y otra vez después del diseño: sin cambios.*

| Principio de la constitución | Cómo lo cumple este plan | Estado |
|---|---|---|
| I. El pago se confirma en el servidor | La notificación solo sale del oyente de `registrar_pago`, que solo alimentan el aviso firmado y las consultas a pey (R-5). El aviso de prueba no lleva monto ni «Recibiste» (RF-015) | Cumple |
| II. Una orden nunca se ejecuta dos veces | El oyente solo se llama si `registrar_pago` devolvió un pago nuevo (H-1). La tabla `notificaciones` tiene `transaccion_id` como llave: una reserva con `on conflict do nothing` evita un segundo envío, también después de un reinicio (RF-020, spec 003 RF-063) | Cumple |
| III. Los secretos nunca salen del backend | La llave privada VAPID es `SecretStr`, va en `.env` y su script no la imprime (R-7). La web solo recibe la pública. El identificador del dispositivo se guarda con hash y nunca se devuelve (R-4) | Cumple |
| IV. Alcance anclado | Solo lo que piden los RF. Los cambios a otras specs ya están aplicados (`C-15` a `C-17`) | Cumple |
| V. Pruebas primero | Cada fase empieza por sus pruebas (§7). Se usan servicio de notificaciones simulado y reloj controlado | Cumple |
| VI. CoDi real, reacción real | El cierre de C1 exige un cobro real de $0.01 con notificación en Android y en iPhone (F6) | Cumple |
| VII. Pensado para el mostrador | El aviso en la página sigue en menos de 3 s (spec 002). La notificación tiene su meta de 5 s como canal adicional (spec QA-9, §12). Los controles se usan a 320 px (RF-055) | Excepción justificada en §12 |
| VIII. Un pago no prueba identidad ni entrega | Se notifican los pagos tardíos, los de monto distinto (RF-028), los de cobros cancelados y los posteriores a la ventana (RF-019). No hay devoluciones | Cumple |
| IX. Lo más simple que gane la demo | Una librería nueva con comparativa (R-1, decidió Hugo). Web sin Workbox ni empaquetador (R-3). Monto hablado sin librería (R-9) | Cumple |
| X. Si no se ve, no existe | Un registro por notificación mandada, fallida o retirada, con `cobro_id` y la clase de error, sin el `endpoint` ni datos de quien paga (RF-025) | Cumple |

---

## 3. Estructura del proyecto (Project Structure)

### 3.1 Documentación de esta funcionalidad

```text
specs/005-aviso-de-pago/
├── spec.md
├── plan.md               # Este archivo
├── research.md           # R-1 a R-11
├── data-model.md         # Columna y tablas nuevas, estados de la notificación
├── contracts/
│   ├── avisos-api.md     # GET /api/avisos/llave, POST /api/avisos/suscripcion, POST /api/avisos/prueba
│   ├── crear-cobro-dispositivo.md  # Campo nuevo "dispositivo" en POST /api/cobros
│   ├── mensaje-push.md   # Lo que el servidor manda cifrado al trabajador
│   └── web-avisos.md     # Trabajador, manifiesto, controles y bocina en la web
├── quickstart.md
├── checklists/requirements.md
├── tasks.md              # /speckit-tasks
└── verification-guide.md # Al cerrar cada fase
```

### 3.2 Código fuente (raíz del repositorio)

```text
backend/
├── app/
│   ├── config.py          # + vapid_llave_privada, vapid_llave_publica, vapid_contacto
│   ├── cobros.py          # + Cobro.dispositivo_hash; oyentes en RepositorioCobros.registrar_pago
│   ├── almacen.py         # + métodos de dispositivos y notificaciones (memoria)
│   ├── almacen_postgres.py# + los mismos métodos en Postgres
│   ├── notificaciones.py  # NUEVO: Mensajero (cifra, firma y envía), Notificador, textos
│   ├── avisos.py          # NUEVO: rutas /api/avisos/*, sus modelos de pydantic y el tope de 4 KB
│   ├── origen.py          # + POST /api/avisos/* en la revisión de Origin
│   └── main.py            # dispositivo en crear_cobro; mensaje de validación por ruta; monta avisos; arranca y apaga el Notificador
├── scripts/generar_llaves_vapid.py   # NUEVO
├── .env.example           # + VAPID_LLAVE_PRIVADA=, VAPID_LLAVE_PUBLICA=, VAPID_CONTACTO=
└── tests/
    ├── test_notificaciones.py        # NUEVO
    ├── test_avisos_api.py            # NUEVO
    └── test_dispositivo_del_cobro.py # NUEVO
supabase/migraciones/0005_notificaciones.sql   # NUEVO
web/
├── index.html             # + manifiesto, metas de iPhone, controles de avisos y bocina
├── manifest.json          # NUEVO
├── sw.js                  # NUEVO: trabajador clásico
├── sin_conexion.html      # NUEVO
├── iconos/                # NUEVO: 192, 512, 512 maskable, 180 para iPhone e insignia monocroma de 96 (provisionales hasta #21)
├── sonidos/sonidos.json   # NUEVO: {"pago": null} hasta que llegue el sonido de #33 (TK-11)
├── estilos.css            # + animación y controles
├── js/
│   ├── avisos.js          # NUEVO: dispositivo, permiso, suscripción, prueba y mensajes del trabajador
│   ├── sw_logica.js       # NUEVO: funciones puras del trabajador
│   ├── bocina.js          # NUEVO (C2): monto hablado, cola y preferencia
│   ├── servidor.js        # + dispositivo al crear; rutas de avisos
│   ├── app.js             # + abrir desde la notificación; pagos notificados sin sonido
│   └── sonido.js          # + archivo de #33 si existe; desbloqueo de la voz
└── tests/
    ├── test_instalable.py, test_avisos.py, test_abrir_desde_notificacion.py,
    ├── test_animacion.py, test_bocina.py   # NUEVOS
    └── servidor_simulado.py # + rutas de avisos y campo "dispositivo" al crear un cobro
```

**Decisión de estructura:** dos módulos nuevos en el backend. `notificaciones.py` tiene el envío y el texto; `avisos.py`, las rutas. Así `main.py` no crece más de lo necesario y las pruebas del envío no dependen de FastAPI. En la web hay un módulo por responsabilidad, igual que en la spec 002.

---

## 4. Módulos y piezas con comportamiento

| Pieza | Responsabilidad | Requisitos |
|---|---|---|
| `config.py` | Leer `VAPID_LLAVE_PRIVADA` (SecretStr), `VAPID_LLAVE_PUBLICA` y `VAPID_CONTACTO`. Los avisos quedan activos solo si están las tres y el contacto empieza con `mailto:` o `https:` (QP-8) | RF-047 |
| `scripts/generar_llaves_vapid.py` | Generar el par P-256 con `cryptography` y escribirlo en `backend/.env` sin imprimir la privada: la privada como 32 bytes en base64url y la pública como punto sin comprimir en base64url (QP-8). No pisa llaves que ya existen sin `--reemplazar` | RF-047 |
| `cobros.py` · `Cobro.dispositivo_hash` | Hash SHA-256 del identificador. Se fija en `RepositorioCobros.nuevo` y no hay método para cambiarlo. `publico()` no lo incluye | RF-018, RF-051 a RF-053; spec 001 RF-044 a RF-046 |
| `cobros.py` · oyentes de `registrar_pago` | Después de guardar un pago nuevo, llamar a cada oyente con `(cobro, pago)`. Un error en un oyente se registra y no rompe el registro | RF-017, RF-019; spec 001 RF-049 |
| `notificaciones.py` · `texto_de_pago` | Título y cuerpo: monto con separador de miles, concepto, «d mmm · HH:MM» en `America/Mexico_City` y « · Pediste $X» si el monto es distinto | RF-026, RF-028 a RF-030 |
| `notificaciones.py` · `Mensajero` | Cifrar con `WebPusher.encode` (aes128gcm), firmar con `Vapid.from_raw` (QP-8), hacer POST con httpx (10 s) y clasificar la respuesta: mandada, vencida, temporal o rechazada. Con vencida retira la suscripción, también en el aviso de prueba (QP-7) | RF-023, RF-024, RF-047 |
| `notificaciones.py` · `Notificador` | Oyente: si el cobro tiene dispositivo con suscripción vigente, espera la reserva de la notificación (una por `transaccion_id`) y después programa el envío. Reintenta a los 5, 20 y 60 s, sin empezar un reintento antes de que termine el anterior. Al arrancar, manda las pendientes de menos de 24 h con los reintentos que les queden. Guarda sus tareas y las cancela al apagar. Registra cada resultado con `tras=<s>` (DP-16, QT-4). Si falla la reserva, manda igual sin constancia (QT-3) | RF-017 a RF-025; spec 003 RF-063 |
| `notificaciones.py` · `aviso_de_prueba` | Mandar «Aviso de prueba…» sin monto al dispositivo que lo pide. No se guarda ni se reintenta. Pasa por la misma clasificación del `Mensajero`: con 404 o 410 retira la suscripción (QP-7) | RF-013 a RF-016, RF-024, RF-054 |
| `avisos.py` · `GET /api/avisos/llave` | Devolver la llave pública, o 503 si no hay llaves | RF-047 |
| `avisos.py` · `POST /api/avisos/suscripcion` | Validar con un modelo de pydantic el identificador, el `endpoint` (https y anfitrión permitido, R-6) y las llaves (DP-17). Insertar o actualizar por dispositivo. 10 por minuto por IP | RF-008, RF-012, RF-048, RF-049 |
| `avisos.py` · `POST /api/avisos/prueba` | Validar con un modelo de pydantic, comprobar la suscripción vigente y aplicar los límites (3 por minuto por dispositivo y 10 por IP) | RF-014, RF-016, RF-054 |
| `avisos.py` · `TopeDeCuerpo` | Middleware para `POST /api/avisos/*`: si el cuerpo pasa de 4096 bytes, responde 422 con el mensaje de la ruta sin llegar a ella (DP-17) | RF-048 |
| `main.py` · `crear_cobro` | Leer el campo opcional `dispositivo`, validarlo y pasar su hash a `nuevo` | RF-018, RF-051; spec 001 RF-044 |
| `main.py` · `errores_de_validacion` | Elegir el mensaje del 422 según la ruta: el de cobros se queda igual; «La suscripción no es válida» en `/api/avisos/suscripcion` y «La solicitud no es válida» en `/api/avisos/prueba` (DP-17) | RF-048; spec 001 RF-004 |
| `origen.py` | Aplicar la revisión de `Origin` también a `POST /api/avisos/*` | RF-049, RF-054 (abuso desde otros sitios) |
| `almacen*.py` | `guardar_dispositivo`, `dispositivo_vigente`, `retirar_dispositivo`, `reservar_notificacion`, `marcar_notificacion` y `notificaciones_pendientes` | spec 003 RF-062, RF-063 |
| `0005_notificaciones.sql` | Columna `cobros.dispositivo_hash`, tablas `dispositivos` y `notificaciones`, RLS, `revoke` y vista recreada (H-8) | spec 003 RF-018, RF-022, RF-062 |
| `web/manifest.json`, `iconos/` | Nombre, colores, `display: standalone`, `start_url` `/` e íconos | RF-001, RF-002 |
| `web/sw.js` + `js/sw_logica.js` | Red primero sin guardar `/api/`; página sin conexión; `skipWaiting`/`claim`. En `push`, siempre `showNotification` dentro de `waitUntil`, silenciosa si hay una ventana a la vista (buscada con `includeUncontrolled: true`) y, si ninguna estaba a la vista, avisa a las ventanas abiertas con `postMessage` (QT-1). El aviso de prueba lleva `renotify: true` (QP-7). En `notificationclick`, enfoca o abre `/?cobro=<id>&pago=<numero>` (QP-1) | RF-002 a RF-005, RF-031 a RF-033; R-2, R-3 |
| `js/avisos.js` | Generar y guardar el identificador. Decidir qué mostrar (botón, activados, pasos de iPhone o sin soporte). Pedir el permiso solo al tocar. Suscribir y mandar al servidor. Confirmar al abrir y, con el permiso concedido y sin suscripción, volver a suscribirse sin preguntar (QP-3). Probar aviso. Recibir los `postMessage` del trabajador | RF-006 a RF-016, RF-051 |
| `js/app.js` | Al abrir con `?cobro=<id>&pago=<numero>`, mostrar el pago (vista o aviso) y limpiar la URL. Contar como avisados, sin sonido, los pagos ya notificados, por `cobro_id` y `numero` (QP-1) | RF-033 a RF-035; spec 002 RF-029, RF-075, RF-080 |
| `index.html` + `estilos.css` | Controles con nombres accesibles, a 320 px y sin tapar el QR, en un lugar provisional hasta #118. Animación de 600 ms con `prefers-reduced-motion` | RF-038, RF-039, RF-055 |
| `js/sonido.js` | Leer `/sonidos/sonidos.json`. Con un nombre válido y una descarga 200, usar el audio de #33 como `blob:` al empezar la siguiente reproducción. Con `pago: null` o si falla la carga, conservar el WAV de dos tonos (TK-11). En C2, el primer toque desbloquea también la voz | RF-036, RF-037, RF-040; RF-050 (C2) |
| `js/bocina.js` (C2) | `monto_hablado`, elección de voz `es`, cola con `onend`, preferencia encendida por defecto y no anunciar pagos mostrados sin sonido | RF-041 a RF-046, RF-050 |

---

## 5. Contratos

| Contrato | Archivo | Requisitos |
|---|---|---|
| `GET /api/avisos/llave`, `POST /api/avisos/suscripcion`, `POST /api/avisos/prueba` | [contracts/avisos-api.md](contracts/avisos-api.md) | RF-008, RF-012 a RF-016, RF-047 a RF-049, RF-054 |
| `POST /api/cobros` con `dispositivo` (amplía `specs/001-backend-mvp/contracts/crear-cobro.md` y la versión de la 004) | [contracts/crear-cobro-dispositivo.md](contracts/crear-cobro-dispositivo.md) | RF-018, RF-051 a RF-053 |
| Mensaje cifrado del servidor al trabajador (pago y prueba) | [contracts/mensaje-push.md](contracts/mensaje-push.md) | RF-014, RF-015, RF-017, RF-026 a RF-030 |
| Comportamiento de la web: manifiesto, trabajador, controles, apertura desde la notificación y bocina | [contracts/web-avisos.md](contracts/web-avisos.md) | RF-001 a RF-016, RF-031 a RF-046, RF-050, RF-055 |

---

## 6. Modelo de datos

El detalle está en [data-model.md](data-model.md). En resumen:
- `cobros.dispositivo_hash`: opcional, se fija al crear el cobro.
- `dispositivos`: una suscripción vigente por dispositivo, con su `retirado_en`.
- `notificaciones`: una fila por `transaccion_id`, con los estados `pendiente → mandada | fallida | vencida`.

Los límites por IP y por dispositivo viven en memoria, como los de la spec 001.

---

## 7. Estrategia de pruebas

- **Pruebas primero** en backend y web (principio V).
- **El servicio de notificaciones simulado** es un `httpx.MockTransport` que responde 201, 404, 410, 429 o 500, o tarda más que el tiempo de espera, según la prueba. También guarda las peticiones para comprobar encabezados y que el cuerpo vaya cifrado, no en claro.
- **Reloj controlado** para los reintentos (5, 20 y 60 s) y la hora del texto.
- **Llaves VAPID de prueba**: un par que generan las pruebas, nunca el de `.env`.
- **Web**: dobles inyectados de `Notification`, `serviceWorker`, `PushManager` y `speechSynthesis` (R-10), activos por defecto para que las pruebas de las specs 002 y 004 no cambien. La lógica del trabajador se prueba como funciones puras. Un accesorio `trabajador_real`, solo en Chromium, quita el doble del trabajador para probar RF-004 y RF-005 con `context.set_offline(True)`. WebKit y los celulares reales van a la guía (QP-5).
- **Lo que depende del sistema operativo** (notificación real, pantalla bloqueada, iPhone instalado, voz real, ruido del negocio) va a la guía de verificación, con un cobro real de $0.01 autorizado por Hugo.

| Requisito | Prueba | Tipo |
|---|---|---|
| RF-001, RF-002 | `test_el_manifiesto_tiene_nombre_iconos_y_pantalla_completa`; instalar en Android, iPhone y computadora | integración web / manual |
| RF-003 | `test_el_trabajador_nunca_guarda_respuestas_de_la_api` | unitaria web |
| RF-004 | `test_el_trabajador_se_activa_sin_esperar_y_toma_las_paginas` (`trabajador_real`); publicar versión y abrir dos veces | integración web en Chromium / manual |
| RF-005 | `test_sin_conexion_se_muestra_la_pagina_de_sin_conexion` (`trabajador_real`) | integración web en Chromium |
| RF-006, RF-007 | `test_el_permiso_solo_se_pide_al_tocar_activar_avisos` | integración web |
| RF-008 | `test_al_aceptar_el_permiso_se_registra_la_suscripcion_y_se_ve_activados` | integración web |
| RF-009, CE-009 | `test_permiso_rechazado_explica_como_activarlo_y_se_sigue_cobrando` | integración web |
| RF-010 | `test_en_iphone_sin_instalar_se_muestran_los_pasos` | integración web (WebKit) |
| RF-011, CE-009 | `test_navegador_sin_notificaciones_avisa_que_solo_hay_aviso_en_pagina`; `test_sin_notificaciones_un_cobro_completo_funciona_como_en_la_002` | integración web |
| RF-012 | `test_un_dispositivo_suscrito_confirma_su_registro_al_abrir`; `test_confirmar_una_suscripcion_la_actualiza_sin_duplicar`; `test_con_permiso_y_sin_suscripcion_se_vuelve_a_suscribir_sin_preguntar` (QP-3) | web / backend |
| RF-013 a RF-016, RF-054 | `test_probar_aviso_manda_solo_al_dispositivo_sin_monto`; `test_el_cuarto_aviso_de_prueba_en_un_minuto_se_rechaza`; `test_el_undecimo_aviso_de_prueba_por_ip_se_rechaza`; `test_el_aviso_de_prueba_vuelve_a_sonar_con_el_mismo_tag` (QP-7) | backend / web |
| RF-017 | `test_un_pago_por_aviso_de_pey_se_notifica`; `test_un_pago_por_reintento_se_notifica`; `test_un_pago_por_consulta_de_respaldo_se_notifica`; `test_un_pago_por_conciliacion_se_notifica` | integración backend |
| RF-018 | `test_un_pago_no_se_notifica_a_otro_dispositivo` (CE-006) | integración backend |
| RF-019 | `test_un_pago_72_horas_despues_de_un_qr_sin_vencimiento_se_notifica` (CE-007); `test_un_pago_tardio_de_un_cobro_que_vence_se_notifica` | integración backend |
| RF-020 | `test_un_pago_repetido_por_aviso_y_consulta_se_notifica_una_vez` (CE-004); `test_tras_reiniciar_no_se_repite_una_notificacion_mandada`; `test_tras_reiniciar_se_manda_una_notificacion_pendiente` (DP-16); `test_si_falla_la_reserva_el_pago_se_notifica_igual` (QT-3) | integración backend |
| RF-021, RF-022 | `test_un_aviso_sin_firma_no_notifica_nada` (CE-005); `test_ninguna_ruta_de_la_web_dispara_una_notificacion_de_pago` | integración backend |
| RF-023 | `test_si_el_servicio_falla_se_reintenta_tres_veces_en_60_segundos` (CE-011); `test_el_webhook_responde_sin_esperar_al_envio`; `test_un_reintento_no_empieza_antes_de_que_termine_el_anterior`; `test_al_apagar_se_cancelan_los_envios_y_quedan_pendientes` (DP-16) | integración backend |
| RF-024 | `test_una_suscripcion_410_se_retira_y_no_recibe_mas`; `test_un_aviso_de_prueba_con_410_retira_la_suscripcion` (QP-7) | integración backend |
| RF-025 | `test_el_registro_de_la_notificacion_no_tiene_endpoint_ni_datos_de_quien_paga` | integración backend |
| RF-026 a RF-030 | `test_texto_de_pago_con_miles_concepto_dia_y_hora_de_mexico`; `test_texto_de_pago_con_monto_distinto`; `test_texto_de_pago_sin_datos_de_quien_paga` (CE-008); `test_el_concepto_va_como_texto`; `test_el_mensaje_de_pago_lleva_cobro_y_numero_sin_transaccion` (QP-1) | unitaria backend |
| RF-031 | `test_con_ventana_a_la_vista_la_notificacion_es_silenciosa`; `test_el_trabajador_siempre_muestra_una_notificacion`; `test_la_busqueda_de_ventanas_incluye_las_no_controladas` (QP-7); `test_notificado_solo_se_manda_sin_ventana_a_la_vista` (QT-1) | unitaria web |
| RF-032 a RF-034 | `test_tocar_la_notificacion_del_cobro_en_pantalla_abre_pago_recibido`; `test_tocar_la_notificacion_de_un_cobro_anterior_muestra_su_aviso`; `test_tocar_la_notificacion_de_un_cobro_fuera_de_escucha_muestra_su_aviso`; `test_la_url_al_tocar_lleva_cobro_y_numero` (QP-1) | integración web |
| RF-035 | `test_un_pago_ya_notificado_no_vuelve_a_sonar` | integración web |
| RF-036, RF-037, RF-040 | `test_sin_archivo_de_33_suena_el_de_dos_tonos`; `test_con_archivo_de_33_suena_ese_archivo`; revisión de la licencia en el README | integración web / manual |
| RF-038, RF-039 | `test_pago_recibido_tiene_animacion_de_no_mas_de_1_5_segundos`; `test_con_reducir_movimiento_no_hay_animacion` | integración web |
| RF-041 a RF-046, RF-050 | `test_monto_hablado_*` (CE-014); `test_la_bocina_viene_encendida`; `test_sin_voz_en_espanol_no_se_habla`; `test_los_anuncios_van_en_cola`; `test_un_pago_mostrado_sin_sonido_no_se_anuncia` | unitaria e integración web |
| RF-047 | `test_sin_llaves_vapid_la_llave_responde_503_y_no_se_manda_nada`; `test_ningun_archivo_de_la_web_tiene_la_llave_privada`; `test_un_contacto_vapid_sin_mailto_ni_https_apaga_los_avisos`; `test_la_llave_privada_en_base64url_firma_y_se_verifica` (QP-8) | backend / revisión |
| RF-048, RF-049 | `test_suscripcion_con_endpoint_fuera_de_la_lista_se_rechaza`; `test_suscripcion_con_llaves_mal_formadas_se_rechaza`; `test_la_undecima_suscripcion_por_ip_se_rechaza`; `test_una_suscripcion_de_mas_de_4_kb_se_rechaza`; `test_una_suscripcion_que_no_es_json_se_rechaza`; `test_crear_cobro_invalido_sigue_con_su_mensaje` (DP-17) | backend |
| RF-051 a RF-053 | `test_el_dispositivo_se_guarda_con_hash_y_no_sale_en_el_cobro` (CE-015); `test_un_dispositivo_mal_formado_se_rechaza`; `test_no_hay_forma_de_cambiar_el_dispositivo_de_un_cobro` | backend |
| RF-055 | `test_los_controles_de_avisos_caben_en_320_px_y_tienen_nombre_accesible` | integración web |
| CE-001 a CE-003, CE-010, CE-012 a CE-014 | Guía de verificación con un cobro real de $0.01 en Android y en iPhone instalado | manual |

---

## 8. Plan de implementación

Implementa Grok por defecto; cualquier agente (Claude, Codex o Gemini) puede tomar una fase si Hugo lo decide. Claude revisa cada fase. Los dueños humanos son los de la spec: Hugo en el servidor, Juan en la migración, Leonel en la web y Miguel en el diseño.

**Puerta S2 (QP-6).** La puerta S2 (domingo 29 de noviembre) pedía la notificación y no se cumplió: el corte 1 se mueve al jueves 3 de diciembre. Por §6.4 del [flujo de construcción](../../docs/flujo-de-construccion.md), F7 (bocina) empieza solo si F6 cerró a más tardar el jueves 3. Si no, F-12 se corta y el corte 2 queda sin construir, anotado como TK en §14.

| Fase | Corte | Fecha meta | Dueño | Qué | Depende de |
|---|---|---|---|---|---|
| F1 | C1 | lun 30 nov | Hugo · Juan (migración) | Configuración VAPID y su script; migración `0005`; métodos del almacén (memoria y Postgres); `dispositivo` en crear cobro, con hash y fuera de `publico()` | — |
| F2 | C1 | mar 1 dic | Hugo | `notificaciones.py` (texto, Mensajero y Notificador), oyentes en `registrar_pago`, reintentos y retoma al arrancar; `avisos.py` con las 3 rutas, límites y `Origin` | F1 |
| F3 | C1 | mar 1 dic | Leonel | Web instalable: manifiesto, íconos provisionales, `sw.js` (red primero, sin conexión y actualización) y metas de iPhone | — (en paralelo con F1 y F2) |
| F4 | C1 | mié 2 dic | Leonel | `avisos.js`, `sw_logica.js` (push y click), apertura desde la notificación, pagos notificados sin sonido y controles a 320 px (lugar provisional hasta #118) | F2 (contrato), F3 |
| F5 | C1 | mié 2 dic | Leonel · Miguel | Animación con reducir movimiento; sonido de #33 si llega | F3 |
| F6 | C1 | jue 3 dic | Hugo · Juan (QA) | Cierre del corte 1: llaves en `.env.demo`, migración en la demo, cobro real de $0.01 con notificación en Android y en iPhone instalado, guía de verificación y PR | F1 a F5 |
| F7 | C2 | vie 4 dic | Leonel | Bocina: `bocina.js`, desbloqueo de la voz y control. Cierra con un cobro real de $0.01 en el que se oye «Recibiste un centavo» (#124) | F6, cerrada a más tardar el jue 3 dic (QP-6) |
| FN | — | sáb 5 dic | Hugo | Cierre de la spec (CE completos, revisión de seguridad, enlaces desde los contratos de la 001) antes de la puerta S3 del domingo 6 | F7 |

### 8.1 Ramas y PRs por issue

Una rama por issue, `feature/<número>-<descripcion>`, con `Closes #<número>`:
- `feature/122-…`: F1 y F2, servidor.
- `feature/22-…`: F3, web instalable.
- `feature/123-…`: F4, avisos en la web.
- `feature/33-…`: F5, animación y sonido.
- `feature/124-…`: F7, bocina.

La migración `0005` va en el PR de #122, con Juan como revisor. Cada quien une su PR, y Juan y Leonel revisan lo unido (flujo de construcción §2.4).

---

## 9. Decisiones

### 9.1 Decisiones del plan

| # | Decisión | Por qué | Alternativas descartadas |
|---|---|---|---|
| DP-1 | El gancho son oyentes en `RepositorioCobros.registrar_pago` (R-5) | Es el único punto por el que pasan las 4 vías, y ya deduplica | Llamar desde cada vía (4 lugares y riesgo de olvidar una); solo desde `registrar_y_avisar` (deja fuera la conciliación) |
| DP-2 | Envío en una tarea aparte (`asyncio.create_task`), con reserva previa en `notificaciones` | El webhook responde a pey sin esperar, y la reserva evita el doble envío aunque el servidor se reinicie | Enviar dentro del webhook (lo hace lento y, si el envío tarda, pey podría reintentar); una cola externa (pieza nueva) |
| DP-3 | Guardar solo el SHA-256 del identificador del dispositivo (R-4) | Una filtración de la base no permite hacerse pasar por un dispositivo | Guardarlo en claro |
| DP-4 | Una suscripción vigente por dispositivo, que se actualiza al confirmar | E-1 manda a un solo dispositivo; renovar no deja duplicados | Varias suscripciones por dispositivo |
| DP-5 | Lista de anfitriones permitidos para el `endpoint` (R-6) | Sin ella, el servidor haría POST a cualquier dirección (SSRF) | Aceptar cualquier `https://` |
| DP-6 | Reintentos a los 5, 20 y 60 s; `TTL` de 24 h; `Urgency: high` (R-6) | Cumple "3 en 60 s" de RF-023 y deja al servicio guardar el mensaje si el celular no tiene conexión | Reintentos sin fin; `TTL` de 0 (se pierde si el celular no tiene conexión) |
| DP-7 | Trabajador clásico, red primero, manifiesto `.json`, sin Workbox (R-3) | Es lo más simple y siempre trae la versión nueva | Workbox; caché primero; trabajador de tipo módulo |
| DP-8 | El trabajador siempre muestra la notificación; silenciosa si hay ventana a la vista (R-2) | Safari retira suscripciones con envíos sin mostrar | Decidir en el servidor si la página está abierta (no lo sabe) |
| DP-9 | Si ninguna ventana estaba a la vista, el trabajador avisa a las ventanas abiertas con `postMessage`, y la página cuenta como avisado sin sonido ese pago, por `cobro_id` y `numero`, en un conjunto en memoria y sin tocar la marca de `Avisados` (QP-1, QT-1) | RF-035 sin guardar nada más en el navegador. El `transaccion_id` de pey no sale del servidor (H-15) | IndexedDB compartido; identificar el pago con el `transaccion_id` |
| DP-10 | Al tocar la notificación se abre `/?cobro=<id>&pago=<numero>` (QP-1); la página consulta el cobro con la ruta pública y limpia la URL | Reusa `GET /api/cobros/{id}` (spec 001) sin ruta nueva | Mandar el pago entero en la URL |
| DP-11 | El texto de la notificación lo arma el servidor (R-8) | Una sola fuente, con reloj controlado; las apps futuras lo reusan | Armarlo en el trabajador |
| DP-12 | Íconos provisionales hechos en el repositorio (fondo verde con «PF») hasta que Miguel entregue #21 | RF-001 no espera al diseño | Esperar #21 |
| DP-13 | Los controles de avisos y bocina van en un lugar provisional (debajo del teclado, plegable) que cumple RF-055, hasta que #118 decida dónde van | QA-8 dejó el lugar al diseño; así C1 no espera | Esperar a #118 para construir |
| DP-14 | Las llaves VAPID las genera un script que escribe en `.env` sin imprimir la privada (R-7); `VAPID_CONTACTO` lo pone Hugo | AGENTS.md §7: los secretos no se imprimen; privacidad del contacto | Generarlas en línea; imprimirlas para copiarlas |
| DP-15 | La revisión de `Origin` (C-11) se extiende a `POST /api/avisos/*` | Evita que otro sitio suscriba o pida pruebas desde el navegador de alguien | Solo CORS (no frena los POST sin *preflight*) |
| DP-16 | Reintentos y reinicio (QP-2): (1) el oyente espera la reserva y después programa el envío; (2) cada reintento empieza en el momento más tarde entre su marca (5, 20 o 60 s) y el fin del intento anterior; (3) al arrancar, cada `pendiente` de menos de 24 h se manda con los reintentos que le queden; (4) el `Notificador` guarda sus tareas y las cancela al apagar, y las deja en `pendiente` | RF-023 rige dentro de una misma corrida del servidor, y RF-063 de la 003 cubre el reinicio. Reservar antes de la tarea evita perder un pago si el servidor se cae | Reservar dentro de la tarea; no retomar al arrancar |
| DP-17 | Las rutas de avisos validan con modelos de pydantic. El manejador global de validación elige el mensaje según la ruta, y un middleware (`TopeDeCuerpo`) rechaza con 422 los cuerpos de más de 4 KB (QP-4, decisión de Hugo) | Reusa la validación de FastAPI sin cambiar el mensaje de las rutas de cobros | Validar a mano, como `leer_solicitud` (era la recomendación) |

### 9.2 Decisiones de Hugo

- **2026-11-29 · Librería de notificaciones (R-1):** `pywebpush` para cifrar y firmar, con el envío por `httpx`. Las alternativas eran `pywebpush` completo con aiohttp y el paquete `webpush` 1.0.6.

### 9.3 Revisión QA del plan

Revisión en una sola pasada, 2026-11-29 (Claude). Hugo decidió los 8 hallazgos el mismo día: 7 aceptados como se recomendaron y 1 cambiado (QP-4). A pedido suyo quedaron aplicados ese mismo día, junto con las 5 erratas, en este plan, los contratos, `data-model.md`, `research.md` y `quickstart.md`.

| # | Tipo | Hallazgo | Requisitos | Recomendación | Decisión |
|---|---|---|---|---|---|
| QP-1 | Contradicción | El plan saca el `transaccion_id` de pey hacia la web: en el mensaje cifrado, en el `tag`, en el `postMessage` «notificado» y en la URL `?pago=<transaccion_id>` (contratos `mensaje-push.md` y `web-avisos.md` §2 y §4; DP-9 y DP-10). Pero el objeto pago público no lo trae (`backend/app/cobros.py:53-60`), y el contrato de la 001 dice: «El objeto pago no expone el `transaccion_id` de pey» (`specs/001-backend-mvp/contracts/crear-cobro.md:72`). Así, la página no puede emparejar la notificación con el pago que le llega por el canal o por la consulta. La web ya lleva la cuenta de los pagos avisados por cobro y por `numero` (`web/js/avisados.js:11-34`) | RF-033 a RF-035; spec 001 RF-018; spec 002 RF-029 | Identificar el pago con `cobro_id` y `numero` en el mensaje, el `tag` (`pago-<cobro_id>-<numero>`), el `postMessage` y la URL (`/?cobro=<id>&pago=<numero>`). La página sube la marca de `Avisados` de ese cobro. El `transaccion_id` nunca sale del servidor. Se ajustan DP-9, DP-10 y los dos contratos. No hace falta un C-n | Aceptada (Hugo, 2026-11-29): `cobro_id` y `numero` |
| QP-2 | Ambigüedad | Hay cuatro huecos en los reintentos y el reinicio. (a) RF-023 permite como máximo 3 reintentos en 60 s, pero `data-model.md` §3 retoma al arrancar las pendientes de hasta 24 h, y RF-063 de la 003 pide seguir mandando después de reiniciar: los dos requisitos no se concilian por escrito. (b) Con 10 s de espera, el reintento de los 5 s puede empezar mientras sigue el primer intento. (c) Si la reserva se hace dentro de la tarea aparte, un reinicio entre guardar el pago y reservar deja el pago sin notificar. Además, ninguna prueba comprueba que una pendiente se mande después de reiniciar. (d) El ciclo de vida solo cancela su propia tarea (`backend/app/main.py:229-249`); nada guarda ni cancela las tareas de envío | RF-020, RF-023; spec 003 RF-063 | Agregar DP-16 con cuatro reglas. (1) El oyente espera la reserva y después programa el envío. (2) Cada reintento empieza en el momento más tarde entre su marca (5, 20 o 60 s) y el fin del intento anterior. (3) Al arrancar, cada `pendiente` de menos de 24 h se manda con los reintentos que le queden: RF-023 rige dentro de una misma corrida y RF-063 cubre el reinicio. (4) El `Notificador` guarda sus tareas y las cancela al apagar, y las deja en `pendiente`. Agregar la prueba `test_tras_reiniciar_se_manda_una_notificacion_pendiente` | Aceptada (Hugo, 2026-11-29): DP-16 con las 4 reglas |
| QP-3 | Hueco | `web-avisos.md` §3 no dice qué mostrar con el permiso `granted` y sin suscripción. Pasa cuando Safari la retira, cuando falla la suscripción después de aceptar o cuando el navegador la renueva. Es justo el caso que motivó RF-012, y hoy ninguna fila de la tabla lo cubre | RF-008, RF-012 | Con `granted` y sin suscripción, la página se vuelve a suscribir en silencio, sin pedir el permiso, y manda la suscripción al servidor. Si falla, muestra «Activar avisos de pago», y al tocarlo reintenta sin volver a pedir el permiso. Agregar una prueba | Aceptada (Hugo, 2026-11-29): suscribirse de nuevo en silencio |
| QP-4 | Hueco | Hay tres problemas en la validación de las rutas de avisos. (a) El manejador global de errores de validación responde «Los datos del cobro no son válidos.» en cualquier ruta (`backend/app/main.py:312-320`): si las rutas nuevas usan modelos de pydantic, el texto no es el del contrato. (b) `avisos-api.md` responde 400 a un cuerpo que no es JSON, pero el servidor usa 422 para eso (`leer_solicitud`, `main.py:128-134`). (c) Hoy nada limita el tamaño del cuerpo: el tope de 4 KB no tiene mecanismo ni prueba | RF-048, RF-049, RF-054 | Validar a mano, como `leer_solicitud`: leer el cuerpo, y si pasa de 4096 bytes o no es JSON, responder 422 con el mensaje de cada ruta. Quitar el 400 del contrato. Agregar `test_una_suscripcion_de_mas_de_4_kb_se_rechaza` y `test_una_suscripcion_que_no_es_json_se_rechaza` | **Cambiada** (Hugo, 2026-11-29): modelos de pydantic, con el manejador global eligiendo el mensaje según la ruta, y un middleware que aplica el tope de 4 KB. Se mantienen las 2 pruebas y se suma una de que las rutas de cobros siguen con su mensaje |
| QP-5 | Ambigüedad | R-10 pone un doble de `navigator.serviceWorker.register` en cada página, pero §7 da la prueba de RF-005 (sin conexión) como integración web. Con el doble, ningún trabajador real se instala y esa prueba no puede correr. Sin el doble, un trabajador real se pondría en medio de todas las pruebas de la web de la 002 y la 004, que usan un servidor uvicorn real en localhost y lo reinician (`web/tests/servidor_simulado.py:210-258`). Además, Playwright con WebKit apenas maneja trabajadores | RF-004, RF-005 | Dejar el doble por defecto, para que las pruebas actuales no cambien. Agregar un accesorio `trabajador_real`, solo en Chromium, para RF-004 y RF-005 con `context.set_offline(True)`. WebKit y los celulares reales van a la guía | Aceptada (Hugo, 2026-11-29): doble por defecto y `trabajador_real` en Chromium |
| QP-6 | Promesa imposible | La puerta S2 es hoy, domingo 29 de noviembre, y pide que «el pago … llega como notificación aunque la web esté en segundo plano» (`docs/flujo-de-construccion.md`, tabla de puertas). El plan cierra el corte 1 el jueves 3 de diciembre. §6.4 dice que, si una puerta no se cumple, lo primero que se corta es F-12 (bocina), pero el plan programa F7 para el 4 de diciembre sin mencionarlo | §8; spec E-6 | Anotar en §8 que la notificación no llegó a S2 y que el corte 1 se movió al 3 de diciembre. F7 empieza solo si F6 cerró a más tardar el jueves 3. Si no, F-12 se corta según §6.4 y el corte 2 queda sin construir, anotado como TK | Aceptada (Hugo, 2026-11-29): F7 solo si F6 cierra a más tardar el jueves 3 |
| QP-7 | Caso límite | Hay tres huecos en el trabajador y el aviso de prueba. (a) Con `tag: "prueba"`, Chrome reemplaza la notificación anterior sin sonar si no lleva `renotify: true`. El segundo «Probar aviso» parece no llegar. (b) `clients.matchAll` sin `includeUncontrolled: true` no ve la página abierta antes de que el trabajador la controle (la primera carga). Entonces no se silencia la notificación ni le llega el `postMessage`. (c) Si el envío de la prueba recibe 404 o 410, el plan no retira la suscripción, porque solo el camino de `notificaciones` lo hace | RF-014, RF-024, RF-031, RF-035 | (a) Usar `renotify: true` con el `tag` de la prueba. (b) Llamar `matchAll({type: "window", includeUncontrolled: true})`. (c) Pasar el aviso de prueba por la misma clasificación del `Mensajero`, y retirar la suscripción con 404 o 410. Cada punto con su prueba de funciones puras o del backend | Aceptada (Hugo, 2026-11-29): se corrigen los tres puntos |
| QP-8 | Ambigüedad | R-7 no fija el formato de `VAPID_LLAVE_PRIVADA` ni valida `VAPID_CONTACTO`. `py_vapid` no exporta la llave privada en crudo, solo en PEM, y la carga con `from_raw` o `from_pem` ([código de py_vapid](https://raw.githubusercontent.com/web-push-libs/vapid/main/python/py_vapid/__init__.py)). RFC 8292 exige que el `sub` empiece con `mailto:` o `https:`, y los servicios rechazan una firma con un `sub` mal formado | RF-047 | La llave privada va como 32 bytes en base64url: el script la serializa con `cryptography` y el `Mensajero` la carga con `Vapid.from_raw`. `config.py` deja los avisos apagados si el contacto no empieza con `mailto:` o `https:`, y entonces `GET /api/avisos/llave` responde 503. Agregar una prueba | Aceptada (Hugo, 2026-11-29): base64url en crudo y validación del contacto |

**Erratas sin efecto en el comportamiento** (corregidas el 2026-11-29):
1. CE-009 no tiene fila en §7. Lo cubren las pruebas de RF-009 y RF-011.
2. El contrato del trabajador usa `badge`, pero no hay ícono de insignia en `web/iconos/` (§3.2 y `web-avisos.md` §1). Hay que agregar uno monocromo de 96 px o quitar `badge`.
3. `quickstart.md` paso 6: en iPhone, el cobro se crea desde la web instalada. Esta guarda sus datos aparte de Safari, así que un cobro creado en Safari no avisa a la web instalada.
4. §3.2: `servidor_simulado.py` también debe aceptar `dispositivo` en `POST /api/cobros`, no solo las rutas de avisos.
5. F7: el criterio de #124 pide demostrarlo con un cobro real de $0.01, y se oye «Recibiste un centavo». Hay que sumarlo al cierre de F7 y al corte 2 de `quickstart.md`.

**Lo que se comprobó, por bloque:**
- **1. Coherencia interna:** cada RF de la spec tiene pieza, contrato o prueba (falta solo CE-009, errata 1). Los DP, R, H, E y QA citados existen. No quedan `[NECESITA ACLARACIÓN]`. La verificación de la constitución recorre I a X con los nombres de `.specify/memory/constitution.md`. El siguiente `C-n` libre es `C-18`, y ningún hallazgo lo necesita.
- **2. Otras specs, plan del hackathon y reglas:** los RF citados de la 001 (RF-018, RF-022, RF-044 a RF-053), la 002 (RF-029, RF-045, RF-054, RF-055, RF-075, RF-080) y la 003 (RF-017, RF-018, RF-022, RF-051, RF-054, RF-062, RF-063) existen y dicen lo que se les atribuye. El contrato de la 001 choca con el plan (QP-1). La puerta S2 y §6.4 chocan con las fechas (QP-6). Las reglas del hackathon se cumplen: cobro real de $0.01 en F6, demo en producción, llaves solo en el servidor y sin reventa del API. Issues #22, #33, #122, #123 y #124: el único criterio sin cubrir es el $0.01 de #124 (errata 5).
- **3. Código:** se confirmaron H-1 a H-14 en su archivo y línea. Las 4 vías pasan por `registrar_pago`, que es asíncrono y corre en el mismo bucle de eventos (`backend/app/respaldo.py:45`, `backend/app/tareas.py:73` y `:175`), así que `asyncio.create_task` sirve. `OrigenEnPosts` solo cubre `/api/cobros` (`backend/app/origen.py:31-40`) y `LimitePorIp` se puede reusar. Las migraciones siguen el patrón de RLS, `revoke` y vista `security_invoker`. Pruebas del backend: 227 pasan y 35 se saltan (2026-11-29).
- **4. API de pey:** el webhook QR trae `amount`, `concept`, `datePaid` (segundos Unix), `transactionId`, `codiQrId`, `metadata`, `numRef` y `type` ([docs.pey.mx](https://docs.pey.mx/en/docs/webhooks/codi/qr/)). La página no dice nada de reintentos (coincide con H-13). El plan no usa ningún campo ni ruta nueva de pey.
- **5. Fuentes y dependencias externas:** `pywebpush` 2.x: `WebPusher.encode` cifra sin red y con `aes128gcm` devuelve solo `body`. `Vapid` es `Vapid02`, que firma `vapid t=…,k=…` como pide `mensaje-push.md` ([código de pywebpush](https://raw.githubusercontent.com/web-push-libs/pywebpush/main/pywebpush/__init__.py)). Los dueños y estados de las dependencias de la spec §7 siguen igual. Sin llaves, la web cae al aviso en la página.
- **6. Ambigüedades y casos límite:** se revisaron vacío, repetido, tardío, reinicio, sin conexión, permiso en cada estado, iPhone sin instalar, 320 px, lector de pantalla y sonido bloqueado. Salieron QP-2, QP-3, QP-5 y QP-7.
- **7. Seguridad y rendimiento:** secretos solo en el servidor, firma del webhook sin cambios, lista de anfitriones contra SSRF, límites por IP y por dispositivo, y `Origin` en los POST nuevos. Lo que falta está en QP-4 y QP-8. Las metas de 5 s y 3 s se miden en F6.
- **8. Construibilidad y reparto:** los dueños coinciden con `docs/flujo-de-construccion.md` (Hugo en el backend, Juan en la base y la QA, Leonel en la web y Miguel en el diseño). Las fechas chocan con S2 (QP-6). F4 depende del contrato de F2, que ya está escrito.

---

## 10. Seguridad

- **Secretos:**
  - `VAPID_LLAVE_PRIVADA` es `SecretStr` y vive en `backend/.env` y `.env.demo`; nunca va en respuestas, registros, capturas ni chats.
  - El script no la imprime.
  - Una prueba revisa que ningún archivo de `web/` la contenga (CE-008).
  - `GET /api/avisos/llave` solo devuelve la pública.
- **Firma de webhooks:** sin cambios. Un aviso sin firma no llega a `registrar_pago` y no dispara nada (RF-022, CE-005).
- **Entradas:**
  - `dispositivo`: exactamente 43 caracteres base64url.
  - `endpoint`: https, máximo 2048 caracteres y anfitrión permitido.
  - `p256dh`: 87 caracteres base64url (65 bytes, punto P-256 sin comprimir).
  - `auth`: 22 caracteres base64url (16 bytes).
  - El cuerpo de las rutas de avisos tiene un tope de 4 KB, que aplica un middleware (DP-17).
- **Abuso de la demo pública:**
  - suscripciones: 10 por minuto por IP;
  - avisos de prueba: 3 por minuto por dispositivo y 10 por minuto por IP;
  - revisión de `Origin` en los POST nuevos;
  - CORS sin cambios.
- **SSRF:** lista de anfitriones de los servicios de notificaciones (DP-5).
- **Suplantación del dispositivo:** identificador de 256 bits, guardado con hash, nunca devuelto y fijado solo al crear el cobro (RF-051 a RF-053).
- **Datos de quien paga:** el texto solo usa monto, concepto y hora; nunca `metadata` (RF-029, spec 003 RF-009).

---

## 11. Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Safari ignora `silent` | Con la página a la vista, en iPhone suenan la página y la notificación | Aceptado en la spec (§7); se anota en la guía |
| iPhone retira la suscripción (envíos sin mostrar, errores del trabajador) | El dispositivo deja de recibir sin aviso | Siempre `showNotification` dentro de `waitUntil` (DP-8); confirmación al abrir (RF-012) |
| El servicio de Apple responde 201 aunque la suscripción ya no sirva | Se "mandan" notificaciones que no llegan | Confirmación al abrir; guía con «Probar aviso» |
| El túnel o el servicio tardan más de 5 s | Falla CE-001 | Medir en F6; la meta tolera 1 de cada 10 |
| pey no reintenta un aviso después de la ventana | Ese pago no se registra ni se notifica | Aceptado en la spec (QA-2) |
| `pywebpush` lo mantiene una sola persona y trae `requests` y `aiohttp` | Riesgo de mantenimiento y peso | Solo se usan 2 funciones estables; versión fijada en `uv.lock` |
| El trabajador guarda una versión vieja | La web instalada no se actualiza | Red primero, `updateViaCache: "none"` y `skipWaiting` (DP-7) |
| Sin voz en español en el dispositivo | La bocina no habla | Queda el sonido (RF-043); se anota en la guía |
| #21 y #118 no llegan | Íconos y controles provisionales en la demo | DP-12 y DP-13 |
| Sonido doble con la página en segundo plano y el canal vivo | La página y la notificación suenan a la vez | DP-9 cubre los pagos ya notificados; si el canal llega antes, se acepta |
| El corte 1 no cierra el jueves 3 | La demo queda sin bocina | F7 solo empieza si F6 cerró a tiempo; si no, F-12 se corta según §6.4 (QP-6) |

---

## 12. Seguimiento de complejidad (Complexity Tracking)

| Excepción | Por qué hace falta | Alternativa más simple descartada y por qué |
|---|---|---|
| Principio VII: la notificación del sistema tiene una meta de 5 s en 9 de cada 10 intentos, no 3 s (spec E-4 y QA-9) | Pasa por los servicios de Google, Apple o Microsoft, que no controlamos. El principio VII lo sigue cumpliendo el aviso en la página (spec 002, CE-002) | Exigir 3 s: el CE fallaría por causas ajenas. Hugo la decidió el 2026-11-29 |

---

## 13. Aprobación

- [x] Plan revisado con `/qa-spec 005 plan` y todos los hallazgos QP decididos (2026-11-29).
- [x] Aprobado por Hugo el 2026-11-29. Aprobar no autoriza a empezar `tasks.md`: se espera a que Hugo lo pida.

---

## 14. Registro de implementación

| # | Fecha | Qué | Por qué | Afecta |
|---|---|---|---|---|
| TK-1 | 2026-11-29 | AlmacenEnMemoria rechaza con ErrorDeDatos las reservas sin pago, cobro o dispositivo y las marcas fuera de los checks de 0005 | Revisión de F1: el doble debe fallar como PostgreSQL para que F2 pruebe en memoria la falla de reserva (QT-3) | backend/app/almacen.py, backend/tests/test_almacen.py |
| TK-2 | 2026-11-29 | Las lecturas de cobros siguen en la tabla cobros; T009 decía cobros_con_estado por errata | Revisión de F1: la vista no aporta nada a esas lecturas | backend/app/almacen_postgres.py, tasks.md T009 |
| TK-3 | 2026-11-29 | `TopeDeCuerpo` termina al recibir `http.disconnect` | Revisión de F2 | `backend/app/avisos.py`, `backend/tests/test_avisos_api.py` |
| TK-4 | 2026-11-29 | Si falla la consulta de notificaciones pendientes, `arrancar()` registra el error y el servidor arranca. Si falla una carga individual, sigue con las demás | Revisión de F2 | `backend/app/notificaciones.py`, `backend/tests/test_avisos_api.py`, `backend/tests/test_notificaciones.py` |
| TK-5 | 2026-11-29 | Un error de red cuenta como temporal. Si falla el retiro, se registra el fallo y se intenta marcar `vencida`. Si falla la marca de un temporal, se registra el fallo y siguen los reintentos | Revisión de F2 | `backend/app/notificaciones.py`, `backend/tests/test_notificaciones.py` |
| TK-6 | 2026-11-29 | El aviso de prueba se programa en segundo plano. Si falla la consulta al almacén, la ruta devuelve 503 con el mensaje aprobado en el contrato | Revisión de F2 | `backend/app/avisos.py`, `backend/app/notificaciones.py`, `backend/app/main.py`, `backend/tests/test_avisos_api.py`, `contracts/avisos-api.md` |
| TK-7 | 2026-11-29 | `crear_app` acepta `cliente_push` para que `Mensajero` use un cliente HTTP inyectado | Revisión de F2 | `backend/app/main.py`, `backend/tests/test_avisos_api.py` |
| TK-8 | 2026-11-30 | `debe_atender` pasa a `sw_logica.js` como función pura; el trabajador ya no tiene código para guardar respuestas; usa `cache: "no-cache"`; la insignia es blanca sobre transparente | Revisión de F3 | `web/js/sw_logica.js`, `web/sw.js`, `web/iconos/insignia-96.png`, `web/tests/conftest.py`, `web/tests/test_instalable.py`, `specs/005-aviso-de-pago/contracts/web-avisos.md` |
| TK-9 | 2026-11-30 | La apertura desde una notificación comparte la consulta del mismo cobro si ya está en curso. Al abrir la web, `Escuchas` restaura el cobro antes de mostrar el pago elegido. El aviso de un cobro anterior se reutiliza si llega por la apertura y por la escucha. Un 404 del cobro elegido conserva el teclado. | T040: preservar el límite de una consulta en curso y un aviso por pago (spec 002, RF-079 y RF-029), el pago elegido y la limpieza silenciosa de la URL (contrato web §4). | `web/js/app.js`, `web/js/escucha.js`, `web/js/servidor.js`, `web/js/vistas.js`, `web/tests/test_abrir_desde_notificacion.py` |
| TK-10 | 2026-11-30 | Siete comparaciones del cuerpo de `POST /api/cobros` en las pruebas de las specs 002 y 004 ignoran solo `dispositivo` mediante `sin_dispositivo()` de `conftest.py`. | Revisión de F4. Desde F4, cada cobro envía `dispositivo` si está disponible (RF-051). T034 comprueba ese campo por separado. | `web/tests/conftest.py`, `web/tests/test_crear_y_mostrar_qr.py`, `web/tests/test_duracion_y_descarga.py`, `web/tests/test_monto_libre_y_reuso.py`, `web/tests/test_teclado.py` |
| TK-11 | 2026-11-30 | Hugo decidió entregar `sonidos.json` con `{"pago": null}`. Cuando indique un nombre válido, se descarga el audio y se usa como `blob:` a partir de la siguiente reproducción. | La petición directa del archivo pendiente devuelve 404 y Chromium y WebKit lo registran como error de consola, en contra de RF-077 de la spec 002. El `blob:` evita que el trabajador pierda la cabecera `Range` de Safari. Aplicarlo al reproducir evita interrumpir un `play()` pendiente. | `web/js/sonido.js`, `web/sonidos/sonidos.json`, `web/tests/servidor_simulado.py`, `web/tests/test_animacion.py`, `web/README.md`, `contracts/web-avisos.md` §5, `research.md` R-11, `plan.md` §4, `tasks.md` T043, T045 y T046 |
| TK-12 | 2026-12-01 | El aviso de prueba llega sin sonido, porque «Probar aviso» siempre se toca con la web a la vista. Hugo decidió conservar el comportamiento y corregir solo la documentación. | T050, Android: la prueba nunca sonó y el pago sí sonó en la página. Cumple RF-031, que silencia toda notificación con la web a la vista. RF-014 y CE-012 no piden sonido. Quickstart §3 esperaba que cada prueba volviera a sonar. | `quickstart.md` §3 paso 5, `contracts/web-avisos.md` §2, `verification-guide.md` F6 paso 5, `guia-de-juan-f6.md` paso 5 |
| TK-13 | 2026-12-01 | Al abrir desde una notificación, los demás cobros recordados se consultan cuando termina la consulta del pago tocado. `index.html` precarga con `modulepreload` los 12 módulos que carga `app.js`. | T050, Android: el paso 7 tardó 4 s (CE-003 pide menos de 3). La web consultaba a la vez el pago tocado y unos 13 cobros anteriores, y el servidor solo tiene 3 conexiones a la base. Los módulos bajaban en cadena, en 4 vueltas por el túnel. Hugo eligió corregir las dos cosas. | `web/js/escucha.js`, `web/index.html`, `web/tests/test_abrir_desde_notificacion.py`, `web/tests/test_instalable.py`, `contracts/web-avisos.md` §4 |
| TK-14 | 2026-12-01 | Con la web a la vista, la notificación de un pago sonó junto con la página en Android 11 con Chrome 158. Hugo lo aceptó como límite del navegador, según el «donde el navegador lo permite» de RF-031, sin cambiar código. | T050, paso 8. El código que decide el silencio es el mismo del aviso de prueba, que sí llegó callado en el paso 5 del mismo equipo, así que la causa no se confirmó. | `verification-guide.md` F6 paso 8 |
| TK-15 | 2026-12-01 | La marca de pagos ya mostrados se guarda por cobro en `localStorage` (`pago_facil_avisados`, hasta 100 cobros). Al abrir la web, un cobro anterior recuperado solo muestra la tarjeta de los pagos que esta web no había mostrado. Si la marca no tiene forma válida, se ignora entera. | F6, Android y iPhone: cada vez que se abría la web salían las tarjetas de todos los pagos anteriores. La marca vivía solo en memoria, en contra de la spec 002, RF-075 («recibió pagos mientras la página estaba cerrada»). Es un fallo de nuestro código. Hugo pidió corregirlo; las pruebas de la spec 002 no cambiaron. | `web/js/avisados.js`, `web/js/memoria.js`, `web/js/escucha.js`, `web/tests/test_tarjetas_repetidas.py` |
| TK-16 | 2026-12-01 | F7 toca tres archivos más de los que nombran T055 y T056. `escucha.js` pasa el pago al aviso con sonido; `index.html` precarga `bocina.js`; `app.js` conecta el interruptor. El toque que repite un sonido bloqueado también dice el enunciado vacío de la voz. | El aviso con sonido no recibía el pago y la bocina necesita su monto. La prueba de TK-13 exige precargar cada módulo que carga `app.js`. Ese toque es el único gesto que deja hablar después en Safari (R-9); el pago ya mostrado sigue sin anunciarse (RF-050). | `web/js/escucha.js`, `web/js/app.js`, `web/index.html` |
| TK-17 | 2026-12-02 | En el iPhone de Hugo la bocina no habló con un pago real: `getVoices()` regresa vacío al abrir la web, se llena tarde y vuelve a vaciarse a ratos (0, 69, 0, 70 voces). La bocina ahora pide las voces al abrir, recuerda la voz en español en cuanto llega y, si al anunciar la lista viene vacía, usa la recordada o espera hasta 2 s a que llegue; sin voz en español queda solo el sonido. | La bocina leía la lista justo al llegar el pago, la veía vacía y se callaba, aunque el iPhone sí habla español (comprobado en la consola). Hugo eligió esperar y recordar sobre hablar por idioma, que pedía un `C-18`: así RF-043 no cambia y nunca se habla en otro idioma. | `web/js/bocina.js`, `web/tests/conftest.py`, `web/tests/test_bocina.py` |
| TK-18 | 2026-12-02 | `backend/.env.demo.example` suma `VAPID_LLAVE_PRIVADA`, `VAPID_LLAVE_PUBLICA` y `VAPID_CONTACTO`, vacías y con el comando del script. T058 no nombra ese archivo. | FN, T058: `docs/operacion-demo.md` §9 pide actualizar la plantilla al agregar una variable, y faltaba desde F1. Sin esas líneas, una demo armada desde la plantilla tomaría las llaves de desarrollo de `backend/.env` (spec 003, DP-44). | `backend/.env.demo.example`, `docs/operacion-demo.md` |
