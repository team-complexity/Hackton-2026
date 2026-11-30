# Guía de verificación: 004 Cobro rápido

## F1 Backend de duración finita del QR

Fecha: 2026-11-28. Hecha por Grok en `feature/120-duracion-qr-backend` (Corte 1 del issue `#120`).

`POST /api/cobros` acepta `duracion_segundos` de 360 a 86400 segundos. Si el campo falta o es `null`, usa `config.expiracion_segundos` (600). Un entero fuera de ese rango, el `0`, un booleano, un decimal, un texto, una lista o un objeto responden `422` con `{"detail": "Elige una duración entre 6 minutos y 24 horas"}` antes del límite por IP y sin llamar a pey. El objeto cobro incluye `duracion_segundos`, derivado de `expira_en - creado_en`. La ventana de escucha sigue siendo el vencimiento más 10 minutos. El `0` no queda habilitado: eso es Corte 2 (F6). No hay migración ni cambios en `web/`.

`validar_duracion` vive a nivel de módulo y recibe `por_defecto`, que el llamador llena con `config.expiracion_segundos`. Así cada app de prueba usa su propia configuración y no un valor global.

### Línea base y pruebas primero

Antes de cambiar el comportamiento, con el entorno ya sincronizado (`uv sync --directory backend --locked`):

```bash
uv run --directory backend pytest -q
```

Resultado: `199 passed, 32 skipped`. Las 32 omitidas son las de PostgreSQL desechable: no hay `PRUEBAS_DATABASE_URL` en local. F1 no las exige (regla 5: ese comando es de F6 y FN).

Después se escribieron las pruebas de T002 y T003, sin implementar todavía. Fallaron 22 y siguieron pasando 197:

- `CAMPOS_COBRO` (17 claves) no coincidía con el objeto público, al que le faltaba `duracion_segundos`.
- Sin duración, pey ya recibía `expiration: 600`, pero la respuesta no traía el campo.
- Con 360, 1800 y 86400, pey seguía recibiendo `expiration: 600`.
- `0`, `359`, `86401`, `-600`, `600.5`, `true`, `false`, `"600"`, `[]` y `{}` creaban el cobro (`201`) en vez de rechazarlo.
- `Cobro` no tenía la propiedad `duracion_segundos`, ni en el modelo ni en el canal.

### Cierre

```bash
uv run --directory backend pytest -q
```

`219 passed, 32 skipped, 1 warning` en 3.24 s. El aviso es el de Starlette sobre `TestClient` y httpx; ya estaba antes de F1. Las 20 pruebas nuevas cubren el defecto, las duraciones finitas (monto fijo y monto libre), los rechazos sin pey y sin gastar el límite de 5 cobros por minuto de la fixture, el vencimiento a los 1800 s con pago dentro de la gracia, y el canal que emite `vencido` al cumplirse `expira_en` y `fin` al cumplirse `expira_en + 600`. El registro `QR creado` incluye `duracion_segundos` y no lleva la llave de prueba ni `Bearer`.

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

`All checks passed!` y `39 files already formatted`.

```bash
uv run --directory backend pytest ../web -q
```

`266 passed, 32 skipped, 1 warning` en 2 min 15 s. La web no cambió: sigue contra `servidor_simulado.py`. El aviso es el de pytest sobre fixtures de clase, anterior a F1.

```bash
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
```

`All checks passed!` y `12 files already formatted`.

### Commit sugerido

```text
feat(004): duración configurable del QR de 6 min a 24 h en el servidor (F1)
```

El pull request de este corte lleva `Refs #120`. No usa `Closes #120`: el issue se cierra en F6 (`T032`).

## F2 Calculadora exacta en el teclado de cobro

Fecha: 2026-11-28. Hecha por Grok en `feature/100-calculadora-teclado` (Corte 1 del issue `#100`).

El teclado arma sumas y multiplicaciones (`+`, `×`, `⌫`, `C`) con precedencia de `×`, aritmética de centavos en `BigInt` y redondeo mitad hacia arriba. La expresión se ve encima del total cuando hay operadores. Sin operadores, el monto grande sigue el texto escrito (`$`, `$0.`, `$25.`). El total que no cabe muestra `El total es demasiado grande`. `Cobrar` envía solo el total y deja el concepto aparte. Un error al crear, *Nuevo cobro* y una cancelación confirmada se comportan como pide la spec. No hay selector de duración ni botón de descarga: eso es F3 y F4.

### Línea base y pruebas primero

Con el entorno ya sincronizado, las pruebas nuevas de `test_teclado.py` y `test_seguridad.py` se escribieron antes del motor. Fallaron 18 y siguieron pasando 32 (6 omitidas por navegador):

- `evaluar_expresion` no existía.
- `aplicar_tecla("25.", "mas")` devolvía `"25."` en lugar de `"25 + "`.
- No había `[data-prueba="expresion"]` ni las teclas `tecla-mas`, `tecla-por` y `tecla-limpiar`. El borrar seguía diciendo `Borrar`.

Las pruebas ya existentes de monto simple (`test_teclado.py`, incluido el caso de `25.`) y de monto libre (`test_monto_libre_y_reuso.py`) no se reescribieron.

### Cierre

```bash
uv run --directory backend pytest -q
```

`219 passed, 32 skipped, 1 warning` en 3.32 s. F2 no toca el servidor: la suite queda como después de F1. El aviso de Starlette ya estaba.

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

`All checks passed!` y `39 files already formatted`.

```bash
uv run --directory backend pytest ../web -q
```

`284 passed, 34 skipped, 1 warning` en 2 min 22 s. Chromium y WebKit. El aviso de pytest sobre fixtures de clase ya estaba.

```bash
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
```

`All checks passed!` y `12 files already formatted`.

### Commit sugerido

```text
feat(004): calculadora exacta con suma y multiplicación en el teclado de cobro (F2)
```

El pull request de este corte usa `Closes #100`. `docs/qa/` todavía no existe en el repositorio. En «Qué quedó pendiente» hay que anotar que la guía QA de pantalla la arma Miguel (`#87`) con `quickstart.md` y esta guía, en el cierre de Corte 1 (`T027`, `QT-6`).

## F3 Selector de duración, cuenta H:MM:SS y tope de 20 min

Fecha: 2026-11-28. Hecha por Grok en `feature/121-duracion-y-descarga-web` (Corte 1 del issue `#121`, después de unir F1 y F2).

El teclado ofrece 6 min, 10 min, 30 min, 1 h y 24 h. 10 min viene elegido y es lo que se envía si no se toca otro. `Cobrar` y `Monto libre` mandan esa duración. Un error la conserva; *Nuevo cobro*, cancelar y recargar vuelven a 10 min. Desde una hora la cuenta se ve `H:MM:SS` y aguanta un reloj del celular desfasado 5 min. Un cobro anterior de más de una hora se escucha 20 min y ese tope se guarda. No hay opción Sin vencimiento ni botón Descargar QR: eso es F7 y F4.

### Línea base y pruebas primero

Tras ampliar `servidor_simulado.py` (defecto 600, rechazo 422 en Corte 1, `reiniciar` deja el modo sin vencimiento en falso), la suite web seguía en `284 passed, 34 skipped`.

Después se escribieron las pruebas de T013 y T014, sin la pantalla. Fallaron por la razón esperada:

- no existía `[data-prueba="selector-duracion"]`;
- `formato(86400)` seguía en `1440:00` y `formato(3600)` en `60:00`;
- `es_sin_vencimiento` no existía;
- `memoria.js` no guardaba `topes_anteriores`;
- los tres `POST /api/cobros` de pantalla seguían sin `duracion_segundos` (el de `crear_cobro(25.5, "Tacos")` sin tercer argumento no se tocó).

### Cierre

```bash
uv run --directory backend pytest -q
```

`219 passed, 32 skipped, 1 warning` en 3.30 s. F3 no cambia el backend. El aviso de Starlette ya estaba.

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

`All checks passed!` y `39 files already formatted`.

```bash
uv run --directory backend pytest ../web -q
```

`302 passed, 36 skipped, 1 warning` en 3 min 38 s. Chromium y WebKit. El aviso de fixtures de clase ya estaba.

```bash
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
```

`All checks passed!` y `13 files already formatted`.

### Commit sugerido

```text
feat(004): selector de duración, cuenta H:MM:SS y tope de 20 min en anteriores largos (F3)
```

Este corte es parte del issue `#121`. El pull request que junte F3 y F4 usa `Refs #121`; `#121` se cierra en F7. `docs/qa/` sigue sin existir: la guía de pantalla la arma Miguel en `T027`.

## F4 Descargar imagen PNG del QR

Fecha: 2026-11-28. Hecha por Grok en `feature/121-duracion-y-descarga-web` (Corte 1 del issue `#121`, después de F3).

La vista QR muestra **Descargar QR** siempre que hay imagen: al crear el cobro, al recargar y al pulsar *Mostrar QR otra vez*. El archivo es un PNG cuyo nombre sale del monto y del concepto (`pago-facil-25-50-tacos-al-pastor.png`, `pago-facil-monto-libre-propina-cafe.png`). Va en minúsculas, sin acentos, barras ni símbolos, y el concepto queda en 30 caracteres. La vista no se cierra y el canal sigue abierto: un pago posterior pasa a Pago recibido. Si el navegador no puede guardar, se lee "No se pudo descargar el QR. Intenta de nuevo." y el QR sigue a la vista. En 320 px no hay scroll horizontal. No hay opción Sin vencimiento ni aviso de fin de escucha: eso es F7.

### Línea base y pruebas primero

Sobre la suite de F3 (`302 passed, 36 skipped`), se escribieron las pruebas de T020 y T021 sin `web/js/descarga.js` ni el botón. Fallaron 10 y se omitieron 2 (las unitarias marcadas solo para Chromium, al pasar por WebKit):

- `import("/js/descarga.js")` no encontraba el módulo (Chromium: *Failed to fetch dynamically imported module*; WebKit: *Importing a module script failed*).
- En la vista QR no existía `[data-prueba="descargar-qr"]`. Seguían la imagen, el monto, el concepto, la indicación CoDi, la cuenta, Cancelar cobro y Nuevo cobro.

### Cierre

```bash
uv run --directory backend pytest -q
```

`219 passed, 32 skipped, 1 warning` en 3.08 s. F4 no cambia el backend. El aviso de Starlette ya estaba.

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

`All checks passed!` y `39 files already formatted`.

```bash
uv run --directory backend pytest ../web -q
```

`312 passed, 38 skipped, 1 warning` en 3 min 45 s. Chromium y WebKit. Las 10 pruebas nuevas cubren el nombre del archivo, la descarga del PNG, la recarga, *Mostrar QR otra vez*, el fallo al guardar y que el `blob:` no dispara `securitypolicyviolation`. El aviso de fixtures de clase ya estaba.

```bash
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
```

`All checks passed!` y `13 files already formatted`.

### Commit sugerido

```text
feat(004): descarga local de la imagen PNG del QR con nombre descriptivo (F4)
```

Este corte, junto con F3, es la parte de pantalla del issue `#121`. El pull request usa `Refs #121`. No usa `Closes #121`: el issue se cierra en F7 (`T036`). `docs/qa/` sigue sin existir. En «Qué quedó pendiente» hay que anotar que la guía QA de pantalla la arma Miguel (`#87`) con `quickstart.md` y esta guía, en el cierre de Corte 1 (`T027`, `QT-6`).

## F5 Verificación integral y cierre del Corte 1 (Puerta S2)

Fecha: 2026-11-28. Rama `docs/004-cierre-corte-1` sobre `main` (`3133fc9`, con `F1` `#120` C1 + `F2` `#100` + `F3`–`F4` `#121` C1 ya integrados).

### T025 — Suites completas integradas e inspección local a `320 × 640 px`

Ejecutado por Antigravity siguiendo [quickstart.md](quickstart.md) §2 y §3 (sin llamar a pey real):

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
uv run --directory backend pytest -q
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
uv run --directory backend pytest ../web -q
```

- **Backend ruff**: `All checks passed!` y `39 files already formatted`.
- **Backend pytest**: `219 passed, 32 skipped, 1 warning` en `3.08 s` (las 32 omitidas son PostgreSQL desechable, reservadas para F6/CI).
- **Web ruff**: `All checks passed!` y `13 files already formatted`.
- **Web pytest (Chromium + WebKit)**: `312 passed, 38 skipped, 1 warning` en `3 min 58 s` (incluye reinicio a `10 min` tras *Nuevo cobro*, cuenta `H:MM:SS`, tope de 20 min, descarga PNG y `320 × 640 px`).

Inspección en navegador local sobre `CARPETA_WEB=../web uv run --directory backend uvicorn app.main:app --port 8000` (`http://127.0.0.1:8000/`, viewport `320 × 640 px`):

- Cero errores de consola, cero peticiones fallidas (`200 OK` en HTML, CSS y módulos JS) y `html`/`body` en `320 px` sin desbordamiento horizontal en los 64 elementos (`[0, 320]`).
- Inicio: `PAGO FÁCIL` visible, `duracion-600` (`10 min`) con `aria-checked="true"`, `expresion` oculta y `monto` = `"$"`.
- Calculadora `3 × 25 + 20`: `expresion` = `"3 × 25 + 20"`, `monto` = `"$95.00"`, `Cobrar` habilitado y `Monto libre` deshabilitado, sin scroll horizontal.
- `⌫`: `expresion` = `"3 × 25 + 2"`, `monto` = `"$77.00"`.
- `C`: limpia expresión (oculta) y deja `"$"`, `Cobrar` deshabilitado y `Monto libre` habilitado.
- Selector `30 min`: cambia `aria-checked="true"` a `duracion-1800` sin desbordar `320 px`; al recargar en Teclado vuelve `10 min` (`duracion-600` en `aria-checked="true"`).
- Nota visual (fuera de alcance hasta `#118`): con los estilos mínimos actuales, el chip activo (`aria-checked="true"`) conserva el borde base de botón igual que el resto; su estilo visual destacado corresponde al rediseño (`#118`).

### T026 — Verificación real en la demo pública (`$0.01` MXN)

Fecha: 2026-11-28. Ejecutada por Hugo con su autorización expresa en la demo pública (`https://pago-facil.tail8d44cb.ts.net`), desde **iPhone** y usando cuentas propias (sin exponer credenciales ni datos bancarios):

- **Duración personalizada y velocidad (`CE-001`, `CE-007`)**: al generar cobros reales en la demo, la primera petición en frío tardó hasta ~`10 s` y las siguientes **`3–4 s`** (`<= 5 s` en 9 de 10). El pago real de **`$0.01`** desde la app del banco en CoDi confirmó **"Pago recibido"** en pantalla.
- **Límite superior `24 h` en pey**: `POST /api/cobros` con **`24 h`** (`86400 s`) creó el QR en vivo sin rechazo de pey (no requirió `TK-n` en `plan.md §14`).
- **Calculadora real (`CE-002`)**: el armado de operaciones y el cobro exacto funcionaron en vivo y completaron el pago real correctamente.
- **Descarga PNG en iPhone (`CE-006`)**: el `.png` guardado con **Descargar QR** fue legible desde la app del banco en CoDi y, al volver al sitio, el cobro sonó y confirmó el pago.
- **Dispositivo pendiente para ronda QA**: comprobado en **iPhone** real; la prueba en dispositivo físico **Android** queda anotada para Miguel (`#87`) durante la ronda de `docs/qa/` (en emulación Chromium `Pixel 7` + WebKit `iPhone 13` las 312 pruebas automáticas están en verde).

### T027 — Cierre del Corte 1 (Puerta S2)

- Todas las suites de `backend/` y `web/` y el estilo (`ruff`) pasaron en verde (sin cambios de código desde `3133fc9`).
- No hubo cambios al plan ni `TK-n` nuevos en `plan.md §14`.
- Insumos listos para entregar a Miguel (`#87`) para `docs/qa/` (`QT-6`): [quickstart.md](quickstart.md) y esta guía (`F1`–`F5`).

### Commit sugerido

```text
docs(004): verificación integral y cierre del Corte 1 para Puerta S2 (F5)
```

Al unir este pull request queda cerrado documentalmente el **Corte 1** (`F1`–`F5`) para la Puerta S2. El siguiente corte en código será **F6** (`#119` de Juan + `#120` Corte 2).

## F6 Migración `0004` y backend de QR sin vencimiento

Fecha: 2026-11-28. Hecha por Hugo y Grok (`#119` por suplencia en PR `#152`, merge `6ddc441`, y `#120` Corte 2: T028–T032). Esta sección no cubre la web (F7).

`POST /api/cobros` acepta `duracion_segundos: 0` (sin vencimiento), además del rango de 360 a 86400 segundos. Si el campo falta o es `null`, sigue usando `config.expiracion_segundos` (600). Un entero distinto de 0 y fuera de ese rango, un booleano, un decimal, un texto, una lista o un objeto responden `422` con `{"detail": "Elige una duración entre 6 minutos y 24 horas, o sin vencimiento"}` antes del límite por IP y sin llamar a pey.

Con duración 0, pey recibe `expiration: 0`. El cobro queda con `duracion_segundos == 0`, `expira_en` null y `fin_ventana == creado_en + 86400`. Sigue `pendiente` después de 10 minutos, de 24 h y de 48 h. El canal no emite `vencido`. Al cumplirse las 24 h emite `fin` y cierra, y `LatidoDeConciliacion` consulta a pey una sola vez. Un aviso firmado a las 48 h registra el pago sin duplicarlo (`estado == "pagado"`, `numero_de_pagos == 1`, `total_recibido`). Cancelar un cobro sin vencimiento que sigue pendiente, incluso pasados 10 minutos, deja pasar un aviso firmado posterior a `pagado`, también sin duplicar.

### Línea base y pruebas primero

Las pruebas de T029 se escribieron antes de cambiar el comportamiento. Resultado: `17 failed, 1 passed, 1 skipped` en 0.19 s.

- Monto fijo y monto libre con `duracion_segundos: 0` respondían `422`.
- `359`, `86401`, `-600`, `600.5`, `true`, `false`, `"600"`, `[]` y `{}` seguían con el mensaje del Corte 1, sin «o sin vencimiento». El `0` ya no está en esa lista.
- `RepositorioCobros.nuevo` con expiración 0 dejaba `expira_en` igual a `creado_en` y `fin_ventana` a los 10 minutos de gracia. El modelo, el canal y el latido no veían un cobro sin vencimiento.
- El aviso a las 48 h y el de después de cancelar ni siquiera creaban el cobro (`422`).
- `AlmacenEnMemoria` ya guardaba y devolvía `expira_en` vacío: esa variante pasó antes del cambio. La de `AlmacenPostgres` se saltó porque no hay `PRUEBAS_DATABASE_URL` en local.

### Cierre

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
uv run --directory backend pytest -q
```

`All checks passed!` y `39 files already formatted`.

`227 passed, 35 skipped, 1 warning`. El aviso es el de Starlette sobre `TestClient` y httpx; ya estaba antes de F6. En F5 eran `219 passed, 32 skipped`. Entraron 9 pruebas de backend en memoria/lógica (almacén en memoria, monto fijo, monto libre, modelo, canal sin `vencido`, canal que cierra a las 24 h, latido a las 24 h, aviso a las 48 h y cancelación con aviso posterior), salió el caso inválido del `0`, y entraron 3 pruebas de PostgreSQL desechable (idempotencia/permisos de `0004`, vista `cobros_con_estado` con `expira_en = NULL` y guardado/carga en `AlmacenPostgres`).

La migración `supabase/migraciones/0004_cobros_sin_vencimiento.sql` y sus pruebas SQL (`T028`, `T030`) ya están integradas desde `main` (PR `#152`, `Closes #119`, trabajo `ci/base-de-datos` en verde en 44 s contra PostgreSQL 17). El comando de PostgreSQL de la regla 5 (`tests/test_migraciones_postgres.py`, `tests/test_esquema_postgres.py` y `tests/test_almacen.py` con `PRUEBAS_DATABASE_URL`) no se corrió en local por no tener `PRUEBAS_DATABASE_URL` definida y se valida íntegro en el trabajo `ci/base-de-datos` de este PR.

```bash
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
uv run --directory backend pytest ../web -q
```

`All checks passed!` y `13 files already formatted`.

`312 passed, 38 skipped, 1 warning` en 3 min 50 s. La web no cambió en este corte: sigue contra `servidor_simulado.py`, que en el Corte 1 rechaza el `0`. Eso es F7. El aviso es el de pytest sobre fixtures de clase, anterior a F6.

### Commit sugerido

```text
feat(004): soporte de cobros sin vencimiento en el servidor y almacén (F6)
```

El pull request de este corte lleva `Closes #120`. La migración `0004` ya quedó unida en el PR `#152` (`Closes #119`).

## F7 Opción Sin vencimiento en la web

Fecha: 2026-11-29. Hecha por Grok en `feature/121-sin-vencimiento-web` (Corte 2 del issue `#121`, T033–T036).

El teclado muestra **Sin vencimiento** (`duracion-0`) junto a 6 min, 10 min, 30 min, 1 h y 24 h. 10 min sigue elegido al abrir, al pulsar Nuevo cobro, al cancelar y al recargar en Teclado. Cobrar y Monto libre envían `duracion_segundos: 0`. En el QR la cuenta dice "Sin vencimiento" y Descargar QR sigue a la vista. Pasados más de 10 minutos la pantalla no pasa a QR vencido.

Al cumplirse las 24 horas —por el evento `fin` o porque el reloj de la página cruza la ventana con el canal cortado— el QR permanece, también si antes se pulsó Mostrar QR otra vez. Aparece el aviso "Este QR sigue vigente, pero ya terminaron las 24 horas de avisos en vivo en esta pantalla." como texto, sin HTML dentro. Se oculta Cancelar cobro. Siguen el QR, la etiqueta "Sin vencimiento", Descargar QR y Nuevo cobro. En Pago recibido, dentro de las 24 h se puede mostrar el QR otra vez; al cumplirlas ese botón se oculta y Nuevo cobro permanece. Un 422 o un 502 al crear deja Sin vencimiento elegido. Cancelar un QR pendiente, o pulsar Nuevo cobro, vuelve el selector a 10 min y acota la escucha de ese cobro como anterior a 20 minutos. Recargar dentro de las 24 h recupera el QR con la misma etiqueta. En 320 × 640 px las seis opciones y el aviso caben sin desplazamiento horizontal.

`servidor_simulado.py` acepta duración 0 por defecto: `expira_en` queda vacío, `fin_ventana` es `creado_en + 86400` y el estado sigue `pendiente` a los 10 minutos, a las 24 h y a las 48 h. Un valor inválido responde 422 con "Elige una duración entre 6 minutos y 24 horas, o sin vencimiento". `fijar_sin_vencimiento(False)` conserva el mensaje corto del Corte 1. `reiniciar()` vuelve a dejar la duración 0 encendida.

### Línea base y pruebas primero

Con el simulado ya en Corte 2, y antes de cambiar la pantalla, la suite web seguía igual que al cerrar F6: `312 passed, 38 skipped, 1 warning` en 3 min 50 s.

Después se actualizó el aserto del selector y se agregaron las 7 pruebas de T034, sin la opción en la página. `web/tests/test_duracion_y_descarga.py` dio `16 failed, 22 passed, 2 skipped, 1 warning` en 6 min 56 s.

- El grupo de duración seguía con cinco radios: 6 min, 10 min (elegido), 30 min, 1 h y 24 h. No existía `[data-prueba="duracion-0"]`.
- La prueba del selector falló al pedirlo visible. Las que lo pulsan esperaron 30 s y agotaron el tiempo.

### Cierre

```bash
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
uv run --directory backend pytest ../web -q
```

`All checks passed!` y `13 files already formatted`.

`326 passed, 38 skipped, 1 warning` en 3 min 54 s. Chromium y WebKit. Respecto de F6 (`312 passed, 38 skipped`) entraron 14 resultados: las 7 pruebas nuevas, cada una en los dos navegadores. El aviso de pytest sobre fixtures de clase ya estaba.

El backend no cambió en este corte.

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
uv run --directory backend pytest -q
```

`All checks passed!` y `39 files already formatted`.

`227 passed, 35 skipped, 1 warning` en 3.43 s. Mismos conteos que F6. El aviso es el de Starlette sobre `TestClient` y httpx.

### Commit sugerido

```text
feat(004): opción Sin vencimiento y aviso de fin de escucha de 24 h en la web (F7)
```

El pull request de este corte lleva `Closes #121`. `docs/qa/` sigue sin existir: la guía de pantalla la arma Miguel (`#87`) en el cierre FN. En «Qué quedó pendiente» de la plantilla del pull request hay que anotar ese estado.

## FN Cierre de la Spec 004

Fecha: 2026-11-29. Paso 1 de FN, en la rama `docs/004-cierre-fn`. Cubre `T037` y `T038`. `T039`, `T040` y `T041` siguen pendientes: el cobro real de `$0.01` con Sin vencimiento no se ejecutó en este paso.

### T037 — Aplicación de C-12, C-13 y C-14

Quedaron aplicados en las specs 001, 002 y 003, en sus contratos y modelos de datos, y en `backend/README.md` y `web/README.md`. La tabla §8.2 de esta spec marca `C-12`, `C-13` y `C-14` como `Aplicado (2026-11-29)`.

- **C-12 (spec 001).** Duración de 360 a 86 400 segundos, defecto 600, y duración 0 sin vencimiento. `duracion_segundos` sale en el cobro. `expira_en` puede ir vacío. `fin_ventana` es `expira_en + 600` si el cobro vence (gracia del corte 2) o `creado_en + 86400` si no vence. Un cobro sin vencimiento no emite `vencido`; a las 24 horas cierra con `fin`, concilia una vez y sigue aceptando avisos firmados. `RF-022`, `RF-025` y `RF-032` conservan la gracia de +10 min para los cobros que sí vencen.
- **C-13 (spec 002, con QT-5).** Calculadora (`+`, `×`, `⌫`, `C`), expresión secundaria, tope de 20 operandos y de `$999,999.99`, selector con Sin vencimiento que vuelve a 10 min y se conserva si crear el cobro falla, cuenta `H:MM:SS` desde 60 min, etiqueta "Sin vencimiento", aviso al cumplir 24 horas, Cancelar cobro oculto en ese momento (`RF-046`), escucha de un cobro cancelado de más de 1 hora acotada a 20 minutos (`RF-049`) y "Sin vencimiento" al pulsar Mostrar QR otra vez (`RF-070`). El botón es Descargar QR.
- **C-14 (spec 003).** La migración `0004_cobros_sin_vencimiento.sql` entra en el conjunto `0001`–`0004`. `expira_en` es `timestamptz` anulable. Siguen los checks `cobros_expira_mayor_creado`, `cobros_fin_ventana_mayor_creado` y `cobros_fin_ventana_mayor_expira`. La vista marca *vencido* con `c.expira_en is not null and now() >= c.expira_en`. `fin_ventana` sigue obligatoria a 24 horas para la conciliación de `RF-061`.

No se tocó código de producción ni pruebas.

### T038 — Revisión de seguridad

Revisión del `plan.md` §10, hecha el 2026-11-29 sobre el árbol que git conoce. No se abrieron archivos `.env` ni `.env.demo`. `git ls-files` de esos nombres solo lista `backend/.env.example` y `backend/.env.demo.example`.

**1. Secretos en código, pruebas y documentos.** Cumple: no hay llave de pey, secreto de aviso ni URL del *pooler* de Supabase.

```bash
git ls-files '*.env' '.env' '.env.*' '**/.env' '**/.env.*'
git grep -nE 'whsec_[A-Za-z0-9+/=]{16,}|Bearer [A-Za-z0-9._-]{16,}|sk_live_|AKIA[0-9A-Z]{16}|tskey-|TS_AUTHKEY|TAILSCALE_AUTH'
git grep -nE '(PEY_API_KEY|PEY_WEBHOOK_SECRET|DATABASE_URL)[[:space:]]*=[[:space:]]*.+'
git grep -nE 'postgres(ql)?://[^[:space:]]+:[^[:space:]]+@'
```

La primera búsqueda de credenciales solo acierta la frase de la guía de la spec 003 que enumera esos mismos términos (`specs/003-infraestructura-demo/verification-guide.md`). Las asignaciones son textos de la spec 003: `DATABASE_URL=` vacía a propósito, o URLs falsas de pruebas (`usuario-falso` / `clave-falsa`). Las URLs con usuario y contraseña son las del PostgreSQL desechable del CI (`postgres` / `prueba`, en `.github/workflows/ci.yml`) y la de la guía local de esta spec (`postgres` / `postgres` en `quickstart.md` y `tasks.md`). Son las mismas que ya documentó la revisión de la spec 003. No hay un valor real de pey ni de la demo.

**2. `eval`, `Function` e `innerHTML` en `web/js/`.** Cumple: cero coincidencias.

```bash
git grep -nE 'eval\(|new Function|innerHTML' -- web/js
```

El comando no escribió ninguna línea. La calculadora parte la expresión en `web/js/teclado.js` y pinta con `textContent`.

**3. Política CSP de `web/index.html`.** Cumple el cierre pedido. La etiqueta es:

```text
default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self' blob:; connect-src 'self'
```

Están `default-src 'self'`, `script-src 'self'`, `img-src 'self' data:` y `connect-src 'self'`. No hay `unsafe-inline` ni `unsafe-eval`. `style-src 'self'` y `media-src 'self' blob:` ya estaban en el MVP para la hoja de estilo y el sonido (spec 002, R-11, QP-2). La descarga del PNG no abre otro origen.

**4. `duracion_segundos` antes del límite por IP y de pey.** Cumple. En `backend/app/main.py`, `validar_duracion` rechaza con 422 y el texto "Elige una duración entre 6 minutos y 24 horas, o sin vencimiento" un booleano, un valor que no es entero (decimal o texto), un negativo y un entero fuera de 360..86400. El 0 se acepta. `leer_solicitud` llama a esa validación y `crear_cobro` la usa antes de `limite.permitir` y antes de `pey.crear_qr`.

**5. Firma y deduplicación en `POST /webhooks/pey`.** Cumple, también para un pago tardío de un cobro sin vencimiento. El aviso pasa por `Webhook(...).verify` (Standard Webhooks) antes de leer el JSON. Después se descarta un `webhook-id` ya visto (`aviso_ya_visto`) y el pago se registra con `transactionId` por `registrar_y_avisar`, que no duplica. La consulta de respaldo sí se detiene al salir de la ventana (`en_ventana` en `consultar`). El camino del aviso firmado no usa esa puerta, así que un pago posterior a las 24 horas se registra.

**6. `revoke` de la vista tras `0004`.** Cumple en el SQL y en la prueba que lo comprueba. `supabase/migraciones/0004_cobros_sin_vencimiento.sql` termina con `revoke all on cobros_con_estado from anon, authenticated;`. `backend/tests/test_migraciones_postgres.py` (`test_migracion_0004_es_idempotente_y_admite_cobro_sin_vencimiento`) exige que `anon` y `authenticated` no puedan hacer `select` sobre `cobros_con_estado` y que `has_table_privilege(..., 'insert')` sea falso. Esta revisión leyó esa prueba; no volvió a correr la suite de PostgreSQL.

**7. Nombre del PNG y `topes_anteriores`.** Cumple. `web/js/descarga.js` pasa el concepto a minúsculas, le quita acentos y sustituye todo lo que no sea `[a-z0-9]` por guiones antes de armar `pago-facil-….png`. `web/js/memoria.js` rechaza el recuerdo entero si una clave de `topes_anteriores` es `__proto__`, `constructor` o `prototype`, si no es un identificador de `anteriores`, o si el valor no es un entero positivo. Un mapa vacío no se escribe.

**8. CORS, origen de los POST, límite por IP y tope de 20 minutos.** Cumple. Siguen `CORSMiddleware` (orígenes configurados, métodos `GET` y `POST`) y `OrigenEnPosts` (C-11) por dentro de CORS. El límite de cobros por IP se cuenta después de validar la duración. En `web/js/escucha.js`, un cobro anterior de más de 1 hora o sin vencimiento acota la escucha a 1200 segundos (`RF-044`).

### T039 — Validación real de $0.01 MXN con Sin vencimiento (CE-009)

Fecha: 2026-11-29. Ejecutada por Hugo con su autorización expresa en la demo pública (`https://pago-facil.tail8d44cb.ts.net`), después de respaldar la base de datos de la demo y de aplicar la migración `0004`. `GET /salud` respondió `{"estado":"ok","llave_pey":true,"secreto_aviso_pey":true,"base_de_datos":"responde"}`, también por el relay público de Tailscale Funnel. No se registran secretos ni datos bancarios.

Dos pruebas reales, las dos sin fallos:

1. Cobro de `$0.01` MXN con **Sin vencimiento**. La pantalla mostró `"Sin vencimiento"`, se descargó el QR en PNG y, al pagarlo desde la app del banco en CoDi, confirmó **"Pago recibido"** de punta a punta.
2. Cobro de **Monto libre** con **Sin vencimiento**. El QR se generó con la etiqueta `"Sin vencimiento"` y la comprobación en vivo se completó correctamente.

Queda confirmado `CE-009`. pey de producción aceptó `expiration: 0` en vivo. No hace falta un ajuste `TK-n` en `plan.md` §14.

### T040 — Validación de quickstart.md (§1 a §4) y criterios de éxito (CE-001 a CE-010)

`quickstart.md` §2.2 ahora incluye `tests/test_almacen.py` en el comando de PostgreSQL desechable, igual que la Regla 5 de `tasks.md` (`QT-3`). Cada tramo de la guía queda enlazado a la sección donde se comprobó.

| Guía | Dónde se comprobó |
|---|---|
| §1 Prerrequisitos (`uv sync`, ruff) | [F5, T025](#t025--suites-completas-integradas-e-inspección-local-a-320-×-640-px) y [FN, T041](#t041--cierre-final-de-fn-y-entrega-a-miguel-87) |
| §2.1 Backend | [F1](#f1-backend-de-duración-finita-del-qr), [F6](#f6-migración-0004-y-backend-de-qr-sin-vencimiento) y [FN, T041](#t041--cierre-final-de-fn-y-entrega-a-miguel-87) |
| §2.2 PostgreSQL desechable (`0001`–`0004` y `test_almacen.py`) | [F6](#f6-migración-0004-y-backend-de-qr-sin-vencimiento) (`ci/base-de-datos` del PR `#152`) y [FN, T041](#t041--cierre-final-de-fn-y-entrega-a-miguel-87) (PRs `#152`, `#153`, `#154` y el run de `main` `46282056092`) |
| §2.3 Web | [F2](#f2-calculadora-exacta-en-el-teclado-de-cobro), [F3](#f3-selector-de-duración-cuenta-hmmss-y-tope-de-20-min), [F4](#f4-descargar-imagen-png-del-qr), [F7](#f7-opción-sin-vencimiento-en-la-web) y [FN, T041](#t041--cierre-final-de-fn-y-entrega-a-miguel-87) |
| §3 Verificación manual en local, `320 × 640 px` | [F5, T025](#t025--suites-completas-integradas-e-inspección-local-a-320-×-640-px) |
| §4 pasos 1 a 4, cobros reales del Corte 1 | [F5, T026](#t026--verificación-real-en-la-demo-pública-001-mxn) |
| §4 paso 5, Sin vencimiento | [FN, T039](#t039--validación-real-de-001-mxn-con-sin-vencimiento-ce-009) |

| Criterio | Dónde se comprobó |
|---|---|
| `CE-001` | [F5, T026](#t026--verificación-real-en-la-demo-pública-001-mxn): `$0.01` con duración distinta de 10 min y "Pago recibido" |
| `CE-002` | [F5, T026](#t026--verificación-real-en-la-demo-pública-001-mxn): calculadora y pago real del total |
| `CE-003` | [F1](#f1-backend-de-duración-finita-del-qr) y [F6](#f6-migración-0004-y-backend-de-qr-sin-vencimiento): 422 en español y cero llamadas a pey |
| `CE-004` | [F1](#f1-backend-de-duración-finita-del-qr): sin duración, el cobro queda en 10 min |
| `CE-005` | [F3](#f3-selector-de-duración-cuenta-hmmss-y-tope-de-20-min): `H:MM:SS` con reloj desfasado, error menor a 2 s |
| `CE-006` | [F4](#f4-descargar-imagen-png-del-qr) en pruebas y [F5, T026](#t026--verificación-real-en-la-demo-pública-001-mxn) en el iPhone |
| `CE-007` | [F5, T026](#t026--verificación-real-en-la-demo-pública-001-mxn): 5 s o menos en 9 de 10, tras el primer cobro en frío |
| `CE-008` | [F5, T025](#t025--suites-completas-integradas-e-inspección-local-a-320-×-640-px) y [F7](#f7-opción-sin-vencimiento-en-la-web): 320 px sin desplazamiento horizontal |
| `CE-009` | [FN, T039](#t039--validación-real-de-001-mxn-con-sin-vencimiento-ce-009) |
| `CE-010` | [F6](#f6-migración-0004-y-backend-de-qr-sin-vencimiento): sin *vencido*, cierre y conciliación a las 24 h, aviso firmado a las 48 h |

Las seis casillas de `spec.md` §9 quedan marcadas. `plan.md` §14 registra el cierre sin `TK-n`.

### T041 — Cierre final de FN y entrega a Miguel (#87)

Fecha: 2026-11-29. Suites locales de la Regla 5, sin pey real. La de la web usó los navegadores ya instalados en esta máquina.

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
uv run --directory backend pytest -q
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
uv run --directory backend pytest ../web -q
```

- Backend, ruff: `All checks passed!` y `39 files already formatted`.
- Backend, pytest: `227 passed, 35 skipped, 1 warning` en 3.33 s. El aviso es el de Starlette sobre `TestClient` y httpx. Las 35 omitidas son PostgreSQL desechable.
- Web, ruff: `All checks passed!` y `13 files already formatted`.
- Web, pytest: `326 passed, 38 skipped, 1 warning` en 4 min 2 s. Chromium y WebKit. El aviso es el de pytest sobre fixtures de clase.

La suite de PostgreSQL 17 (`tests/test_migraciones_postgres.py`, `tests/test_esquema_postgres.py` y `tests/test_almacen.py`) no se volvió a correr en local. El trabajo `base-de-datos` pasó en verde en los PRs `#152` (44 s), `#153` (45 s) y `#154` (41 s), y en el run de `main` `46282056092` (conclusión `success`). Volverá a correr en el CI del PR final.

Paquete listo para Miguel (`#87`) y la guía QA en `docs/qa/` (`QT-6`): `specs/004-cobro-rapido/quickstart.md` y `specs/004-cobro-rapido/verification-guide.md`, secciones `F1` a `FN`. `docs/qa/` sigue sin existir: en «Qué quedó pendiente» del PR hay que anotar que Miguel arma esa guía con estos dos archivos.

Commit sugerido, sin re-cerrar `#132` (ya cerrado en el PR inicial de documentación):

```text
docs(004): cierre de la spec 004, aplicación de C-12 a C-14 y guía de verificación final (FN)
```

El commit y el push los hace Hugo.
