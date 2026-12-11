---
description: "Lista de tareas por fase para Spec 006: Cuenta del negocio e historial (#24, #30, #38, #39)"
---

# Tasks: Cuenta del negocio e historial (Spec 006)

- **Spec**: [spec.md](spec.md), estado: Aprobada el 2026-12-09
- **Plan**: [plan.md](plan.md), aprobado por su dueño (confirmado por el solicitante el 2026-12-09)
- **Fecha**: 2026-12-09
- **Estado**: `F1 y F2 terminadas en main (PR #167, #175); F3 cerrada en backend (T006) y F4 implementada en la web (T007, T008); T009 (validación manual con cobros reales) pendiente de autorización de Hugo`
- **Entrada**: `specs/006-cuenta-negocio-historial/`: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/` y `quickstart.md`

---

## Fase 1 (F1): Cuentas y sesiones del negocio (#24, #30) — ✅ Hecha en `main`

- [X] T001 [US1] Registro, inicio de sesión, cierre de sesión y aislamiento por `negocio_id` en backend y web (PR #167, migración `0006_cuentas_y_sesiones.sql`)
  - **RF**: RF-001–RF-006
  - **Dep.**: ninguna
  - **Hecho cuando**: `backend/tests/test_cuentas.py` en verde en `main`

---

## Fase 2 (F2): Vista de historial en base de datos (#169) — ✅ Hecha en `main`

- [X] T002 [US2] Vista `historial_transacciones` con `security_invoker = true` en `supabase/migraciones/0008_asistente_e_historial.sql` (PR #175)
  - **RF**: RF-007
  - **Dep.**: T001
  - **Hecho cuando**: migración `0008` en verde en CI (`base-de-datos`)

---

## Fase 3 (F3): Historia 2 y 3 — Backend de historial, corte del día y CSV (#38) 🎯 Pendiente principal

### Pruebas de F3 (primero)

- [X] T003 [P] [US2] Escribir pruebas de `GET /api/historial` (filtros `fecha` en `America/Mexico_City`, `estado`, `limite` 1–100, errores `422` y aislamiento entre negocios `RF-005`) en `backend/tests/test_historial.py`
  - **RF**: RF-005, RF-007, RF-008, RF-009, RF-010, RF-018
  - **Dep.**: T002
  - **Hecho cuando**: pruebas fallan antes de crear `backend/app/historial.py`
- [X] T004 [P] [US3] Escribir pruebas de `GET /api/historial/corte` (suma solo pagos confirmados reales, monto distinto y múltiples pagos, medianoche en `America/Mexico_City` con `RelojFalso`, conteo pendientes/vencidos/cancelados, ahorro 3.5 %) y `GET /api/historial/exportar.csv` (protección contra inyección de fórmulas `RF-017`) en `backend/tests/test_historial.py`
  - **RF**: RF-011, RF-012, RF-013, RF-017, RF-018
  - **Dep.**: T002
  - **Hecho cuando**: pruebas fallan antes de implementar corte y CSV

### Implementación de F3

- [X] T005 [US2] [US3] Implementar `AlmacenHistorialEnMemoria`, `AlmacenHistorialPostgres` (sobre `historial_transacciones` y `pagos`), cálculo de corte en `America/Mexico_City`, sanitización CSV y router `incluir_historial` en `backend/app/historial.py`, registrándolo en `backend/app/main.py`
  - **RF**: RF-005, RF-007–RF-013, RF-017, RF-018
  - **Dep.**: T003, T004
  - **Hecho cuando**: T003 y T004 pasan en verde
- [X] T006 Cierre de F3: `pytest`, `ruff check` y `ruff format --check` en verde + sección F3 en `verification-guide.md`
  - **RF**: —
  - **Dep.**: T005
  - **Hecho cuando**: backend en verde y listo para F4
  - **Cierre (2026-12-10)**: suite backend completa 546 pasaron y 80 omitidas; `ruff check` y `ruff format --check` en verde en `web`, `backend/app` y los archivos de F3. Pendiente honesto: `PRUEBAS_DATABASE_URL` no estaba configurada, así que el SQL de `AlmacenHistorialPostgres` sigue sin validar contra un PostgreSQL real (las pruebas de base de datos se omiten, como antes).

---

## Fase 4 (F4): Pantalla de historial y corte del día en la web (#39)

### Pruebas de F4 (primero)

- [X] T007 [P] [US2] [US3] Escribir pruebas Playwright en 320 px de la pantalla de historial (corte del día arriba con ahorro 3.5 %, selector de fecha, filtro por estado, lista ordenada, actualización al recibir pago y estados carga/error/vacío) en `web/tests/test_historial_web.py`
  - **RF**: RF-014, RF-015, RF-016
  - **Dep.**: T006
  - **Hecho cuando**: pruebas Playwright fallan antes de implementar `web/js/historial.js`

### Implementación y cierre de F4

- [X] T008 [US2] [US3] Implementar vista real de historial y corte del día (sin `innerHTML`, 320 px+, botón opcional de descarga CSV) en `web/js/historial.js` y conectarla en `web/js/app.js` reemplazando la vista demo de historial
  - **RF**: RF-014, RF-015, RF-016, RF-017
  - **Dep.**: T007
  - **Hecho cuando**: T007 pasa en verde
- [ ] T009 Validación manual de `specs/006-cuenta-negocio-historial/quickstart.md` (3 cobros con $0.01 real, autorización de Hugo) y cierre de F4
  - **RF**: RF-001–RF-018
  - **Dep.**: T008
  - **Hecho cuando**: `CE-001`–`CE-004` comprobados y PR documentado

---

## Trazabilidad

| Requisito | Tareas |
|---|---|
| RF-001–RF-004, RF-006 | T001, T009 |
| RF-005 | T001, T003, T005, T009 |
| RF-007 | T002, T003, T005, T009 |
| RF-008–RF-010 | T003, T005, T009 |
| RF-011–RF-013 | T004, T005, T009 |
| RF-014–RF-016 | T007, T008, T009 |
| RF-017 | T004, T005, T008, T009 |
| RF-018 | T003, T004, T005, T009 |
