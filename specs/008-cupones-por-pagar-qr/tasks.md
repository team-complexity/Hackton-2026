---
description: "Lista de tareas por fase para Spec 008: Cupones por pagar con QR (#128, #129, #37)"
---

# Tasks: Cupones por pagar con QR (Spec 008)

- **Spec**: [spec.md](spec.md), estado: Aprobada el 2026-12-09 (`E-1` y `E-2` aplicadas)
- **Plan**: [plan.md](plan.md), estado: Borrador el 2026-12-09
- **Fecha**: 2026-12-09
- **Estado**: `F1 terminada (PR #188), F2 cerrada (#129), F3–F4 pendientes (#37)`
- **Entrada**: `specs/008-cupones-por-pagar-qr/`: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/` y `quickstart.md`

---

## Reglas de ejecución

1. **Pruebas primero (Principio V):** en cada fase se escriben pruebas en español con `RelojFalso` y pey simulado antes de implementar.
2. **Una fase cierra con:** `pytest -q`, `ruff check`, `ruff format --check`, sección en `verification-guide.md` y commit `tipo(008): descripción en español`.
3. **Sin dinero real en pruebas automáticas:** la validación real de $0.01 requiere autorización de Hugo.

---

## Fase 1 (F1): Promoción, emisión automática y página pública (#128 / N-13) — ✅ Hecha en PR #188

- [X] T001 Crear migración `supabase/migraciones/0009_cupones_por_pago.sql` con `promociones_cupon` (RLS + `REVOKE ALL`) y columnas `cobro_origen_id` y `token_publico` con índices únicos parciales en `cupones`
  - **RF**: RF-001, RF-005, RF-009
  - **Dep.**: ninguna
  - **Hecho cuando**: migración idempotente validada en PostgreSQL 17
- [X] T002 [US1] [US2] Escribir pruebas de promoción, emisión única ante webhook/reenvío, monto mínimo, página pública XSS-safe y aislamiento por negocio en `backend/tests/test_cupones.py`
  - **RF**: RF-001–RF-007, RF-009–RF-012, RF-019
  - **Dep.**: T001
  - **Hecho cuando**: pruebas fallan antes de implementar `backend/app/cupones.py`
- [X] T003 [US1] [US2] Implementar `AlmacenCupones` (memoria y Postgres), `ServicioCupones.al_pagar` (oyente `pago.numero == 1`), endpoints `GET/PUT /api/cupones/promocion`, `GET /api/cupones`, `GET /api/cobros/{id}/cupon`, `GET /api/cupones/publico/{token}` y `GET /cupon/{token}` en `backend/app/cupones.py`, cableados en `backend/app/main.py` y `backend/app/origen.py`
  - **RF**: RF-001–RF-007, RF-009–RF-012, RF-019
  - **Dep.**: T002
  - **Hecho cuando**: `pytest` y `ruff` pasan en verde (PR #188)

---

## Fase 2 (F2): Pantalla del cupón tras «Pago recibido» (#129 / N-14) — ✅ Cerrada

- [X] T004 [US2] Mostrar enlace/QR del cupón emitido tras «Pago recibido» para escaneo con cámara normal (#129)
  - **RF**: RF-010
  - **Dep.**: T003
  - **Hecho cuando**: issue #129 cerrado

---

## Fase 3 (F3): Historia 3 — Canje de cupones antes de generar el QR (#37) 🎯 Pendiente principal

**Objetivo**: aplicar `cupon_codigo` en `POST /api/cobros`, calcular el descuento en el servidor en `Decimal`, consumir 1 uso solo al confirmarse el pago (`pago.numero == 1`) y bloquear encadenamiento (`RF-008`) y descuentos >= monto (`RF-016`).

### Pruebas de la historia 3 (primero)

- [ ] T005 [P] [US3] Escribir pruebas de canje en `POST /api/cobros` (cupón vigente porcentaje y monto reduce QR y guarda `monto_original`/`cupon_id`, cancelar/vencer no consume uso, pagar consume 1 uso una sola vez, no emite cupón en cadena `RF-008`, concurrencia sin exceder `usos_maximos`) en `backend/tests/test_cupones.py`
  - **RF**: RF-008, RF-013, RF-017, RF-018
  - **Dep.**: T003
  - **Hecho cuando**: pruebas fallan antes de implementar canje
- [ ] T006 [P] [US3] Escribir pruebas de rechazo de cupones inválidos (inexistente, otro negocio, inactivo, vencido, agotado, monto libre `RF-015`, descuento >= monto `RF-016`) en `backend/tests/test_cupones.py`
  - **RF**: RF-003, RF-014, RF-015, RF-016
  - **Dep.**: T003
  - **Hecho cuando**: pruebas fallan antes de implementar validaciones

### Implementación de la historia 3

- [ ] T007 [US3] Agregar `validar_y_calcular_descuento` y `consumir_uso` (con `UPDATE ... WHERE usos < usos_maximos` y candado) en `backend/app/cupones.py`, y omitir emisión automática en `al_pagar` cuando `cobro.cupon_id is not None` (`RF-008`)
  - **RF**: RF-008, RF-013, RF-014, RF-015, RF-016, RF-017, RF-018
  - **Dep.**: T005, T006
  - **Hecho cuando**: lógica de validación, cálculo `Decimal` y consumo atómico implementada
- [ ] T008 [US3] Extender `Cobro` (`monto_original`, `cupon_id`) en `backend/app/cobros.py`, persistirlos en `backend/app/almacen.py` / `backend/app/almacen_postgres.py` y aceptar `cupon_codigo` opcional en `POST /api/cobros` (`backend/app/main.py`) según `contracts/canje-en-cobro.md`
  - **RF**: RF-013, RF-014, RF-015, RF-016, RF-017
  - **Dep.**: T007
  - **Hecho cuando**: T005 y T006 pasan en verde
- [ ] T009 [US3] Cierre de F3: pruebas en verde, sección F3 en `verification-guide.md` y commit sugerido
  - **RF**: —
  - **Dep.**: T008
  - **Hecho cuando**: `pytest` y `ruff` en verde

---

## Fase 4 (F4): Historia 4 (Cupones manuales) y Pulido / Demo $0.01

- [ ] T010 [P] [US4] Escribir pruebas de `POST /api/cupones` (crear cupón manual con `codigo` `^[A-Z0-9_-]{3,20}$`, rechazo `409` en duplicado por negocio, aislamiento y listado conjunto) en `backend/tests/test_cupones.py`
  - **RF**: RF-003, RF-019, RF-020
  - **Dep.**: T009
  - **Hecho cuando**: pruebas fallan antes de implementar `POST /api/cupones`
- [ ] T011 [US4] Implementar `POST /api/cupones` en `backend/app/cupones.py` y protegerlo en `backend/app/origen.py` (`OrigenEnPosts`)
  - **RF**: RF-003, RF-019, RF-020
  - **Dep.**: T010
  - **Hecho cuando**: T010 pasa en verde
- [ ] T012 Validación manual de `specs/008-cupones-por-pagar-qr/quickstart.md` en la demo pública con cobro real de $0.01 (con autorización de Hugo) y cierre de F4
  - **RF**: RF-001–RF-020
  - **Dep.**: T011
  - **Hecho cuando**: `CE-001`–`CE-005` comprobados y PR documentado

---

## Trazabilidad

| Requisito | Tareas |
|---|---|
| RF-001 | T001, T002, T003, T012 |
| RF-002 | T002, T003, T012 |
| RF-003 | T002, T003, T006, T010, T011, T012 |
| RF-004 | T002, T003, T012 |
| RF-005 | T001, T002, T003, T012 |
| RF-006 | T002, T003, T012 |
| RF-007 | T002, T003, T012 |
| RF-008 | T005, T007, T012 |
| RF-009 | T001, T002, T003, T012 |
| RF-010 | T002, T003, T004, T012 |
| RF-011 | T002, T003, T012 |
| RF-012 | T002, T003, T012 |
| RF-013 | T005, T007, T008, T012 |
| RF-014 | T006, T007, T008, T012 |
| RF-015 | T006, T007, T008, T012 |
| RF-016 | T006, T007, T008, T012 |
| RF-017 | T005, T007, T008, T012 |
| RF-018 | T005, T007, T012 |
| RF-019 | T002, T003, T010, T011, T012 |
| RF-020 | T010, T011, T012 |
