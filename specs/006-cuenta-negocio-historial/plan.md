# Plan: Cuenta del negocio e historial (Spec 006)

- **Rama**: `feature/134-spec-006-cuenta-negocio-historial`
- **Fecha**: 2026-12-09
- **Spec**: [spec.md](spec.md), estado: Aprobada el 2026-12-09 (`E-1`, `E-2`, `P-1`)
- **Estado del plan**: `Aprobado por su dueño (confirmado por el solicitante, 2026-12-09)`
- **Entrada**: la spec de `specs/006-cuenta-negocio-historial/spec.md`

---

## 0. Resumen

Las cuentas y sesiones del negocio (**#24, #30**) y la vista SQL `historial_transacciones` (**#169**) ya están construidas en `main`. Este plan cubre la implementación limpia de **#38 (historial y corte del día en backend)** y **#39 (pantalla de historial en la web)** sin migraciones SQL nuevas ni librerías adicionales: un `APIRouter` aislado en `backend/app/historial.py` (con paridad memoria + PostgreSQL y día comercial en `America/Mexico_City`) y un módulo dedicado `web/js/historial.js` (sin `innerHTML`, 320 px+) que reemplaza la pantalla demo de historial.

### 0.1 Hechos del código y de las fuentes

| # | Hecho | Evidencia |
|---|---|---|
| H-1 | Registro, login, logout y sesiones por cookie (`scrypt`, `cuenta_autenticada`) ya están en `main`. | `backend/app/autenticacion.py`, `backend/app/main.py:463-555`, `web/js/autenticacion.js`, `0006_cuentas_y_sesiones.sql` |
| H-2 | La vista `historial_transacciones` ya existe en PostgreSQL con `security_invoker = true` y RLS en tablas base. | `supabase/migraciones/0008_asistente_e_historial.sql:67-86` |
| H-3 | La pantalla de historial en la web hoy es un prototipo demo en `web/js/vistas.js` y `web/js/app.js`. | `web/js/vistas.js:930`, `web/js/app.js:1082` |

---

## 1. Contexto técnico (Technical Context)

- **Lenguaje y versión**: Python 3.11+ (`zoneinfo`, `csv`, `Decimal`), HTML5/CSS3/JS ES Modules sin framework.
- **Dependencias principales**: FastAPI, `psycopg`/`psycopg_pool` (cero dependencias nuevas; Principio IX).
- **Almacenamiento**: Vista `historial_transacciones` + `pagos` en PostgreSQL (`0008`) y lectura equivalente en `AlmacenHistorialEnMemoria`.
- **Pruebas**: `pytest` con `RelojFalso` (backend) + `pytest` Playwright en 320 px (web).
- **Plataforma de destino**: Backend FastAPI en proceso único + PWA web móvil (320 px+).
- **Tipo de proyecto**: Servicio web REST + vista PWA.
- **Metas de rendimiento**: Consulta de historial y corte `< 2 s` (`CE-002`).
- **Restricciones**: Aislamiento estricto por `negocio_id`, zona horaria `America/Mexico_City`, sin `innerHTML`, sin migraciones nuevas.
- **Escala**: Decenas a cientos de cobros diarios por negocio; límite de 100 cobros por consulta y 60 req/min por IP.

---

## 2. Verificación de la constitución (Constitution Check)

| Principio de la constitución | Cómo lo cumple este plan | Estado |
|---|---|---|
| I. El pago se confirma en el servidor | El corte suma exclusivamente `pagos.monto_recibido` confirmados en el servidor. | Cumple |
| II. Una orden nunca se ejecuta dos veces | Los pagos ya deduplicados en `pagos` garantizan que el corte no cuente dos veces un mismo pago. | Cumple |
| III. Los secretos nunca salen del backend | Solo se exponen metadatos públicos de cobros del negocio autenticado; nunca contraseñas, hashes ni llaves. | Cumple |
| IV. Alcance anclado y trabajo documentado | Cubre exactamente #24, #30 (ya en `main`), #38 y #39 con contratos claros y trazabilidad 18/18. | Cumple |
| V. Pruebas primero, en todo | Pruebas en español con `RelojFalso` antes de implementar backend (#38) y web (#39). | Cumple |
| VI. CoDi real, reacción real | Validación manual con 3 cobros incluyendo $0.01 real (`quickstart.md`). | Cumple |
| VII. Pensado para el mostrador | Corte arriba en grande con ahorro ~3.5 %, filtros claros y estados de carga/error/vacío desde 320 px. | Cumple |
| VIII. Un pago no prueba identidad ni entrega | Corte basado en montos reales recibidos (`RF-013`), día comercial `America/Mexico_City` y devoluciones documentadas en §4. | Cumple |
| IX. Lo más simple que gane la demo | Reutiliza `historial_transacciones` de `0008`; cero librerías ni migraciones nuevas. | Cumple |
| X. Si no se ve, no existe | Logs con `negocio_id` y errores sanitizados sin exponer contraseñas ni datos bancarios. | Cumple |

---

## 3. Estructura del proyecto (Project Structure)

### 3.1 Documentación de esta funcionalidad

```text
specs/006-cuenta-negocio-historial/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── contracts/
│   └── historial-y-corte.md
├── quickstart.md
├── verification-guide.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### 3.2 Código fuente (raíz del repositorio)

```text
backend/
├── app/
│   ├── historial.py              # Nuevo: AlmacenHistorial (memoria + Postgres) y APIRouter (#38)
│   └── main.py                   # Cambio mínimo: registrar incluir_historial()
└── tests/
    └── test_historial.py         # Nuevo: pruebas unitarias e integración (#38)
web/
├── js/
│   ├── historial.js              # Nuevo: vista real de historial, corte y filtros (#39)
│   └── app.js                    # Cambio mínimo: conectar sección «Historial» a historial.js
└── tests/
    └── test_historial_web.py     # Nuevo: pruebas Playwright en 320 px (#39)
```

---

## 4. Módulos y piezas con comportamiento

| Pieza | Responsabilidad | Requisitos |
|---|---|---|
| `backend/app/autenticacion.py` + `main.py` *(ya en `main`)* | Registro, login, logout y sesiones aisladas por cuenta | RF-001–RF-006 |
| `backend/app/historial.py` | `GET /api/historial`, `GET /api/historial/corte`, `GET /api/historial/exportar.csv` (con `America/Mexico_City`, paridad memoria/Postgres, protección CSV y `LimitePorIp`) | RF-005, RF-007–RF-013, RF-017, RF-018 |
| `web/js/historial.js` | Pantalla de historial con corte del día, ahorro 3.5 %, selector de fecha, filtro de estado, refresco al pagar y estados carga/error/vacío (320 px+, sin `innerHTML`) | RF-014–RF-016 |

---

## 5. Contratos

| Contrato | Archivo | Requisitos |
|---|---|---|
| `GET /api/historial`, `GET /api/historial/corte`, `GET /api/historial/exportar.csv` | [contracts/historial-y-corte.md](contracts/historial-y-corte.md) | RF-005, RF-007–RF-013, RF-017, RF-018 |

---

## 6. Modelo de datos

Detalle en [data-model.md](data-model.md). Sin migraciones nuevas: lee `historial_transacciones` y `pagos`.

---

## 7. Estrategia de pruebas

| Requisito | Prueba | Tipo |
|---|---|---|
| RF-001–RF-006 | `backend/tests/test_cuentas.py` *(ya en `main`)* | Integración |
| RF-005, RF-007–RF-010 | `test_historial_filtra_por_fecha_estado_y_aisla_por_negocio` | Integración (backend) |
| RF-011–RF-013 | `test_corte_del_dia_suma_pagos_reales_y_calcula_ahorro_3_5_porciento` | Integración (backend) |
| RF-008, RF-011 | `test_corte_respeta_medianoche_en_hora_de_mexico` | Unitaria (backend, `RelojFalso`) |
| RF-017 | `test_exportar_csv_escapa_formulas_y_filtra_por_negocio` | Integración (backend) |
| RF-014–RF-016 | `test_pantalla_historial_muestra_corte_filtros_y_actualiza_al_pagar` | Integración (web Playwright 320 px) |
| CE-001–CE-004 | Validación manual con 3 cobros incluyendo $0.01 real (`quickstart.md`) | Manual |

---

## 8. Plan de implementación

| Fase | Issue | Quién | Qué | Estado |
|---|---|---|---|---|
| F1 | #24, #30 | Hugo / Miguel | Registro, login, logout y sesiones | Hecha en `main` (PR #167) |
| F2 | #169 | Juan | Vista `historial_transacciones` (`0008`) | Hecha en `main` (PR #175) |
| F3 | #38 | Hugo / Leonel | `backend/app/historial.py` (`GET /api/historial`, `/corte`, `/exportar.csv`) y `test_historial.py` | Implementada; T006 pendiente de cierre por Ruff y PostgreSQL sin configurar |
| F4 | #39 | Miguel / Leonel | `web/js/historial.js` (reemplaza demo) y `test_historial_web.py` | Implementada (T007, T008); falta T009, la validación manual con cobros reales |

---

## 9. Decisiones

### 9.1 Decisiones del plan

| # | Decisión | Por qué | Alternativas descartadas |
|---|---|---|---|
| DP-1 | Leer directo de `historial_transacciones` y `pagos` sin tabla nueva | Única fuente de verdad y cero migraciones adicionales | Tabla materializada separada |
| DP-2 | Día comercial en `America/Mexico_City` con `zoneinfo` | Evita que cobros nocturnos en México caigan al día siguiente en UTC | Cortes en UTC |
| DP-3 | Router dedicado `backend/app/historial.py` y módulo `web/js/historial.js` | Mantiene `main.py` y `app.js` desacoplados | Agregar lógica en `main.py` y `vistas.js` |

### 9.2 Decisiones de requisitos (2026-12-09)

- `E-1`: Zona horaria `America/Mexico_City` para el corte del día.
- `E-2`: El corte suma siempre los montos realmente recibidos en pagos confirmados.
- `P-1`: Mostrar ahorro estimado del 3.5 % frente a terminal de tarjeta.

### 9.3 Revisión QA del plan

*(Opcional si el dueño decide correr `/qa-spec 006 plan`.)*

---

## 10. Seguridad

- **Aislamiento:** todas las consultas filtran por `negocio_id == cuenta.id` (`401` sin sesión).
- **Entradas:** validación estricta de `fecha` (`AAAA-MM-DD`), `estado` (enum cerrado) y `limite` (1–100).
- **CSV:** sanitización contra fórmulas (`=`, `+`, `-`, `@`, `\t`, `\r`).
- **Límites:** `LimitePorIp(60, reloj)` y `Cache-Control: no-store`.

---

## 11. Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Divergencia entre modo memoria y PostgreSQL en totales | Pruebas en memoria podrían diferir de Supabase | Probar ambos almacenes con el mismo set de casos en `test_historial.py` |

---

## 12. Seguimiento de complejidad (Complexity Tracking)

Sin excepciones a la constitución.

---

## 13. Aprobación

- [X] Plan aprobado por su dueño antes de ejecutar `tasks.md` (confirmado por el solicitante el 2026-12-09).

---

## 14. Registro de implementación

| # | Fecha | Qué | Por qué | Afecta |
|---|---|---|---|---|
| TK-1 | 2026-12-09 | F1 (#24, #30) y F2 (#169) ya integradas en `main` | Construidas antes de consolidar la spec 006 | `backend/app/autenticacion.py`, `0008_asistente_e_historial.sql` |
| TK-2 | 2026-12-09 | F3 implementada y suite backend validada; cierre de T006 aún pendiente | Registrar el estado verificable sin declarar como exitosos los chequeos bloqueados | `backend/app/historial.py`, `backend/app/main.py`, `backend/tests/test_historial.py` |
| TK-3 | 2026-12-10 | F3 cerrada (T006) y F4 implementada (T007, T008): pantalla real de historial y corte en `web/js/historial.js`, conectada en `app.js` y refrescada al llegar un pago; falta T009 (cobros reales, con autorización de Hugo) | Cerrar #39/#38 sin la validación manual, que no depende del código | `web/js/historial.js`, `web/js/app.js`, `web/tests/test_historial_web.py` |
