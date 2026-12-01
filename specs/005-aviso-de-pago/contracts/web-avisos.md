# Contrato: web instalable, avisos y bocina (comportamiento de la pantalla)

- **Spec**: 005 · **Plan**: §4, DP-7 a DP-10, DP-12, DP-13; QP-1, QP-3, QP-5, QP-7 · **Investigación**: R-2, R-3, R-4, R-9 a R-11
- Las pruebas lo comprueban con los dobles de R-10. Lo que depende del sistema operativo va a la guía de verificación.

---

## 1. Manifiesto `web/manifest.json` (RF-001, RF-002)

| Campo | Valor |
|---|---|
| `name` / `short_name` | `PAGO FÁCIL` |
| `start_url` / `scope` | `/` |
| `display` | `standalone` |
| `background_color` / `theme_color` | Los colores actuales de `estilos.css` |
| `icons` | 192×192, 512×512 y 512×512 `maskable` (PNG en `web/iconos/`, provisionales hasta #21). Aparte, una insignia monocroma de 96×96 para el `badge` de la notificación |
| `lang` | `es-MX` |

`index.html` suma `<link rel="manifest">`, `<meta name="theme-color">`, `<link rel="apple-touch-icon">` (180×180) y `<meta name="apple-mobile-web-app-capable" content="yes">`.

---

## 2. Trabajador `web/sw.js` + `web/js/sw_logica.js`

| Evento | Comportamiento | Requisitos |
|---|---|---|
| `install` | Guarda en caché `sin_conexion.html`, `estilos.css` y los íconos; llama `skipWaiting()` | RF-004, RF-005 |
| `activate` | Borra cachés de versiones anteriores; llama `clients.claim()` | RF-004 |
| `fetch` (mismo origen, GET, fuera de `/api/`) | Red primero. Si la red falla en una navegación, responde `sin_conexion.html`. Nunca guarda respuestas | RF-003, RF-005 |
| `fetch` a `/api/` o de otro origen | No lo toca: pasa directo a la red | RF-003 |
| `push` | Dentro de `event.waitUntil`: lee el JSON, busca las ventanas con `clients.matchAll({type: "window", includeUncontrolled: true})`, para ver también la página que todavía no controla (QP-7), y **siempre** llama `showNotification(titulo, {body: cuerpo, tag, icon, badge, data, silent, renotify})`. El `tag` es `pago-<cobro_id>-<numero>` o `prueba`. La prueba lleva `renotify: true`, para que cada «Probar aviso» vuelva a mostrarse en lugar de reemplazar el anterior en silencio (QP-7). Como el botón se toca con la web a la vista, la prueba llega sin sonido (RF-031, TK-12). `silent: true` si alguna ventana tiene `visibilityState === "visible"`. Después, solo si ninguna ventana estaba a la vista, manda `postMessage({tipo: "notificado", cobro_id, numero})` a todas las ventanas (QP-1, QT-1): con la página a la vista suena el aviso en la página (RF-031) | RF-014, RF-031, RF-035; R-2 |
| `notificationclick` | Cierra la notificación. Si hay una ventana abierta, la enfoca y le manda `postMessage({tipo: "abrir_pago", cobro_id, numero})`; si no, abre `/?cobro=<cobro_id>&pago=<numero>` (QP-1). En una prueba, solo enfoca o abre `/` | RF-032 |

`sw_logica.js` expone para las pruebas las funciones puras `opciones_de_notificacion(mensaje, hay_ventana_visible)`, `mensaje_para_ventanas(mensaje, hay_ventana_visible)`, `url_al_tocar(mensaje)`, `debe_guardarse(peticion)` y `debe_atender(peticion)`, y la constante `OPCIONES_DE_BUSQUEDA` que usa `matchAll`.

**Registro:** `navigator.serviceWorker.register("/sw.js", {scope: "/", updateViaCache: "none"})` al cargar, si el navegador tiene `serviceWorker`.

---

## 3. Apartado de avisos (`web/js/avisos.js`)

**Identificador:** la clave `pago_facil_dispositivo` de `localStorage`, con 32 bytes aleatorios en base64url. Se crea una sola vez y viaja en cada `POST /api/cobros` y en las rutas de avisos (RF-051). Si `localStorage` no se puede usar, el cobro se crea sin `dispositivo` y el apartado dice que en ese navegador no hay avisos. En iPhone, Safari y la web instalada guardan sus datos aparte, así que cada una tiene su propio identificador: un cobro creado en Safari no avisa a la web instalada.

**Qué muestra** (el primer caso que se cumple):

| Condición | Se muestra | Requisitos |
|---|---|---|
| iOS y `navigator.standalone === false` | Pasos: «Para recibir avisos, toca Compartir y luego "Agregar a pantalla de inicio"» | RF-010 |
| Sin `serviceWorker`, `PushManager` o `Notification` | «En este navegador solo te avisamos con la página abierta» | RF-011 |
| `Notification.permission === "denied"` | «Los avisos están bloqueados. Actívalos en los ajustes del navegador para PAGO FÁCIL» | RF-009 |
| `Notification.permission === "default"` | Botón «Activar avisos de pago» y la frase «Para enterarte de tus pagos aunque la pantalla esté bloqueada» | RF-006 |
| `granted` y suscrito | «Avisos de pago activados» y el botón «Probar aviso» | RF-008, RF-013 |
| `granted` y sin suscripción | Se vuelve a suscribir en silencio, sin pedir el permiso: `GET /api/avisos/llave`, `pushManager.subscribe` y `POST /api/avisos/suscripcion`. Mientras tanto, y si falla, muestra «Activar avisos de pago»; al tocarlo reintenta sin volver a pedir el permiso (QP-3) | RF-008, RF-012 |

**Flujo de «Activar avisos de pago»** (RF-007, RF-008):
1. Al tocar, se llama `Notification.requestPermission()`.
2. Si es `granted`: `GET /api/avisos/llave`, después `pushManager.subscribe({userVisibleOnly: true, applicationServerKey})` y después `POST /api/avisos/suscripcion`.
3. Si algo falla, se muestra «No se pudieron activar los avisos. Intenta de nuevo.» y el cobro sigue normal.

**Confirmación al abrir** (RF-012): con `granted` y una suscripción existente (`pushManager.getSubscription()`), se repite `POST /api/avisos/suscripcion` en silencio. Si `getSubscription()` devuelve `null`, se sigue la fila «`granted` y sin suscripción» (QP-3).

**«Probar aviso»** (RF-014, RF-016): hace `POST /api/avisos/prueba` y muestra el `detail` si responde 404 o 429.

**Lugar y accesibilidad** (RF-055, DP-13):
- Un apartado plegable «Avisos» debajo del teclado, hasta que #118 decida dónde va.
- Cada control tiene un nombre accesible en español.
- Se usa a 320 px sin desplazamiento horizontal.
- No aparece en las vistas QR ni Pago recibido, así que nunca tapa el QR ni el aviso.

---

## 4. Abrir desde la notificación y pagos ya notificados (`web/js/app.js`)

| Caso | Comportamiento | Requisitos |
|---|---|---|
| La página carga con `?cobro=<id>&pago=<numero>`, o recibe `abrir_pago` (QP-1) | Consulta `GET /api/cobros/{id}`. Si es el cobro en pantalla, va a Pago recibido. Si es un cobro anterior en escucha, muestra su aviso (spec 002, RF-045). Si ya no está en escucha, muestra el aviso de RF-045 sin escucharlo otra vez (spec 002, RF-080). Siempre sin sonido. Después hace `history.replaceState` a `/`. Al cargar con la URL, los demás cobros recordados se consultan cuando termina la consulta del pago tocado (TK-13) | RF-033, RF-034; CE-003 |
| Llega `notificado` con `cobro_id` y `numero` (solo pasa si la página no estaba a la vista) | Se anota el par en un conjunto en memoria, sin tocar la marca de `Avisados` (QP-1, QT-1). Si después llega ese pago por el canal o por la consulta, se muestra sin sonido ni voz | RF-035 |
| El cobro de la URL no existe (404) | No muestra nada y limpia la URL | — |

---

## 5. Animación y sonido (`estilos.css`, `web/js/sonido.js`)

- La clase `pago-animado` se pone en la vista Pago recibido al mostrarla. Hace una escala de 0.9 a 1 y dibuja la palomita en 600 ms (RF-038).
- `@media (prefers-reduced-motion: reduce)` quita la animación de la escala y del trazo: el fondo cambia a verde y la palomita aparece completa, sin movimiento (RF-039).
- Al cargar, `sonido.js` lee `/sonidos/sonidos.json`. Se entrega con `{"pago": null}`, que conserva el WAV de dos tonos. Con respuesta 200 y un nombre simple de 1 a 40 caracteres minúsculos ASCII, dígitos, guiones o guiones bajos antes de `.mp3` o `.wav`, descarga `/sonidos/<nombre>`. Si el audio responde 200, crea una URL `blob:` para evitar que el trabajador interfiera con las peticiones por rangos de Safari. Aplica la nueva fuente al comienzo de la siguiente reproducción, de forma síncrona antes de `play()`. Ante datos inválidos, una respuesta distinta de 200 o un fallo de red se conserva el WAV (RF-036, RF-037, TK-11).

---

## 6. Bocina (`web/js/bocina.js`, corte 2)

| Pieza | Comportamiento | Requisitos |
|---|---|---|
| `monto_hablado(centavos)` | Función pura en español de México, para 1 a 99 999 999 999 centavos. Ejemplos: 1 → «un centavo», 100 → «un peso», 2100 → «veintiún pesos», 15000 → «ciento cincuenta pesos», 15050 → «ciento cincuenta pesos con cincuenta centavos», 100000 → «mil pesos», 125050 → «mil doscientos cincuenta pesos con cincuenta centavos», 99999999 → «novecientos noventa y nueve mil novecientos noventa y nueve pesos con noventa y nueve centavos» | RF-042, CE-014 |
| Voz | La primera de `speechSynthesis.getVoices()` con `lang` `es-MX`; si no hay, la primera que empiece con `es`. Si no hay ninguna, no se habla | RF-041, RF-043 |
| Cuándo | Después del sonido de pago recibido, solo si el sonido sí se reprodujo. No anuncia los pagos que se muestran sin sonido (bloqueo, recuperados o ya notificados), ni siquiera después del toque | RF-041, RF-050 |
| Cola | Un anuncio espera el `onend` del anterior | RF-046 |
| Control | Interruptor «Anunciar pagos en voz alta», con su nombre accesible, en el apartado «Avisos». La clave `pago_facil_bocina` vale `"si"` o `"no"` en `localStorage`; sin valor, está encendida | RF-044, RF-045 |
| Desbloqueo | El primer toque que desbloquea el sonido (spec 002, RF-054) también dice un enunciado vacío | RF-050; R-9 |
