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
