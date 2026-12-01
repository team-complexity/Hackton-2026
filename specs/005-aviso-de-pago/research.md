# Investigación: Spec 005 — Aviso de pago en todas partes

- **Fecha**: 2026-11-29
- **Plan**: [plan.md](plan.md) · **Spec**: [spec.md](spec.md)

Cada decisión lleva su formato: **Decisión**, **Por qué** y **Alternativas descartadas**. Las fuentes externas se citan con su URL.

---

## R-1. Librería para mandar las notificaciones (principio IX)

**Decisión (Hugo, 2026-11-29):** `pywebpush` 2.x solo para **cifrar** el mensaje (`WebPusher.encode`, cifrado `aes128gcm` del RFC 8188) y **firmar** con las llaves VAPID (`py_vapid`, que llega como dependencia de `pywebpush`). El **envío** lo hace `httpx`, que ya usamos con pey. La versión exacta se fija con `uv add` al implementar y queda en `uv.lock`.

| Criterio | A. pywebpush cifra + httpx envía (elegida) | B. pywebpush completo (`webpush_async`, aiohttp) | C. Paquete `webpush` 1.0.6 |
|---|---|---|---|
| Madurez | Librería de referencia del grupo web-push-libs, designada "proyecto crítico" en PyPI | Igual que A | Poco usada; mantenimiento incierto |
| Pruebas | El servicio de notificaciones se simula con `httpx.MockTransport`, igual que pey (principio V) | Hay que simular aiohttp: otra herramienta | Igual que A |
| Async | Nativo con httpx | Nativo con aiohttp | Con httpx |
| Código propio | Armar 4 encabezados (`TTL`, `Urgency`, `Content-Encoding`, `Authorization`) | Mínimo | Mínimo |
| Dependencias de más | Trae `requests` y `aiohttp` sin usarlas | Trae `requests` sin usarla | Pocas |
| Curva de aprendizaje | Baja | Baja | Baja, pero con poca documentación |

**Por qué:** las pruebas del envío quedan iguales a las de pey, y los tiempos de espera y los registros se manejan en un solo cliente HTTP. El riesgo que señala el propio mantenedor (una sola persona) se acota porque solo se usan dos funciones estables.

**Fuentes:** [pywebpush en GitHub](https://github.com/web-push-libs/pywebpush), [PyPI](https://pypi.org/project/pywebpush/), [código 2.0.3 en Debian](https://sources.debian.org/src/python-pywebpush/2.0.3-1/pywebpush/__init__.py), [paquete webpush](https://pypi.org/project/webpush/).

---

## R-2. Qué exigen los navegadores al recibir una notificación

**Decisión:** el trabajador de la web (*service worker*) **siempre** muestra una notificación por cada mensaje que recibe, dentro de `event.waitUntil`. Con la página a la vista, la muestra con `silent: true` (RF-031, QA-1).

**Por qué:** Safari exige `userVisibleOnly: true`, y si un mensaje no muestra notificación retira la suscripción; el código de WebKit la quita después de 3 envíos así. Chrome muestra un aviso genérico si no se muestra nada. Además, si `showNotification` corre fuera de `waitUntil`, Safari lo cuenta como envío sin mostrar.

**Límite conocido:** `silent` funciona en Chrome. En Safari no está claro que se respete (bug de WebKit 254562), así que en iPhone puede sonar también la notificación con la página a la vista; la spec ya lo acepta (§7).

**Fuentes:** [WebKit, Meet Web Push](https://webkit.org/?p=12945), [commit "Enforce silent push quota"](https://webkit.googlesource.com/WebKit/+/108ccb442e40e9705d212e74c1f213e3b5a0ea05), [Apple: web push en Safari](https://developer.apple.com/documentation/usernotifications/sending-web-push-notifications-in-web-apps-and-browsers), [MDN: Notification.silent](https://developer.mozilla.org/docs/Web/API/Notification/silent), [WebKit bug 254562](https://bugs.webkit.org/show_bug.cgi?id=254562).

---

## R-3. Web instalable sin librerías

**Decisión:** un manifiesto `web/manifest.json` y un trabajador clásico `web/sw.js` en la raíz (alcance `/`), escritos a mano, sin Workbox ni empaquetador. El trabajador usa **red primero** para todo lo propio y solo usa la copia guardada si no hay conexión, para mostrar `sin_conexion.html` (RF-005). Nunca guarda nada de `/api/` (RF-003). Al instalarse llama `skipWaiting()` y al activarse `clients.claim()`, y se registra con `updateViaCache: "none"` (RF-004).

**Por qué:**
- La web es JS sin framework (#115 sigue abierto).
- Con red primero, cada apertura con conexión ya trae la versión nueva. RF-004 pide "a más tardar la segunda".
- El manifiesto se llama `.json` porque `StaticFiles` de Starlette sirve la extensión `.webmanifest` sin un tipo seguro.
- El trabajador es clásico (`importScripts`) y no módulo, porque no está claro que todos los Safari 16.4+ admitan trabajadores de tipo módulo.

**Alternativas descartadas:**
- Workbox: es una pieza nueva para cuatro reglas.
- Caché primero: arriesga mostrar una versión vieja o estados viejos (RF-003).

**iPhone:** las notificaciones solo funcionan con la web instalada en la pantalla de inicio y con iOS 16.4 o posterior (fuente de Apple en R-2). Para detectar "Safari sin instalar" se usa `navigator.standalone === false` en un dispositivo iOS.

---

## R-4. Identificador del dispositivo (E-1, QA-5)

**Decisión:** la web genera una sola vez 32 bytes aleatorios con `crypto.getRandomValues`, en base64url (43 caracteres), y los guarda en `localStorage`. Los manda al crear cada cobro y al suscribirse. El servidor **solo guarda su SHA-256** (64 caracteres hex): en `cobros.dispositivo_hash` y como llave de la suscripción.

**Por qué:**
- 256 bits no se pueden adivinar (RF-051).
- Con el hash, una filtración de la base de datos no permite hacerse pasar por un dispositivo.
- El identificador nunca vuelve en una respuesta (RF-052), y el hash tampoco, porque `Cobro.publico()` no lo incluye.

**Alternativas descartadas:**
- Usar el `endpoint` de la suscripción como identificador: cambia cuando el navegador renueva la suscripción, y un cobro creado antes de suscribirse quedaría sin dispositivo.
- Una galleta (*cookie*) de sesión: el servidor no tiene sesiones y la CSP es del mismo origen; no aporta nada.

**Limitación aceptada:** si se borran los datos del navegador o se reinstala la web, el identificador cambia (spec §7).

---

## R-5. Gancho único en las cuatro vías de registro (QA-2)

**Decisión:** `RepositorioCobros.registrar_pago` (`backend/app/cobros.py:284`) es el único lugar por el que pasa todo pago nuevo:
- aviso de pey: `main.py` → `respaldo.registrar_y_avisar`;
- reintento de un aviso guardado: `tareas.py:73`;
- consulta de respaldo: `respaldo.py:86`;
- conciliación: `tareas.py:175`.

Se le agrega una lista de **oyentes** que se llaman con `(cobro, pago)` cuando el pago es nuevo y ya quedó guardado. El `Notificador` se suscribe al arrancar la app.

**Por qué:**
- Cumple el principio II: la notificación cuelga de la misma transición que ya deduplica por `transactionId`.
- Cubre también la conciliación, que hoy no publica en el canal.
- No duplica la llamada en cuatro lugares.

**Cómo no frena a pey:** el oyente solo programa la tarea, con `asyncio.create_task`, y el envío corre aparte. Así el webhook responde a pey sin esperar al servicio de notificaciones.

**Alternativa descartada:** llamar al notificador desde `registrar_y_avisar` deja fuera la conciliación (`tareas.py:175`).

---

## R-6. Envío, reintentos y suscripciones vencidas

**Decisión:**

**Encabezados**
- `TTL: 86400`: el servicio conserva el mensaje hasta 24 h si el celular está sin conexión.
- `Urgency: high`.
- `Content-Encoding: aes128gcm`.
- `Authorization: vapid t=…, k=…`.
- `Topic`: no se usa. Cada pago es un mensaje aparte.

**Qué se hace con cada respuesta**

| Respuesta | Qué hace el servidor |
|---|---|
| 201 o 200 | Mandada |
| 404 o 410 | La suscripción ya no existe: se marca retirada (RF-024) |
| 429, 5xx o tiempo agotado (10 s) | Se reintenta a los 5, 20 y 60 s desde el primer intento. Son 3 reintentos como máximo dentro de 60 s (RF-023). Un reintento nunca empieza antes de que termine el anterior. Al reiniciar, las pendientes de menos de 24 h se mandan con los reintentos que les queden (plan DP-16) |
| Otro 4xx (400, 403, 413) | Fallida sin reintento, con su clase en el registro |

**Seguridad (SSRF):** el servidor solo manda a `endpoint` con `https://` en los anfitriones de los servicios conocidos:
- `fcm.googleapis.com` (Chrome, Edge, Android);
- `*.push.apple.com` (Safari);
- `updates.push.services.mozilla.com` (Firefox);
- `*.notify.windows.com` (Edge en Windows).

Cualquier otro anfitrión se rechaza al suscribir (RF-048).

**Fuente:** RFC 8030 (Web Push: 201 Created; 404/410 suscripción terminada) y RFC 8292 (VAPID).

---

## R-7. Llaves VAPID

**Decisión:** un par de llaves P-256 propio:
- la privada en `VAPID_LLAVE_PRIVADA`, como `SecretStr`;
- la pública en `VAPID_LLAVE_PUBLICA`;
- el contacto que exige VAPID (`sub`, con `mailto:` o `https:`) en `VAPID_CONTACTO`.

Las tres van en `backend/.env` y en `.env.demo`, con la variable vacía en `.env.example`. Las genera `backend/scripts/generar_llaves_vapid.py`, que **escribe directo en `backend/.env` sin imprimir la privada** (AGENTS.md §7).

**Formato (QP-8):**
- La privada son 32 bytes en base64url. `py_vapid` solo la exporta en PEM, así que el script la serializa con `cryptography`, y el envío la carga con `Vapid.from_raw` ([código de py_vapid](https://raw.githubusercontent.com/web-push-libs/vapid/main/python/py_vapid/__init__.py)).
- La pública es el punto P-256 sin comprimir (65 bytes) en base64url, la misma que recibe la web.
- El contacto debe empezar con `mailto:` o `https:` (RFC 8292). Si no, los avisos quedan apagados y `GET /api/avisos/llave` responde 503.

**Qué pasa sin llaves:** `GET /api/avisos/llave` responde 503 y el servidor no intenta mandar nada. El cobro sigue funcionando con el aviso en la página.

**Contacto:** lo pone Hugo. Un agente no debe escribir el correo personal de nadie (privacidad).

---

## R-8. Texto de la notificación (RF-026, RF-028, RF-030)

**Decisión:** el texto lo arma el servidor:
- **Título:** «PAGO FÁCIL».
- **Cuerpo:** «Recibiste $1,250.50 · Tacos · 29 nov · 12:41».
- **Monto distinto:** se agrega « · Pediste $25.50».

La hora sale de `pagado_en` (los segundos Unix de `datePaid` de pey, o la hora del servidor) convertida a `America/Mexico_City` con `zoneinfo`. Los meses se escriben con una tabla propia en español (`ene`, `feb`…), sin depender del *locale* del sistema. El concepto va como texto plano: las notificaciones del sistema no interpretan HTML.

**Por qué:** una sola fuente de verdad, que se prueba con reloj controlado. Las apps nativas futuras podrán reusar el mismo texto.

**Fuente:** [webhook QR de pey](https://docs.pey.mx/en/docs/webhooks/codi/qr/): `datePaid` en segundos Unix.

---

## R-9. Bocina (RF-041 a RF-046, RF-050)

**Decisión:**
- **Voz:** `speechSynthesis` del navegador. Se usa una voz cuyo `lang` empiece con `es`, prefiriendo `es-MX`. Si no hay ninguna, no se habla (RF-043).
- **Texto:** una función pura `monto_hablado(centavos)` en `web/js/bocina.js`, sin librería, que cubre de $0.01 a $999,999,999.99 (por ejemplo, «mil doscientos cincuenta pesos con cincuenta centavos», «un peso», «un centavo»).
- **Orden:** una cola con `onend`, para que un anuncio no corte al siguiente (RF-046).
- **Desbloqueo:** el primer toque que ya desbloquea el sonido (spec 002, RF-054) también habla un enunciado vacío, porque Safari pide un gesto antes de la primera voz (QA-6).
- **Preferencia:** en `localStorage`, encendida si no hay valor guardado (RF-045).

**Alternativa descartada:** `Intl.NumberFormat` con estilo `spellout`, porque no existe en los navegadores.

---

## R-10. Pruebas de la web sin servicio de notificaciones real

**Decisión:** el guion que ya se inyecta antes de cada página (`web/tests/conftest.py`, `_ARRANQUE`) suma dobles de:
- `Notification.requestPermission`;
- `navigator.serviceWorker.register` y `ready`;
- `PushManager.subscribe`;
- `speechSynthesis`.

Todos registran lo que se les pide, igual que hoy se hace con `play()` y `vibrate`. Están activos por defecto, así que las pruebas de las specs 002 y 004 no cambian. Un accesorio `trabajador_real`, solo en Chromium, quita el doble del trabajador para probar la versión nueva (RF-004) y la página sin conexión (RF-005) con `context.set_offline(True)`. WebKit y los celulares reales van a la guía (QP-5).

La lógica del trabajador va en `web/js/sw_logica.js`, en funciones puras: armar las opciones de la notificación, decidir el silencio y armar la URL al tocar. El trabajador la carga con `importScripts`, y las pruebas la cargan en una página.

El servidor simulado de la web suma las rutas de `contracts/` (llave, suscripción y prueba).

**Por qué:** Playwright sin pantalla no tiene un servicio de notificaciones real. Así se prueba todo lo nuestro, y lo que depende del sistema operativo va a la guía manual.

---

## R-11. Animación de pago recibido (RF-038, RF-039)

**Decisión:**
- **Animación:** CSS en `estilos.css`, aplicada al mostrar la vista Pago recibido: escala de 0.9 a 1 y una palomita que se dibuja, en 600 ms (el tope es 1.5 s).
- **Reducir movimiento:** con `@media (prefers-reduced-motion: reduce)`, sin movimiento, solo el cambio de color.
- **Sonido:** se queda el WAV de dos tonos de la spec 002 mientras `/sonidos/sonidos.json` indique `{"pago": null}` o falle la carga. Cuando Miguel entregue #33, se sube a `web/sonidos/`, se escribe su nombre simple `.mp3` o `.wav` en `sonidos.json` y se anota su licencia en el README de la web. `sonido.js` usa una URL `blob:` para reproducir el archivo descargado con 200 y la aplica al iniciar la siguiente reproducción (E-5, RF-040, TK-11).
