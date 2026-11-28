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
