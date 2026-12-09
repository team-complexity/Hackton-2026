---
description: "Lista de tareas por fase para Spec 009: Cobro en entregas a domicilio (Corte 1 MVP + Corte 2 opcional)"
---

# Tasks: Cobro en entregas a domicilio (Spec 009)

- **Spec**: [spec.md](spec.md), estado: Aprobada el 2026-12-09 (con `E-1`–`E-3` y `QA-1`–`QA-5`)
- **Plan**: [plan.md](plan.md), estado: Borrador el 2026-12-09 (pendiente de aprobación del dueño)
- **Fecha**: 2026-12-09
- **Estado**: `Borrador`
- **Entrada**: `specs/009-cobro-entregas-domicilio/`: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/` y `quickstart.md`

> **Notas para los comandos de spec-kit.**
> - Cada tarea sigue el formato obligatorio `- [ ] T001 [P] [US1] Descripción con ruta del archivo`.
> - `/speckit-implement` la marca como `[X]` al terminarla.
> - `[P]` = se puede hacer en paralelo (otros archivos, sin dependencias pendientes).
> - `[US1]`–`[US4]` = historia de la spec a la que pertenece.

---

## Reglas de ejecución

1. **Las fases van en orden.** Al empezar y cerrar cada fase se anota en **Estado**.
2. **Pruebas primero (Principio V).** En cada historia se escriben las pruebas, se ven fallar y después se implementa.
3. **Solo se hace la tarea pedida.** Sin cambios cosméticos ni funciones fuera de alcance.
4. **Si el código obliga a cambiar algo**, se registra como `TK-n` en `plan.md` §14.
5. **Una fase cierra con tres cosas:**
   - todas las pruebas en verde (`uv run --directory backend pytest -q`, `uv run --directory backend ruff check backend web`, `uv run --directory backend ruff format --check backend web` y `uv run --directory backend pytest ../web/tests/test_repartidor.py -q`);
   - su sección en `specs/009-cobro-entregas-domicilio/verification-guide.md`;
   - mensaje de commit sugerido `tipo(009): descripción en español`.
6. **Ninguna prueba automática llama al pey real.** Las pruebas reales son de $0.01 con autorización de Hugo.

## Reparto

| Fase | Corte | Quién la hace | Quién la revisa |
|---|---|---|---|
| F1 (Setup / BD) | C1 | Juan (`#130`) | Leonel / Hugo |
| F2 (Base / Almacén) | C1 | Hugo / Leonel (`#130`) | Leonel / Juan |
| F3 (US1 · Negocio) | C1 | Hugo + Leonel (`#130`, `#131`) | Juan / Leonel |
| F4 (US2 · Repartidor) | C1 | Leonel (`#131`) | Hugo / Juan |
| F5 (US3 · Entregado y privacidad) | C1 | Hugo + Leonel (`#130`, `#131`) | Juan |
| F6 (US4 · Cancelación, vencimiento y pulido) | C1 | Hugo + Leonel | Juan / Hugo |
| F7 (Extensiones opcionales) | C2 | Hugo + Leonel | Juan |

## Dependencias externas

| Dependencia | Qué bloquea | Estado |
|---|---|---|
| CoDi activo en banco de prueba y autorización de Hugo ($0.01) | Verificación manual real de F6 (`CE-001`) | Listo (coordinar con Hugo) |
| Tailscale Funnel con HTTPS | Prueba en dos celulares con audio/Wake Lock (`quickstart.md`) | Listo (operado por Hugo) |

---

## Fase 1 (F1): Preparación y migración de base de datos (Setup)

**Propósito**: crear el esquema persistente `pedidos_entrega` en Supabase/PostgreSQL sin modificar `cobros` ni `cobros_con_estado`.

- [ ] T001 Crear migración SQL `supabase/migraciones/0009_entregas_a_domicilio.sql` con tabla `pedidos_entrega` (`id uuid primary key default gen_random_uuid()`, `negocio_id uuid not null references negocios(id)`, `cobro_id text not null references cobros(id)`, `token_repartidor text not null unique`, `concepto text not null check (length(trim(concepto)) between 1 and 80)`, `cliente_nombre text not null check (length(trim(cliente_nombre)) between 1 and 80)`, `direccion_entrega text not null check (length(trim(direccion_entrega)) between 1 and 300)`, `referencia text check (referencia is null or length(trim(referencia)) between 1 and 200)`, `cliente_telefono char(10) check (cliente_telefono is null or cliente_telefono ~ '^[0-9]{10}$')`, `estado_entrega text not null default 'pendiente_entrega' check (estado_entrega in ('pendiente_entrega', 'entregado', 'cancelado'))`, `solicitud_id uuid references solicitudes(id)`, `creado_en timestamptz not null`, `entregado_en timestamptz`, `cancelado_en timestamptz`), RLS habilitado, `REVOKE ALL FROM anon, authenticated` e índices (`pedidos_entrega_negocio_creado_idx`, `pedidos_entrega_cobro_idx`, índice único parcial en `solicitud_id where solicitud_id is not null`)
  - **RF**: RF-001, RF-002, RF-005, RF-006, RF-008, RF-009
  - **Dep.**: ninguna
  - **Hecho cuando**: `uv run --directory backend python -m app.migraciones aplicar --entorno local` pasa dos veces seguidas sin error (idempotente) y el job `base-de-datos` queda en verde
- [ ] T002 Cierre de F1: pruebas de migración en verde, sección F1 en `specs/009-cobro-entregas-domicilio/verification-guide.md` y commit sugerido
  - **RF**: —
  - **Dep.**: T001
  - **Hecho cuando**: migración aplicada limpiamente y registrada en `verification-guide.md`

---

## Fase 2 (F2): Base que bloquea (Foundational)

**Propósito**: modelos de dominio, interfaz `AlmacenEntregas` (memoria y PostgreSQL con `Reloj` inyectable), validación de entradas y registro del router + protección `Origin` / límites por IP.

**⚠️ Ninguna historia empieza antes de cerrar esta fase.**

- [ ] T003 Escribir pruebas base de modelos, validación de longitudes (`concepto` 1–80, `cliente_nombre` 1–80, `direccion_entrega` 1–300, `referencia` ≤ 200, `cliente_telefono` 10 dígitos) y paridad `AlmacenEntregasEnMemoria` vs `AlmacenEntregasPostgres` en `backend/tests/test_entregas.py`
  - **RF**: RF-001, RF-002, RF-005, RF-006, RF-009
  - **Dep.**: T002
  - **Hecho cuando**: las pruebas existen y fallan por ausencia del módulo `backend/app/entregas.py`
- [ ] T004 Implementar `PedidoEntrega`, validación de campos, generación de `token_repartidor` con `secrets.token_urlsafe(24)` (32 chars URL-safe), `AlmacenEntregas`, `AlmacenEntregasEnMemoria` y `AlmacenEntregasPostgres` (compartiendo `AsyncConnectionPool` y usando `Reloj.ahora()`) en `backend/app/entregas.py`
  - **RF**: RF-001, RF-002, RF-003, RF-005, RF-006, RF-009
  - **Dep.**: T003
  - **Hecho cuando**: las pruebas de T003 pasan en memoria y contra PostgreSQL
- [ ] T005 Registrar `incluir_entregas` en `backend/app/main.py` y cubrir `POST /api/entregas*` en `backend/app/origen.py` (`OrigenEnPosts`) más límites `LimitePorIp` (30 GET/min, 10 POST/min) y `LimiteDeCanales` (3 SSE/IP)
  - **RF**: RF-003, RF-028
  - **Dep.**: T004
  - **Hecho cuando**: `crear_app()` monta el router sin romper ninguna prueba existente de `backend/tests/`
- [ ] T006 Cierre de F2: pruebas en verde, sección F2 en `specs/009-cobro-entregas-domicilio/verification-guide.md` y commit sugerido
  - **RF**: —
  - **Dep.**: T005
  - **Hecho cuando**: `pytest` y `ruff` en verde y guía F2 redactada

---

## Fase 3 (F3): Historia 1 — Crear pedido y compartir enlace al repartidor (P1) 🎯 MVP

**Objetivo**: el dueño con sesión crea un pedido a domicilio con cobro QR en puerta, obtiene el enlace único `/repartidor.html?t=...` y consulta la lista de pedidos de su negocio con estados de pago y entrega separados.

**Prueba independiente**: crear un pedido de $0.01 autenticado, copiar el enlace y confirmar que aparece en `GET /api/entregas` solo para ese negocio.

### Pruebas de la historia 1 (primero)

- [ ] T007 [P] [US1] Escribir pruebas de `POST /api/entregas` y `GET /api/entregas` (creación con cobro QR, validaciones 422, aislamiento anti-IDOR 404/lista filtrada, falla de pey sin crear pedido huérfano) en `backend/tests/test_entregas.py`
  - **RF**: RF-001, RF-002, RF-003, RF-005, RF-006, RF-007, RF-009
  - **Dep.**: T006
  - **Hecho cuando**: pruebas fallan antes de implementar los endpoints de negocio
- [ ] T008 [P] [US1] Escribir pruebas Playwright de creación y listado de pedidos en la web del negocio (formulario, estados de carga/error/vacío y botón copiar enlace) en `web/tests/test_repartidor.py`
  - **RF**: RF-001, RF-005, RF-007, RF-028
  - **Dep.**: T006
  - **Hecho cuando**: pruebas web existen y fallan antes de implementar `web/js/entregas.js`

### Implementación de la historia 1

- [ ] T009 [US1] Implementar `POST /api/entregas` y `GET /api/entregas` según `contracts/pedidos-negocio.md` en `backend/app/entregas.py`
  - **RF**: RF-001, RF-002, RF-003, RF-005, RF-006, RF-007, RF-009
  - **Dep.**: T007
  - **Hecho cuando**: T007 pasa en verde
- [ ] T010 [US1] Implementar vista «Entregas» del dueño (formulario validado, copiar enlace del repartidor, tabla/tarjetas con estado de pago y entrega separados, estados de carga/error/vacío) en `web/js/entregas.js` y enlazarla en `web/index.html` y `web/js/app.js`
  - **RF**: RF-001, RF-002, RF-005, RF-007, RF-028
  - **Dep.**: T008, T009
  - **Hecho cuando**: T008 pasa en verde sin usar `innerHTML`
- [ ] T011 [US1] Cierre de F3: pruebas en verde, sección F3 en `specs/009-cobro-entregas-domicilio/verification-guide.md` y commit sugerido
  - **RF**: —
  - **Dep.**: T010
  - **Hecho cuando**: backend + web en verde y F3 documentada

**Punto de control**: el negocio ya puede crear pedidos a domicilio y generar enlaces únicos de repartidor.

---

## Fase 4 (F4): Historia 2 — Vista del repartidor, QR en puerta y aviso «Pagado: entrega el pedido» (P1)

**Objetivo**: el repartidor abre `/repartidor.html?t=...` sin iniciar sesión en un celular de 320 px+, muestra el QR grande, activa el sonido con un toque inicial y recibe «Pagado: entrega el pedido» en `< 3 s` al confirmarse el pago real.

**Prueba independiente**: abrir el enlace sin sesión, simular webhook de pago y verificar sonido + «Pagado: entrega el pedido» + ocultamiento del QR una sola vez.

### Pruebas de la historia 2 (primero)

- [ ] T012 [P] [US2] Escribir pruebas de `GET /api/entregas/repartidor/{token}` y SSE `GET /api/entregas/repartidor/{token}/avisos` (sin sesión, 404 con token inválido, consulta de respaldo, evento `pago` único ante reenvío de webhook, pago tardío y monto distinto, límites por IP) en `backend/tests/test_entregas.py`
  - **RF**: RF-010, RF-011, RF-012, RF-014, RF-015, RF-016, RF-017, RF-019, RF-020, RF-028
  - **Dep.**: T011
  - **Hecho cuando**: pruebas fallan antes de implementar las rutas del repartidor
- [ ] T013 [P] [US2] Escribir pruebas Playwright de `web/repartidor.html` en 320 px (sin login, QR grande + aviso app de banco CoDi, toque «Activar aviso sonoro», transición a «Pagado: entrega el pedido» ocultando QR, reconexión y estado error 404) en `web/tests/test_repartidor.py`
  - **RF**: RF-010, RF-011, RF-012, RF-014, RF-015, RF-017, RF-018, RF-019, RF-020, RF-028
  - **Dep.**: T011
  - **Hecho cuando**: pruebas Playwright fallan antes de crear `web/repartidor.html` y `web/js/repartidor.js`

### Implementación de la historia 2

- [ ] T014 [US2] Implementar `GET /api/entregas/repartidor/{token}` y `GET /api/entregas/repartidor/{token}/avisos` según `contracts/vista-repartidor.md` y `contracts/canal-repartidor.md` en `backend/app/entregas.py`
  - **RF**: RF-010, RF-011, RF-012, RF-014, RF-015, RF-016, RF-017, RF-019, RF-020, RF-028
  - **Dep.**: T012
  - **Hecho cuando**: T012 pasa en verde
- [ ] T015 [US2] Crear `web/repartidor.html` (CSP estricta, 320 px+) y `web/js/repartidor.js` reutilizando `web/js/sonido.js`, `web/js/pantalla.js` y `web/js/cuenta.js` (SSE + polling de respaldo desde apertura, botón «Activar aviso sonoro», «Pagado: entrega el pedido» deduplicado, sin `innerHTML`)
  - **RF**: RF-010, RF-011, RF-012, RF-014, RF-015, RF-017, RF-018, RF-019, RF-020, RF-028
  - **Dep.**: T013, T014
  - **Hecho cuando**: T013 pasa en verde
- [ ] T016 [US2] Cierre de F4: pruebas en verde, sección F4 en `specs/009-cobro-entregas-domicilio/verification-guide.md` y commit sugerido
  - **RF**: —
  - **Dep.**: T015
  - **Hecho cuando**: pruebas en verde y guía F4 redactada

---

## Fase 5 (F5): Historia 3 — Marcar «Entregado» y ocultar datos personales (P1)

**Objetivo**: el repartidor marca «Entregado» solo cuando el pedido ya está pagado (`E-1`), el dueño ve la hora de entrega, y el enlace del repartidor oculta de inmediato nombre, dirección y teléfono del cliente (`E-3`).

**Prueba independiente**: intentar entregar antes del pago (bloqueado / `409`), pagar, marcar «Entregado», recargar enlace y verificar PII en `null` + estado reflejado en vista del dueño.

### Pruebas de la historia 3 (primero)

- [ ] T017 [P] [US3] Escribir pruebas de `POST /api/entregas/repartidor/{token}/entregar` (rechaza con `409` si pago != `pagado`, transiciona a `entregado` con candado por pedido, idempotente al repetir, oculta `cliente_nombre`/`direccion_entrega`/`referencia`/`cliente_telefono`/`qr_imagen` tras entregar y persiste tras reinicio) en `backend/tests/test_entregas.py`
  - **RF**: RF-021, RF-022, RF-023, RF-027
  - **Dep.**: T016
  - **Hecho cuando**: pruebas fallan antes de implementar `POST .../entregar`
- [ ] T018 [P] [US3] Escribir pruebas Playwright del botón «Entregado» (deshabilitado antes del pago, habilitado al pagar, oculta datos del cliente al pulsar y al recargar) en `web/tests/test_repartidor.py`
  - **RF**: RF-021, RF-022, RF-023, RF-027
  - **Dep.**: T016
  - **Hecho cuando**: pruebas Playwright fallan antes de conectar el botón en `web/js/repartidor.js`

### Implementación de la historia 3

- [ ] T019 [US3] Implementar `POST /api/entregas/repartidor/{token}/entregar` con candado por pedido y proyección de privacidad (`RF-027`) en `backend/app/entregas.py`
  - **RF**: RF-021, RF-022, RF-023, RF-027
  - **Dep.**: T017
  - **Hecho cuando**: T017 pasa en verde
- [ ] T020 [US3] Conectar botón «Entregado» y comprobante final sin datos personales en `web/js/repartidor.js`, y mostrar hora de entrega en `web/js/entregas.js`
  - **RF**: RF-021, RF-022, RF-023, RF-027
  - **Dep.**: T018, T019
  - **Hecho cuando**: T018 pasa en verde
- [ ] T021 [US3] Cierre de F5: pruebas en verde, sección F5 en `specs/009-cobro-entregas-domicilio/verification-guide.md` y commit sugerido
  - **RF**: —
  - **Dep.**: T020
  - **Hecho cuando**: pruebas en verde y guía F5 redactada

---

## Fase 6 (F6): Historia 4 (Cancelación + QR vencido) y Pulido del Corte 1 (P2)

**Objetivo**: permitir al dueño cancelar pedidos impagos, mostrar estado claro ante QR vencido y cerrar el Corte 1 (MVP) con revisión de seguridad y validación real de $0.01.

### Pruebas de la historia 4 (primero)

- [ ] T022 [P] [US4] Escribir pruebas de `POST /api/entregas/{pedido_id}/cancelar` (cancela pedido y cobro pendiente, emite `cancelado` por SSE, oculta PII, rechaza con `409` si ya está pagado) y comportamiento ante QR vencido en `backend/tests/test_entregas.py`
  - **RF**: RF-024, RF-025, RF-027
  - **Dep.**: T021
  - **Hecho cuando**: pruebas fallan antes de implementar cancelación
- [ ] T023 [P] [US4] Escribir pruebas Playwright de pedido cancelado (oculta QR y PII) y QR vencido (oculta QR y muestra aviso de pedir renovación al negocio) en `web/tests/test_repartidor.py`
  - **RF**: RF-024, RF-025, RF-027
  - **Dep.**: T021
  - **Hecho cuando**: pruebas Playwright fallan antes de implementarlo

### Implementación y pulido Corte 1

- [ ] T024 [US4] Implementar `POST /api/entregas/{pedido_id}/cancelar` en `backend/app/entregas.py` y manejo de estados `cancelado` / `vencido` en `web/js/entregas.js` y `web/js/repartidor.js`
  - **RF**: RF-024, RF-025, RF-027
  - **Dep.**: T022, T023
  - **Hecho cuando**: T022 y T023 pasan en verde
- [ ] T025 [P] Actualizar documentación (`backend/README.md` y `web/README.md`) con las rutas de entregas y el enlace `/repartidor.html?t=...`
  - **RF**: —
  - **Dep.**: T024
  - **Hecho cuando**: documentación refleja exactamente los contratos del Corte 1
- [ ] T026 Revisión de seguridad y validación manual de `specs/009-cobro-entregas-domicilio/quickstart.md` con cobro real de $0.01 en dos celulares (con autorización de Hugo)
  - **RF**: RF-001–RF-003, RF-005–RF-007, RF-009–RF-012, RF-014–RF-025, RF-027, RF-028
  - **Dep.**: T024
  - **Hecho cuando**: `CE-001` a `CE-006` comprobados y revisión de secretos/PII/CORS en verde
- [ ] T027 Cierre de F6 (Corte 1 MVP completo): todas las pruebas en verde, sección F6 en `specs/009-cobro-entregas-domicilio/verification-guide.md` y commit sugerido
  - **RF**: —
  - **Dep.**: T025, T026
  - **Hecho cuando**: Corte 1 listo para PR y demo pública

---

## Fase 7 (F7): Corte 2 — Extensiones opcionales (solo si da tiempo antes del 10 dic)

**Propósito**: añadir modalidad de cobro a distancia (`RF-004`, `RF-013`), renovación de QR vencido por el dueño (`RF-026`) y vinculación opcional con `solicitudes` de WhatsApp (`RF-008`). No bloquea el cierre del Corte 1.

- [ ] T028 [P] [US4] Escribir pruebas de modalidad `"distancia"` («Esperando pago a distancia» sin QR), `POST /api/entregas/{pedido_id}/renovar-cobro` y vinculación opcional por `solicitud_id` en `backend/tests/test_entregas.py` y `web/tests/test_repartidor.py`
  - **RF**: RF-004, RF-008, RF-013, RF-026
  - **Dep.**: T027
  - **Hecho cuando**: pruebas fallan antes de implementar Corte 2
- [ ] T029 [US4] Implementar modalidad `"distancia"`, `POST /api/entregas/{pedido_id}/renovar-cobro` y `solicitud_id` en `backend/app/entregas.py`, `web/js/entregas.js` y `web/js/repartidor.js`
  - **RF**: RF-004, RF-008, RF-013, RF-026
  - **Dep.**: T028
  - **Hecho cuando**: T028 pasa en verde
- [ ] T030 [US4] Cierre de F7: pruebas en verde, sección F7 en `specs/009-cobro-entregas-domicilio/verification-guide.md` y commit sugerido
  - **RF**: —
  - **Dep.**: T029
  - **Hecho cuando**: Corte 2 validado y documentado

---

## Dependencias y orden de ejecución

```text
F1 (Migración 0009) → F2 (AlmacenEntregas + router) → F3 (US1, MVP negocio)
  → F4 (US2, vista repartidor + SSE + audio) → F5 (US3, Entregado + privacidad)
  → F6 (US4, cancelación + vencido + demo $0.01) ──[Corte 1 cerrado]──► F7 (Corte 2 opcional)
```

- Dentro de F3, F4, F5 y F6, las pruebas de backend y de web (`[P]`) pueden redactarse en paralelo porque viven en archivos separados (`backend/tests/test_entregas.py` y `web/tests/test_repartidor.py`).

## Estrategia

1. **MVP primero (Corte 1: F1–F6):** entrega valor completo y demostrable con un cobro real de $0.01 antes del cierre del 10 de diciembre.
2. **Corte 2 opcional (F7):** solo se inicia con Corte 1 cerrado y en verde; si no alcanza el tiempo, queda documentado como limitación aceptada (Principio IX).

## Trazabilidad

| Requisito | Tareas |
|---|---|
| RF-001 | T001, T003, T004, T007, T008, T009, T010, T026 |
| RF-002 | T001, T003, T004, T007, T009, T010, T026 |
| RF-003 | T004, T005, T007, T009, T026 |
| RF-004 *(C2)* | T028, T029 |
| RF-005 | T001, T003, T004, T007, T008, T009, T010, T026 |
| RF-006 | T001, T003, T004, T007, T009, T026 |
| RF-007 | T007, T008, T009, T010, T026 |
| RF-008 *(C2)* | T001, T028, T029 |
| RF-009 | T001, T003, T004, T007, T009, T026 |
| RF-010 | T012, T013, T014, T015, T026 |
| RF-011 | T012, T013, T014, T015, T026 |
| RF-012 | T012, T013, T014, T015, T026 |
| RF-013 *(C2)* | T028, T029 |
| RF-014 | T012, T013, T014, T015, T026 |
| RF-015 | T012, T013, T014, T015, T026 |
| RF-016 | T012, T014, T026 |
| RF-017 | T012, T013, T014, T015, T026 |
| RF-018 | T013, T015, T026 |
| RF-019 | T012, T013, T014, T015, T026 |
| RF-020 | T012, T013, T014, T015, T026 |
| RF-021 | T017, T018, T019, T020, T026 |
| RF-022 | T017, T018, T019, T020, T026 |
| RF-023 | T017, T018, T019, T020, T026 |
| RF-024 | T022, T023, T024, T026 |
| RF-025 | T022, T023, T024, T026 |
| RF-026 *(C2)* | T028, T029 |
| RF-027 | T017, T018, T019, T020, T022, T023, T024, T026 |
| RF-028 | T005, T008, T010, T012, T013, T014, T015, T026 |

## Revisión QA de tasks

*(Pendiente de `/qa-spec 009 tasks` si el dueño decide ejecutarla.)*
