# Guía de verificación: 005 Aviso de pago en todas partes

## F1 Llaves VAPID, migración 0005, almacén y dispositivo del cobro

Fecha: 2026-11-29. Hecha por Grok en `feature/122-aviso-push-servidor` (corte 1 del issue `#122`).

El servidor acepta un `dispositivo` de 43 caracteres al crear un cobro y guarda solo su SHA-256. Sin el campo, o con `null`, el cobro se crea igual y el hash queda vacío. Un valor mal formado responde 422 con `{"detail": "No se pudo identificar este dispositivo. Recarga la página."}` antes del límite por IP, sin llamar a pey y sin guardar el cobro. El hash no sale en la respuesta, en el canal ni en los registros, y cancelar no lo cambia.

`pywebpush` 2.5.0 y `py-vapid` 1.9.6 quedan fijos en `backend/uv.lock`. Las tres variables VAPID están vacías en `backend/.env.example`. Los avisos quedan activos solo si las tres tienen valor y el contacto empieza por `mailto:` o `https:`. El script `backend/scripts/generar_llaves_vapid.py` escribe la privada (32 bytes, base64url) y la pública sin comprimir (65 bytes, base64url) sin imprimir la privada. La migración `0005` agrega `cobros.dispositivo_hash`, las tablas `dispositivos` y `notificaciones`, vuelve a crear `cobros_con_estado` con `security_invoker` y les quita los permisos a `anon` y `authenticated`. No hay envío de notificaciones ni cambios en `web/`: eso es F2 y las fases de la web.

### Línea base y pruebas primero

Antes de instalar la librería, con el entorno ya sincronizado (`uv sync --directory backend --locked`):

```bash
uv run --directory backend pytest -q
```

Resultado: `227 passed, 35 skipped`. Las 35 omitidas son las de PostgreSQL desechable.

Después de `uv add --directory backend "pywebpush>=2,<3"`, la misma suite siguió en `227 passed, 35 skipped`.

Luego se escribieron las pruebas de T002 a T005, sin implementar todavía. En memoria fallaron 17:

- `Configuracion` no tenía `avisos_activos` ni `vapid_llave_privada`.
- No existía `backend/scripts/generar_llaves_vapid.py`.
- `Cobro` no tenía `dispositivo_hash`, así que un `POST /api/cobros` con dispositivo respondía 201 y el cobro no guardaba el hash.
- Un dispositivo de 42 caracteres, con `+`, número, lista u objeto también respondía 201 en lugar de 422.
- `AlmacenEnMemoria` no tenía `guardar_dispositivo`.

En PostgreSQL local, las pruebas nuevas de esquema y la lista de versiones fallaron porque no existían la columna, las tablas ni la versión `0005` (la lista aplicada terminaba en `0004`).

### Cierre

```bash
uv run --directory backend pytest -q
```

`244 passed, 48 skipped, 1 warning` en 3.80 s. El aviso es el de Starlette sobre `TestClient` y httpx; ya estaba antes de F1. Las 17 pruebas nuevas que corren sin base cubren las tres variables VAPID, el contacto, que la privada no sale en `repr`, el script (escribe, no pisa y firma), el hash del cobro, el 422 sin gastar el límite y el almacén en memoria. Las 13 omitidas de más son las de PostgreSQL de esta fase (7 del almacén, 5 del esquema y 1 de la migración `0005`).

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

`All checks passed!` y `42 files already formatted`.

```bash
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
uv run --directory backend pytest ../web -q
```

`All checks passed!`, `13 files already formatted` y `326 passed, 38 skipped, 1 warning` en 3 min 53 s. La web no cambió. El aviso es el de pytest sobre fixtures de clase, anterior a F1. En esta máquina los navegadores están en el caché de Playwright; sin esa ruta el lanzador busca un binario que no está.

```bash
PRUEBAS_DATABASE_URL="postgresql://$USER@127.0.0.1:5432/postgres" uv run --directory backend pytest tests/test_migraciones_postgres.py tests/test_esquema_postgres.py tests/test_almacen.py -q
```

Con PostgreSQL de Homebrew en Mac ese comando corre directo: la prueba crea su propia base `prueba_<aleatorio>` y la borra al terminar, sin tocar las demás. En el cierre de F1 dio `72 passed, 1 warning` en 6.83 s (el mismo aviso de Starlette). En CI corre con PostgreSQL 17 y la URL de `tasks.md`.

### Qué mirar a mano, sin secretos

No hace falta abrir `backend/.env`. En `backend/.env.example` las tres variables `VAPID_` están vacías y el comentario dice que el contacto lo pone Hugo.

Para ver el script sin tocar el `.env` real:

```bash
cd backend && uv run python scripts/generar_llaves_vapid.py --archivo /tmp/vapid-prueba.env
```

La terminal solo dice `Llaves VAPID escritas en /tmp/vapid-prueba.env`. El archivo tiene `VAPID_LLAVE_PRIVADA` y `VAPID_LLAVE_PUBLICA`. Volver a correrlo sin `--reemplazar` sale con error y no cambia el archivo. Borrar `/tmp/vapid-prueba.env` al terminar. No pegar esas llaves en el chat ni en el pull request.

### Commit sugerido

```text
feat(005): llaves VAPID, migración 0005, almacén de avisos y dispositivo del cobro (F1)
```

F1 y F2 van en `feature/122-aviso-push-servidor`. El pull request se abre al cerrar F2, con `Refs #122`. Juan revisa la migración `0005`.

### Correcciones de la revisión

Tras la revisión de F1 (Claude) se aplicaron los cuatro hallazgos y se registraron en `plan.md` §14 como `TK-1` y `TK-2`:

- **Hallazgo 1 (`TK-2`)**: en `backend/app/almacen_postgres.py` (`_SQL_POR_ID`, `_SQL_POR_QR` y `_SQL_VENTANA`) las lecturas de cobros volvieron de `cobros_con_estado` a la tabla `cobros` (conservando `dispositivo_hash` en el `select`), y en `specs/005-aviso-de-pago/tasks.md` (`T009`) se corrigió la errata que decía `cobros_con_estado` por `cobros`.
- **Hallazgo 2 (`TK-1`)**: en `backend/app/almacen.py`, `AlmacenEnMemoria.reservar_notificacion` rechaza con `ErrorDeDatos("reservar notificación", "ForeignKeyViolation")` cuando falta el pago, el cobro o el dispositivo (manteniendo antes el retorno `False` si `transaccion_id` ya estaba reservado), y `AlmacenEnMemoria.marcar_notificacion` rechaza con `ErrorDeDatos("marcar notificación", "CheckViolation")` los estados, intentos negativos o clases de error fuera de los checks de `0005`. En `backend/tests/test_almacen.py` se agregaron las dos pruebas parametrizadas en memoria y PostgreSQL (confirmadas en rojo en memoria antes de implementar `AlmacenEnMemoria`).
- **Hallazgo 3**: en `specs/005-aviso-de-pago/tasks.md` se actualizó la línea de **Estado** a `Aprobado · F1 terminada (Grok, 2026-11-29), con las correcciones de la revisión de Claude aplicadas por Gemini (TK-1, TK-2)` sin la nota previa a F1, y se agregaron `TK-1` y `TK-2` en `specs/005-aviso-de-pago/plan.md` (§14).
- **Hallazgo 4**: en esta guía se actualizó el comando de PostgreSQL local para Mac con Homebrew (`postgresql://$USER@127.0.0.1:5432/postgres`), aclarando que crea una base `prueba_<aleatorio>` y la borra al terminar, mientras CI corre con PostgreSQL 17 y la URL de `tasks.md`.

Resultados exactos tras aplicar las correcciones:

```bash
uv run --directory backend pytest -q
```

`246 passed, 50 skipped, 1 warning` en `3.39 s` (`0 failed`; las 50 omitidas son las de PostgreSQL desechable, incluidas las 2 variantes `[postgres]` de las pruebas nuevas de `test_almacen.py`; el aviso es el `StarletteDeprecationWarning` de `TestClient` y `httpx`).

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

`All checks passed!` y `42 files already formatted`.

```bash
PRUEBAS_DATABASE_URL="postgresql://$USER@127.0.0.1:5432/postgres" uv run --directory backend pytest tests/test_migraciones_postgres.py tests/test_esquema_postgres.py tests/test_almacen.py -q
```

`76 passed, 1 warning` en `7.09 s` (`0 failed, 0 skipped`; el mismo `StarletteDeprecationWarning`).

## F2 Notificador y rutas de avisos

Fecha: 2026-11-29. Hecha por Grok en `feature/122-aviso-push-servidor`, encima del commit `697e65a` de F1.

Cada pago nuevo, por aviso firmado, reintento, consulta de respaldo o conciliación, manda un solo mensaje cifrado al dispositivo de ese cobro. Los reintentos salen a los 0, 5, 20 y 60 s, sin empezar antes de que termine el anterior. Al arrancar, si la base de datos responde, se retoman las notificaciones pendientes de menos de 24 h. Al apagar se cancelan los envíos en curso y las notificaciones de pago siguen pendientes. `GET /api/avisos/llave`, `POST /api/avisos/suscripcion` y `POST /api/avisos/prueba` responden lo de `contracts/avisos-api.md`. Sin llaves VAPID el servidor no crea notificador y esas rutas responden 503. La web no cambia.

### Pruebas primero

Se escribieron T014 a T017 y se corrieron antes de implementar:

```bash
uv run --directory backend pytest tests/test_notificaciones.py tests/test_avisos_api.py -q --tb=line
```

`62 failed, 7 passed`. Las 7 que pasan son las 6 de las llaves de F1 y la de que un cobro inválido sigue diciendo «Escribe un monto mayor a $0 con máximo 2 decimales». Las otras fallan porque no existe `app.notificaciones` (`ModuleNotFoundError`) o porque `/api/avisos/*` responde 404.

### Cierre

```bash
uv run --directory backend pytest -q
```

`309 passed, 50 skipped, 1 warning` en 4.01 s. El aviso es el de Starlette sobre `TestClient`, anterior a F2. Las 50 omitidas siguen siendo las de PostgreSQL desechable.

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

`All checks passed!` y `45 files already formatted`.

```bash
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
uv run --directory backend pytest ../web -q
```

`All checks passed!`, `13 files already formatted` y `326 passed, 38 skipped, 1 warning` en 3 min 54 s. La web no cambió. El aviso es el de pytest sobre fixtures de clase.

```bash
PRUEBAS_DATABASE_URL="postgresql://$USER@127.0.0.1:5432/postgres" uv run --directory backend pytest tests/test_migraciones_postgres.py tests/test_esquema_postgres.py tests/test_almacen.py -q
```

`76 passed, 1 warning` en 7.44 s. F2 no toca el esquema: es el mismo resultado que tras las correcciones de F1. El aviso es el de Starlette.

### Correcciones de la revisión

1. **Desconexión al leer el cuerpo (`TK-3`).** `TopeDeCuerpo` termina al recibir `http.disconnect`, sin llamar a la ruta ni mandar una respuesta.
2. **Arranque con fallas de la base (`TK-4`).** El servidor arranca y `GET /salud` sigue disponible si falla la consulta de avisos pendientes. Si falla la carga de una pendiente, el notificador registra el error y sigue con las demás.
3. **Error de red y retiro de una suscripción (`TK-5`).** Un error de transporte es temporal y los intentos salen a los 0, 5, 20 y 60 s. Si falla el retiro de una suscripción vencida, el notificador registra el error e intenta marcar la notificación como `vencida`.
4. **Marca posterior a un fallo temporal (`TK-5`).** Si falla la marca en la base de datos tras un intento temporal, se registra el error y siguen los reintentos.
5. **Aviso de prueba en segundo plano (`TK-6`).** `POST /api/avisos/prueba` devuelve 202 al programar un envío único, sin crear una fila en `notificaciones`. Un 404 o 410 del servicio retira la suscripción. Si falla la consulta de la suscripción, la ruta devuelve 503 con el mensaje aprobado en el contrato.
6. **Cliente HTTP inyectable (`TK-7`).** `crear_app` acepta `cliente_push`. La prueba integra el arranque y el cierre de la aplicación, y comprueba que un webhook firmado de pey genera un aviso cifrado de tipo `pago`.
7. **Anotaciones de tipo.** `Oyente` declara el contrato asíncrono de los oyentes de pago e `incluir_avisos` recibe una instancia de `FastAPI`.

#### Resultados de la revisión

Las pruebas nuevas agregaron 13 casos al backend. La corrida final usó una configuración de pruebas aislada de los archivos locales de credenciales.

- `uv run --directory backend pytest -q` → `322 passed, 50 skipped, 0 failed`. Las omitidas requieren PostgreSQL. Hubo un aviso de deprecación de Starlette sobre `TestClient`.
- `uv run --directory backend ruff check .` → `All checks passed!`.
- `uv run --directory backend ruff format --check .` → `45 files already formatted`.
- `uv run --directory backend pytest ../web -q` → `326 passed, 38 skipped, 0 failed`. Hubo un aviso de deprecación de pytest sobre fixtures definidos como métodos de instancia.
- `uv run --directory backend ruff check --config pyproject.toml ../web` → `All checks passed!`.
- `uv run --directory backend ruff format --config pyproject.toml --check ../web` → `13 files already formatted`.
- `PRUEBAS_DATABASE_URL="postgresql://$USER@127.0.0.1:5432/postgres" uv run --directory backend pytest tests/test_migraciones_postgres.py tests/test_esquema_postgres.py tests/test_almacen.py -q` → `76 passed, 0 skipped, 0 failed`. Hubo un aviso de deprecación de Starlette sobre `TestClient`.

### Ver la llave sin secretos

Este comando no abre `backend/.env`. Arma una configuración vacía y solo imprime el código y el texto:

```bash
uv run --directory backend python -c '
from fastapi.testclient import TestClient
from app.config import Configuracion
from app.main import crear_app
aplicacion = crear_app(Configuracion(_env_file=None), tareas_en_segundo_plano=False)
with TestClient(aplicacion) as cliente:
    respuesta = cliente.get("/api/avisos/llave")
    print(respuesta.status_code)
    print(respuesta.json()["detail"])
'
```

Resultado: `503` y `Los avisos de pago no están configurados en el servidor`. También avisa que, sin `DATABASE_URL` en esa configuración aislada, los cobros quedan en memoria. No imprime llaves.

### Commit sugerido

```text
feat(005): notificación de pago desde el servidor con reintentos y rutas de avisos (F2)
```

El pull request lo abre Hugo después de la revisión de Claude, con `Refs #122`. F1 y F2 van en la misma rama.

## F3 Web instalable

Fecha: 2026-11-29. Hecha por Grok en `feature/22-web-instalable`, que sale de `main` con F1 y F2 ya unidos. No cambia `backend/`.

La web se instala con el nombre PAGO FÁCIL y abre a pantalla completa. `index.html` enlaza el manifiesto, el color de tema, el ícono de 180 px y `apple-mobile-web-app-capable`. Al cargar, si el navegador tiene `serviceWorker`, registra `/sw.js` con alcance `/` y `updateViaCache: "none"`. Un fallo de ese registro no impide cobrar. La política de seguridad de `index.html` no cambió: `default-src 'self'` ya cubre el manifiesto y el trabajador.

El trabajador es clásico (`importScripts("/js/sw_logica.js")`). En `install` guarda en la caché `pago-facil-v1` la página sin conexión, `estilos.css` y los íconos, y llama `skipWaiting()`. En `activate` borra las otras cachés y llama `clients.claim()`. En `fetch`, un GET del mismo origen y fuera de `/api/` va a la red primero y no guarda la respuesta. Si esa red falla en una navegación, responde «Sin conexión: no se puede cobrar. Revisa tu internet.». A `/api/` y a otros orígenes no los toca. `debe_guardarse` es falso en todos los casos, también en un GET propio.

Los 4 íconos del manifiesto y de iOS son provisionales hasta #21: fondo `#128a3e` (el `background` de la vista de pago en `estilos.css`) con «PF» en blanco. El manifiesto usa ese mismo verde en `background_color` y `theme_color`. La insignia de 96 px no va en el manifiesto: queda en `web/iconos/` para el `badge` de F4 y es «PF» blanco sobre fondo transparente (`TK-8`).

### Pruebas primero

Se escribieron T026, T027 y T028 y se corrieron antes de implementar:

```bash
uv run --directory backend pytest ../web/tests/test_instalable.py -q --tb=line
```

`7 failed, 3 skipped`. Las 3 omitidas son las de lógica pura y las del trabajador real en WebKit (`only_browser("chromium")`, QP-5). Las 7 fallan por lo que todavía no existía:

- `test_el_manifiesto_tiene_nombre_iconos_y_pantalla_completa`: no existe `web/manifest.json`.
- `test_la_pagina_trae_las_metas_de_instalacion`: `index.html` no tiene `<link rel="manifest">`.
- `test_la_pagina_registra_el_trabajador_sin_cache` en Chromium y en WebKit: `window.__trabajadores` queda `[]`. El doble sí está; nadie llama a `register`.
- `test_el_trabajador_nunca_guarda_respuestas_de_la_api`: no carga `/js/sw_logica.js`.
- `test_el_trabajador_se_activa_sin_esperar_y_toma_las_paginas` y `test_sin_conexion_se_muestra_la_pagina_de_sin_conexion`: a los 15 s `navigator.serviceWorker.controller` sigue null, porque no hay trabajador.

Aparte, `test_la_pagina_abre_y_muestra_pago_facil` y `test_la_pagina_carga_sin_errores_ni_bloqueos_de_la_politica` siguieron en verde en Chromium y en WebKit. El doble nuevo no las rompe.

### Cierre

```bash
uv run --directory backend pytest ../web -q
```

`340 passed, 45 skipped, 1 warning` en `232.12 s` (`3 min 52 s`). `0 failed`. Respecto de los `333 passed, 41 skipped` del cierre inicial de F3 (Grok), la revisión (`TK-8`) suma 7 casos en verde y 4 omitidos más en WebKit (`only_browser("chromium")` para `debe_atender` y las 3 pruebas adicionales con `trabajador_real`), para un total de 14 casos en verde y 7 omitidos en `test_instalable.py` sobre la base de F2 (`326 passed, 38 skipped`). El aviso es el de pytest sobre fixtures de clase, anterior a F3. En esta máquina los navegadores están en el caché de Playwright; sin esa ruta el lanzador busca un binario que no está.

```bash
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
```

`All checks passed!` y `14 files already formatted`.

```bash
uv run --directory backend pytest -q
```

`322 passed, 50 skipped, 1 warning` en `4.40 s`. `0 failed`. El backend no cambió: es el mismo resultado que tras la revisión de F2. Las 50 omitidas siguen siendo las de PostgreSQL desechable. El aviso es el de Starlette sobre `TestClient`.

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

`All checks passed!` y `45 files already formatted`.

### Correcciones de la revisión

Tras la revisión de F3 (Claude) se aplicaron los hallazgos `H1` a `H6`, registrados como `TK-8` en `plan.md` §14 y reflejados en `contracts/web-avisos.md` (§2) y `tasks.md` (línea de **Estado**):

1. **`debe_atender` como función pura y trabajador sin escritura a caché (`H1`, `TK-8`).** En `web/js/sw_logica.js` se movió `debe_atender(peticion)` como función pura expuesta en `self` (con `try/catch` en `new URL(peticion.url)`, filtro de método `GET`, mismo origen y exclusión de `/api` y `/api/`), conservando `debe_guardarse(peticion)` en `self` y agregando `debe_atender(peticion)` a `contracts/web-avisos.md` §2. En `web/sw.js`, `fetch` llama a `self.debe_atender(evento.request)` y en `ir_a_la_red` se eliminó la rama `if (self.debe_guardarse(peticion))` con `cache.put`, dejando al trabajador sin código para guardar respuestas. Se agregaron `test_el_trabajador_solo_atiende_lo_propio` (`only_browser("chromium")`) y `test_el_trabajador_no_toca_el_api_ni_guarda_respuestas` (`trabajador_real`, `only_browser("chromium")`, que verifica `from_service_worker` verdadero en `/estilos.css` y `/manifest.json`, falso en `/api/cobros/no-existe` y exactamente las 7 claves de `install` en `pago-facil-v1`).
   - En `test_el_trabajador_no_toca_el_api_ni_guarda_respuestas`, pedir también `/manifest.json` (que no está en la caché de `install`) asegura que la prueba falla si el trabajador guarda respuestas en `pago-facil-v1` (comprobado insertando temporalmente `guardar.put` en `ir_a_la_red`: la aserción de claves falló por incluir `/manifest.json`, y volvió a verde al quitarlo).
2. **Insignia monocroma blanca sobre transparente (`H2`, `TK-8`).** `web/iconos/insignia-96.png` pasó de RGB a PNG de 96×96 px, 8 bits por canal y tipo de color 6 (RGBA), de 205 bytes, con «PF» en blanco opaco `(255, 255, 255, 255)` (939 píxeles) sobre fondo transparente `(0, 0, 0, 0)` (8277 píxeles, incluidas las 4 esquinas), generado solo con biblioteca estándar (`zlib` y `struct`) sin alterar los otros 4 íconos. Se agregó `test_la_insignia_es_blanca_sobre_transparente` (sin navegador, decodificando IHDR e IDAT con `zlib` y `struct`).
3. **Limpieza de cachés viejas y estilos sin conexión (`H3`).** Se agregó `test_al_activarse_borra_las_caches_viejas` (`trabajador_real`, `only_browser("chromium")`: crea `pago-facil-viejo` desde `/sin_conexion.html`, abre `/` y comprueba que `caches.keys()` queda en `["pago-facil-v1"]`) y en `test_sin_conexion_se_muestra_la_pagina_de_sin_conexion` se sumó la comprobación de estilos (`document.styleSheets` con alguna hoja con `cssRules.length > 0`).
4. **Red primero (`H4`).** Se agregó `test_el_trabajador_va_a_la_red_primero` (`trabajador_real`, `only_browser("chromium")`), que cuenta peticiones a red en `**/estilos.css` y verifica `>= 1` al hacer `fetch("/estilos.css")` aunque ya esté en caché.
5. **Revalidación con `cache: "no-cache"` (`H5`, `TK-8`).** En `web/sw.js`, `ir_a_la_red` cambió de `cache: "no-store"` a `cache: "no-cache"`, con su JSDoc explicando la revalidación con 304 (RF-004, servidor sin `Cache-Control`).
6. **Fallo de registro sin romper el cobro (`H6`).** En `web/tests/conftest.py` (`_ARRANQUE`), `serviceWorkerFalso.register` rechaza con `Promise.reject(new Error("No se pudo registrar el trabajador"))` cuando `window.__error_registro` es verdadero (manteniendo el comportamiento previo cuando no está). Se agregó `test_si_el_registro_falla_el_cobro_sigue` (Chromium y WebKit), que verifica la creación del cobro y la vista QR sin errores de consola, `pageerror` ni `unhandledrejection`.

#### Pruebas primero de la revisión (antes de corregir)

Contra el código intacto de Grok:

```bash
uv run --directory backend pytest ../web/tests/test_instalable.py -q --tb=line
```

Resultado: `2 failed, 12 passed, 7 skipped, 1 warning` en `3.78 s`.

- Fallaron 2 pruebas por los huecos reales en el código:
  - `test_el_trabajador_solo_atiende_lo_propio[chromium]`: `Page.evaluate: TypeError: self.debe_atender is not a function` (`sw_logica.js` aún no exponía `debe_atender`).
  - `test_la_insignia_es_blanca_sobre_transparente`: `assert 2 == 6` (`web/iconos/insignia-96.png` tenía tipo de color 2 RGB en lugar de 6 RGBA).
- Pasaron 12: las 7 pruebas originales de F3 más las 5 ejecuciones nuevas que cubrían comportamiento ya presente en el código de Grok (`test_el_trabajador_no_toca_el_api_ni_guarda_respuestas` en Chromium, `test_al_activarse_borra_las_caches_viejas` en Chromium, la comprobación de estilos en `test_sin_conexion_se_muestra_la_pagina_de_sin_conexion`, `test_el_trabajador_va_a_la_red_primero` en Chromium, y `test_si_el_registro_falla_el_cobro_sigue` en Chromium y WebKit). Las 7 omitidas son las pruebas marcadas con `only_browser("chromium")` en la corrida de WebKit.

#### Resultados finales de la revisión

- `uv run --directory backend pytest ../web/tests/test_instalable.py -q` → `14 passed, 7 skipped, 1 warning` en `3.85 s` (`0 failed`).
- `uv run --directory backend pytest ../web -q` → `340 passed, 45 skipped, 1 warning` en `232.12 s` (`0:03:52`, `0 failed`).
- `uv run --directory backend ruff check --config pyproject.toml ../web` → `All checks passed!`.
- `uv run --directory backend ruff format --config pyproject.toml --check ../web` → `14 files already formatted`.
- `uv run --directory backend pytest -q` → `322 passed, 50 skipped, 1 warning` en `4.40 s` (`0 failed`).

### Qué mirar a mano (Leonel, túnel HTTPS)

CE-010 y `quickstart.md` §3, pasos 1 a 3. Los hace Leonel; esta fase no los corrió. Hace falta la demo con HTTPS.

| # | Paso | Resultado esperado |
|---|---|---|
| 1 | Abrir la demo en Android (Chrome), instalarla y abrirla desde el ícono | Abre como PAGO FÁCIL a pantalla completa, sin barra del navegador |
| 2 | Lo mismo en iPhone (Safari → Compartir → Agregar a pantalla de inicio) y en la computadora (Chrome o Edge) | Igual que el paso 1 |
| 3 | En el iPhone, abrir la demo en Safari sin instalar | Se abre la web de cobro. La frase «Para recibir avisos, toca Compartir y luego "Agregar a pantalla de inicio"» es del apartado de avisos (F4, RF-010); en F3 todavía no está en la pantalla |

La página sin conexión y el control de la página al primer cargado los cubre la prueba automática en Chromium. En un celular, el paso 9 de `quickstart.md` §3 queda para cuando la web ya esté instalada.

### Commit sugerido

```text
feat(005): web instalable con manifiesto, íconos provisionales y trabajador red primero (F3)
```

El pull request lo abre Hugo después de la revisión de Claude, con `Refs #22`. No cierra el issue: cierra en F6. Esta fase no abre el PR.

