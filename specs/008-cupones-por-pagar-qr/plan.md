# Plan: Cupones por pagar con QR (Spec 008)

- **Rama**: `feature/136-spec-008-cupones-por-pagar-qr`
- **Fecha**: 2026-12-09
- **Spec**: [spec.md](spec.md), estado: Aprobada el 2026-12-09 (con `E-1` y `E-2` aplicadas)
- **Estado del plan**: `Borrador`
- **Entrada**: la spec de `specs/008-cupones-por-pagar-qr/spec.md`

---

## 0. Resumen

Se implementa el ciclo completo de **F-09 (Cupones por pagar con QR)** en dos bloques incrementales sobre el esquema `cupones` ya creado en `0001_esquema_inicial.sql`: (1) **Emisión automática y página pública (#128, #129)** mediante la migración aditiva `0009_cupones_por_pago.sql` y el módulo dedicado `backend/app/cupones.py` conectado al oyente `cobros.agregar_oyente` (ya construido en PR #188); y (2) **Canje y cupones manuales (#37)** extendiendo `POST /api/cobros` con `cupon_codigo` calculado en `Decimal` en el servidor, consumiendo el uso del cupón únicamente en la primera transición a *pagado* (Principio II) y bloqueando emisión en cadena (`E-1`) y descuentos >= monto (`E-2`).

### 0.1 Hechos del código y de las fuentes

| # | Hecho | Evidencia |
|---|---|---|
| H-1 | La tabla `cupones` y las columnas `cobros.monto_original` + `cobros.cupon_id` ya existen en PostgreSQL desde la migración inicial. | `supabase/migraciones/0001_esquema_inicial.sql:31-48, 59-60, 73` |
| H-2 | `historial_transacciones` ya expone `(c.cupon_id is not null) as uso_cupon` leyendo desde `cobros_con_estado`. | `supabase/migraciones/0008_asistente_e_historial.sql:76` |
| H-3 | `RepositorioCobros.agregar_oyente` dispara oyentes solo cuando un pago nuevo se persiste en el almacén. | `backend/app/cobros.py:460-465` |
| H-4 | La emisión automática, `promociones_cupon`, página pública HTML/JSON y pruebas base ya fueron implementadas en #128 (PR #188). | PR #188 (`backend/app/cupones.py`, `supabase/migraciones/0009_cupones_por_pago.sql`) |

---

## 1. Contexto técnico (Technical Context)

- **Lenguaje y versión**: Python 3.11+ (backend), HTML/CSS sin framework para la página pública del cupón.
- **Dependencias principales**: FastAPI, `pydantic`, `psycopg`/`psycopg_pool`, `standardwebhooks` (cero librerías nuevas; Principio IX).
- **Almacenamiento**: `AlmacenCuponesEnMemoria` (dev/pruebas) y `AlmacenCuponesPostgres` sobre Supabase PostgreSQL (`0001` + `0009`).
- **Pruebas**: `pytest` con `RelojFalso` y pey simulado (`backend/tests/test_cupones.py`).
- **Plataforma de destino**: Backend FastAPI en proceso único tras Tailscale Funnel (HTTPS) + navegador móvil (320 px+) del cliente al escanear el cupón.
- **Tipo de proyecto**: Servicio web REST + página pública HTML ligera.
- **Metas de rendimiento**: Validación de cupón y creación de QR `< 3 s`; consulta de página pública `< 300 ms`.
- **Restricciones**: Un solo proceso, secretos solo en backend, sin datos personales del cliente (`RF-007`), sin modificar `cobros_con_estado`.
- **Escala**: Decenas de cupones emitidos/canjeados por día por negocio en la demo pública; límite 30 consultas/min por IP en rutas públicas.

---

## 2. Verificación de la constitución (Constitution Check)

*Puerta de paso: evaluada antes de Fase 0 y reconfirmada tras Fase 1 (sin excepciones).*

| Principio de la constitución | Cómo lo cumple este plan | Estado |
|---|---|---|
| I. El pago se confirma en el servidor | Tanto la emisión del cupón (#128) como el consumo de su uso (#37) dependen exclusivamente de la confirmación real en el servidor. | Cumple |
| II. Una orden nunca se ejecuta dos veces | Candado por cobro + índice único `cupones_un_cupon_por_cobro` evitan doble emisión; `UPDATE ... WHERE usos < usos_maximos` en `pago.numero == 1` evita doble consumo. | Cumple |
| III. Los secretos nunca salen del backend | La página pública `/cupon/{token}` y los endpoints de cupones no tocan credenciales de pey ni datos sensibles. | Cumple |
| IV. Alcance anclado y trabajo documentado | Cubre exactamente #128, #129 y #37 con contratos explícitos y trazabilidad completa de `RF-001`–`RF-020`. | Cumple |
| V. Pruebas primero, en todo | Pruebas en español con `RelojFalso` y pey simulado antes de implementar cada bloque; cobro real de $0.01 con autorización de Hugo. | Cumple |
| VI. CoDi real, reacción real | Validación de punta a punta en `quickstart.md` con cobro real de $0.01. | Cumple |
| VII. Pensado para el mostrador | Página pública legible desde 320 px con código en grande; mensajes de error claros en español al canjear. | Cumple |
| VIII. Un pago no prueba identidad ni entrega | Cupones anónimos (`RF-007`); pagos tardíos, montos distintos, devoluciones y concurrencia cubiertos en §4 de `spec.md`. | Cumple |
| IX. Lo más simple que gane la demo | Reutiliza tabla `cupones` y columnas de `cobros` existentes desde `0001`; cero librerías nuevas. | Cumple |
| X. Si no se ve, no existe | Logs con `cobro.id` y `codigo` al emitir o canjear, sin secretos ni datos bancarios. | Cumple |

---

## 3. Estructura del proyecto (Project Structure)

### 3.1 Documentación de esta funcionalidad

```text
specs/008-cupones-por-pagar-qr/
├── spec.md                         # Qué y por qué (aprobada con E-1 y E-2)
├── plan.md                         # Este archivo (/speckit-plan)
├── research.md                     # Fase 0: decisiones investigadas
├── data-model.md                   # Fase 1: promociones_cupon, cupones y estados
├── contracts/
│   ├── promocion-y-cupones.md      # Endpoints autenticados del negocio
│   ├── pagina-publica-cupon.md     # API JSON y página HTML pública
│   └── canje-en-cobro.md           # Extensión cupon_codigo en POST /api/cobros (#37)
├── quickstart.md                   # Fase 1: guía de validación
└── checklists/
    └── requirements.md             # Checklist de calidad (16/16)
```

### 3.2 Código fuente (raíz del repositorio)

```text
supabase/
└── migraciones/
    └── 0009_cupones_por_pago.sql   # promociones_cupon + cobro_origen_id + token_publico
backend/
├── app/
│   ├── cupones.py                  # Módulo, AlmacenCupones, ServicioCupones y APIRouter
│   ├── main.py                     # Registro incluir_cupones + cupon_codigo en POST /api/cobros (#37)
│   ├── cobros.py                   # Campos opcionales monto_original y cupon_id en Cobro (#37)
│   └── origen.py                   # OrigenEnPosts en PUT /api/cupones/promocion y POST /api/cupones
└── tests/
    └── test_cupones.py             # Pruebas de promoción, emisión, página pública y canje
```

**Decisión de estructura**: Mantener todo el dominio de cupones aislado en `backend/app/cupones.py`, tocando solo los puntos mínimos de integración en `main.py`, `cobros.py` y `origen.py`.

---

## 4. Módulos y piezas con comportamiento

| Pieza | Responsabilidad | Requisitos |
|---|---|---|
| `supabase/migraciones/0009_cupones_por_pago.sql` | Tabla `promociones_cupon` + columnas e índices únicos en `cupones` | RF-001, RF-005, RF-009 |
| `backend/app/cupones.py` (`AlmacenCupones`, `ServicioCupones`) | Promoción, emisión única al pagar, validación/cálculo de descuento, consumo de uso y cupones manuales | RF-001–RF-020 |
| `backend/app/cupones.py` (página pública) | `GET /api/cupones/publico/{token}` y `GET /cupon/{token}` con `html.escape`, CSP y `LimitePorIp` | RF-007, RF-009–RF-012 |
| `backend/app/main.py` (`POST /api/cobros`) | Aceptar `cupon_codigo` opcional, aplicar descuento vía `ServicioCupones`, crear QR por `monto_final` y guardar `monto_original` + `cupon_id` | RF-013–RF-018 |

---

## 5. Contratos

| Contrato | Archivo | Requisitos |
|---|---|---|
| Promoción, listado y cupones manuales | [contracts/promocion-y-cupones.md](contracts/promocion-y-cupones.md) | RF-001–RF-005, RF-019, RF-020 |
| Página y consulta pública del cupón | [contracts/pagina-publica-cupon.md](contracts/pagina-publica-cupon.md) | RF-007, RF-009–RF-012 |
| Canje de cupón en `POST /api/cobros` (#37) | [contracts/canje-en-cobro.md](contracts/canje-en-cobro.md) | RF-003, RF-008, RF-013–RF-018 |

---

## 6. Modelo de datos

Detalle completo en [data-model.md](data-model.md). En resumen: `promociones_cupon` (1 por negocio) + `cupones` (`0001` extendida con `cobro_origen_id` y `token_publico`) + `cobros.monto_original` y `cobros.cupon_id` (ya presentes en `0001`).

---

## 7. Estrategia de pruebas

| Requisito | Prueba | Tipo |
|---|---|---|
| RF-001, RF-002 | `test_configurar_y_consultar_promocion_del_negocio` | Integración *(hecha en #128)* |
| RF-004, RF-005, RF-009–RF-012 | `test_emitir_cupon_una_sola_vez_al_pagar_qr_y_mostrar_pagina_publica` | Integración *(hecha en #128)* |
| RF-006 | `test_no_emite_cupon_si_promocion_inactiva_o_monto_menor_al_minimo` | Integración *(hecha en #128)* |
| RF-003 | `test_aislamiento_entre_negocios_en_cupones` | Integración *(hecha en #128)* |
| RF-008, RF-013–RF-018 | `test_canje_reduce_monto_consume_uso_al_pagar_y_bloquea_encadenamiento` | Integración *(pendiente en #37)* |
| RF-014, RF-015, RF-016 | `test_rechaza_cupon_vencido_agotado_ajeno_monto_libre_o_descuento_excesivo` | Integración *(pendiente en #37)* |
| RF-019, RF-020 | `test_crear_y_listar_cupones_manuales_del_negocio` | Integración *(pendiente en #37)* |
| CE-001, CE-003 | Validación manual con $0.01 real (`quickstart.md`) | Manual |

---

## 8. Plan de implementación

| Fase | Issue | Quién | Qué | Estado |
|---|---|---|---|---|
| F1 | #128 (N-13) | Leonel / Juan | Migración `0009`, promoción, emisión única por pago QR, página pública y pruebas | Hecha en PR #188 |
| F2 | #129 (N-14) | Miguel | Enseñar QR del cupón en la pantalla tras «Pago recibido» | Cerrado |
| F3 | #37 | Juan / Leonel | Canje en `POST /api/cobros` (`cupon_codigo`, `monto_original`, `cupon_id`), consumo al pagar, no encadenamiento (`RF-008`) y CRUD de cupones manuales | Pendiente |
| F4 | #128, #37 | Hugo + equipo | Prueba manual con $0.01 real en demo pública (`quickstart.md`) | Pendiente |

---

## 9. Decisiones

### 9.1 Decisiones del plan

| # | Decisión | Por qué | Alternativas descartadas |
|---|---|---|---|
| DP-1 | Reutilizar `cupones` de `0001` + extensión aditiva `0009` | Mantiene compatibilidad con `historial_transacciones` y evita tocar `cobros_con_estado` | Tabla duplicada `cupones_emitidos` |
| DP-2 | Emisión y consumo en oyente `RepositorioCobros.agregar_oyente` (`pago.numero == 1`) | Cumple Principio II (ni crear ni cancelar consumen uso; reenvíos no duplican) | Descontar uso al crear QR |
| DP-3 | Descuento calculado en servidor con `Decimal` y rechazo `422` si `monto_final <= 0` | Cumple `E-2` y evita cobros inválidos en CoDi | Cálculo en cliente o cobro simbólico de $0.01 |

### 9.2 Decisiones de requisitos (2026-12-09)

- `E-1`: Un cobro creado con cupón aplicado no emite otro cupón en cadena (`RF-008`).
- `E-2`: Si el descuento de un cupón de monto fijo es >= monto de compra, se rechaza con mensaje claro (`RF-016`).

### 9.3 Revisión QA del plan

*(Opcional: pendiente si el dueño decide correr `/qa-spec 008 plan`.)*

---

## 10. Seguridad

- **Secretos:** nunca salen del backend.
- **Webhooks:** firma `standardwebhooks` y deduplicación intactas; el fallo de un oyente nunca revierte ni pierde un pago.
- **Entradas:** validación estricta en Pydantic (`tipo`, `valor`, `vigencia_dias`, `monto_minimo`, `mensaje`, `codigo`).
- **Rutas públicas:** `token_publico` de 192 bits, `LimitePorIp(30, reloj)`, `html.escape`, CSP `default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'` y cero datos personales.

---

## 11. Riesgos

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Concurrencia entre dos cobros que usan el mismo cupón de 1 uso | Podría superar `usos_maximos` | `UPDATE cupones SET usos = usos + 1 WHERE id = %s AND (usos_maximos IS NULL OR usos < usos_maximos)` + candado por cupón; el pago real nunca se pierde |
| Conflicto de numeración de migraciones (`0009` en 008 vs 009) | Dos PRs con prefijo `0009_` | Renombrar la segunda migración que entre a `main` a `0010_` antes de unir |

---

## 12. Seguimiento de complejidad (Complexity Tracking)

Sin excepciones a la constitución.

---

## 13. Aprobación

- [ ] Plan aprobado por su dueño antes de iniciar `tasks.md` o implementación de #37.

---

## 14. Registro de implementación

| # | Fecha | Qué | Por qué | Afecta |
|---|---|---|---|---|
| TK-1 | 2026-12-09 | F1 (emisión automática, promoción y página pública) ya implementada y en revisión en PR #188 | Se construyó N-13 (#128) antes de redactar la spec 008 | `backend/app/cupones.py`, `supabase/migraciones/0009_cupones_por_pago.sql` |
