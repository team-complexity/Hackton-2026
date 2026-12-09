# Investigación — Spec 009: Cobro en entregas a domicilio

**Fecha:** 2026-12-09 · **Rama:** `feature/137-spec-009-cobro-entregas-domicilio`

Decisiones técnicas investigadas sobre el código existente en `main` (`backend/app/`, `web/`, `supabase/migraciones/0001`–`0008`) antes de diseñar contratos y el plan.

---

## R-1 · Token del enlace del repartidor (no enumerable y sin sesión)

- **Decisión:** Generar `token_repartidor` en el servidor con `secrets.token_urlsafe(24)` (192 bits de entropía, 32 caracteres URL-safe), almacenado con restricción `UNIQUE` en `pedidos_entrega`.
- **Por qué:** Cumple `RF-009` y `RF-010` sin requerir cuenta propia ni librerías adicionales (stdlib de Python). Con 192 bits es impracticable enumerar pedidos por fuerza bruta, y el enlace funciona como credencial de alcance estrictamente acotado a un solo pedido (`RF-014`, `RF-015`).
- **Alternativas descartadas:**
  - *JWT firmado sin estado:* complicaría revocar/ocultar PII al instante al entregar o cancelar (`RF-027`) y duplicaría estado.
  - *UUID v4 o ID corto de 8 caracteres:* menor entropía que 192 bits y el ID corto de cobros (`cobros.id`) ya circula en logs y URLs internas.

---

## R-2 · Estrategia de tiempo real en la vista del repartidor

- **Decisión:** Exponer un canal SSE dedicado `GET /api/entregas/repartidor/{token}/avisos` que suscribe al mismo bus de eventos del cobro (`RepositorioCobros` + `canal.py`) y reutilizar consulta de respaldo `GET /api/entregas/repartidor/{token}` cada 3–8 s ante caídas de red (mismo patrón probado en `web/js/escucha.js`).
- **Por qué:** Garantiza `< 3 s` tras la confirmación del pago (`CE-002`) sin exponer `cobro_id` ni rutas autenticadas del negocio al repartidor (`RF-015`). Además, si el dueño cancela el pedido o renueva el QR (Corte 2), el evento fluye por el mismo canal.
- **Alternativas descartadas:**
  - *Solo polling cada 3–5 s:* puede superar los 3 s de `CE-002` y genera más carga sobre el pool de PostgreSQL.
  - *Reutilizar `GET /api/cobros/{id}/avisos`:* esa ruta exige sesión autenticada del negocio (`cuenta_autenticada`), lo que rompería `RF-010` y `RF-015`.

---

## R-3 · Aislamiento modular en backend (`APIRouter` y `AlmacenEntregas`)

- **Decisión:** Implementar la lógica y rutas en `backend/app/entregas.py` (con `APIRouter`, igual que `backend/app/avisos.py`) y separar la persistencia en una interfaz dedicada `AlmacenEntregas` (`AlmacenEntregasEnMemoria` y `AlmacenEntregasPostgres` compartiendo el mismo `AsyncConnectionPool` ya existente), respaldada por la migración `supabase/migraciones/0009_entregas_a_domicilio.sql`.
- **Por qué:** Evita seguir engrosando `backend/app/main.py` y la interfaz monolítica `Almacen` (hallazgo `ARQ-12` de #114), mantiene paridad memoria/PostgreSQL con `Reloj` inyectable (DP-10), y no toca la tabla `cobros` ni la vista `cobros_con_estado` (evitando el choque de vistas encadenadas de `ARQ-11`).
- **Alternativas descartadas:**
  - *Agregar métodos a `Almacen` y rutas dentro de `crear_app()` en `main.py`:* aumentaría acoplamiento y conflictos de merge con otros issues.

---

## R-4 · Vista independiente del repartidor en `web/`

- **Decisión:** Crear una página ligera independiente `web/repartidor.html` con módulo dedicado `web/js/repartidor.js`, reutilizando los módulos puros existentes `web/js/sonido.js`, `web/js/pantalla.js` y `web/js/cuenta.js` (más `web/estilos.css`). La ruta del enlace será `/repartidor.html?t=<token>`. En la web del negocio (`web/index.html`), agregar un módulo dedicado `web/js/entregas.js` para crear y listar pedidos.
- **Por qué:** El repartidor no carga el flujo de login, ni el teclado de cobro, ni el panel lateral del negocio (`RF-010`, `RF-015`). Funciona de inmediato con `StaticFiles` y CSP estricta (`default-src 'self'`), sin frameworks nuevos (Principio IX) y sin engrosar `web/js/app.js` ni `web/js/vistas.js` (`ARQ-09`).
- **Alternativas descartadas:**
  - *Incrustar la vista del repartidor dentro de `web/index.html` y `web/js/app.js`:* obligaría a esquivar el arranque de sesión (`autenticacion.js`) y aumentaría el riesgo de regresiones en el cobro en mostrador.

---

## R-5 · Desbloqueo de sonido móvil y protección anti-abuso en enlace público

- **Decisión:**
  1. **Audio móvil (`QA-1` / `RF-018`):** Al abrir `web/repartidor.html` en estado *pendiente de pago*, mostrar un botón destacado «Activar aviso sonoro» (y desbloquear también con cualquier primer toque en la página) que invoca `desbloquear()` de `web/js/sonido.js` y solicita Wake Lock vía `web/js/pantalla.js`.
  2. **Protección anti-abuso (`QA-3` / `RF-028`):** Aplicar `LimitePorIp` (30 consultas/minuto y 10 acciones `POST`/minuto por IP) y `LimiteDeCanales` (3 canales SSE simultáneos por IP) sobre `/api/entregas/repartidor/*`, más `OrigenEnPosts` en `POST /api/entregas/*`.
- **Por qué:** Resuelve el bloqueo de autoplay en iOS Safari / Chrome Android sin añadir dependencias externas y protege los endpoints sin sesión frente a fuerza bruta o saturación en Tailscale Funnel.
- **Alternativas descartadas:**
  - *Intentar reproducir audio sin interacción previa:* falla silenciosamente en iOS/Android.
  - *Notificaciones Web Push para repartidores:* descartado en `QA-1` para la versión mínima (requiere instalación PWA en iOS 16.4+ y gestión de suscripciones por enlace).
