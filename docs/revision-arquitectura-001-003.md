# Revisión de Arquitectura — Specs 001 a 003 (N-03)

- **Issue:** #114 · **Épica:** #75
- **Revisor:** Leonel Mendiola (`mendiolaleonel2002-debug`)
- **Alcance:** Specs, planes, contratos y código en `main` (hasta `33b87fd`) para **001 (Backend MVP)**, **002 (Web MVP)** y **003 (Infraestructura y Demo)**, contrastados contra la [constitución](../.specify/memory/constitution.md) y [flujo-de-construccion.md](flujo-de-construccion.md) (§2.4).
- **Regla de trabajo (§2.4):** Estas observaciones se hacen sobre lo implementado; cada dueño decide si las atiende (como cambio o issue `tipo: bug`) o las descarta con motivo.

---

## 1. Puntos fuertes del núcleo actual

- **Principios I, II, III y X sólidos en el flujo de cobros:** ningún cliente puede marcar un cobro como pagado; los webhooks validan firma `standardwebhooks` sobre el cuerpo crudo ([main.py](../backend/app/main.py#L721-L739)); `registrar_pago` es idempotente por `transaccion_id` y `webhook_id` en la misma transacción ([almacen_postgres.py](../backend/app/almacen_postgres.py#L351-L369)); los secretos usan `SecretStr` y `ErrorDeAlmacen` sanitiza errores de `psycopg`.
- **Aislamiento multi-cuenta y seguridad base:** validación anti-IDOR (`cobro.negocio_id == cuenta.id` → `404`), `scrypt` en `asyncio.to_thread` con mitigación de timing attacks ([autenticacion.py](../backend/app/autenticacion.py#L41-L54)), sesión por cookies (`credentials: "include"`) en lugar de tokens en `localStorage`, y RLS + `REVOKE ALL` por defecto en todas las tablas de Supabase (`0001`–`0008`).
- **Dominio web limpio y tiempo real resiliente:** montos en centavos con `BigInt` ([teclado.js](../web/js/teclado.js#L173-L259)), límite de 3 canales SSE simultáneos con degradación a polling ([escucha.js](../web/js/escucha.js#L600-L619)), CSP estricta en [index.html](../web/index.html#L6-L9) y `localStorage` validado contra prototype pollution ([memoria.js](../web/js/memoria.js#L78-L166)).
- **Testabilidad y CI real:** `Reloj` inyectable en todo el backend, migrador transaccional con guarda `local`/`demo`, y CI con PostgreSQL 17 real validando idempotencia de migraciones ([ci.yml](../.github/workflows/ci.yml#L19-L95)).

---

## 2. Tabla de seguimiento de observaciones

| ID | Severidad | Spec | Hallazgo | Dueño sugerido | Acción sugerida | Estado |
|---|---|---|---|---|---|---|
| **ARQ-01** | Alta | 003 | `CARPETA_WEB=../web` expone `web/tests/*`, `pytest.ini` y docs en la URL pública | Hugo | `tipo: bug` | Pendiente |
| **ARQ-02** | Alta | 001 / 003 | `POST /api/auth/*` fuera de `OrigenEnPosts` (Logout CSRF) + sin límite de tamaño de cuerpo en `/api/*` y `/webhooks/pey` | Hugo | `tipo: bug` | Pendiente |
| **ARQ-03** | Alta | 001 / 003 | Condición de carrera en `RepositorioCobros.cancelar` (sin candado ni guarda SQL contra pagos) | Hugo | `tipo: bug` | Pendiente |
| **ARQ-04** | Alta | 001 | `_pago_de` en `pey.py` no captura errores de parseo (provoca 500 y rompe SSE) y acepta monto `0` | Hugo | `tipo: bug` | Pendiente |
| **ARQ-05** | Alta | 001 | `hash_token` usa `.encode("ascii")` → `UnicodeEncodeError` (HTTP 500) con cookies no-ASCII | Hugo | `tipo: bug` | Pendiente |
| **ARQ-06** | Alta | 001 / 003 | Crecimiento no acotado en RAM (`RepositorioCobros`, `eventos.py`, `ReintentosDeAvisos`) | Hugo | `tipo: bug` | Pendiente |
| **ARQ-07** | Alta | 002 | Al cerrar sesión no se limpia `localStorage` ni se detienen escuchas ante `401` | Leonel | `tipo: bug` | Pendiente |
| **ARQ-08** | Alta | 002 | `estado.vista` no se actualiza al abrir vistas demo (teclado físico y timer de 250 ms rompen la navegación) | Leonel / Miguel | `tipo: bug` | Pendiente |
| **ARQ-09** | Alta | 002 | `app.js` (1,281 líneas) y `vistas.js` (1,180 líneas) monolíticos con estado global fragmentado | Leonel / Miguel | Observación | Pendiente |
| **ARQ-10** | Alta | 003 | Pérdida de paridad `AlmacenEnMemoria` vs `AlmacenPostgres` en `crear_cuenta` (`plan`, `creado_en`) | Hugo / Juan | `tipo: bug` | Pendiente |
| **ARQ-11** | Alta | 003 | Vistas encadenadas con `SELECT c.*` (`cobros_con_estado` → `historial_transacciones`) y deriva de FK `negocio_id` | Juan | `tipo: bug` | Pendiente |
| **ARQ-12** | Media | 001 / 003 | `main.py` monolítico (535 líneas en `crear_app`) y `Almacen` como *God-Interface* (34 métodos) | Hugo | Observación | Pendiente |
| **ARQ-13** | Media | 001 | Contratos de Spec 001 desalineados del código real (auth, `401`, `503`, `cobro.publico()` asimétrico) | Hugo | Observación | Pendiente |
| **ARQ-14** | Media | 001 | Reordenamiento FIFO en `canal.py` (`_esperar_o_evento`) y evento `vencido` duplicado | Hugo | `tipo: bug` | Pendiente |
| **ARQ-15** | Media | 002 | Polling de respaldo no arranca si `EventSource` se queda colgado en `CONNECTING` | Leonel | `tipo: bug` | Pendiente |
| **ARQ-16** | Media | 002 | `mostrar_acceso` destruye `#vistas` con `innerHTML` y rompe el ciclo de vida de `vistas.js` | Leonel / Miguel | Observación | Pendiente |
| **ARQ-17** | Media | 002 | `servidor.js` muestra `[object Object]` en `422` y faltan `encodeURIComponent(id)`; `sw.js` sin `try/catch` en `push` | Leonel | `tipo: bug` | Pendiente |
| **ARQ-18** | Media | 002 | Re-renderizado completo del QR cada 250 ms (`role="alert"`) y acumulación de nodos DOM de avisos | Leonel / Miguel | Observación | Pendiente |
| **ARQ-19** | Media | 003 | Pool PostgreSQL `max_size=3` ajustado ante auth por petición + sesiones expiradas nunca purgadas | Hugo / Juan | Observación | Pendiente |
| **ARQ-20** | Media | 003 | `.env.demo.example` omite variables de `Configuracion` (riesgo sobre DP-44) | Hugo | Observación | Pendiente |
| **ARQ-21** | Baja | 001 / 002 / 003 | Mejoras menores de higiene y operación (detalle en §5) | Varios | Opcional | Pendiente |

---

## 3. Detalle — Severidad Alta

### ARQ-01 · Exposición pública de pruebas y docs al montar `CARPETA_WEB=../web` *(Spec 003)*
- **Ubicación:** [main.py](../backend/app/main.py#L761-L766), [.env.demo.example](../backend/.env.demo.example#L20)
- **Evidencia:** `StaticFiles(directory=ruta_web, html=True)` sirve todo el árbol `web/` en `/` de la URL pública de Tailscale Funnel, exponiendo `web/tests/` (23 archivos Python, incluido `test_seguridad.py`), `pytest.ini` y documentos `.md`.
- **Impacto:** Exposición innecesaria de pruebas y supuestos de seguridad a escáneres automáticos en internet público.
- **Recomendación:** Mover los estáticos de la PWA a `web/public/` (o sacar `web/tests/` y `pytest.ini` de la carpeta servida) y apuntar `CARPETA_WEB` solo a los archivos públicos.

### ARQ-02 · Logout CSRF en `/api/auth/*` y falta de límite de cuerpo en rutas públicas *(Specs 001 y 003)*
- **Ubicación:** [origen.py](../backend/app/origen.py#L31-L48), [avisos.py](../backend/app/avisos.py#L121-L134), [main.py](../backend/app/main.py#L536-L554)
- **Evidencia:**
  1. `OrigenEnPosts` valida `Origin` solo sobre una lista manual de 6 rutas de cobros/avisos, dejando fuera `/api/auth/cerrar-sesion`, `/api/auth/iniciar-sesion` y `/api/auth/registro`. Como `POST /api/auth/cerrar-sesion` no exige cuerpo ni `Content-Type: application/json`, un `<form method="POST">` externo puede cerrar la sesión del negocio.
  2. `TopeDeCuerpo` solo limita `/api/avisos/*` a 4 KB; `/api/cobros`, `/api/auth/*` y `/webhooks/pey` leen el cuerpo completo en RAM sin límite de bytes.
- **Impacto:** Logout CSRF, riesgo de que futuras rutas mutadoras (cupones, entregas) queden sin validación de `Origin`, y riesgo de DoS por memoria en la demo pública.
- **Recomendación:** Validar `Origin` por defecto en todo método mutador bajo `/api/` (excluyendo `/webhooks/*`) y extender `TopeDeCuerpo` a todas las rutas `POST/PUT/PATCH` (ej. 16 KB en `/api/*`, 64 KB en `/webhooks/pey`).

### ARQ-03 · Condición de carrera en `RepositorioCobros.cancelar` *(Specs 001 y 003)*
- **Ubicación:** [cobros.py](../backend/app/cobros.py#L467-L473), [almacen_postgres.py](../backend/app/almacen_postgres.py#L75-L79), [main.py](../backend/app/main.py#L669-L685)
- **Evidencia:** `cancelar()` no adquiere `self._candado_de(cobro.id)` (a diferencia de `registrar_pago`, `vincular_push`, `vincular_enlace` y `cancelar_dudoso`), y `_SQL_CANCELAR` solo comprueba `cancelado_en is null`. Si un pago y una cancelación concurren, ambos pueden completarse, emitiendo un evento SSE `cancelado` sobre un cobro pagado y dejando `cancelado_en` poblado en BD junto con pagos.
- **Impacto:** Inconsistencia en auditoría, historial y futuras acciones atadas a cancelación/pago.
- **Recomendación:** Proteger `cancelar()` con `async with self._candado_de(cobro.id):`, revalidar `cobro.estado(ahora) != PENDIENTE` dentro del candado y añadir `AND NOT EXISTS (SELECT 1 FROM pagos WHERE cobro_id = cobros.id)` a `_SQL_CANCELAR`.

### ARQ-04 · Excepciones no controladas en `pey.py` (`_pago_de`) rompen resiliencia *(Spec 001)*
- **Ubicación:** [pey.py](../backend/app/pey.py#L305-L317), [respaldo.py](../backend/app/respaldo.py#L86-L93)
- **Evidencia:** `_pago_de()` convierte `amount`, `base` y `datePaid` sin capturar `(InvalidOperation, ValueError, TypeError)`, mientras `ConsultaDeRespaldo` solo captura `ErrorPey`. Además, si `amount` falta o es `"0"`, construye un `PagoPey` de `$0`.
- **Impacto:** Una respuesta malformada de pey dispara `500` en `GET /api/cobros/{id}` (violando `contracts/ver-cobro.md:28`) y tumba el generador SSE sin evento `fin`.
- **Recomendación:** Validar `amount > 0` y los tipos dentro de `_pago_de`, convirtiendo errores de parseo en `ErrorPey(502, ...)`.

### ARQ-05 · `hash_token` lanza `UnicodeEncodeError` (500) con cookies no-ASCII *(Spec 001)*
- **Ubicación:** [autenticacion.py](../backend/app/autenticacion.py#L62-L64)
- **Evidencia:** `token.encode("ascii")` recibe el valor crudo de la cookie de sesión sin validación previa.
- **Impacto:** Cualquier petición con una cookie manipulada no-ASCII dispara `500` en todas las rutas autenticadas y en `/api/auth/cerrar-sesion`.
- **Recomendación:** Usar `.encode("utf-8")` o rechazar tokens no-ASCII devolviendo `401`.

### ARQ-06 · Crecimiento no acotado en RAM en proceso único *(Specs 001 y 003)*
- **Ubicación:** [cobros.py](../backend/app/cobros.py#L208-L213), [eventos.py](../backend/app/eventos.py#L40-L71), [tareas.py](../backend/app/tareas.py#L66)
- **Evidencia:**
  - `RepositorioCobros` retiene indefinidamente `_por_id` (incluyendo PNG base64 de `qr_imagen`), índices secundarios, `_avisos` y `_candados` (`olvidar()` no borra `_candados`).
  - `LimitePorIp._usos` y `LimiteDeCanales._abiertos` nunca eliminan claves IP al vaciarse.
  - `ReintentosDeAvisos` reintenta sin tope ni TTL.
- **Impacto:** Fuga progresiva de memoria durante la operación continua (12–14 dic) o bajo escaneos desde múltiples IPs.
- **Recomendación:** Usar `WeakValueDictionary` en `_candados` (como ya hace [topes.py](../backend/app/topes.py#L33-L34)), eliminar claves vacías en `eventos.py`, acotar `_por_id`/`_avisos` con LRU/TTL y poner tope/TTL a `ReintentosDeAvisos`.

### ARQ-07 · Al cerrar sesión o recibir `401` no se limpia `localStorage` ni se detienen escuchas *(Spec 002)*
- **Ubicación:** [autenticacion.js](../web/js/autenticacion.js#L103-L121), [servidor.js](../web/js/servidor.js#L164-L167), [escucha.js](../web/js/escucha.js#L354-L356)
- **Evidencia:** `cerrar-sesion` recarga la página sin limpiar `pago_facil_escucha` ni `pago_facil_avisados`. Si entra otra cuenta en el mismo navegador, intenta recuperar cobros de la cuenta anterior. Además, ante `401`, `consultar_cobro` devuelve `{ sin_conexion: true }` y `Escucha` sigue reprogramando polling.
- **Impacto:** Fuga de IDs entre cuentas en dispositivos compartidos y errores `404` inesperados al cambiar de cuenta.
- **Recomendación:** Agregar `limpiar()` en `memoria.js` al cerrar sesión (o aislar claves por `cuenta_id`), y retornar `{ sesion_vencida: true }` para cerrar todas las escuchas de inmediato.

### ARQ-08 · `estado.vista` desincronizado en vistas demo rompe navegación y teclado físico *(Spec 002)*
- **Ubicación:** [app.js](../web/js/app.js#L561-L601), [app.js](../web/js/app.js#L917-L928), [app.js](../web/js/app.js#L1074-L1093)
- **Evidencia:** `al_click_demo` muestra la vista demo pero no cambia `estado.vista`. Si era `"qr"`, el `setInterval` de 250 ms vuelve a ejecutar `mostrar_qr()` y expulsa al usuario de la vista demo a los 250 ms; si era `"teclado"`, las teclas físicas siguen disparando el teclado de cobro.
- **Impacto:** Navegación rota con QR activo o teclado físico; bloquea la transición a vistas reales en el menú lateral.
- **Recomendación:** Actualizar `estado.vista` (o separar `estado.seccion` del subestado de cobro) al cambiar de sección.

### ARQ-09 · `app.js` y `vistas.js` monolíticos con estado fragmentado *(Spec 002)*
- **Ubicación:** [app.js](../web/js/app.js#L45-L92) (1,281 líneas), [vistas.js](../web/js/vistas.js#L885-L1180) (1,180 líneas)
- **Evidencia:** `app.js` mezcla 7 responsabilidades y mantiene >12 variables de estado sueltas fuera de `estado` (con `estado.monto` y `estado.expresion` duplicados). `vistas.js` mezcla ~295 líneas de pantallas demo con el núcleo de cobro.
- **Impacto:** Alto costo de mantenimiento y alto riesgo de regresiones al construir historial, cuentas, cupones, entregas y chatbot.
- **Recomendación:** Extraer el código demo a `web/js/demo.js` y dividir `app.js` en `enrutador.js`, `controlador_cobro.js`, `controlador_notificaciones.js` y un store único `estado_cobro.js`.

### ARQ-10 · Pérdida de paridad en `AlmacenPostgres.crear_cuenta` y etiqueta en `aviso_visto` *(Spec 003)*
- **Ubicación:** [almacen_postgres.py](../backend/app/almacen_postgres.py#L201-L204), [almacen_postgres.py](../backend/app/almacen_postgres.py#L385-L393), [almacen.py](../backend/app/almacen.py#L764-L770)
- **Evidencia:** `_SQL_CREAR_CUENTA` ignora `cuenta.plan` (PostgreSQL fuerza `'gratis'`) y usa `default now()` en vez de `self._reloj.ahora()` (incumpliendo DP-10). Además, `aviso_visto` reporta `"cargar cobro"` en caso de error.
- **Impacto:** Divergencia silenciosa entre memoria y PostgreSQL al probar planes o fechas controladas, y logs confusos en fallos de webhooks.
- **Recomendación:** Insertar `plan` y `creado_en` desde `self._reloj.ahora()` en `_SQL_CREAR_CUENTA`, y corregir la etiqueta de `aviso_visto`.

### ARQ-11 · Vistas SQL encadenadas con `SELECT c.*` y deriva de FK `cobros.negocio_id` *(Spec 003)*
- **Ubicación:** [0001_esquema_inicial.sql](../supabase/migraciones/0001_esquema_inicial.sql#L57), [0006_cuentas_y_sesiones.sql](../supabase/migraciones/0006_cuentas_y_sesiones.sql#L20-L31), [0008_asistente_e_historial.sql](../supabase/migraciones/0008_asistente_e_historial.sql#L64-L84)
- **Evidencia:** `0008` crea `historial_transacciones` dependiendo de `cobros_con_estado`. Como `cobros_con_estado` usa `SELECT c.*`, cada migración previa (`0004`, `0005`, `0007`) la destruía con `DROP VIEW`, lo cual ahora fallará por la dependencia de `historial_transacciones`. Además, `0001` y `0006` divergen en `ON DELETE CASCADE` para `cobros_negocio_id_fkey`.
- **Impacto:** Riesgo alto de romper migraciones futuras al agregar columnas a `cobros` (cupones, entregas, etc.).
- **Recomendación:** Listar columnas explícitas en `cobros_con_estado` para permitir `CREATE OR REPLACE VIEW` sin `DROP VIEW` y unificar la política `ON DELETE` en `negocios → cobros → pagos`.

---

## 4. Detalle — Severidad Media

- **ARQ-12 · Modularización del backend (`main.py` y `Almacen`):** [main.py](../backend/app/main.py#L233-L768) concentra 535 líneas en `crear_app()`, mezcla acceso por `app.state` y *closures*, y usa 3 estilos de validación. [almacen.py](../backend/app/almacen.py#L189-L395) tiene 34 métodos abstractos en una sola interfaz. **Recomendación:** separar `APIRouter` por dominio (`rutas_auth`, `rutas_cobros`, `rutas_webhooks`), usar `AsyncExitStack` en `lifespan` y segmentar `Almacen` por dominio compartiendo el mismo pool.
- **ARQ-13 · Contratos de Spec 001 desalineados:** `specs/001-backend-mvp/contracts/*.md` dicen *"No requiere autenticación"* (sin `401` ni `503`), y `POST /api/cobros` devuelve `cobro.publico(incluir_datos_a_distancia=False)` distinto al de `GET`/SSE. **Recomendación:** actualizar los contratos antes de que las apps Android/iOS se construyan contra ellos y unificar el esquema de `cobro.publico()`.
- **ARQ-14 · Orden FIFO y evento `vencido` duplicado en `canal.py`:** en [canal.py](../backend/app/canal.py#L27-L38), `_esperar_o_evento` reencola `lector.result()` al final de la cola FIFO (invirtiendo pagos simultáneos), y `ya_vencido` inicia en `False` aunque el cobro ya esté vencido en ventana de gracia ([canal.py](../backend/app/canal.py#L73-L90)). **Recomendación:** devolver directamente `lector.result()` e inicializar `ya_vencido = cobro.estado(reloj.ahora()) == VENCIDO`.
- **ARQ-15 · Polling de respaldo inactivo si SSE queda en `CONNECTING`:** en [escucha.js](../web/js/escucha.js#L178-L238), `_abrir_canal()` no agenda `_consultar_luego()` hasta recibir `open` o `error`. **Recomendación:** invocar `this._consultar_luego()` al iniciar `_abrir_canal()`.
- **ARQ-16 · `mostrar_acceso` destruye `#vistas` con `innerHTML`:** [autenticacion.js](../web/js/autenticacion.js#L4-L32) borra `#vistas` (incluido `estado-conexion`) y rompe el supuesto `listas = false` de `vistas.js` (y la regla `DP-13` sin `innerHTML`, también usada en `a_distancia.js:24,100`). **Recomendación:** montar `vista-acceso` como `<section>` hermana sin `innerHTML`.
- **ARQ-17 · Validación defensiva en red y Service Worker:** [servidor.js](../web/js/servidor.js#L71-L72) no verifica `typeof cuerpo?.detail === "string"` en `crear_cobro`/`cancelar_cobro` (renderiza `[object Object]` ante `422`) y omite `encodeURIComponent(id)` en varias rutas; [sw.js](../web/sw.js#L45-L47) llama `entrada.json()` sin `try/catch`. **Recomendación:** normalizar el manejo de `detail`, usar `encodeURIComponent(id)` y proteger `entrada?.json()` con `try/catch`.
- **ARQ-18 · Re-renderizado cada 250 ms y acumulación de DOM en web:** [app.js](../web/js/app.js#L877-L928) y [vistas.js](../web/js/vistas.js#L568-L618) ejecutan ~40 consultas DOM/s y reescriben `role="alert"` en cada tick; además `pagos_notificados` y nodos ocultos de avisos anteriores crecen sin límite ([vistas.js](../web/js/vistas.js#L793-L814)). **Recomendación:** actualizar solo el texto de la cuenta regresiva (helper `fijar_texto`) y aplicar límite LRU + borrado del DOM en avisos antiguos.
- **ARQ-19 · Contención del pool (`max_size=3`) y purga de sesiones:** [almacen_postgres.py](../backend/app/almacen_postgres.py#L259-L266) atiende validación de sesión por petición + cobros + tareas con solo 3 conexiones, y `sesiones_autenticacion` vencidas nunca se purgan. **Recomendación:** subir `max_size` (ej. a `8`) y purgar sesiones expiradas periódicamente desde `LatidoDeConciliacion`.
- **ARQ-20 · `.env.demo.example` incompleto frente a DP-44:** [.env.demo.example](../backend/.env.demo.example#L1-L31) omite `MONTO_MAXIMO`, `EXPIRACION_SEGUNDOS`, `PROXIES_CONFIABLES`, `GRACIA_SEGUNDOS` y `PEY_API_BASE_URL`, permitiendo heredar valores de desarrollo desde `backend/.env`. **Recomendación:** declarar explícitamente todas las variables de `Configuracion`.

---

## 5. Detalle — Severidad Baja (ARQ-21)

- **Backend (001):**
  - `app = crear_app()` al importar [main.py](../backend/app/main.py#L771) crea un `httpx.AsyncClient` en cada import; conviene usar `uvicorn app.main:crear_app --factory`.
  - `RepositorioCobros.registrar_pago` ([cobros.py](../backend/app/cobros.py#L427-L451)) no actualiza la caché `_avisos` en memoria al procesar un pago QR.
  - [topes.py](../backend/app/topes.py#L50-L63) acopla lógica de dominio a `HTTPException` y hardcodea topes `3` y `5`.
  - [pey.py](../backend/app/pey.py#L257) y `:274` no aplican `quote(codi_qr_id, safe="")`.
- **Web (002):**
  - Sin botón de escape (`Nuevo cobro`) en pantalla de recuperación cuando la red sigue caída ([app.js](../web/js/app.js#L1022-L1034)).
  - Desfase de reloj duplicado entre `app.js` (`diferencia_cuenta`) y `Escucha` (`this.desfase`).
  - `URL.createObjectURL` en [sonido.js](../web/js/sonido.js#L126) sin `revokeObjectURL`, export `servidor` sin usar en `app.js`, y parpadeo inicial en `panel-inicio` ([index.html](../web/index.html#L45)).
- **Infraestructura (003):**
  - `migraciones.py` sin `statement_timeout`; `generar_llaves_vapid.py` sin `chmod 0600`; `docs/operacion-demo.md` sugiere `caffeinate -w` separado en vez de `caffeinate -is -- uv run ...`; CI no valida `datos_de_prueba.sql`.
