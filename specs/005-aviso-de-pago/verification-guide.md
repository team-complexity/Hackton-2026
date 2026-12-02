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


## F4 Avisos en la web y apertura del pago desde la notificación

Fecha 2026-11-30. Implementada por Codex en `feature/123-aviso-en-la-web` para el issue #123.

En la vista Teclado, abre «Avisos» debajo de los controles. Se puede activar el permiso, suscribir el navegador con la llave pública que devuelve el servidor y pedir un aviso de prueba. Si el permiso ya está concedido, la web confirma la suscripción al abrir y vuelve a suscribir si el navegador la retiró. El identificador se guarda en `pago_facil_dispositivo` y llega al servidor en los cuerpos de cobros y avisos. Si falla el almacenamiento, sigue disponible el cobro en la página.

El trabajador muestra las notificaciones del sistema y las silencia cuando alguna ventana está a la vista. En segundo plano, el mensaje `notificado` conserva el aviso visual de la página y evita otro sonido o vibración para ese pago. Al tocar una notificación, la web consulta el pago identificado por cobro y número. Muestra Pago recibido para el cobro en pantalla o un aviso de cobro anterior sobre la vista en curso. La apertura comparte una consulta en curso para ese cobro y limpia la URL. El caso con 404 también conserva el teclado cuando coincide con el cobro recordado (TK-9).

### Pruebas primero

```bash
uv run --directory backend pytest ../web/tests/test_avisos.py ../web/tests/test_abrir_desde_notificacion.py -q --tb=line
```

Antes de implementar se confirmaron 74 casos en rojo, 4 ya en verde y 18 omitidos por las marcas de navegador. Faltaban el identificador, el apartado, las rutas JS de avisos y los manejadores del trabajador. La página dejaba la consulta en la URL, ignoraba los mensajes del trabajador y sonaba al mostrar un pago ya notificado. En la primera corrida, seis casos usaron un selector ambiguo de «Nuevo cobro». Se acotó al botón visible y se repitieron esos casos junto con dos escenarios de recuperación. Los diez fallaron por los comportamientos pendientes. Durante T040 se comprobó en ambos motores que tocar una notificación podía iniciar una segunda consulta en curso. Tras compartir la petición, otro caso mostró que el mismo pago anterior podía aparecer dos veces. Esos cuatro casos se vieron fallar antes de la corrección correspondiente.

Los dobles del navegador registran los bytes de `applicationServerKey`, devuelven una suscripción ficticia válida y permiten entregar un `MessageEvent` a la página. El doble simula la web instalada por defecto. Las pruebas de iPhone fijan por separado `standalone: false` y `undefined`. El servidor simulado registra los cuerpos, valida dispositivo y suscripción, y permite programar los códigos y textos de las tres rutas. Las siete comparaciones en cuatro archivos de las specs 002 y 004 comprueban todo el cuerpo de `POST /api/cobros` salvo `dispositivo`, que comprueba T034. El ajuste está registrado en TK-10. La prueba previa que invoca `crear_cobro` directamente conserva su comparación original.

### Archivos de F4

- Nuevos en la web: `web/js/avisos.js`, `web/tests/test_avisos.py` y `web/tests/test_abrir_desde_notificacion.py`.
- Interfaz y lógica web: `web/index.html`, `web/estilos.css`, `web/js/vistas.js`, `web/js/app.js`, `web/js/escucha.js`, `web/js/servidor.js`, `web/js/sw_logica.js` y `web/sw.js`.
- Dobles y regresiones: `web/tests/conftest.py`, `web/tests/servidor_simulado.py`, `web/tests/test_crear_y_mostrar_qr.py`, `web/tests/test_monto_libre_y_reuso.py`, `web/tests/test_teclado.py` y `web/tests/test_duracion_y_descarga.py`.
- Documentación: `plan.md` (TK-9), `tasks.md` y esta guía.

### Cobertura del contrato

**§2 · Trabajador**

- El registro, la instalación, la activación, la red primero y la exclusión del API siguen cubiertos por `test_instalable.py`. Incluye `test_la_pagina_registra_el_trabajador_sin_cache`, `test_al_activarse_borra_las_caches_viejas`, `test_el_trabajador_va_a_la_red_primero` y `test_el_trabajador_no_toca_el_api_ni_guarda_respuestas`.
- `test_el_trabajador_siempre_muestra_una_notificacion` ejecuta el manejador real. Comprueba `waitUntil`, la búsqueda con `includeUncontrolled`, título, cuerpo, icono, insignia, datos, etiqueta, silencio, repetición del aviso de prueba y destinatarios de `notificado`. Los casos cubren cero ventanas, ventanas ocultas y una ventana visible entre varias.
- `test_tocar_notificacion_cierra_y_enfoca_o_abre_la_ventana` comprueba el cierre, el enfoque, `abrir_pago` y la URL al abrir una ventana. Cubre pago y prueba con y sin ventana.

**§3 · Apartado**

- `test_el_identificador_se_crea_una_vez_y_viaja_en_cada_cobro` comprueba el uso de 32 bytes de `crypto.getRandomValues`, base64url sin relleno, persistencia al recargar y envío en los cuerpos. `test_sin_almacenamiento_el_cobro_omite_el_dispositivo` cubre errores de lectura y escritura.
- `test_en_iphone_sin_instalar_se_muestran_los_pasos` distingue `standalone === false` de `undefined`. Las pruebas de navegador sin notificaciones prueban la ausencia de cada API, el permiso rechazado y un cobro completo en ambos escenarios.
- `test_el_permiso_solo_se_pide_al_tocar_activar_avisos` comprueba la frase inicial, el gesto y el texto de permiso rechazado. `test_al_aceptar_el_permiso_se_registra_la_suscripcion_y_se_ve_activados` comprueba llave → suscripción → confirmación. `test_si_falla_activar_avisos_muestra_el_texto_y_se_puede_cobrar` conserva el flujo de cobro ante fallos en esos tres pasos.
- `test_un_dispositivo_suscrito_confirma_su_registro_al_abrir`, `test_con_permiso_y_sin_suscripcion_el_alta_automatica_funciona` y `test_con_permiso_y_sin_suscripcion_se_vuelve_a_suscribir_sin_preguntar` cubren la confirmación, la renovación automática y el reintento sin diálogo.
- `test_probar_aviso_muestra_el_mensaje_del_servidor` comprueba 202, los textos de errores y la presentación de un mensaje con marcas HTML como texto. `test_los_controles_de_avisos_caben_en_320_px_y_tienen_nombre_accesible` comprueba la ubicación, los nombres, el ancho y que se oculte el apartado en QR y Pago recibido.

**§4 · Apertura y silencio**

- `test_tocar_la_notificacion_del_cobro_en_pantalla_abre_pago_recibido` comprueba el monto de los pagos 1 y 2 del mismo cobro al abrir su URL, consulta el cobro al servidor y comprueba que se limpia la URL. `test_tocar_la_notificacion_de_un_cobro_anterior_muestra_su_aviso` comprueba el monto de ambos pagos al variar `numero` en `abrir_pago` y que se conserve lo escrito. `test_tocar_la_notificacion_de_un_cobro_fuera_de_escucha_muestra_su_aviso` comprueba que el canal no se reabre.
- `test_un_cobro_que_no_existe_solo_limpia_la_url` y su variante con un cobro recordado cubren 404. `test_la_url_solo_se_usa_para_un_numero_entero` comprueba que un destino inválido se ignore.
- `test_un_pago_notificado_igual_se_muestra_al_llegar_por_el_canal` comprueba tanto el canal como la consulta. El pago sigue mostrándose sin sonido ni vibración y el siguiente sí suena. `test_un_pago_ya_notificado_no_vuelve_a_sonar` comprueba que la marca corresponde al par de cobro y número.
- `test_la_apertura_unifica_la_consulta_y_el_aviso_de_un_anterior_recordado` y `test_abrir_pago_comparte_una_consulta_en_curso` comprueban una sola consulta y un solo aviso cuando coincide la apertura con la recuperación o la consulta periódica. Volver a tocar la notificación repone el aviso anterior si ya se cerró.

### Cierre automático

```bash
uv run --directory backend pytest ../web -q
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
uv run --directory backend pytest -q
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

- Web en Chromium y WebKit. Pasaron 422, se omitieron 63 por las marcas de navegador y hubo 1 aviso de deprecación de pytest en 250.33 s. Las pruebas de F4 aportaron 82 casos aprobados y 18 omitidos.
- Ruff de la web aprobó el lint y confirmó 16 archivos formateados.
- Backend en una copia temporal sin credenciales locales y con el entorno limpio. Pasaron 322, se omitieron 50 de PostgreSQL desechable y hubo un aviso de deprecación de Starlette.
- Ruff del backend aprobó el lint y confirmó 45 archivos formateados.

### Correcciones de la revisión

1. **H1 · Abrir el pago indicado.** `test_tocar_la_notificacion_del_cobro_en_pantalla_abre_pago_recibido` y `test_tocar_la_notificacion_de_un_cobro_anterior_muestra_su_aviso` ahora prueban ambos números de pago. El caso `pago-2` exige $5.00 en Pago recibido para la URL y en el aviso de cobro anterior para el mensaje `abrir_pago`.
2. **H2 · Comparaciones de las specs 002 y 004 (TK-10).** El plan registra las siete comparaciones en cuatro archivos que usan `sin_dispositivo()` para comparar el cuerpo de `POST /api/cobros` salvo ese campo. `test_el_identificador_se_crea_una_vez_y_viaja_en_cada_cobro` comprueba `dispositivo` por separado (T034, RF-051).
3. **H3 · Confirmación silenciosa al abrir.** `activar_avisos` escribe el error solo si `por_toque` es verdadero, tanto si el intento devuelve fallo como si lanza una excepción. `test_con_permiso_y_sin_suscripcion_se_vuelve_a_suscribir_sin_preguntar` comprueba el 503 silencioso al abrir, el mismo 503 con mensaje al tocar y el reintento exitoso. `test_si_falla_la_confirmacion_al_abrir_solo_se_muestra_el_boton_para_reintentar` cubre el 503 al confirmar una suscripción existente y el reintento. `test_si_la_suscripcion_falla_al_abrir_solo_se_muestra_el_boton` cubre el fallo por excepción al abrir (cuando `subscribe()` rechaza sin suscripción previa), el error al tocar el botón y el reintento exitoso. En los tres flujos el permiso concedido se conserva.

#### Pruebas primero de la revisión

- **H1.** En una copia temporal de `web/`, se sustituyó la búsqueda por número por `cobro.pagos[0]`. Los cuatro casos `pago-2` fallaron en Chromium y WebKit. Las dos rutas mostraron $2.00 y las pruebas esperaban $5.00.
- **H3.** Las dos pruebas de 503 fallaron en ambos motores antes de corregir. Tras el 503 automático, `mensaje-avisos` contenía «No se pudieron activar los avisos. Intenta de nuevo.» y las pruebas esperaban que quedara vacío. Al quitar la corrección en la copia temporal volvieron a fallar los mismos cuatro casos por ese motivo. Para el fallo por excepción al abrir, en otra copia temporal de `web/` se quitó `if (por_toque)` del bloque `catch` de `activar_avisos` en `js/avisos.js` (`mensaje.textContent = ERROR_ACTIVAR;` directo); al correr `test_si_la_suscripcion_falla_al_abrir_solo_se_muestra_el_boton`, falló en Chromium y WebKit (`2 failed`) al comprobar `mensaje-avisos` vacío tras abrir porque mostró «No se pudieron activar los avisos. Intenta de nuevo.».

#### Resultados finales de la revisión

- `uv run --directory backend pytest ../web/tests/test_avisos.py ../web/tests/test_abrir_desde_notificacion.py -q` aprobó 90 casos y omitió 18 por las marcas de navegador (`23.30 s`). Hubo un aviso de deprecación de pytest.
- `uv run --directory backend pytest ../web -q` aprobó 430 pruebas en Chromium y WebKit, con 63 omitidas y cero fallos. Hubo 1 aviso de deprecación de pytest en 254.18 s.
- `uv run --directory backend ruff check --config pyproject.toml ../web` dio `All checks passed!`.
- `uv run --directory backend ruff format --config pyproject.toml --check ../web` confirmó 16 archivos formateados.

### Comprobación por el túnel

Hugo y Leonel hacen estas comprobaciones en Android y iPhone con la demo HTTPS instalada. `GET /api/avisos/llave` debe dar 200 para poder probar avisos reales. El cobro real de $0.01 corresponde a F6 y requiere autorización de Hugo al ejecutarlo. Ver [quickstart §3](quickstart.md#3-comprobación-manual-del-corte-1).

1. Abre la web desde el ícono. En «Avisos» toca «Activar avisos de pago» y concede el permiso. Debe aparecer «Avisos de pago activados» y el botón «Probar aviso».
2. Toca «Probar aviso». Debe llegar «PAGO FÁCIL · Aviso de prueba: así te avisaremos cuando te paguen». El cuarto intento dentro de un minuto debe mostrar «Espera un minuto para volver a probar».
3. En F6, crea el cobro de $0.01 desde la web instalada, ponla en segundo plano y paga desde CoDi en la app del banco. La notificación debe mostrar $0.01 y el concepto. Tócala y confirma el pago indicado en la web, sin un segundo sonido de la página.
4. Repite con otro cobro y la web cerrada. Al tocar la notificación, debe abrir el aviso del pago indicado en menos de tres segundos. Confirma que la web queda en `/` y que la página no vuelve a sonar.

### Commit sugerido

```text
feat(005): activar y probar avisos, notificación en la web instalada y abrir el pago al tocarla (F4)
```

Hugo abre el pull request con `Refs #123` después de la revisión de Claude.

---

## F5 Animación y sonido de pago recibido

Fecha 2026-11-30. Implementada por Codex en `feature/33-momento-del-pago` para el issue #33.

La vista Pago recibido hace una escala de 0.9 a 1 y dibuja una palomita decorativa una vez en 600 ms. La palomita queda visible al terminar. Otro pago del mismo QR reinicia ambas animaciones. Con «Reducir movimiento», la vista aparece verde con la palomita completa desde el comienzo.

`/sonidos/sonidos.json` se entrega con `{"pago": null}`, que mantiene el WAV de dos tonos. Al configurar un archivo válido, el módulo lo descarga y prepara una URL `blob:` para la siguiente reproducción. Así se evita que el trabajador interfiera con las peticiones por rangos de Safari y que una descarga interrumpa un `play()` pendiente (TK-11).

### Pruebas primero

```bash
uv run --directory backend pytest ../web/tests/test_animacion.py -q --tb=line
```

Antes de implementar, el resultado en Chromium y WebKit fue `36 failed, 1 warning in 34.77s`. Faltaban la clase `pago-animado` y la palomita, el segundo pago no tenía animación en curso y no se hacían las peticiones de `sonidos.json` ni del audio.

Las pruebas reutilizan el doble de `play()`, que ya registra el volumen, el silencio y la fuente. Un iframe del mismo origen creado por la prueba lee los bytes de esa fuente con `fetch()`. La política de la vista permite reproducir `blob:` por `media-src` y limita `connect-src` al origen.

En copias temporales se comprobó que la prueba correspondiente falla en ambos motores al hacer la animación infinita o de dos segundos, omitir «Reducir movimiento», ocultar el trazo al terminar, quitar el reinicio, omitir la validación del nombre o asignar la ruta directa al audio. El cambio de fuente al empezar el siguiente `play()` se comprobó por lectura del código porque el doble de `play()` se resuelve al instante.

### Cierre automático

```bash
uv run --directory backend pytest -q
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
uv run --directory backend pytest ../web -q
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
```

- Backend en una copia temporal sin credenciales locales. `322 passed, 50 skipped, 1 warning in 4.23s`. Las omisiones corresponden a PostgreSQL desechable y el aviso es de deprecación de Starlette.
- Ruff del backend devolvió `All checks passed!` y `45 files already formatted`.
- Web en Chromium y WebKit, tras las dos rondas de correcciones. `487 passed, 63 skipped, 1 warning in 295.81s (0:04:55)`. Las omisiones corresponden a las marcas de navegador y el aviso es de deprecación de pytest. Pasaron los 57 casos de `test_animacion.py` (28 por motor y la prueba del manifiesto) y la regresión de carga sin errores de consola de la spec 002 (RF-077).
- Ruff de las pruebas web devolvió `All checks passed!` y `17 files already formatted`.
- Con la carpeta `web/` montada en el backend de prueba, `GET /sonidos/sonidos.json` respondió `200 application/json` con `{"pago": null}`.

### Correcciones de la revisión

Las revisiones encontraron huecos en las pruebas, no en el código: el código de producción de F5 sigue como lo entregó Codex. Claude corrigió las pruebas en `web/tests/test_animacion.py` y actualizó esta guía y el Estado de `tasks.md`.

#### Primera ronda (revisión de Claude)

Para la descarga lenta, `_cobrar_y_recibir` se dividió en `_primer_toque` y `_terminar_cobro`, y `_audio_reproducido` acepta `audible=False` para leer el `play()` silencioso del desbloqueo. El lector de sonido reutiliza el mismo marco oculto en cada lectura.

1. **Descarga lenta.** `test_si_el_archivo_de_33_llega_despues_del_primer_toque_suena_ese_archivo` retiene la respuesta de `/sonidos/pago.mp3` hasta después del primer toque. El desbloqueo silencioso usa el WAV, y el pago suena con los bytes servidos como `blob:`. Cubre el caso para el que la fuente se aplica al reproducir y no solo al desbloquear (TK-11).
2. **Ancla final del nombre.** `test_un_sonidos_json_invalido_suena_el_de_dos_tonos` suma `pago.mp3.exe` y `pago.mp3/../../tests/conftest.py`. El navegador normaliza el segundo a `/tests/conftest.py`.
3. **Escala que se mueve.** `test_pago_recibido_tiene_animacion_de_no_mas_de_1_5_segundos` exige que la animación de escala empiece por debajo de 1.

Resultados:

- `uv run --directory backend pytest ../web/tests/test_animacion.py -q` → `42 passed` en Chromium y WebKit.
- Mutaciones: antes se detectaban 25 de 29; ahora se detectan 28 de 29 en Chromium. La que quedaba cambia `src` en cuanto termina la descarga. No es equivalente: en un navegador real aborta un `play()` pendiente, pero el doble de `play()` no la veía. La segunda ronda la cubre. En WebKit, las pruebas también detectan las tres mutaciones corregidas (escala desde 1, regex sin ancla final y fuente aplicada solo en silencio).
- `uv run --directory backend pytest ../web -q` → `472 passed, 63 skipped, 1 warning in 292.31s (0:04:52)`.
- `uv run --directory backend ruff check --config pyproject.toml ../web` y `uv run --directory backend ruff format --config pyproject.toml --check ../web` → `All checks passed!` y `17 files already formatted`.
- El backend no cambió: sigue con `322 passed, 50 skipped`.

#### Segunda ronda (revisión de Gemini)

Gemini encontró 11 mutaciones más que las pruebas no detectaban, y dos esperas que podían fallar de forma intermitente. Claude confirmó las 11 en Chromium antes de corregir:

1. **Animación anotada al empezar.** Las animaciones duran 600 ms y no se conservan al terminar, así que leerlas con `getAnimations()` después de varias idas y vueltas podía no encontrar nada. Ahora un escucha de `animationstart` las anota en cuanto empiezan. La prueba exige:
   - que la escala empiece por debajo de 1 y termine en 1;
   - que el trazo empiece oculto, con un desplazamiento de al menos un guion y `stroke-dasharray` definido, y termine en 0;
   - que el segundo pago reinicie las dos animaciones, no solo una.
2. **Sin espera de tiempo real.** Se quitó el bucle de `wait_for_timeout(50)`: la respuesta retenida no llega hasta que la prueba llama a `fulfill`, así que basta con comprobar la ruta después del primer toque.
3. **Espías de audio.** Un script de la prueba cuenta los `blob:` creados y anota cada cambio de `src` con cuántos `play()` hubo antes. Las pruebas esperan al segundo `blob:` en vez de suponer que ya existe, y exigen:
   - que la fuente no cambie al terminar la descarga;
   - que cambie una sola vez, justo antes de la siguiente reproducción;
   - que el desbloqueo use el archivo descargado cuando ya llegó.
4. **Más casos inválidos.** El audio que responde 201 conserva el WAV. El manifiesto rechaza una lista, un nombre de 41 caracteres, `.mp3` sin nombre, mayúsculas y un nombre sin punto. Se acepta un nombre de 40 caracteres con guion y dígitos.
5. **Manifiesto del repositorio.** Una prueba sin navegador comprueba que `web/sonidos/sonidos.json` es JSON con `pago` en `null` o con un nombre válido de un archivo que existe.

Además, las pruebas de descarga correcta revisan los errores de página.

Resultados:

- `uv run --directory backend pytest ../web/tests/test_animacion.py -q` → `57 passed` (28 casos por motor y la prueba del manifiesto).
- Mutaciones: las pruebas detectan las 40 en Chromium y en WebKit: las 29 de la primera ronda, incluida la del cambio de `src` al descargar, y las 11 de Gemini.
- `uv run --directory backend pytest ../web -q` → `487 passed, 63 skipped, 1 warning in 295.81s (0:04:55)`.
- `uv run --directory backend ruff check --config pyproject.toml ../web` y `uv run --directory backend ruff format --config pyproject.toml --check ../web` → `All checks passed!` y `17 files already formatted`.

### Comprobación en Android y iPhone

Estos pasos se hacen en la demo HTTPS instalada con el recorrido de F6. El cobro real es de $0.01, con cuentas propias y con la autorización de Hugo al ejecutarlo. [Guía rápida de F6](quickstart.md#3-comprobación-manual-del-corte-1).

1. Deja la web a la vista en el celular del negocio. Paga el cobro desde la opción CoDi de la app del banco. Comprueba que «Pago recibido» aparece en verde, suena el aviso y la palomita se dibuja en una animación corta y queda completa.
2. En Android, abre Ajustes → Accesibilidad → Quitar animaciones y activa esa opción. En iPhone, abre Configuración → Accesibilidad → Movimiento → Reducir movimiento y actívala.
3. Repite en cada celular con la opción activada. Confirma que el fondo se pone verde y la palomita aparece completa de inmediato, sin escala ni animación del trazo.

### Entrega del sonido de #33

Cuando Miguel entregue el archivo, súbelo a `web/sonidos/`, cambia `null` por el nombre del archivo en `sonidos.json` y completa la fila del README con su autor, licencia que permita su uso y enlace. Abre de nuevo la web y comprueba el sonido en ambos teléfonos. [Componentes de terceros](../../web/README.md#componentes-de-terceros).

CE-013 se mide con el sonido de Miguel. En un lugar con ruido de negocio, 4 de 4 integrantes deben distinguirlo de una notificación común. El equipo anota el resultado en la guía QA.

### Commit sugerido

```text
feat(005): animación de pago recibido con reducir movimiento y sonido de #33 cuando llegue (F5)
```

Hugo abre el pull request con `Refs #33` después de las revisiones de Claude y Gemini.

## F6 Cierre del corte 1 con pagos reales

**Inicio:** 2026-11-30. Codex preparó la hoja y la parte automática; Claude acompaña las pruebas reales. Pagos y teléfonos de Hugo y Juan.

### Comprobaciones automáticas

Se usó el entorno local de Python y se ejecutaron los comandos desde la raíz de una copia temporal de `docs/005-cierre-corte-1` (`ad73769`) sin credenciales de la demo.

| Comando | Salida |
|---|---|
| `uv run --directory backend pytest -q` | `322 passed, 50 skipped, 1 warning in 4.22s` |
| `uv run --directory backend ruff check .` | `All checks passed!` |
| `uv run --directory backend ruff format --check .` | `45 files already formatted` |
| `uv run --directory backend pytest ../web -q` | `487 passed, 63 skipped, 1 warning in 292.10s (0:04:52)` |
| `uv run --directory backend ruff check --config pyproject.toml ../web` | `All checks passed!` |
| `uv run --directory backend ruff format --config pyproject.toml --check ../web` | `17 files already formatted` |

El backend omitió los casos de PostgreSQL desechable y emitió un aviso de deprecación de Starlette. La suite web corrió en Chromium y WebKit, omitió los casos marcados por navegador y emitió un aviso de deprecación de pytest.

### Preparación de la demo

- T048, llaves VAPID generadas por Hugo el 2026-11-30. Resultado en la terminal: `Llaves VAPID escritas en .env.demo`.
- T048, Hugo guardó el contacto VAPID y confirmó el arranque de la demo el 2026-11-30.
- T048, código HTTP de `GET /api/avisos/llave` por el túnel público: `200`.
- T049, antes de migrar, `estado` en la base de la demo: `Entorno: demo.`, `Aplicadas: 0001, 0002, 0003, 0004.`, `Pendientes: 0005.`
- T049, copia antes de migrar (spec 003, RF-051): **no se hizo de la base de la demo.** Los CSV de `~/respaldo_pago_facil_supabase_30_11_26` (`cobros`, `pagos`, `cupones`, `cambios_de_estructura`, `entorno_de_la_base` y la vista `cobros_con_estado`) salieron del proyecto `pago-facil` de la organización de Hugo, que es la base de desarrollo (`entorno_de_la_base` = `local`). Hugo lo confirmó el 2026-12-01. La base de la demo es el proyecto `pago-fácil-para-demos` de la organización `demos-pago-facil` (spec 003, #19). Hugo tiene acceso y la encontró el 2026-12-01. La migración sí se aplicó en la base correcta (`Entorno: demo.`), pero sin copia previa.
- T049, `aplicar` el 2026-11-30: `Aplicada 0005 notificaciones.`
- T049, `estado` después de migrar: `Entorno: demo.`, `Aplicadas: 0001, 0002, 0003, 0004, 0005.`, `Pendientes: ninguna.`
- T049, `GET /salud` por el túnel público después de migrar: `{"estado":"ok","llave_pey":true,"secreto_aviso_pey":true,"base_de_datos":"responde"}`. `GET /api/avisos/llave` sigue en `200`.

### Correcciones durante las pruebas (TK-12 a TK-14)

- **TK-12:** el aviso de prueba llega sin sonido con la web a la vista. Solo se corrigió la documentación.
- **TK-13**, corregido por Claude el 2026-12-01 para el paso 7:
  - el pago tocado se consulta antes que los demás cobros recordados;
  - `index.html` precarga los 12 módulos;
  - pruebas nuevas: `test_al_abrir_desde_la_notificacion_los_otros_cobros_esperan_al_pago_tocado` (anterior y en pantalla), `test_si_falla_la_consulta_del_pago_tocado_igual_se_recuperan_los_demas` y `test_la_pagina_precarga_todos_sus_modulos_en_una_sola_vuelta`. Las dos primeras fallaron antes del cambio.
- **TK-14:** se acepta como límite del navegador que la notificación suene con la web a la vista en el Android de las pruebas.

| Comando | Salida después de TK-13 |
|---|---|
| `uv run --directory backend pytest -q` | `322 passed, 50 skipped, 1 warning in 3.49s` |
| `uv run --directory backend pytest ../web -q` | `494 passed, 63 skipped, 1 warning in 289.99s (0:04:49)` |
| `uv run --directory backend ruff check --config pyproject.toml ../web` | `All checks passed!` |
| `uv run --directory backend ruff format --config pyproject.toml --check ../web` | `17 files already formatted` |

- **TK-15**, corregido por Claude el 2026-12-01:
  - la marca de pagos ya mostrados se guarda en `localStorage`, así que al abrir la web solo salen las tarjetas de los pagos que no se habían visto;
  - cinco pruebas nuevas en `web/tests/test_tarjetas_repetidas.py`. Cuatro fallaron antes del cambio, y la de la marca dañada detecta tres mutaciones de la validación;
  - las pruebas de la spec 002 no cambiaron.

| Comando | Salida después de TK-15 |
|---|---|
| `uv run --directory backend pytest ../web -q` | `504 passed, 63 skipped, 1 warning in 303.19s (0:05:03)` |
| `uv run --directory backend ruff check --config pyproject.toml ../web` | `All checks passed!` |
| `uv run --directory backend ruff format --config pyproject.toml --check ../web` | `18 files already formatted` |

### Equipos usados

| Equipo | Modelo | Sistema y versión | Navegador y versión |
|---|---|---|---|
| Android | Moto G9 | Android 11 | Chrome 158.0.8127.92 |
| iPhone | iPhone Air | iOS 27.2.1 | Safari de iOS 27.2.1 |
| Computadora | Mac de Hugo | macOS | Chrome 158.0.8127.37 (arm64); también Safari 27.0 (22625.1.29.11.27) |

### Comprobación manual del corte 1 (T050)

Recorrido de [quickstart.md §3](quickstart.md#3-comprobación-manual-del-corte-1). «—» indica que el paso no aplica a ese equipo.

| Paso | Comprobación | Android | iPhone | Computadora |
|---|---|---|---|---|
| 1 | Instalar en Android y abrir desde el ícono, sin barra del navegador | Correcto (Hugo, 2026-12-01): abre desde el ícono sin barra del navegador | — | — |
| 2 | Instalar en iPhone y computadora y abrir desde el ícono, sin barra del navegador | — | Correcto (Hugo, 2026-12-01): abre desde el ícono sin barra de Safari | Correcto en Chrome y en Safari de macOS (Hugo, 2026-12-01) |
| 3 | Ver las instrucciones de instalación en Safari | — | Correcto (Hugo, 2026-12-01) | — |
| 4 | Activar avisos en la web instalada y aceptar el permiso | Correcto (Hugo, 2026-12-01): «Avisos de pago activados» | Correcto (Hugo, 2026-12-01): «Avisos de pago activados» | Correcto en Chrome y en Safari de macOS (Hugo, 2026-12-01) |
| 5 | Recibir el aviso de prueba, comprobar el texto, que llega sin sonido con la web a la vista (TK-12), y que el cuarto toque en un minuto se rechace | Correcto (Hugo, 2026-12-01): llega «Aviso de prueba: así te avisaremos cuando te paguen», sin sonido con la web a la vista (TK-12); el cuarto toque muestra «Espera un minuto para volver a probar» | Correcto (Hugo, 2026-12-01): llega sin sonido (TK-12); el cuarto toque muestra «Espera un minuto para volver a probar» | — |
| 6 | Recibir el aviso de un pago de $0.01 con pantalla bloqueada. Medir los diez intentos por teléfono | pendiente | pendiente | — |
| 7 | Con la web cerrada, tocar el aviso de un pago de $0.01 y cronometrar la apertura del pago correcto. Comprobar que la página abre en menos de 3 s y no vuelve a sonar | **No cumple** (Hugo, 2026-12-01): 4 s con cronómetro, la meta es menos de 3 s. Abrió el pago correcto y sin sonido. Además aparecieron las tarjetas de todos los pagos anteriores; las tarjetas salen porque la marca de pagos avisados vive solo en memoria, en contra de la spec 002, RF-075; va en un issue aparte. Con TK-13 en la demo, Hugo repitió el paso el 2026-12-01: 8 s con cronómetro. No mejoró | **No cumple** (Hugo, 2026-12-01): 4 s con cronómetro, la meta es menos de 3 s, y al abrir desde la notificación volvió a sonar (RF-035). Repetido el mismo día con el inspector web de Safari: la app abrió una página nueva en `/?cobro=…&pago=1`, mostró el pago sin sonar y salieron 3 tarjetas de pagos anteriores. El sonido no se reprodujo | — |
| 8 | Con la web a la vista, pagar $0.01 y comprobar el sonido en la página y el silencio del aviso. En iPhone, registrar si suenan ambos | **Límite aceptado** (Hugo, 2026-12-01, TK-14): suenan la página y la notificación; RF-031 pide el silencio donde el navegador lo permite | Registrado (Hugo, 2026-12-01): suenan la página y la notificación, como prevé quickstart §3 para iPhone; Safari no respeta el silencio (TK-14) | — |
| 9 | Abrir sin conexión y comprobar el mensaje | Correcto (Hugo, 2026-12-01) | Correcto (Hugo, 2026-12-01) | Correcto en Chrome y en Safari de macOS (Hugo, 2026-12-01) |
| 10 | Tras publicar una versión nueva, abrir la web instalada dos veces y comprobar que ya muestra la versión nueva en la segunda apertura o antes | Correcto (Hugo, 2026-12-01): con un cambio temporal, el título «PAGO FÁCIL · v2» y la caché `pago-facil-v2`, la app instalada tomó la versión nueva. Claude lo revirtió después, sin commit | No se repitió: Hugo lo dio por comprobado con Android (2026-12-01) | No se repitió, por la misma razón |
| 11 | Distinguir el sonido del pago de una notificación común en un lugar con ruido, en grupo de cuatro | pendiente (#33) | pendiente (#33) | — |
| 12 | Activar «Reducir movimiento», simular un pago y comprobar que aparece sin animación de movimiento | Correcto (Hugo, 2026-12-01), con «Quitar animaciones» | Correcto (Hugo, 2026-12-01), con «Reducir movimiento» | No se hizo, para ahorrar un pago: queda cubierto por Android, el iPhone y las pruebas automáticas (decisión de Hugo, 2026-12-01) |

**Pagos de los pasos 7, 8 y 12 en Android:** Hugo autorizó el 2026-12-01 tres cobros de $0.01 desde su cuenta y pidió hacer todas las pruebas de Android antes de cualquier corrección, porque el equipo es prestado.

**Paso 11:** pendiente del sonido de #33. Se registra como pendiente del corte, con el resultado de los cuatro integrantes cuando el sonido esté disponible.

### Tiempos de las notificaciones de pago

Medir desde que el banco confirma el pago en CoDi hasta que aparece la notificación (QT-4). El aviso esperado dice «PAGO FÁCIL · Recibiste $0.01» e incluye concepto, día y hora. Cada equipo debe registrar al menos 9 de 10 avisos correctos en menos de 5 s. Si un intento supera 5 s, copiar solo `tras=` del registro del servidor.

#### Android (CE-001)

Hugo autorizó el 2026-12-01 este bloque de 10 cobros de $0.01, pagados desde su cuenta. Antes del bloque, un pago de $0.01 sin cronometrar con la pantalla bloqueada dio una notificación con sonido en la barra, con el monto, el concepto, el día y la hora.

| Intento | Segundos con cronómetro | `tras=` si supera 5 s | ¿Texto correcto? |
|---|---|---|---|
| 1 | 3 | — | Sí |
| 2 | 5 | ≤ 2.4 (consulta) | Sí |
| 3 | 2 | — | Sí |
| 4 | 3 | — | Sí |
| 5 | 5 | ≤ 2.4 (consulta) | Sí |
| 6 | 3 | — | Sí |
| 7 | 3 | — | Sí |
| 8 | 4 | — | Sí |
| 9 | 3 | — | Sí |
| 10 | 8 | ≤ 2.4 (consulta) | Sí |

#### iPhone instalado (CE-002)

Hugo repite en su iPhone las pruebas de iPhone y computadora. El 2026-12-01 autorizó 14 cobros de $0.01 desde su cuenta: 13 en el iPhone (pasos 6, 7, 8 y 12) y 1 en la computadora (paso 12).

| Intento | Segundos con cronómetro | `tras=` si supera 5 s | ¿Texto correcto? |
|---|---|---|---|
| 1 | 4 | — | Sí |
| 2 | 3 | — | Sí |
| 3 | 6 | ≤ 2.4 (consulta) | Sí |
| 4 | 12 | ≤ 2.4 (consulta) | Sí |
| 5 | 6 | ≤ 2.4 (consulta) | Sí |
| 6 | 6 | ≤ 2.4 (consulta) | Sí |
| 7 | 16 | ≤ 2.4 (consulta) | Sí |
| 8 | 3 | — | Sí |
| 9 | 3 | — | Sí |
| 10 | 3 | — | Sí |

### Consulta de tiempos en la base de la demo

Hugo la corrió el 2026-12-01 en el SQL Editor de `pago-fácil-para-demos`. Toma los pagos de $0.01 desde el 2026-11-30: son 33. La consulta no separa los pagos por teléfono.

| Medida | Resultado | Lado |
|---|---|---|
| `tras_s`: del registro del pago a la respuesta del servicio de avisos | 30 notificaciones mandadas, de 1.0 a 2.4 s, todas con `intentos = 1` | Nuestro servidor |
| `pey_a_servidor_s`: de que pey marca el pago a que el servidor lo registra | De 1.1 a 32.3 s. Siete pasan de 5 s: 5.7, 5.8, 6.7, 7.0, 13.7, 29.4 y 32.3. El de 29.4 s lo registró la consulta de respaldo porque pey no mandó su aviso | pey |
| Pagos sin notificación | 3, a las 09:58, 12:32 y 13:02. No tienen constancia, así que el servidor no tenía un dispositivo al cual avisar. Hugo confirmó que fueron cobros de prueba creados aparte, fuera de la web instalada | Ninguno: es lo esperado |

### Resultados por criterio

- **CE-001:** cumple, medido como lo define la spec, desde que el servidor registra el pago: las 30 notificaciones mandadas tardaron de 1.0 a 2.4 s, sin reintentos. El texto salió correcto 10 de 10. Por cronómetro, desde que confirma el banco, quedaron 7 de 10 por debajo de 5 s. La diferencia es de pey: tardó hasta 32.3 s en avisar al servidor. Hugo lo había visto en el primer pago de un cobro nuevo.
- **CE-002:** cumple por la misma medición que CE-001, en el iPhone Air con iOS 27.2.1. El texto salió correcto 10 de 10. Por cronómetro quedaron 5 de 10 por debajo de 5 s, con picos de 12 s y 16 s. Esos picos son la demora de pey.
- **CE-003:** no se cumple en Android con la demo por túnel: 4 s y luego 8 s, con el pago correcto y sin sonido. Causas fuera del código: Chrome arranca en frío en un Moto G9, y la primera conexión al túnel tardó 3.1 s en una medición desde la Mac. Hugo decidió el 2026-12-01 no repetir más pagos y dejarlo así. TK-13 se conserva. Falta la medición del iPhone.
- **CE-010:** cumple. Se instala y abre desde el ícono, sin barra del navegador, en Android (Chrome 158), en iPhone (Safari de iOS 27.2.1) y en la computadora (Chrome 158 en macOS, y también Safari 27).
- **CE-012:** cumple en Android y en iPhone. Llega «Aviso de prueba: así te avisaremos cuando te paguen», sin monto ni «Recibiste», y el cuarto intento en un minuto muestra «Espera un minuto para volver a probar». Llega sin sonido con la web a la vista (TK-12).
- **CE-013:** pendiente del sonido de #33. Se comprobará si 4 de 4 integrantes distinguen el sonido del pago en un lugar con ruido.

### Cierre de F6

**Terminada el 2026-12-01.** Pruebas reales: Hugo, en el Moto G9 prestado, su iPhone Air y su Mac. Acompañó y registró Claude.

| Hallazgo | Lado | Qué sigue |
|---|---|---|
| Avisos lentos por cronómetro en CE-001 y CE-002 | pey, confirmado: tardó hasta 32.3 s en avisar al servidor; nuestro servidor tardó de 1.0 a 2.4 s | Nada que corregir. CE-001 y CE-002 cumplen |
| Abrir desde la notificación tarda más de 3 s (CE-003) | Mixto: nuestro código, ya corregido (TK-13); túnel; arranque en frío de Chrome en el Moto G9 | Límite aceptado |
| La notificación suena con la web a la vista (paso 8) | Android: sin confirmar entre navegador y código. iPhone: Safari | Límite aceptado (TK-14) |
| En iPhone, al abrir desde la notificación vuelve a sonar (paso 7, RF-035) | No reproducido: al repetirlo con el inspector, iOS abrió una página nueva con la URL del pago y no sonó | Si vuelve a pasar, revisar la consola del inspector |
| Al abrir la web salen las tarjetas de todos los pagos anteriores (spec 002, RF-075) | Nuestro código: la marca de avisados vivía solo en memoria | Corregido en TK-15. En el iPhone, la primera apertura con la versión nueva mostró 3 tarjetas de pagos que no estaban marcados, y la siguiente ya no mostró ninguna (Hugo, 2026-12-01) |
| Copia de T049 tomada de la base de desarrollo | Operación | La próxima copia sale de `pago-fácil-para-demos` |

Quedan pendientes del corte el paso 11 y CE-013, hasta que llegue el sonido de #33.

`docs/qa/` no existe en el repositorio. La entrega a Miguel (#87) se anota en el PR.

## F7 Bocina de cobro

Fecha 2026-12-01. Implementada por Claude en `feature/124-bocina-de-cobro` para el issue #124. Hugo decidió construirla porque F6 cerró antes del jueves 3 (T052, QP-6).

Con la página abierta, después del sonido de un pago nuevo, el celular dice «Recibiste \<monto hablado\>» con una voz `es-MX` (o, si no hay, la primera en español). Los anuncios van en cola: cada uno espera el fin del anterior. Un pago que se muestra sin sonido no se anuncia: si el navegador bloqueó el sonido, si se recuperó al abrir la página o si ya llegó por notificación. Tampoco se anuncia después del toque que reactiva el sonido (RF-050). El toque que desbloquea el sonido también dice un enunciado vacío, para que Safari deje hablar después (R-9). El interruptor «Anunciar pagos en voz alta» está en el apartado «Avisos». Viene encendido y guarda `"si"` o `"no"` en `pago_facil_bocina`.

### Pruebas primero

```bash
uv run --directory backend pytest ../web/tests/test_bocina.py -q
```

- Con `bocina.js` de T054 y antes de conectarlo: `12 failed, 24 passed, 18 skipped`. Fallaban en los dos motores la bocina encendida, el control, los tres casos sin sonido y el desbloqueo de la voz. `monto_hablado`, la voz y la cola ya pasaban.
- Después de T055: `2 failed, 34 passed`. Solo fallaba el control, como pide T055.
- Después de T056: `36 passed, 18 skipped`.
- TK-17 (2026-12-02), con el doble que entrega las voces tarde: `4 failed, 4 passed` en las pruebas nuevas (las voces que llegan tarde y la voz recordada, en los dos motores; la espera sin voz ya pasaba porque antes siempre se callaba). Después del arreglo: `42 passed, 18 skipped`.

### Archivos de F7

- `web/js/bocina.js` (nuevo): `monto_hablado`, elección de voz, cola con `onend`, preferencia y desbloqueo de la voz. Pide las voces al abrir, recuerda la de español y espera hasta 2 s si la lista viene vacía (TK-17).
- `web/js/sonido.js`: `desbloquear()` también dice el enunciado vacío.
- `web/js/escucha.js`: el aviso con sonido recibe el pago (TK-16).
- `web/js/app.js`: anuncia el monto cuando el sonido de un pago nuevo sí arrancó; el sonido que repite el toque no trae pago y no se anuncia; conecta el interruptor (TK-16).
- `web/index.html` y `web/estilos.css`: el interruptor, con `role="switch"` y 44 px de alto, y la precarga de `bocina.js` (TK-16).
- `web/tests/conftest.py` y `web/tests/test_bocina.py`: el doble de `speechSynthesis`, que también entrega voces tarde con `voiceschanged` (TK-17), y las pruebas.

### Cierre automático

```bash
uv run --directory backend pytest -q
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
uv run --directory backend pytest ../web -q
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
```

- Backend: `322 passed, 50 skipped, 1 warning in 3.54s`. Las omisiones son de PostgreSQL desechable, que F7 no toca.
- Ruff del backend: `All checks passed!` y `45 files already formatted`.
- Web en Chromium y WebKit: `540 passed, 81 skipped, 1 warning in 309.45s (0:05:09)`. Con TK-17 (2026-12-02): `546 passed, 81 skipped, 1 warning in 305.77s (0:05:05)`.
- Ruff de las pruebas web: `All checks passed!` y `19 files already formatted`.

### Comprobación manual del corte 2 (T057)

`quickstart.md` §4, en Android y iPhone, con la web instalada y abierta. El paso 4 es un cobro real de $0.01 y necesita la autorización de Hugo en ese momento.

| # | Paso | Esperado | Android | iPhone |
|---|---|---|---|---|
| 1 | Bocina sin tocar, pago de $150.00 | «Recibiste ciento cincuenta pesos» después del sonido | Correcto (Hugo, 2026-12-02): desde la consola de la página con `anunciar(15000)` | Correcto (Hugo, 2026-12-02): desde la consola de la página con `anunciar(15000)` |
| 2 | Apagar «Anunciar pagos en voz alta» y repetir | Solo el sonido | Correcto (Hugo, 2026-12-02): con la bocina apagada no dijo nada | Correcto (Hugo, 2026-12-02): con la bocina apagada no dijo nada |
| 3 | Dispositivo sin voz en español | Solo el sonido, sin voz en otro idioma | Cubierto por prueba automática (decisión de Hugo, 2026-12-02) | Cubierto por prueba automática (decisión de Hugo, 2026-12-02) |
| 4 | Cobro real de $0.01 | «Recibiste un centavo» después del sonido (#124) | Correcto (Hugo, 2026-12-02): sonó la campanita y después la voz | Correcto (Hugo, 2026-12-02): sonó la campanita y después la voz, ya con TK-17 |

Qué mirar además:

- La voz arranca en cuanto empieza el sonido de pago, no cuando termina. Las pruebas no pueden esperar al final del audio porque el doble de `play()` se resuelve al instante y el reloj está detenido. Si en el celular la voz tapa el sonido, se anota como TK y se decide si se espera al evento `ended`. En iPhone (Hugo, 2026-12-02) se oyeron bien los dos, y en Android no se reportó que la voz tapara la campanita, así que no hace falta TK.
- Paso 3: las voces en español vienen con el sistema en iPhone y en Android con el celular en español, así que no se pueden quitar para probarlo a mano. Lo cubren `test_sin_voz_en_espanol_no_se_habla` (solo voces en inglés) y `test_sin_voces_tras_la_espera_no_se_habla` (ninguna voz tras 2 s, TK-17), en Chromium y WebKit: `4 passed, 56 deselected, 1 warning in 4.31s` (2026-12-02).
- En iPhone, crear el primer cobro con un toque y comprobar que el pago habla sin otro toque. Comprobado en el paso 4 (Hugo, 2026-12-02): el único toque fue «Cobrar».
- Primer intento en iPhone (Hugo, 2026-12-02): no habló. En la consola de la página, `getVoices()` dio `[]` al principio y luego 0, 69, 0 y 70 voces; con `lang = "es-MX"` sí habló. Se corrigió con TK-17. Al repetir el paso 4 con un cobro real de $0.01 sí habló.

### Commit sugerido

```text
feat(005): bocina de cobro que anuncia el monto en voz alta (F7)
```

## FN Cierre de la spec 005

Fecha: 2026-12-02. La preparó Claude sobre `main` en `41245e6`, con F7 ya unida (PR #166). La rama `docs/005-cierre-fn` la crea Hugo. No se abrieron `backend/.env` ni `backend/.env.demo`, no se hicieron pagos reales y no hubo pruebas en teléfonos: el cierre se apoya en las secciones F6 y F7.

### T058 — Documentación

| Documento | Qué cambió |
|---|---|
| `backend/README.md` | Las tres variables VAPID, sin valores. Cómo correr `scripts/generar_llaves_vapid.py` (`--archivo` y `--reemplazar`). Cómo comprobar las llaves con `GET /api/avisos/llave`. Las rutas `/api/avisos/*`, el campo `dispositivo` y las reglas de las notificaciones |
| `web/README.md` | La web instalable, el apartado «Avisos», Pago recibido y la bocina. Quita la frase que dejaba la web instalable fuera del MVP |
| `docs/operacion-demo.md` | Las llaves VAPID en `backend/.env.demo`, escritas una sola vez con `--archivo .env.demo`. La comprobación con `GET /api/avisos/llave` (200 o 503). Qué hacer si no llega ninguna notificación. La copia de T049 sale de `pago-fácil-para-demos` |
| `specs/001-backend-mvp/contracts/crear-cobro.md` | Un enlace a `specs/005-aviso-de-pago/contracts/crear-cobro-dispositivo.md` para el campo `dispositivo` (C-15) |
| `specs/003-infraestructura-demo/contracts/comando-migraciones.md` | El conjunto vigente pasa a `0001`–`0005`. Se agrega `Aplicada 0005 notificaciones.` en las salidas y en el ejemplo, y RF-062 en los requisitos (C-17) |

Además, `backend/.env.demo.example` suma las tres líneas VAPID vacías (TK-18). `docs/operacion-demo.md` §9 pide actualizar esa plantilla cuando se agrega una variable, y faltaba desde F1. Sin esas líneas, una demo armada desde la plantilla tomaría las llaves de desarrollo de `backend/.env` (spec 003, DP-44).

### T059 — Revisión de seguridad

La revisión se hizo el 2026-12-02 sobre los archivos que git conoce, con las búsquedas de la revisión de la spec 004 y otras nuevas para esta spec. `git ls-files` de los nombres `.env` solo lista `backend/.env.example` y `backend/.env.demo.example`.

| # | Punto | Resultado | Cómo se comprobó |
|---|---|---|---|
| 1 | Ninguna llave privada en `web/` (CE-008) | Cumple | En los archivos publicables de `web/` (sin `tests/`) no hay `VAPID_`, `PEY_API_KEY`, `PEY_WEBHOOK_SECRET`, `DATABASE_URL` ni `whsec_`. Tampoco hay cadenas base64url de 43 caracteres (tamaño de la llave privada) ni de 87 (la pública). La web pide la pública a `GET /api/avisos/llave` al activar los avisos (`web/js/avisos.js`). `test_la_llave_publica_se_entrega_sin_la_privada_ni_el_contacto` comprueba que esa ruta no da la privada, `test_la_llave_privada_no_sale_en_repr` que no sale en el `repr` de la configuración y `test_el_script_escribe_las_llaves_sin_imprimir_la_privada` lo mismo para el script. **Falta**: la prueba automática que recorre `web/` buscando la llave, que promete `plan.md` §10, no existe. Este punto queda cubierto por la búsqueda de esta revisión |
| 2 | Registros sin `endpoint`, identificador ni hash | Cumple | Todas las líneas de registro de `backend/app/avisos.py` y `backend/app/notificaciones.py` llevan solo textos fijos, el `id` del cobro, el resultado, los intentos y `tras=`. En `main.py`, `cobros.py`, `tareas.py` y `respaldo.py` ninguna línea de registro lleva `dispositivo`, `endpoint` ni hash. Lo comprueban `test_el_registro_de_la_notificacion_no_tiene_endpoint_ni_datos_de_quien_paga` y `test_el_dispositivo_se_guarda_con_hash_y_no_sale_en_el_cobro` (CE-015) |
| 3 | Lista de anfitriones (SSRF, DP-5) | Cumple | `backend/app/avisos.py` solo acepta `https` sin usuario, contraseña ni puerto, a `fcm.googleapis.com`, `updates.push.services.mozilla.com`, `*.push.apple.com` o `*.notify.windows.com`. Prueba: `test_suscripcion_con_endpoint_fuera_de_la_lista_se_rechaza` |
| 4 | `Origin` en los POST nuevos | Cumple | `backend/app/origen.py` revisa `/api/avisos/suscripcion` y `/api/avisos/prueba` igual que crear y cancelar (C-11). Pruebas: `test_suscripcion_de_otro_origen_se_rechaza_y_sin_origen_sigue` y `test_prueba_de_otro_origen_se_rechaza` |
| 5 | Límites | Cumple | 10 suscripciones por minuto por IP, 10 avisos de prueba por minuto por IP y 3 por dispositivo, contados sobre el hash. La IP sale de `X-Forwarded-For` solo desde `PROXIES_CONFIABLES`, como en los cobros. Pruebas: `test_la_undecima_suscripcion_por_ip_se_rechaza` y `test_el_cuarto_aviso_de_prueba_en_un_minuto_se_rechaza`. En teléfonos reales lo confirmó F6, paso 5 |
| 6 | Tope de 4 KB | Cumple | `TopeDeCuerpo` corta los POST de las dos rutas de avisos que anuncian o envían más de 4096 bytes, y termina si el cliente se desconecta (TK-3). Pruebas: `test_una_suscripcion_de_mas_de_4_kb_se_rechaza`, `test_prueba_mal_formada_o_grande_se_rechaza` y `test_un_cliente_que_se_desconecta_no_deja_el_tope_en_un_bucle` |
| 7 | `/api/` fuera de la caché del trabajador | Cumple | `debe_atender` (`web/js/sw_logica.js`) deja pasar sin tocar todo lo que no sea `GET` del mismo origen y todo `/api/`. `debe_guardarse` no guarda ninguna respuesta. El trabajador solo guarda al instalarse la página sin conexión, la hoja de estilo y los íconos. Pruebas: `test_el_trabajador_nunca_guarda_respuestas_de_la_api` y `test_el_trabajador_no_toca_el_api_ni_guarda_respuestas` |
| 8 | CSP sin cambios | Cumple | `web/index.html` y `web/sin_conexion.html` llevan `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self' blob:; connect-src 'self'`. Es la misma política del cierre de la spec 004 (`278744b`). No hay `unsafe-inline` ni `unsafe-eval`. `eval`, `new Function` e `innerHTML` no aparecen en `web/js/` ni en `web/sw.js` |
| 9 | Secretos en código, pruebas y documentos | Cumple | Sin coincidencias de `whsec_…`, `Bearer …`, `sk_live_`, `AKIA…`, `tskey-` ni `-----BEGIN`. La única asignación con valor de una variable secreta es `VAPID_LLAVE_PRIVADA=privada-vieja` en `backend/tests/test_notificaciones.py`, un texto falso de la prueba del script. Las demás son las de la spec 003 que ya documentó la revisión de la spec 004 |
| 10 | Datos de quien paga y firma de webhooks | Cumple | El texto solo usa monto, concepto, día y hora (`test_texto_de_pago_sin_datos_de_quien_paga`). Un aviso sin firma no registra el pago ni manda nada (`test_un_aviso_sin_firma_no_notifica_nada`) |

Comandos de la revisión, desde la raíz:

```bash
git ls-files '*.env' '.env' '.env.*' '**/.env' '**/.env.*'
git grep -nE 'whsec_[A-Za-z0-9+/=]{16,}|Bearer [A-Za-z0-9._-]{16,}|sk_live_|AKIA[0-9A-Z]{16}|tskey-|-----BEGIN'
git grep -nE '(PEY_API_KEY|PEY_WEBHOOK_SECRET|DATABASE_URL|VAPID_LLAVE_PRIVADA)[[:space:]]*=[[:space:]]*[^[:space:]]+'
git grep -n -iE 'PEY_API_KEY|PEY_WEBHOOK_SECRET|VAPID_|DATABASE_URL|whsec_' -- web ':!web/tests' ':!web/README.md'
git grep -nE '(^|[^A-Za-z0-9_-])[A-Za-z0-9_-]{43}([^A-Za-z0-9_-]|$)' -- web ':!web/tests' ':!*.png'
git grep -nE '[A-Za-z0-9_-]{87}' -- web ':!web/tests'
git grep -nE 'eval\(|new Function|innerHTML' -- web/js web/sw.js
```

### T060 — Criterios de éxito y quickstart

| Criterio | Resultado | Dónde se comprobó |
|---|---|---|
| CE-001 | Cumple | [F6](#f6-cierre-del-corte-1-con-pagos-reales), Moto G9: las 30 notificaciones mandadas tardaron de 1.0 a 2.4 s desde que el servidor registró el pago, sin reintentos, y el texto salió bien 10 de 10. Medido con cronómetro desde que confirma el banco, 7 de 10 quedaron por debajo de 5 s: la demora es de pey (hasta 32.3 s) |
| CE-002 | Cumple | [F6](#f6-cierre-del-corte-1-con-pagos-reales), iPhone Air con iOS 27.2.1: la misma medición del servidor y el texto bien 10 de 10. Por cronómetro, 5 de 10 bajo 5 s, por la demora de pey |
| CE-003 | **No cumple, límite aceptado** | [F6](#f6-cierre-del-corte-1-con-pagos-reales), paso 7: abrió el pago correcto y sin sonido, pero tardó 4 y 8 s en Android y 4 s en iPhone. La meta es menos de 3 s. TK-13 corrigió lo que dependía de nuestro código. Lo demás es el túnel y el arranque en frío de Chrome en el Moto G9. Hugo decidió el 2026-12-01 dejarlo así |
| CE-004 | Cumple | `test_un_pago_repetido_por_aviso_y_consulta_se_notifica_una_vez` |
| CE-005 | Cumple | `test_un_aviso_sin_firma_no_notifica_nada` |
| CE-006 | Cumple | `test_un_pago_no_se_notifica_a_otro_dispositivo` |
| CE-007 | Cumple | `test_un_pago_72_horas_despues_de_un_qr_sin_vencimiento_se_notifica` |
| CE-008 | Cumple | `test_texto_de_pago_sin_datos_de_quien_paga`, `test_el_registro_de_la_notificacion_no_tiene_endpoint_ni_datos_de_quien_paga` y la [revisión de los archivos de la web](#t059--revisión-de-seguridad), punto 1 |
| CE-009 | Cumple | `test_sin_notificaciones_un_cobro_completo_funciona_como_en_la_002`, en Chromium y WebKit |
| CE-010 | Cumple | [F6](#f6-cierre-del-corte-1-con-pagos-reales), pasos 1 y 2: Android (Chrome 158), iPhone (Safari de iOS 27.2.1) y Mac (Chrome 158 y Safari 27) |
| CE-011 | Cumple | `test_si_el_servicio_falla_se_reintenta_tres_veces_en_60_segundos` |
| CE-012 | Cumple | `test_probar_aviso_manda_solo_al_dispositivo_sin_monto` y `test_el_cuarto_aviso_de_prueba_en_un_minuto_se_rechaza`, y en [F6](#f6-cierre-del-corte-1-con-pagos-reales), paso 5, en Android y en iPhone |
| CE-013 | **Pendiente de #33** | Miguel no ha entregado el sonido. Según E-5, eso no bloquea el corte 1. Falta que 4 de 4 integrantes distingan el sonido en un lugar con ruido (F6, paso 11) |
| CE-014 | Cumple | `test_monto_hablado_en_espanol_de_mexico` con los ocho montos de CE-014 y el máximo del contrato, y en [F7](#f7-bocina-de-cobro), pasos 1 y 4: en Android y en iPhone se oyó «Recibiste ciento cincuenta pesos» con `anunciar(15000)` y «Recibiste un centavo» con un pago real |
| CE-015 | Cumple | `test_el_dispositivo_se_guarda_con_hash_y_no_sale_en_el_cobro`, `test_no_hay_forma_de_cambiar_el_dispositivo_de_un_cobro` y, en PostgreSQL, `test_cobros_dispositivo_hash_es_char_64_y_rechaza_mayusculas_o_63` y `test_un_cobro_guarda_y_recupera_su_dispositivo_hash` |

| Guía | Dónde se comprobó |
|---|---|
| §1 Requisitos previos (llaves, `VAPID_CONTACTO`, `0005` y HTTPS) | [F6, preparación de la demo](#preparación-de-la-demo) |
| §2 Pruebas automáticas | [Cierre de FN](#t061--cierre-de-fn), más abajo |
| §3 Corte 1, pasos 1 a 12 | [F6, T050](#comprobación-manual-del-corte-1-t050). El paso 11 sigue pendiente de #33 |
| §4 Corte 2, pasos 1 a 4 | [F7, T057](#comprobación-manual-del-corte-2-t057). El paso 3 lo cubren pruebas automáticas, por decisión de Hugo |
| §5 Si algo falla | Ahora también en `docs/operacion-demo.md` §8 |

### T061 — Cierre de FN

Fecha: 2026-12-02. Las suites de la regla 5 se corrieron en local sobre `41245e6` con los cambios de FN, sin pey real ni servicio de notificaciones real.

| Comando | Salida |
|---|---|
| `uv run --directory backend pytest -q` | `322 passed, 50 skipped, 1 warning in 3.85s` |
| `uv run --directory backend ruff check .` | `All checks passed!` |
| `uv run --directory backend ruff format --check .` | `45 files already formatted` |
| `uv run --directory backend pytest ../web -q` | `546 passed, 81 skipped, 1 warning in 320.92s (0:05:20)` |
| `uv run --directory backend ruff check --config pyproject.toml ../web` | `All checks passed!` |
| `uv run --directory backend ruff format --config pyproject.toml --check ../web` | `19 files already formatted` |

Los avisos son los mismos de F6 y F7: la deprecación de Starlette en el backend y la de los fixtures de clase de pytest en la web. Las 50 omisiones del backend son de PostgreSQL desechable.

**PostgreSQL desechable:** no se corrió en local, porque el PostgreSQL de esta Mac no tiene el rol `postgres` que pide `PRUEBAS_DATABASE_URL`, y crearlo cambiaría la base local de Hugo. El trabajo `base-de-datos` pasó en verde en el run de `main` `47036973873`, sobre `41245e6`, el mismo código que este cierre: FN no toca código, pruebas ni migraciones. Volverá a correr en el CI del PR de `docs/005-cierre-fn`.

**Decisión de cierre:** Hugo decidió el 2026-12-03 cerrar la spec con CE-003 como límite aceptado y CE-013 pendiente del sonido de #33. Quedan marcadas las cinco casillas de `spec.md` §9.

**Pendientes al cerrar:**
- CE-013 y el paso 11 de F6 esperan el sonido de #33 (Miguel).
- La prueba automática que recorre `web/` buscando la llave privada, que promete `plan.md` §10, no existe. Lo cubre la búsqueda de T059.
- `docs/qa/` no existe. La entrega a Miguel (#87) se anota en el PR.

### Commit sugerido

```text
docs(005): cierre de la spec 005 con revisión de seguridad y guía de verificación final (FN)
```

El commit, la rama y el push los hace Hugo.
