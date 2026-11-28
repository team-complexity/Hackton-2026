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
