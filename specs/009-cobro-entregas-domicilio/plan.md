# Plan: Cobro en entregas a domicilio (Spec 009)

- **Rama**: `feature/137-spec-009-cobro-entregas-domicilio`
- **Fecha**: 2026-12-09
- **Spec**: [spec.md](spec.md), estado: Aprobada el 2026-12-09 (con `E-1`–`E-3` y `QA-1`–`QA-5` aplicados)
- **Estado del plan**: `Borrador`
- **Entrada**: la spec de `specs/009-cobro-entregas-domicilio/spec.md`

> **Notas para los comandos de spec-kit.**
> - `[NECESITA ACLARACIÓN: …]` equivale a *NEEDS CLARIFICATION*.
> - Los títulos marcados entre paréntesis (*Technical Context*, *Constitution Check*, *Project Structure*, *Complexity Tracking*) son las secciones que espera `/speckit-plan`.
> - El plan se escribe en español.
> - El plan dice **CÓMO**. Cada pieza cita los RF de la spec que cumple.

---

## 0. Resumen

Se construye la funcionalidad **F-10 (Cobro en entregas a domicilio)** sobre el núcleo existente de cobros CoDi (specs 001–005 y 007) en **dos cortes**: el **Corte 1 (MVP)** agrega la tabla `pedidos_entrega` (migración `0009`), un router aislado `backend/app/entregas.py` con su almacén dedicado `AlmacenEntregas` (memoria + PostgreSQL), la gestión de pedidos en la web del negocio (`web/js/entregas.js`) y una vista ligera sin sesión para el repartidor (`web/repartidor.html` + `web/js/repartidor.js`) que recibe el aviso en tiempo real «Pagado: entrega el pedido», desbloquea sonido con un toque inicial, habilita «Entregado» solo tras pago confirmado y oculta los datos personales del cliente al cerrar. El **Corte 2 (opcional)** añade modalidad a distancia, renovación de QR vencido y vinculación con `solicitudes` de WhatsApp.

### 0.1 Hechos del código y de las fuentes

| # | Hecho | Evidencia |
|---|---|---|
| H-1 | Los cobros QR y su canal de avisos SSE/respaldo ya existen y validan firmas Standard Webhooks + deduplicación por `transactionId`/`webhook-id`. | `backend/app/cobros.py`, `backend/app/canal.py`, `backend/app/respaldo.py`, `backend/app/main.py:721-739` |
| H-2 | Las cuentas de negocio y sesiones por cookie (`cuenta_autenticada`) están activas en `main` (migración `0006`). | `backend/app/main.py:336-355`, `supabase/migraciones/0006_cuentas_y_sesiones.sql` |
| H-3 | `supabase/migraciones/0008_asistente_e_historial.sql` ya fija longitudes de cliente (`cliente_nombre` 1–80, `direccion_entrega` 1–300, `cliente_telefono` 10 dígitos) y define `historial_transacciones` sobre `cobros_con_estado`. | `supabase/migraciones/0008_asistente_e_historial.sql:40-44, 67-84` |
| H-4 | La web ya cuenta con módulos reutilizables sin framework para sonido WAV en memoria, Wake Lock y cuenta regresiva. | `web/js/sonido.js`, `web/js/pantalla.js`, `web/js/cuenta.js` |
| H-5 | Los cobros a distancia (`canal = "celular"`) no generan `qr_imagen`. | `backend/app/cobros.py:100, 158-159` |
| H-6 | En la demo pública (`CARPETA_WEB=../web`), los archivos HTML en `web/` se sirven directamente en el mismo origen por FastAPI. | `backend/app/main.py:761-766`, `web/README.md:55-63` |

---

## 1. Contexto técnico (Technical Context)

- **Lenguaje y versión**: Python 3.11+ (backend), HTML5 / CSS3 / JavaScript ES Modules sin framework (web).
- **Dependencias principales**: FastAPI, `httpx`, `pydantic`, `psycopg` / `psycopg_pool`, `standardwebhooks` (cero librerías nuevas; Principio IX).
- **Almacenamiento**: `AlmacenEntregasEnMemoria` (pruebas/dev) y `AlmacenEntregasPostgres` sobre Supabase PostgreSQL (`0009_entregas_a_domicilio.sql`, compartiendo el pool existente).
- **Pruebas**: `pytest` con pey simulado y `RelojFalso` (backend) + `pytest` con Playwright y servidor simulado (web).
- **Plataforma de destino**: Backend FastAPI en proceso único tras Tailscale Funnel (HTTPS) + PWA en celular del dueño y navegador móvil (320 px+) del repartidor.
- **Tipo de proyecto**: Servicio web REST + SSE y aplicación web móvil (PWA + página pública ligera del repartidor).
- **Metas de rendimiento**: Aviso «Pagado: entrega el pedido» en `< 3 s` tras confirmación del servidor (`CE-002`); reflejo de «Entregado» en `< 3 s` (`CE-003`); creación de pedido en `< 30 s` (`CE-004`).
- **Restricciones**: Un solo proceso (`uvicorn` sin `--workers`), secretos solo en `backend/.env` / hosting, sin frameworks de frontend, sin llamadas directas a pey desde la web, cierre de desarrollo 10 dic 2026.
- **Escala**: Negocios pequeños en demo pública, decenas de pedidos al día por negocio, hasta 3 canales SSE simultáneos por IP de repartidor.

---

## 2. Verificación de la constitución (Constitution Check)

*Puerta de paso: evaluada antes de Fase 0 y reconfirmada tras Fase 1 (sin violaciones ni excepciones).*

| Principio de la constitución | Cómo lo cumple este plan | Estado |
|---|---|---|
| I. El pago se confirma en el servidor | `estado_pago` proviene únicamente del `Cobro` en `RepositorioCobros` (webhook firmado o consulta de respaldo); el repartidor no tiene ningún endpoint para alterar el pago. | Cumple |
| II. Una orden nunca se ejecuta dos veces | El aviso «Pagado: entrega el pedido» cuelga de la única transición *pendiente* → *pagado* del cobro; `POST /entregar` es idempotente y usa candado por pedido. | Cumple |
| III. Los secretos nunca salen del backend | `web/repartidor.html` y `web/js/entregas.js` solo llaman a `/api/entregas/*`; ninguna llave de pey sale del backend. | Cumple |
| IV. Alcance anclado y trabajo documentado | Plan derivado de `spec.md` aprobada, dividido en Corte 1 (MVP) y Corte 2 (opcional), con contratos y trazabilidad de cada RF. | Cumple |
| V. Pruebas primero, en todo | Cada fase escribe pruebas en español con `RelojFalso` y pey simulado antes de implementar; demostración final con $0.01 real autorizada por Hugo. | Cumple |
| VI. CoDi real, reacción real | `quickstart.md` incluye validación de punta a punta con $0.01 real y reacción sonora/visual en segundo celular (`CE-001`). | Cumple |
| VII. Pensado para el mostrador | Vista del repartidor operable desde 320 px, monto y QR grandes, aviso de pagar con app del banco (CoDi), toque claro para audio y estados de carga/error/reconexión. | Cumple |
| VIII. Un pago no prueba identidad ni entrega | `estado_entrega` vive separado de `estado_pago`; «Entregado» solo se habilita tras pago confirmado (`RF-021`, `RF-022`); pagos tardíos, montos distintos y devoluciones cubiertos. | Cumple |
| IX. Lo más simple que gane la demo | Cero librerías nuevas, sin cuentas de repartidor ni GPS, Corte 1 demostrable por sí solo sin depender de Corte 2. | Cumple |
| X. Si no se ve, no existe | Logs estructurados con `pedido_id`, `cobro_id` y transición de entrega, sin registrar nombre, dirección ni teléfono del cliente. | Cumple |

---

## 3. Estructura del proyecto (Project Structure)

### 3.1 Documentación de esta funcionalidad

```text
specs/009-cobro-entregas-domicilio/
├── spec.md                     # Qué y por qué (aprobada con E-1–E-3 y QA-1–QA-5)
├── plan.md                     # Este archivo (/speckit-plan)
├── research.md                 # Fase 0: decisiones investigadas
├── data-model.md               # Fase 1: entidad pedidos_entrega, estados y privacidad
├── contracts/
│   ├── pedidos-negocio.md      # Endpoints autenticados del dueño
│   ├── vista-repartidor.md     # Endpoints públicos por token del repartidor
│   └── canal-repartidor.md     # Canal SSE del repartidor
├── quickstart.md               # Fase 1: guía de validación de punta a punta
├── checklists/
│   └── requirements.md         # Checklist de calidad de spec (16/16)
├── tasks.md                    # Lista de tareas por fase (/speckit-tasks)
└── verification-guide.md       # Verificación manual al cerrar cada fase
```

### 3.2 Código fuente (raíz del repositorio)

```text
supabase/
└── migraciones/
    └── 0009_entregas_a_domicilio.sql   # Nueva tabla pedidos_entrega + RLS + índices
backend/
├── app/
│   ├── entregas.py                     # Nuevo: modelos, servicio, AlmacenEntregas y APIRouter
│   ├── main.py                         # Cambio mínimo: registrar router incluir_entregas()
│   └── origen.py                       # Cambio mínimo: cubrir POST /api/entregas/* en OrigenEnPosts
└── tests/
    └── test_entregas.py                # Nuevo: pruebas unitarias e integración (memoria y Postgres)
web/
├── repartidor.html                     # Nuevo: página ligera del repartidor (sin login)
├── js/
│   ├── repartidor.js                   # Nuevo: lógica SSE/polling, audio, Wake Lock y «Entregado»
│   ├── entregas.js                     # Nuevo: vista y formulario de pedidos en la web del dueño
│   └── app.js                          # Cambio mínimo: conectar sección «Entregas» en el panel
└── tests/
    └── test_repartidor.py              # Nuevo: pruebas Playwright en 320 px con servidor simulado
```

**Decisión de estructura**: Se aísla el dominio de entregas en `backend/app/entregas.py`, `web/repartidor.html`, `web/js/repartidor.js` y `web/js/entregas.js` para tocar lo mínimo posible de `main.py` y `app.js` (evitando regresiones en el flujo crítico de cobro en mostrador y siguiendo las observaciones de arquitectura `#114`). No se modifica `cobros` ni `cobros_con_estado`.

---

## 4. Módulos y piezas con comportamiento

| Pieza | Responsabilidad | Requisitos |
|---|---|---|
| `supabase/migraciones/0009_entregas_a_domicilio.sql` | Define tabla `pedidos_entrega`, constraints de longitud/estado, RLS sin acceso público e índices | RF-001, RF-002, RF-005, RF-008, RF-009 |
| `backend/app/entregas.py` (`AlmacenEntregas`) | Persistencia en memoria y PostgreSQL (`AsyncConnectionPool` compartido) con `Reloj` inyectable y candado por pedido | RF-001–RF-003, RF-007, RF-021, RF-023, RF-024 |
| `backend/app/entregas.py` (rutas negocio) | `POST /api/entregas`, `GET /api/entregas`, `POST .../cancelar`, `POST .../renovar-cobro` (C2) con `cuenta_autenticada` y anti-IDOR | RF-001–RF-008, RF-024, RF-026 |
| `backend/app/entregas.py` (rutas repartidor + SSE) | `GET /api/entregas/repartidor/{token}`, `POST .../entregar` y `GET .../avisos` con proyección de privacidad (`RF-027`) y límites por IP | RF-009–RF-023, RF-025, RF-027, RF-028 |
| `web/js/entregas.js` | Pantalla en la web del negocio para crear pedidos, copiar enlace del repartidor, listar estados separados y cancelar | RF-001–RF-007, RF-024, RF-028 |
| `web/repartidor.html` + `web/js/repartidor.js` | Vista pública móvil (320 px+) sin login: datos de entrega, QR grande, toque de audio + Wake Lock, SSE + polling respaldo, «Pagado: entrega el pedido», «Entregado» y ocultamiento de PII | RF-010–RF-023, RF-025, RF-027, RF-028 |

---

## 5. Contratos

| Contrato | Archivo | Requisitos |
|---|---|---|
| `POST /api/entregas`, `GET /api/entregas`, `POST .../cancelar`, `POST .../renovar-cobro` | [contracts/pedidos-negocio.md](contracts/pedidos-negocio.md) | RF-001–RF-009, RF-024, RF-026 |
| `GET /api/entregas/repartidor/{token}`, `POST .../entregar` | [contracts/vista-repartidor.md](contracts/vista-repartidor.md) | RF-009–RF-023, RF-025, RF-027, RF-028 |
| `GET /api/entregas/repartidor/{token}/avisos` (SSE) | [contracts/canal-repartidor.md](contracts/canal-repartidor.md) | RF-016–RF-020, RF-024–RF-028 |

---

## 6. Modelo de datos

El detalle completo está en [data-model.md](data-model.md). En resumen: una tabla nueva `pedidos_entrega` enlazada por llave foránea a `negocios(id)` y `cobros(id)` (y opcionalmente `solicitudes(id)` en Corte 2), con `token_repartidor` único de 192 bits, `estado_entrega` (`pendiente_entrega` → `entregado` | `cancelado`) independiente de `estado_pago`, y proyección estricta que omite `cliente_nombre`, `direccion_entrega`, `referencia`, `cliente_telefono` y `qr_imagen` en cuanto el pedido cierra (`RF-027`).

---

## 7. Estrategia de pruebas

- **Pruebas primero**: cada fase escribe sus pruebas en español antes del código y las ve fallar.
- **Pruebas automáticas**: `RelojFalso` y pey simulado; nunca llaman al API real de pey.
- **Pruebas reales**: cobro de $0.01 en la demo pública con autorización de Hugo (`CE-001`).

| Requisito | Prueba | Tipo |
|---|---|---|
| RF-001, RF-002, RF-009 | `test_crear_pedido_genera_cobro_y_enlace_unico_no_predecible` | Integración (backend) |
| RF-003, RF-007 | `test_un_negocio_no_ve_ni_cancela_pedidos_de_otro_negocio` | Integración (backend) |
| RF-005, RF-006 | `test_rechaza_pedido_con_campos_vacios_o_fuera_de_limite` | Unitaria (backend) |
| RF-010, RF-011, RF-014 | `test_repartidor_consulta_pedido_sin_sesion_y_token_invalido_da_404` | Integración (backend) |
| RF-012, RF-018, RF-020 | `test_repartidor_muestra_qr_pendiente_activa_sonido_y_oculta_qr_al_pagar` | Integración (web Playwright 320 px) |
| RF-016, RF-017, RF-019 | `test_webhook_pagado_emite_evento_pago_una_sola_vez_al_repartidor` | Integración (backend + SSE) |
| RF-021, RF-022, RF-023 | `test_solo_permite_entregar_si_esta_pagado_y_es_idempotente` | Integración (backend) |
| RF-024 | `test_cancelar_pedido_pendiente_cancela_cobro_y_rechaza_si_ya_esta_pagado` | Integración (backend) |
| RF-025 | `test_qr_vencido_oculta_imagen_y_avisa_en_vista_repartidor` | Integración (backend + web) |
| RF-027 | `test_al_entregar_o_cancelar_se_ocultan_datos_personales_del_cliente` | Integración (backend + web) |
| RF-028 | `test_limite_por_ip_en_enlace_repartidor_y_estados_de_error_reconexion` | Integración (backend + web) |
| RF-004, RF-008, RF-026 (C2) | `test_corte_2_distancia_renovacion_qr_y_vinculo_solicitud` | Integración (backend, Corte 2) |
| CE-001, CE-002, CE-003 | Validación manual con $0.01 real en dos celulares (`quickstart.md`) | Manual |

---

## 8. Plan de implementación

| Fase | Corte | Quién | Qué | Depende de |
|---|---|---|---|---|
| F1 | C1 (MVP) | Juan (`#130`) | Migración `0009_entregas_a_domicilio.sql` + verificación en CI PostgreSQL | Spec 009 aprobada |
| F2 | C1 (MVP) | Hugo / Leonel (`#130`) | `backend/app/entregas.py` (`AlmacenEntregas` memoria/Postgres + rutas negocio + rutas repartidor + SSE) y `test_entregas.py` | F1 |
| F3 | C1 (MVP) | Leonel (`#131`) | `web/repartidor.html`, `web/js/repartidor.js`, `web/js/entregas.js` (panel del dueño) y `test_repartidor.py` (320 px) | F2 |
| F4 | C1 (MVP) | Leonel + Hugo | Prueba real de $0.01 en la demo pública con dos celulares (`quickstart.md`) | F3 |
| F5 | C2 (Opcional) | Hugo + Leonel | Modalidad a distancia (`RF-004`, `RF-013`), renovación de QR vencido (`RF-026`) y vínculo con `solicitudes` (`RF-008`) | F4 cerrada (solo si da tiempo antes del 10 dic) |

---

## 9. Decisiones

### 9.1 Decisiones del plan

| # | Decisión | Por qué | Alternativas descartadas |
|---|---|---|---|
| DP-1 | `token_repartidor` de 192 bits con `secrets.token_urlsafe(24)` | No enumerable (`RF-009`), sin librerías nuevas y revocable en servidor (`RF-027`) | JWT sin estado (no revoca PII al instante); ID de 8 chars (poca entropía) |
| DP-2 | Página dedicada `web/repartidor.html` + `web/js/repartidor.js` | Aísla la vista sin sesión del repartidor sin tocar el arranque ni el teclado de `app.js` | Incrustar en `index.html` / `app.js` (mayor riesgo de regresión en mostrador) |
| DP-3 | `APIRouter` y `AlmacenEntregas` separados en `backend/app/entregas.py` | Evita engrosar `main.py` y `Almacen` (hallazgo `ARQ-12`), comparte `AsyncConnectionPool` | Agregar 8+ métodos a `almacen.py` / `almacen_postgres.py` |
| DP-4 | Canal SSE propio `/api/entregas/repartidor/{token}/avisos` + polling de respaldo desde apertura | Cumple `< 3 s` (`CE-002`) sin exponer `cobro_id` ni rutas autenticadas, y evita el bug `ARQ-15` | Solo polling (latencia > 3 s) o reutilizar ruta SSE autenticada |

### 9.2 Decisiones del dueño de la spec (Leonel, 2026-12-09)

- `E-1` (2026-12-09): «Entregado» solo se habilita cuando el cobro está confirmado como *pagado*.
- `E-2` (2026-12-09): Solo el dueño puede renovar un QR vencido (Corte 2); el enlace del repartidor se actualiza automáticamente.
- `E-3` (2026-12-09): Al marcarse como *entregado* o *cancelado*, se ocultan de inmediato nombre, dirección y teléfono del cliente en el enlace del repartidor.
- `QA-1` a `QA-5` (2026-12-09): Todas aceptadas como se recomendaron (audio con toque inicial, sin push de repartidor en MVP, estado «Esperando pago a distancia» en C2, longitudes alineadas con `0008` + límite por IP, reinicio de servidor + estados de pantalla, y separación en Corte 1 y Corte 2).

### 9.3 Revisión QA del plan

*(Pendiente de `/qa-spec 009 plan` si el dueño decide ejecutarla.)*

---

## 10. Seguridad

- **Secretos:** `PEY_API_KEY` y `PEY_WEBHOOK_SECRET` nunca salen del backend; el repartidor solo ve el PNG del QR y el estado público.
- **Firma de webhooks:** se hereda íntegramente `POST /webhooks/pey` con verificación `standardwebhooks` y deduplicación por `transactionId`/`webhook-id`.
- **Entradas:** validación estricta en servidor de `monto`, `concepto` (1–80), `cliente_nombre` (1–80), `direccion_entrega` (1–300), `referencia` (≤ 200), `cliente_telefono` (10 dígitos) y formato de `token_repartidor`.
- **Privacidad y abuso:** `token_repartidor` de 192 bits, ocultamiento inmediato de PII en `entregado`/`cancelado` (`RF-027`), RLS sin políticas públicas en `pedidos_entrega`, `LimitePorIp` (30 GET/min, 10 POST/min) y `LimiteDeCanales` (3 SSE/IP), `OrigenEnPosts` en todos los `POST /api/entregas/*`, y renderizado con `textContent` (sin `innerHTML`).

---

## 11. Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Cierre de desarrollo el 10 dic (poco tiempo) | Quedar a medias si se intenta construir todo a la vez | Corte 1 (MVP) se construye, prueba y cierra primero; Corte 2 es estrictamente opcional |
| Bloqueo de autoplay de sonido en iOS/Android | El repartidor no oye «Pagado: entrega el pedido» | Botón claro «Activar aviso sonoro» + desbloqueo en primer toque + alerta visual a pantalla completa |
| Pérdida de señal móvil del repartidor en la calle | El canal SSE se corta y no llega el evento `pago` | Polling de respaldo cada 3 s iniciado desde `_abrir_canal()` + indicador visible de reconexión |

---

## 12. Seguimiento de complejidad (Complexity Tracking)

Sin excepciones a la constitución.

---

## 13. Aprobación

- [ ] Plan revisado (opcional: `/qa-spec 009 plan`).
- [ ] Aprobado por Leonel Mendiola el [AAAA-MM-DD]. Aprobar no autoriza a empezar `tasks.md`: se espera a que el dueño lo pida.

---

## 14. Registro de implementación

*(Vacío hasta iniciar la implementación.)*
