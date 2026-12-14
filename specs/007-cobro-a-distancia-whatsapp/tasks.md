# Tasks: Cobro a distancia y cobro por WhatsApp (cortes 1 y 2)

- **Spec**: [spec.md](spec.md), estado: Aprobada el 2026-12-06 (`E-1` a `E-5`, `QA-1` a `QA-7`; `C-19` aplicado)
- **Plan**: [plan.md](plan.md), estado: Aprobado el 2026-12-06 (`DP-1` a `DP-16`, `QP-1` a `QP-9`)
- **Fecha**: 2026-12-06
- **Estado**: `Aprobado` el 2026-12-06 por Hugo, después de la QA de tasks (`QT-1` a `QT-5`, aplicadas con sus erratas). Lo redactó Claude el 2026-12-06. F1 terminada (Codex, 2026-12-06). F2 terminada (Codex, 2026-12-06). F3 terminada (Codex, 2026-12-07). F4 cerrada el 2026-12-08 sin el pago real de push y enlace (TK-12, TK-14). Pendiente la revisión de Juan de la migración `0007`. F5 terminada el 2026-12-08 (Codex T042 a T050; Claude TK-16 y C-20 con T063; Hugo y Claude T064 y T051, TK-17 y TK-18). El 2026-12-09, al unir `main`, F5 pasó a español e inglés (TK-19). F6 terminada (Codex, 2026-12-09).
- **Entrada**: los documentos de `specs/007-cobro-a-distancia-whatsapp/`: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/` y `quickstart.md`

> **Notas para los comandos de spec-kit.**
> - Cada tarea sigue el formato obligatorio `- [ ] T001 [P] [US1] Descripción con ruta del archivo`.
> - `/speckit-implement` la marca como `[X]` al terminarla.
> - Los detalles van como sub-puntos sangrados debajo de la tarea.
> - `[P]` = se puede hacer en paralelo (otros archivos, sin dependencias pendientes).
> - `[US1]`, `[US2]` y `[US3]` = Historias 1, 2 y 3 de la spec. F0, F1 y FN son base común o cierre y sus tareas no llevan historia. Las Historias 4 a 6 (corte 3) no tienen tareas aquí (plan, DP-12).
> - Las casillas van siempre en listas, nunca en tablas (en las tablas no se ven).
> - Todas las rutas son relativas a la raíz del repositorio. Los comandos se corren desde la raíz, salvo que la tarea diga otra cosa.
> - Las fases siguen el plan (`plan.md §8`, con las fechas de QP-8): `F1` a `F4` son el **corte 1** (cobro a distancia) y `F5` a `F7` el **corte 2** (WhatsApp). El corte 3 se agrega como fases nuevas solo cuando F7 cierre.

---

## Reglas de ejecución

1. **Las fases van en el orden del grafo de dependencias.** Cada fase la hace una sola persona o agente: Grok por defecto, o Claude, Codex o Gemini si Hugo lo decide. Claude revisa cada fase. Al empezar se anota en **Estado** (`"F1 en curso (Grok)"`) y al cerrar también (`"F1 terminada (Grok, AAAA-MM-DD)"`).
2. **Pruebas primero (principio V).** Se escriben las pruebas, se ven fallar por la razón esperada y después se implementa.
3. **Solo se hace la tarea pedida.** Nada de funciones sorpresa, retoques cosméticos ni refactorizaciones fuera de la tarea. El corte 3 (asistente, #47, #169) queda fuera.
4. **Si el código obliga a cambiar algo**, se anota en el *Registro de implementación* del plan (`plan.md §14`) como `TK-n`. Si toca una spec aprobada, se presenta como cambio `C-n` (**el siguiente libre es `C-21`**), que Hugo aprueba por separado.
5. **Una fase cierra con tres cosas:**
   - todo en verde:
     - backend: `uv run --directory backend pytest -q`, `uv run --directory backend ruff check .` y `uv run --directory backend ruff format --check .`;
     - web: `uv run --directory backend pytest ../web -q`;
     - estilo del Python de las pruebas de la web: `uv run --directory backend ruff check --config pyproject.toml ../web` y `uv run --directory backend ruff format --config pyproject.toml --check ../web`;
     - PostgreSQL desechable (en F1, F5 y FN, o en CI): `PRUEBAS_DATABASE_URL="postgresql://postgres:postgres@127.0.0.1:5432/pago_facil_prueba" uv run --directory backend pytest tests/test_migraciones_postgres.py tests/test_esquema_postgres.py tests/test_almacen.py -q`;
   - su sección en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`;
   - el mensaje de commit sugerido, con formato `tipo(007): descripción en español`.
   - El commit, el push, las ramas y el pull request los hace Hugo o el dueño de la rama. Los agentes usan Git solo en lectura. Cada PR usa `.github/pull_request_template.md`.
6. **Ninguna prueba automática llama al pey real ni a Meta real, ni espera tiempo real.** Usan `PeySimulado` (`backend/tests/conftest.py`), un Meta simulado con `httpx.MockTransport`, `RelojFalso` (`backend/app/reloj.py`), `AlmacenEnMemoria`, PostgreSQL desechable y `web/tests/servidor_simulado.py`. Los secretos de Meta de las pruebas los inventa la propia prueba. Las pruebas de pantalla corren en Chromium (`Pixel 7`) y WebKit (`iPhone 13`).
7. **Dinero real**: solo cobros de `$0.01`, solo a celulares del equipo y únicamente en F4 (`T037`, `T038`) y F7 (`T057`), con la autorización de Hugo en ese momento. Los topes (CE-011) se prueban con pey simulado.
8. **Secretos**: nadie lee, imprime, cita ni pega `PEY_API_KEY`, `PEY_WEBHOOK_SECRET`, `DATABASE_URL`, `WHATSAPP_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN` ni el contenido de `backend/.env` o `backend/.env.demo`. Para saber si están puestos se usa `GET /salud`. Los celulares completos tampoco se escriben en registros, guías ni PR: solo los últimos 4 dígitos.

---

## Reparto

| Fase | Issue · corte | Fecha meta | Quién la hace | Quién la revisa |
|---|---|---|---|---|
| F0 Trámites con Meta y CoDi | `#46` · C2 | dom 6 – lun 7 dic | Hugo | — |
| F1 Migración `0007`, modelo, almacén, cliente de pey y webhook | `#36` · C1 | lun 7 dic | Grok (dueño humano: Hugo; migración: Juan) | Claude; Juan revisa la migración |
| F2 Rutas del cobro al celular, enlace, topes y páginas de regreso | `#36` · C1 · Historia 1 | lun 7 – mar 8 dic | Grok (Hugo) | Claude |
| F3 Cobro al celular en la web | `#36` · C1 · Historia 1 | lun 7 – mar 8 dic (en paralelo con F2, con sus contratos) | Grok (Miguel; Leonel de respaldo) | Claude |
| F4 Cierre del corte 1 con $0.01 real | `#36` · C1 | mié 9 dic, mañana | Hugo · Juan (QA) | Hugo (pagos reales) |
| F5 WhatsApp en el servidor | `#46`, `#48` · C2 · Historias 2 y 3 | mié 9 – jue 10 dic | Grok (Hugo) | Claude |
| F6 WhatsApp en la web | `#48` · C2 · Historia 3 | mié 9 – jue 10 dic (en paralelo con F5, con sus contratos) | Grok (Miguel; Leonel de respaldo) | Claude |
| F7 Cierre del corte 2 con $0.01 real | `#46` · C2 | jue 10 dic, noche | Hugo · Juan (QA) | Hugo (pagos reales) |
| FN Cierre de la spec | 007 | vie 11 – sáb 12 dic | Hugo | Claude; Juan y Leonel |

El viernes 11 también es para el video (#54) y los ajustes (QP-8). Si C2 no cierra el jueves 10, el video muestra C1 y FN escribe C2 como limitación.

**Ramas y etiquetas (`plan.md §8.1`):**

| Issue | Fases | Rama | Etiqueta en el PR | Base y orden |
|---|---|---|---|---|
| `#135` | Spec, plan y `tasks.md` | `feature/135-spec-007-cobro-a-distancia-whatsapp` | `Closes #135` | Sale de `main` y se une primero |
| `#36` | F1, F2 y F3 (C1) | `feature/36-cobro-a-distancia` | `Closes #36` (al cerrar F4) | Sale de `main` tras unir `#135`. Juan revisa la migración `0007` |
| `#46` | F5 y F6 (C2) | `feature/46-canal-whatsapp` | `Refs #46` y `Refs #48` (al cerrar F7; TK-26) | Sale de `main` tras unir `#36` |
| — | FN | `docs/007-cierre-fn` | — | Tras F7, o tras F4 si C2 no llega |

---

## Dependencias externas

| Dependencia | Dueño | Qué bloquea | Estado |
|---|---|---|---|
| `uv sync --directory backend --locked` en la copia local | Quien implementa | Correr las pruebas desde F1 | Pendiente en cada copia |
| Celular del equipo con CoDi registrado en la app de su banco | Hugo (`T003`) | `T037`, `T057` (CE-001, CE-004) | Pendiente |
| Webhook de pey apuntando a `https://<túnel>/webhooks/pey` | Hugo | Avisos reales (F4) | Listo desde la spec 001; no se cambia |
| `WEB_ORIGIN` de la demo con la dirección HTTPS del túnel primero | Hugo | El enlace de respaldo real (`T038`) | Por confirmar en F4 |
| Copia exportada de la base de la demo antes de aplicar `0007` (spec 003, RF-051) | Hugo | Migrar la demo (`T035`) | Pendiente |
| App de Meta, número de prueba, teléfonos registrados y token permanente | Hugo (`T001`) | F5 en real (`T051`), F7 | Pendiente |
| Las tres plantillas aprobadas por Meta | Hugo (`T002`) | Aviso fuera de la ventana en F7 | Pendiente (plan B: el cliente escribe "hola" antes) |
| Autorización de Hugo para cada cobro de $0.01 | Hugo | `T037`, `T038`, `T057` | Al ejecutar |
| PostgreSQL 17 desechable en local (`PRUEBAS_DATABASE_URL`) | Quien implementa | Pruebas SQL y de almacén en local (en CI siempre corren) | Opcional en local |
| Avisar a jesusvasquezjr3 que la #169 usa la migración `0008` (DP-4) | Hugo | Que no haya dos `0007` | Pendiente |

---

## Formato de cada tarea

```text
- [ ] T001 [P] [US1] Descripción con la ruta exacta del archivo
  - **RF**: RF-001, RF-002
  - **Dep.**: T000 (o "ninguna")
  - **Hecho cuando**: criterio verificable (prueba que pasa, comando y salida esperada)
```

---

## Fase 0 (F0): Trámites con Meta y CoDi (`#46`, C2 · dom 6 – lun 7 dic)

**Propósito**: que los trámites lentos de Meta corran en paralelo con todo el corte 1. Lo hace Hugo a mano; ningún agente lo hace por él.

**Prueba independiente**: el panel de Meta muestra la app, el número de prueba, los teléfonos registrados, el token permanente y las tres plantillas enviadas; la app del banco del celular de prueba muestra CoDi activo.

- [x] T001 Crear la app de Meta con WhatsApp Cloud API, registrar los teléfonos del equipo y poner las 4 variables en `backend/.env`
  - Portafolio comercial gratuito de Meta (no hace falta WhatsApp Business ni verificar la empresa, QP-7).
  - Destinatarios de prueba: solo teléfonos del equipo, máximo 5.
  - Usuario del sistema administrador con permiso `whatsapp_business_messaging` y **token permanente** (no el temporal de la pantalla de prueba, que vence a las 24 horas). Si Meta no deja crearlo sin verificar la empresa, se anota como `TK-n` y se usa el temporal renovado a mano del 10 al 14.
  - `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN` (lo inventa Hugo) y `WHATSAPP_APP_SECRET` solo en `backend/.env` y `backend/.env.demo`. Nadie los imprime.
  - **RF**: RF-053 (prerrequisito de RF-011 a RF-027)
  - **Dep.**: ninguna
  - **Hecho cuando**: Hugo confirma en la sección F0 de la guía de verificación, sin valores, que las 4 variables están puestas y el token es permanente.
- [x] T002 [P] Pedir a Meta las tres plantillas de utilidad en `es_MX` con los textos de `research.md` R-6
  - `aviso_de_cobro`: «Hola, {{1}} te envió un cobro de {{2}} por {{3}}. Acéptalo en la app de tu banco, en CoDi.»
  - `enlace_de_pago`: «Hola, {{1}} te envió un enlace para pagar {{2}} por {{3}}: {{4}} ¡Gracias!» (QP-6)
  - `pago_confirmado`: «✅ Recibimos tu pago de {{1}} en {{2}}. ¡Gracias!»
  - **RF**: RF-022, RF-024, RF-063
  - **Dep.**: T001
  - **Hecho cuando**: las tres aparecen en el panel de Meta como enviadas o aprobadas; su estado queda en la guía de F0.
- [x] T003 [P] Confirmar que un celular del equipo tiene CoDi registrado en la app de su banco (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - Si el banco no muestra CoDi o los cobros por notificación, se prueba con otro banco del equipo (riesgo en `plan.md §11`).
  - **RF**: CE-001, CE-004 (prerrequisito)
  - **Dep.**: ninguna
  - **Hecho cuando**: la guía de F0 dice qué banco se usa y los últimos 4 dígitos del celular.
- [x] T004 Escribir la sección F0 de `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`
  - Estado de T001 a T003, sin secretos ni celulares completos.
  - La prueba de humo del webhook de Meta por el Funnel (plan, F0) necesita la ruta de verificación del servidor, así que se hace en `T051`, en cuanto la ruta existe.
  - **RF**: —
  - **Dep.**: T001, T002, T003
  - **Hecho cuando**: la sección existe y Hugo la revisó.

---

## Fase 1 (F1): Migración `0007`, modelo, almacén, cliente de pey y webhook (`#36`, C1 · lun 7 dic)

**Propósito**: dejar la base que necesitan las Historias 1 y 3: la migración, los campos nuevos del cobro y del pago, el plan de la cuenta, los métodos del almacén, las llamadas nuevas a pey y **el webhook de pey con los dos eventos nuevos antes de cualquier push real** (DP-6).

**Prueba independiente**: con `PeySimulado` y `AlmacenEnMemoria` (y PostgreSQL desechable), un cobro al celular se guarda con sus campos, su objeto público no trae el celular completo, y un aviso firmado de push o de enlace pagado registra el pago una sola vez, con su método y su monto base.

**⚠️ F2 no empieza antes de cerrar esta fase. F3 puede empezar con los contratos.**

### Pruebas de F1 (primero, deben fallar antes de implementar)

- [X] T005 [P] Pruebas de la migración `0007` en `backend/tests/test_migraciones_postgres.py` y `backend/tests/test_esquema_postgres.py`
  - La `0007` se aplica sobre `0001` a `0006` y el comando de migraciones la lista.
  - `cobros` tiene `canal text not null default 'qr'`, `celular char(10)`, `pn_transaccion_id text`, `enlace_id text`, `enlace_url text`, `avisar_whatsapp boolean not null default false`, `whatsapp_aviso text`, `whatsapp_confirmacion text`, `whatsapp_aviso_id text` y `whatsapp_confirmacion_id text`; los cobros existentes quedan con `canal = 'qr'`.
  - Restricciones de `data-model.md §1`, cada una con un `insert` que falla: `canal in ('qr', 'celular')`; `celular ~ '^[0-9]{10}$'`; un cobro `'celular'` exige `celular`, `monto` y `expira_en`; un cobro `'qr'` no admite `celular`, `pn_transaccion_id` ni `enlace_id`; `whatsapp_aviso in ('pendiente', 'enviado', 'no_llego')`; `whatsapp_confirmacion in ('enviado', 'no_llego')`; `pn_transaccion_id` y `enlace_id` únicos.
  - Índices `cobros_celular_por_fecha`, `cobros_por_whatsapp_aviso` y `cobros_por_whatsapp_confirmacion` (únicos parciales).
  - `pagos.metodo` admite `null`, `'CODI'` y `'CARD'`, y nada más.
  - `contactos_whatsapp (celular char(10) primary key, ultimo_mensaje_en timestamptz not null)` con `check (celular ~ '^[0-9]{10}$')`, RLS activa y sin permisos para `anon` ni `authenticated`.
  - La vista `cobros_con_estado` trae las columnas nuevas y `pagado_dos_veces` (`canal = 'celular'` y 2 pagos o más); el estado se calcula igual que antes.
  - **RF**: RF-005, RF-016, RF-060, RF-061, RF-082
  - **Dep.**: ninguna
  - **Hecho cuando**: las pruebas existen y fallan (o se saltan sin `PRUEBAS_DATABASE_URL`) porque la `0007` no existe.
- [X] T006 [P] Pruebas del modelo en `backend/tests/test_modelo.py`
  - `test_un_cobro_al_celular_publico_trae_los_ultimos_4_y_no_el_celular`: `publico()` trae `canal`, `celular_ultimos4`, `enlace_url`, `pagado_dos_veces` y `whatsapp`, y ningún valor del objeto contiene los 10 dígitos.
  - `test_un_cobro_con_qr_publico_trae_canal_qr_y_celular_ultimos4_nulo`.
  - `test_pagado_dos_veces_solo_en_cobros_al_celular_con_dos_pagos`.
  - `test_whatsapp_es_nulo_si_no_se_pidio_aviso` y su forma `{"aviso": …, "confirmacion": …}` cuando sí; nunca trae `whatsapp_aviso_id` ni `whatsapp_confirmacion_id`.
  - `test_un_pago_sin_metodo_se_publica_como_codi` y `test_un_pago_con_tarjeta_se_publica_como_card`.
  - `test_una_cuenta_sin_plan_es_gratis` (`Cuenta.plan`).
  - **RF**: RF-009, RF-010, RF-060, RF-061, RF-070, RF-080, RF-083
  - **Dep.**: ninguna
  - **Hecho cuando**: las pruebas existen y fallan porque faltan los campos.
- [X] T007 [P] Pruebas del almacén para el corte 1 en `backend/tests/test_almacen.py` (parametrizadas en memoria y Postgres)
  - Guardar y recuperar un cobro al celular con todos sus campos (también con `cargar_por_id`).
  - `cargar_por_pn_transaccion`, `cargar_por_enlace` (por `enlace_id`) y la búsqueda por id para el respaldo del aviso (DP-14).
  - `vincular_push(cobro, transaccion_id)` y `vincular_enlace(cobro, enlace_id, enlace_url)`; el segundo enlace del mismo cobro no se guarda.
  - `cancelar_dudoso(cobro, ahora)`: deja `cancelado_en` sin `pn_transaccion_id` (DP-2).
  - `contar_al_celular_desde(negocio_id, desde)` y `contar_celular_desde(celular, desde)`: solo `canal = 'celular'`, con los cancelados incluidos y los descartados fuera.
  - Un pago guarda y recupera `metodo`.
  - `Cuenta` cargada desde la base trae `plan` (`'gratis'` por defecto; `'premium'` si se cambia a mano).
  - **RF**: RF-005, RF-056, RF-060, RF-068, RF-070, RF-071
  - **Dep.**: ninguna
  - **Hecho cuando**: las pruebas existen y fallan porque faltan los métodos.
- [X] T008 [P] Pruebas del cliente de pey en `backend/tests/test_pey_a_distancia.py` (nuevo), con `PeySimulado` ampliado en `backend/tests/conftest.py`
  - `PeySimulado` aprende `POST /codi/pn`, `POST /payment-link/create`, `GET /transaction/{id}` y `GET /payment-link/{id}`, con respuestas programables y errores 400, 429, 500, 503 y tiempo agotado.
  - `test_crear_push_manda_monto_celular_concepto_duracion_numref_y_metadata`: cuerpo `amount`, `phoneNumber` (10 dígitos), `concept`, `expiration`, `numRef` y `metadata: {"cobro_id": …}`; devuelve `transactionId`.
  - `test_un_400_del_push_es_rechazo_seguro` y `test_tiempo_agotado_o_500_del_push_es_respuesta_dudosa` (`ErrorPey` con `estado` 400 frente a `estado` 0 por `"sin conexión"` o 500, QP-1).
  - `test_crear_enlace_va_sin_propina_un_solo_pago_y_con_paginas_de_regreso`: `hasTip: false`, `isMultiplePayments: false`, `clientReferenceId` = id del cobro, `metadata` con `cobro_id` y `concepto` (C-19), `successUrl` y `backUrl` del primer origen de `WEB_ORIGIN`; devuelve `id` y `url`.
  - `test_pagos_del_cobro_al_celular_consulta_la_transaccion_y_el_enlace`: un `PAID` de cada uno da dos `PagoPey` con método y monto base; `PENDING` no da pagos; un cobro QR sigue usando `pagos_del_qr`.
  - **RF**: RF-001, RF-002, RF-007, RF-008, RF-059, RF-060, RF-074, RF-075, RF-076
  - **Dep.**: ninguna
  - **Hecho cuando**: las pruebas existen y fallan porque faltan los métodos del cliente.
- [X] T009 [P] Pruebas del webhook de pey con los eventos nuevos en `backend/tests/test_aviso_pey_a_distancia.py` (nuevo)
  - `test_el_aviso_de_un_push_pagado_registra_el_pago_una_vez` (reenvío con otro `webhook-id`: un solo pago).
  - `test_un_aviso_de_push_que_llega_antes_que_la_respuesta_encuentra_el_cobro`: usa el **ejemplo exacto** de la documentación de pey (`metadata.externalMetadata.cobro_id`, QP-2).
  - `test_el_pago_de_un_push_dudoso_entra_como_pago_tardio`: cobro cancelado sin `pn_transaccion_id` se encuentra por `externalMetadata` y queda pagado (QP-1).
  - `test_el_enlace_pagado_registra_cada_transaccion_con_metodo_monto_base_y_hora` (`pagado_en` de `transactions[].datePaid`).
  - `test_el_aviso_del_enlace_en_proceso_o_parcial_no_cambia_el_cobro`.
  - `test_un_pago_del_enlace_despues_de_vencer_se_registra_como_tardio` y lo mismo después de cancelar.
  - `test_pagar_push_y_enlace_marca_pagado_dos_veces`.
  - `test_el_pago_con_comision_se_compara_con_el_monto_base` (monto 100, base 100, `amount` 103.50: no es monto distinto).
  - `test_un_aviso_de_cobro_desconocido_responde_200_y_se_marca_visto`; `test_un_aviso_de_pago_sin_transaction_id_se_rechaza_con_400`.
  - `test_un_aviso_de_push_con_la_base_caida_se_reintenta`: 503 y la cola de reintentos lo procesa después.
  - `test_el_pago_de_un_push_avisa_al_dispositivo_del_dueno` (QP-3): el cobro con `dispositivo_hash` dispara el notificador de la spec 005.
  - `test_los_registros_del_aviso_no_traen_el_celular_completo` (`caplog`).
  - Agregadas en la revisión de F1 (TK-4): `test_un_aviso_del_enlace_con_monto_invalido_responde_400`, `test_la_referencia_del_push_solo_encuentra_un_cobro_al_celular_sin_push` (ni un QR ni un cobro con otro push) y `test_una_referencia_que_no_coincide_advierte_y_registra_en_el_cobro_de_pey`.
  - **RF**: RF-006, RF-007, RF-054, RF-060, RF-061, RF-074, RF-075, RF-076, RF-079
  - **Dep.**: T008 (usa los ayudantes de `conftest.py`)
  - **Hecho cuando**: las pruebas existen y fallan porque el webhook ignora los eventos nuevos.
- [X] T010 [P] Pruebas de la consulta de respaldo y la conciliación por canal en `backend/tests/test_respaldo.py` y `backend/tests/test_conciliacion.py`
  - `test_la_consulta_de_respaldo_encuentra_el_push_pagado` y `test_la_consulta_de_respaldo_encuentra_el_enlace_pagado`.
  - `test_la_conciliacion_de_un_cobro_al_celular_usa_pagos_del_cobro`.
  - Las pruebas existentes del QR siguen pasando sin cambios.
  - **RF**: RF-007
  - **Dep.**: T008
  - **Hecho cuando**: las pruebas nuevas existen y fallan porque `respaldo.py` y `tareas.py` solo llaman a `pagos_del_qr`.

### Implementación de F1

- [X] T011 Escribir `supabase/migraciones/0007_cobro_a_distancia.sql`
  - Todo lo de `data-model.md` §1 a §7, en este orden: columnas y restricciones de `cobros`, índices, `pagos.metodo`, `contactos_whatsapp`, `drop view` y `create view cobros_con_estado` con `pagado_dos_veces` (como la `0005`, H-5), RLS y `revoke`.
  - Comentarios en español con el porqué (DP-2, DP-11, QA-6).
  - **RF**: RF-005, RF-016, RF-060, RF-061, RF-082
  - **Dep.**: T005
  - **Hecho cuando**: T005 pasa con PostgreSQL desechable y Juan revisó la migración.
  - **Avance (2026-12-06)**: 48 pruebas de migración y esquema en PostgreSQL 17 desechable. Pendiente la revisión de Juan.
- [X] T012 Agregar los campos nuevos de `Cobro` y `Pago` y su `publico()` en `backend/app/cobros.py`
  - `Cobro`: `canal`, `celular`, `pn_transaccion_id`, `enlace_id`, `enlace_url`, `avisar_whatsapp`, `whatsapp_aviso`, `whatsapp_confirmacion`, `whatsapp_aviso_id`, `whatsapp_confirmacion_id` (data-model §8). `RepositorioCobros.nuevo` acepta `canal`, `celular` y `avisar_whatsapp`.
  - `Pago.metodo`; `registrar_pago` lo recibe y lo guarda.
  - `publico()` según [crear-cobro-celular.md](contracts/crear-cobro-celular.md) §6; nunca el celular completo ni los ids de Meta.
  - **RF**: RF-009, RF-010, RF-060, RF-061, RF-080, RF-083
  - **Dep.**: T006
  - **Hecho cuando**: T006 pasa y las pruebas existentes del cobro siguen en verde.
- [X] T013 Agregar los métodos del corte 1 al almacén en `backend/app/almacen.py` y `backend/app/almacen_postgres.py`, y `Cuenta.plan`
  - Los métodos de T007 en los dos almacenes, con `RepositorioCobros` como única entrada desde las rutas.
  - Los conteos usan `creado_en >= desde` y `canal = 'celular'`.
  - **RF**: RF-005, RF-056, RF-060, RF-068, RF-070, RF-071
  - **Dep.**: T007, T011, T012
  - **Hecho cuando**: T007 pasa en memoria y en PostgreSQL desechable.
- [X] T014 Agregar `crear_push`, `crear_enlace`, `consultar_transaccion`, `consultar_enlace` y `pagos_del_cobro` a `backend/app/pey.py`
  - `crear_push` y `crear_enlace` esperan `ESPERA_CREAR_SEGUNDOS`; las consultas, `ESPERA_CONSULTA_SEGUNDOS`.
  - `pagos_del_cobro(cobro, vistas)` elige por canal ([webhook-pey-007.md](contracts/webhook-pey-007.md) §5) y solo devuelve pagos `PAID`, con `monto_base` y método.
  - **RF**: RF-001, RF-002, RF-007, RF-059, RF-060, RF-074, RF-075, RF-076
  - **Dep.**: T008
  - **Hecho cuando**: T008 pasa.
- [X] T015 Procesar `codi.pn.payment_received` y `payment_link.status_updated` en `POST /webhooks/pey` (`backend/app/main.py`) y generalizar `ReintentosDeAvisos` en `backend/app/tareas.py`
  - Búsqueda, registro y respuestas según [webhook-pey-007.md](contracts/webhook-pey-007.md) §3 y §4; todo pago entra por `registrar_pago` con su `metodo`.
  - La cola de reintentos guarda el tipo de evento y el id con que se busca el cobro, para los tres tipos.
  - Registros con `type`, id del cobro, `transactionId` y `requestId`; nunca el celular completo.
  - **RF**: RF-006, RF-007, RF-054, RF-060, RF-061, RF-074, RF-075, RF-076, RF-079
  - **Dep.**: T009, T012, T013, T014
  - **Hecho cuando**: T009 pasa y `backend/tests/test_aviso_pey.py` sigue en verde.
- [X] T016 Usar `pagos_del_cobro` en `backend/app/respaldo.py` y `backend/app/tareas.py`
  - **RF**: RF-007
  - **Dep.**: T010, T014
  - **Hecho cuando**: T010 pasa y las pruebas del respaldo y la conciliación del QR siguen en verde.
- [X] T017 Cierre de F1: pruebas en verde (regla 5, con PostgreSQL desechable), sección F1 en `verification-guide.md` y commit sugerido
  - Commit sugerido: `feat(007): migración 0007, modelo y webhook de pey para push y enlace (F1)`.
  - **RF**: —
  - **Dep.**: T011 a T016
  - **Hecho cuando**: la regla 5 se cumple completa.

---

## Fase 2 (F2): Rutas del cobro al celular, enlace, topes y páginas de regreso (`#36`, C1 · lun 7 – mar 8 dic · Historia 1 en el servidor)

**Propósito**: exponer `POST /api/cobros/celular` y `POST /api/cobros/{id}/enlace` con sus validaciones, sus topes y su manejo de fallas de pey, el tope de registros por IP y las dos páginas de regreso.

**Prueba independiente**: con sesión y `PeySimulado`, un cobro al celular de $1.50 crea el push con la duración elegida y devuelve 201 con los últimos 4 dígitos; el sexto del día de una cuenta gratuita se rechaza; un push rechazado ofrece el enlace y uno dudoso deja el cobro cancelado.

### Pruebas de F2 (primero, deben fallar antes de implementar)

- [X] T018 [P] [US1] Pruebas de `POST /api/cobros/celular` en `backend/tests/test_cobro_al_celular.py` (nuevo)
  - `test_un_cobro_al_celular_pide_el_push_a_pey_con_la_duracion_elegida` (y 600 s si falta).
  - Validaciones con cero solicitudes a pey y sin guardar nada: `test_un_cobro_al_celular_sin_monto_se_rechaza` (`null`, ausente o 0: "Escribe el monto que vas a cobrar"); `test_un_celular_que_no_tiene_10_digitos_se_rechaza_sin_llamar_a_pey` (`+52 55…`, 9 y 11 dígitos: "Escribe los 10 dígitos del celular, sin +52"; con espacios y guiones se acepta); `test_una_duracion_de_cero_o_fuera_de_rango_se_rechaza`; el concepto y el `dispositivo` usan las reglas y mensajes de las specs 001 y 005.
  - `test_sin_sesion_responde_401` y `test_con_origin_ajeno_responde_403` sin leer el cuerpo.
  - `test_el_dispositivo_se_guarda_con_hash` (QP-3).
  - `test_si_pey_rechaza_el_push_no_queda_cobro_y_se_ofrece_el_enlace`: 400 de pey → 502 con `puede_usar_enlace: true` y ningún cobro guardado.
  - `test_si_pey_no_contesta_el_push_el_cobro_queda_cancelado_sin_enlace`: tiempo agotado o 500 → 502 con `puede_usar_enlace: false` y el cobro guardado con `cancelado_en` (DP-2).
  - `test_un_429_de_pey_dice_que_pey_esta_ocupado`; `test_pey_en_mantenimiento_responde_503`; `test_la_llave_rechazada_responde_502_sin_enlace`.
  - `test_el_respaldo_con_enlace_crea_el_cobro_sin_push`: `respaldo = "enlace"` llama solo a `POST /payment-link/create` y devuelve `enlace_url`.
  - `test_otra_cuenta_no_ve_el_cobro_al_celular` (404 en `GET /api/cobros/{id}`).
  - `test_ninguna_respuesta_trae_el_celular_completo` (201, `GET`, cancelar y eventos) y `test_los_registros_no_traen_el_celular_completo` (`caplog`).
  - `test_cancelar_un_cobro_al_celular_sigue_registrando_pagos`.
  - **RF**: RF-001, RF-003 a RF-008, RF-010, RF-054, RF-058, RF-062, RF-064, RF-067, RF-079, RF-081, RF-083
  - **Dep.**: T017
  - **Hecho cuando**: las pruebas existen y fallan porque la ruta no existe.
- [X] T019 [P] [US1] Pruebas de los topes diarios en `backend/tests/test_topes.py` (nuevo)
  - `test_el_sexto_cobro_del_dia_de_una_cuenta_gratuita_se_rechaza` (429 con "Llegaste a 5 cobros al celular hoy…").
  - `test_una_cuenta_premium_pasa_del_quinto` (y sí le aplica el tope por celular).
  - `test_el_cuarto_cobro_del_dia_al_mismo_celular_se_rechaza_aunque_sea_otra_cuenta` ("Ese celular ya recibió 3 cobros hoy…").
  - `test_el_tope_se_reinicia_a_medianoche_de_la_ciudad_de_mexico` (con `RelojFalso`: 23:59 y 00:00 de `America/Mexico_City`, no de UTC).
  - `test_un_push_rechazado_no_cuenta_y_uno_dudoso_si`.
  - `test_dos_peticiones_simultaneas_al_quinto_cobro_dejan_solo_cinco` (QP-4, con `asyncio.gather` y un pey simulado lento).
  - **RF**: RF-056, RF-068, RF-071, RF-072, CE-011
  - **Dep.**: T017
  - **Hecho cuando**: las pruebas existen y fallan porque no hay topes.
- [X] T020 [P] [US1] Pruebas de `POST /api/cobros/{id}/enlace` en `backend/tests/test_enlace_de_respaldo.py` (nuevo)
  - `test_el_enlace_se_crea_sin_propina_por_el_mismo_monto` (200 con `enlace_url`).
  - `test_pedir_el_enlace_dos_veces_devuelve_el_mismo` (una sola llamada a pey) y lo mismo con dos peticiones al mismo tiempo.
  - `test_no_se_crea_enlace_de_un_cobro_vencido` (y cancelado o pagado): 409 "Este cobro ya no está en espera. Crea uno nuevo."
  - `test_un_cobro_con_qr_no_lleva_enlace` (409); otra cuenta → 404; sin sesión → 401; `Origin` ajeno → 403.
  - `test_sin_origen_https_el_enlace_responde_503`.
  - `test_si_pey_rechaza_el_enlace_responde_502`.
  - **RF**: RF-002, RF-059, RF-062, RF-073
  - **Dep.**: T017
  - **Hecho cuando**: las pruebas existen y fallan porque la ruta no existe.
- [X] T021 [P] [US1] Pruebas del tope diario de registros por IP en `backend/tests/test_autenticacion.py`
  - `test_la_cuarta_cuenta_del_dia_desde_una_ip_se_rechaza` (429 "Ya se crearon 3 cuentas hoy desde esta conexión. Inténtalo mañana.").
  - `test_un_registro_fallido_no_cuenta_para_el_tope` (422 y 409).
  - `test_el_tope_de_registros_se_reinicia_a_medianoche_de_la_ciudad_de_mexico`.
  - `test_una_cuenta_nueva_es_gratuita`.
  - **RF**: RF-069, RF-070, RF-072
  - **Dep.**: T017
  - **Hecho cuando**: las pruebas existen y fallan porque no hay tope diario.
- [X] T022 [P] [US1] Pruebas de las páginas de regreso y del `Origin` en `backend/tests/test_web_desde_el_servidor.py` y `backend/tests/test_origen_en_posts.py`
  - `test_las_paginas_de_regreso_no_cambian_el_cobro`: `GET /pago-listo.html` y `GET /pago-sin-completar.html` con parámetros de pey responden 200 con el texto de [paginas-de-regreso.md](contracts/paginas-de-regreso.md) §3, sin `<script>`, y el cobro no cambia.
  - Los dos `POST` nuevos rechazan un `Origin` ajeno con 403 antes de leer el cuerpo.
  - **RF**: RF-077, RF-084
  - **Dep.**: T017
  - **Hecho cuando**: las pruebas existen y fallan porque faltan las páginas y las rutas en `origen.py`.

### Implementación de F2

- [X] T023 [US1] Escribir `backend/app/topes.py`
  - `TopesDiarios` cuenta por cuenta y por celular desde la medianoche de `America/Mexico_City` (`zoneinfo`) y guarda el cobro dentro de los candados `asyncio.Lock` por celular y después por cuenta (DP-15). Las cuentas `premium` se saltan el tope por cuenta.
  - `LimiteDiarioPorIp(3)` en memoria, por IP y día de la Ciudad de México.
  - **RF**: RF-056, RF-068, RF-069, RF-071, RF-072
  - **Dep.**: T019, T021
  - **Hecho cuando**: las pruebas de lógica de T019 y T021 pasan (las de ruta pasan en T025 y T026).
- [X] T024 [US1] Escribir `backend/app/a_distancia.py` con `crear_cobro_al_celular` y `crear_enlace`
  - Orden de [crear-cobro-celular.md](contracts/crear-cobro-celular.md) §4 y comportamiento de [enlace-de-respaldo.md](contracts/enlace-de-respaldo.md) §4.
  - Rechazo seguro (400 y demás 4xx, o sin llave) → descartar; respuesta dudosa (`ErrorPey.estado` 0 por `"sin conexión"`, o 500) → `cancelar_dudoso` (DP-2).
  - Candado por cobro para que el enlace se cree una sola vez.
  - Registros con id del cobro, `requestId` y últimos 4 dígitos.
  - **RF**: RF-001 a RF-005, RF-008, RF-054, RF-058, RF-059, RF-062, RF-064, RF-067, RF-073, RF-081
  - **Dep.**: T018, T020, T023
  - **Hecho cuando**: las pruebas de lógica de T018 y T020 pasan.
- [X] T025 [US1] Agregar `POST /api/cobros/celular` y `POST /api/cobros/{id}/enlace` a `backend/app/main.py` y sus rutas a `_es_post_de_cobro` en `backend/app/origen.py`
  - Sesión con `cuenta_autenticada`; límite por minuto de la spec 001; mensajes de los contratos.
  - **RF**: RF-001 a RF-008, RF-062, RF-073, RF-083
  - **Dep.**: T024
  - **Hecho cuando**: T018, T019, T020 y T022 (parte de `Origin`) pasan.
- [X] T026 [US1] Aplicar `LimiteDiarioPorIp(3)` en `POST /api/auth/registro` de `backend/app/main.py`
  - Después del límite por minuto; solo cuenta los 201.
  - **RF**: RF-069, RF-070, RF-072
  - **Dep.**: T023
  - **Hecho cuando**: T021 pasa y el resto de `backend/tests/test_autenticacion.py` sigue en verde.
- [X] T027 [P] [US1] Escribir `web/pago-listo.html` y `web/pago-sin-completar.html`
  - HTML estático sin JavaScript, con `estilos.css`, legible a 320 px y con zoom al 200 %; textos de [paginas-de-regreso.md](contracts/paginas-de-regreso.md) §3.
  - **RF**: RF-077, RF-084
  - **Dep.**: T022
  - **Hecho cuando**: T022 pasa.
- [X] T028 Cierre de F2: pruebas en verde (regla 5), sección F2 en `verification-guide.md` y commit sugerido
  - Commit sugerido: `feat(007): cobro al celular con push CoDi, enlace de respaldo y topes diarios (F2)`.
  - **RF**: —
  - **Dep.**: T023 a T027
  - **Hecho cuando**: la regla 5 se cumple completa.

---

## Fase 3 (F3): Cobro al celular en la web (`#36`, C1 · lun 7 – mar 8 dic · Historia 1 en la web)

**Propósito**: "Enviar al celular" junto a "Cobrar", la vista de espera en lugar del QR, el enlace de respaldo y las marcas en cobros anteriores y en la vista pagada. Se puede empezar con los contratos de F2 y el servidor simulado.

**Prueba independiente**: con `web/tests/servidor_simulado.py`, el dueño teclea $1.50, toca "Enviar al celular", escribe un celular y ve la espera con `$1.50` y los últimos 4 dígitos; al pagar, la web reacciona como con el QR.

### Pruebas de F3 (primero, deben fallar antes de implementar)

- [X] T029 [P] [US1] Ampliar `web/tests/servidor_simulado.py` con `POST /api/cobros/celular` y `POST /api/cobros/{id}/enlace`
  - Mismas validaciones, mensajes y objeto ampliado que los contratos; respuestas programables (`responder_celular`, `responder_enlace`) para 502 con y sin `puede_usar_enlace`, 429 de tope y 422.
  - **RF**: — (infraestructura de pruebas de RF-001 a RF-010)
  - **Dep.**: ninguna (usa los contratos)
  - **Hecho cuando**: el simulado responde las dos rutas y las pruebas existentes de la web siguen en verde.
- [X] T030 [US1] Pruebas de la web en `web/tests/test_cobro_al_celular.py` (nuevo)
  - `test_enviar_al_celular_esta_junto_a_cobrar`.
  - `test_enviar_al_celular_se_desactiva_con_monto_vacio` (y con 0).
  - `test_sin_vencimiento_desactiva_enviar_al_celular` con el texto "Elige una duración".
  - `test_un_celular_mal_escrito_muestra_como_escribirlo` (mensaje del servidor; no se crea cobro).
  - `test_la_vista_de_espera_muestra_monto_y_ultimos_4` en lugar del QR, sin el celular completo en la página.
  - `test_el_cobro_al_celular_manda_el_dispositivo` (QP-3).
  - `test_pedir_el_enlace_muestra_la_direccion_para_copiar_y_compartir`.
  - `test_si_pey_rechaza_el_push_se_ofrece_crear_el_enlace` (vuelve a llamar con `respaldo = "enlace"`) y `test_si_la_respuesta_es_dudosa_solo_dice_intenta_de_nuevo`.
  - `test_los_topes_se_muestran_con_el_mensaje_del_servidor`.
  - `test_un_cobro_al_celular_vencido_muestra_vencido`, cancelar y nuevo cobro.
  - `test_el_pago_de_un_cobro_al_celular_reacciona_como_el_qr` (vista verde y sonido de la spec 002).
  - `test_un_pago_con_tarjeta_muestra_el_metodo` y `test_pagado_dos_veces_se_marca`.
  - `test_cobros_anteriores_marca_al_celular`.
  - `test_la_pantalla_de_cobro_cabe_en_320_px_con_el_boton_nuevo`.
  - **RF**: RF-004, RF-009, RF-010, RF-057, RF-060, RF-061, RF-062, RF-067, RF-078, RF-079, RF-080, RF-081
  - **Dep.**: T029
  - **Hecho cuando**: las pruebas existen y fallan porque la web no tiene el botón.

### Implementación de F3

- [X] T031 [P] [US1] Agregar `crear_cobro_al_celular` y `crear_enlace` a `web/js/servidor.js`
  - **RF**: RF-001, RF-002
  - **Dep.**: T030
  - **Hecho cuando**: las pruebas de T030 que solo llaman al servidor pasan.
- [X] T032 [US1] Escribir `web/js/a_distancia.js`
  - Botón, campo de celular, vista de espera, enlace con copiar y compartir, ofrecer el enlace solo con `puede_usar_enlace: true`, mensajes de tope y de respuesta dudosa, cancelar y nuevo cobro.
  - Reusa la escucha del cobro de las specs 002 y 004 (`web/js/escucha.js`) para pago, vencido y cancelado.
  - **RF**: RF-009, RF-057, RF-062, RF-067, RF-078, RF-079, RF-081
  - **Dep.**: T031
  - **Hecho cuando**: las pruebas de T030 de la vista de espera pasan.
- [X] T033 [US1] Integrar el cobro al celular en `web/js/vistas.js`, `web/js/app.js` y `web/estilos.css`
  - Botón junto a "Cobrar"; marca "al celular", método de pago y "Pagado dos veces" en cobros anteriores y en la vista pagada.
  - **RF**: RF-057, RF-060, RF-061, RF-080
  - **Dep.**: T032
  - **Hecho cuando**: T030 pasa completo en Chromium y WebKit, y las pruebas existentes de la web siguen en verde.
- [X] T034 Cierre de F3: pruebas en verde (regla 5), sección F3 en `verification-guide.md` y commit sugerido
  - Commit sugerido: `feat(007): enviar al celular desde la pantalla de cobro (F3)`.
  - **RF**: —
  - **Dep.**: T031 a T033
  - **Hecho cuando**: la regla 5 se cumple completa.

---

## Fase 4 (F4): Cierre del corte 1 con $0.01 real (`#36`, C1 · mié 9 dic, mañana)

**Propósito**: comprobar C1 en la demo con dinero real y cerrar `#36`.

**Prueba independiente**: CE-001 y CE-002 comprobados con cobros reales de $0.01.

- [X] T035 Migrar la demo a `0007` (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - Antes, Hugo exporta una copia de la base de la demo (spec 003, RF-051). Después, `uv run --directory backend --env-file .env.demo python -m app.migraciones aplicar` (`docs/operacion-demo.md`).
  - **RF**: RF-005
  - **Dep.**: T017, T028, T034
  - **Hecho cuando**: `uv run --directory backend --env-file .env.demo python -m app.migraciones estado` no tiene pendientes.
- [X] T036 Desplegar la rama de C1 en la demo y revisar su configuración (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - `GET /salud` con `llave_pey` y `secreto_aviso_pey` verdaderos; `WEB_ORIGIN` con la dirección HTTPS del túnel primero.
  - **RF**: RF-054
  - **Dep.**: T035
  - **Hecho cuando**: `/salud` responde bien y un enlace de prueba no da 503.
- [ ] T037 Cobro real de $0.01 por push a un celular propio, con autorización de Hugo (CE-001) (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - [quickstart.md](quickstart.md) §3.1; se mide el tiempo entre la confirmación de pey y "Pago recibido".
  - **RF**: RF-001, RF-006, RF-009, CE-001
  - **Dep.**: T003, T036
  - **Hecho cuando**: la web muestra "Pago recibido" en menos de 3 s y la notificación llega al teléfono del dueño.
  - **Cierre**: bloqueada por pey (TK-12). pey acepta el push y lo deja en `PENDING`, pero la solicitud de CoDi no llega a BBVA. C1 se cerró sin este pago real por decisión de Hugo (TK-14); se reintenta con otro banco en F7.
- [ ] T038 Enlace de respaldo real de $0.01, con autorización de Hugo (CE-002) (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - [quickstart.md](quickstart.md) §3.2; la página de regreso de pey es `pago-listo.html` y el pago lo marca el aviso, no la página.
  - **RF**: RF-002, RF-006, RF-077, CE-002
  - **Dep.**: T036
  - **Hecho cuando**: la web reacciona igual que en T037.
  - **Cierre**: bloqueada por pey (TK-12). pey acepta el enlace y lo deja en `PENDING`, pero la solicitud de CoDi no llega a BBVA. C1 se cerró sin este pago real por decisión de Hugo (TK-14); se reintenta con otro banco en F7.
- [X] T039 Revisar en la demo los casos sin dinero de [quickstart.md](quickstart.md) §3.3 (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - Los de tope se comprueban con las pruebas automáticas (CE-011, T019 y T021) para no gastar cobros reales.
  - **RF**: RF-004, RF-010, RF-056, RF-067, RF-068, RF-069, RF-078, RF-079, RF-081, CE-011
  - **Dep.**: T036
  - **Hecho cuando**: cada caso da lo esperado o queda como `TK-n`.
- [X] T040 Crear en la demo la cuenta de prueba de los jueces y marcarla Premium (Hugo, QT-1) (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - Hugo registra la cuenta desde la web de la demo (registro de #24) con datos ficticios y después la marca Premium a mano en la base de la demo: `update negocios set plan = 'premium' where lower(correo) = lower('<correo de la cuenta>');` (RF-071).
  - La contraseña no va en el repositorio, en la guía ni en el PR: solo en las instrucciones de prueba para los jueces (#55). La guía dice que la cuenta existe y es Premium, sin el correo ni la contraseña.
  - Sirve aunque C3 no llegue (spec §7, QA-5).
  - **RF**: RF-070, RF-071
  - **Dep.**: T036
  - **Hecho cuando**: `select plan from negocios where lower(correo) = lower('<correo de la cuenta>');` en la demo dice `premium` y Hugo entra con esa cuenta a la web de la demo.
- [X] T041 Cierre de C1: sección F4 en `verification-guide.md` (sin celulares completos), commit sugerido y PR de `feature/36-cobro-a-distancia` con `Closes #36`
  - Commit sugerido: `docs(007): cierre del corte 1 con push y enlace reales de $0.01 (F4)`.
  - **RF**: —
  - **Dep.**: T037, T038, T039, T040
  - **Hecho cuando**: la guía tiene F1 a F4 y Hugo abrió el PR.

---

## Fase 5 (F5): WhatsApp en el servidor (`#46`, `#48`, C2 · mié 9 – jue 10 dic · Historias 2 y 3 en el servidor)

**Propósito**: el webhook de Meta, la respuesta fija, el cliente y el mensajero de WhatsApp, el aviso y la confirmación del cobro, el filtro de direcciones y la salud.

**Prueba independiente**: con un Meta simulado, un "hola" firmado recibe la respuesta fija una sola vez; un cobro al celular con aviso manda el push y el mensaje; al pagar sale una sola confirmación.

### Pruebas de F5 (primero, deben fallar antes de implementar)

- [X] T042 [P] [US2] Pruebas del almacén para el corte 2 en `backend/tests/test_almacen.py` (parametrizadas en memoria y Postgres)
  - `guardar_contacto(celular, momento)` con `greatest`: un mensaje viejo reenviado no mueve la hora hacia atrás; `ultimo_mensaje(celular)`.
  - `guardar_estado_whatsapp(cobro, aviso=…, confirmacion=…, aviso_id=…, confirmacion_id=…)` y `cargar_por_whatsapp_id(wamid)` (aviso o confirmación).
  - **RF**: RF-016, RF-023, RF-025
  - **Dep.**: T041, con `#36` ya unido en `main`: la rama `feature/46-canal-whatsapp` sale de ahí (QT-4)
  - **Hecho cuando**: las pruebas existen y fallan porque faltan los métodos.
- [X] T043 [P] [US2] Pruebas del webhook de WhatsApp en `backend/tests/test_whatsapp_webhook.py` (nuevo)
  - `test_meta_verifica_el_webhook_con_el_token_correcto` (200 `text/plain` con el `hub.challenge`) y `test_un_token_incorrecto_se_rechaza` (403; también sin token configurado).
  - `test_un_aviso_de_whatsapp_sin_firma_se_rechaza_sin_leerlo` (401, también con firma mal formada; el cuerpo no se parsea).
  - `test_un_mensaje_recibe_la_respuesta_fija` (texto de [webhook-whatsapp.md](contracts/webhook-whatsapp.md) §4.2) y también con audio, foto o ubicación.
  - `test_un_mensaje_reenviado_se_contesta_una_vez` (mismo `wamid`).
  - `test_se_guarda_la_hora_del_ultimo_mensaje`.
  - `test_el_mensaje_21_del_minuto_no_se_contesta` (con `RelojFalso`) y vuelve a contestar al pasar el minuto.
  - `test_un_mensaje_largo_se_recorta_a_1000` y su texto no aparece en los registros.
  - `test_un_wa_id_con_521_se_normaliza_a_10_digitos`.
  - `test_un_estado_failed_de_meta_marca_el_aviso_como_no_llego` y emite el evento `whatsapp`.
  - `test_la_base_caida_responde_503_sin_marcar_los_mensajes`.
  - **RF**: RF-011 a RF-018, RF-023
  - **Dep.**: T042
  - **Hecho cuando**: las pruebas existen y fallan porque las rutas no existen.
- [X] T044 [P] [US3] Pruebas del cliente y el mensajero de WhatsApp en `backend/tests/test_whatsapp_mensajes.py` (nuevo), con Meta simulado por `httpx.MockTransport`
  - `test_dentro_de_24_horas_el_aviso_es_texto_libre` y `test_fuera_de_24_horas_el_aviso_usa_la_plantilla` (también si nunca escribió).
  - `test_el_mensaje_dice_el_negocio` con monto `$1.50` y concepto; `to` es `52` + 10 dígitos.
  - `test_fuera_de_24_horas_el_enlace_usa_la_plantilla_enlace_de_pago`.
  - `test_la_confirmacion_lleva_la_palomita` ("✅ Recibimos tu pago de …").
  - `test_si_meta_rechaza_el_mensaje_queda_no_llego` (error y tiempo agotado) y `test_whatsapp_sin_configurar_deja_no_llego_sin_llamar_a_meta`.
  - `test_un_token_vencido_de_meta_se_registra_sin_el_token` (código 190, QP-7).
  - **RF**: RF-020 a RF-023, RF-025, RF-053
  - **Dep.**: T042
  - **Hecho cuando**: las pruebas existen y fallan porque falta `backend/app/whatsapp.py`.
- [X] T045 [P] [US3] Pruebas del cobro por WhatsApp, el filtro y la salud en `backend/tests/test_cobro_por_whatsapp.py` (nuevo)
  - `test_con_la_casilla_marcada_salen_push_y_aviso` y `test_con_la_casilla_desmarcada_solo_sale_el_push`.
  - `test_sin_push_no_sale_aviso_hasta_crear_el_enlace` (400 y respuesta dudosa).
  - `test_el_enlace_de_un_cobro_con_whatsapp_se_manda_por_whatsapp` (también con `respaldo = "enlace"`).
  - `test_si_meta_rechaza_el_aviso_el_push_sigue_y_la_web_lo_dice` (201 con `whatsapp.aviso = "no_llego"` y evento `whatsapp`).
  - `test_al_pagar_sale_una_sola_confirmacion` (aviso reenviado y consulta de respaldo; un segundo pago no manda otra, DP-8) y `test_un_pago_tardio_tambien_confirma`.
  - `test_si_la_confirmacion_falla_el_cobro_sigue_pagado_y_se_marca`.
  - `test_con_aviso_por_whatsapp_se_rechaza_un_concepto_con_direccion` (`paga en bit.ly/x`, `http://x`, `www.x`, `tacos.mx`) y `test_con_aviso_por_whatsapp_se_rechaza_un_negocio_con_direccion` (422, mensajes del contrato, sin llamar a pey); `test_sin_aviso_por_whatsapp_el_concepto_con_punto_se_acepta` y `test_un_concepto_con_kg_o_sa_pasa_el_filtro` ("1.5 kg", "S.A.").
  - `test_salud_dice_si_whatsapp_esta_configurado_sin_valores`.
  - `test_ningun_registro_ni_respuesta_trae_los_secretos_de_meta`.
  - **RF**: RF-019, RF-023 a RF-027, RF-053, RF-055, RF-063, RF-065, RF-066
  - **Dep.**: T042
  - **Hecho cuando**: las pruebas existen y fallan porque falta el aviso por WhatsApp.

### Implementación de F5

- [X] T046 [US2] Agregar la configuración de WhatsApp a `backend/app/config.py` y `backend/.env.example`
  - `whatsapp_token`, `whatsapp_app_secret` y `whatsapp_verify_token` como `SecretStr`; `whatsapp_phone_number_id`; `whatsapp_api_base_url` (`https://graph.facebook.com/v23.0`); `whatsapp_plantilla_aviso`, `whatsapp_plantilla_enlace` y `whatsapp_plantilla_confirmacion`; `whatsapp_idioma` (`es_MX`); propiedad `whatsapp_configurado`.
  - En `backend/.env.example` solo se agregan las variables nuevas que no son secretas, vacías o con su valor por defecto.
  - **RF**: RF-053, RF-055
  - **Dep.**: T044
  - **Hecho cuando**: las pruebas de configuración de T044 y T045 pasan.
- [X] T047 [US2] Agregar los métodos del corte 2 al almacén en `backend/app/almacen.py` y `backend/app/almacen_postgres.py`
  - **RF**: RF-016, RF-023, RF-025
  - **Dep.**: T042
  - **Hecho cuando**: T042 pasa en memoria y en PostgreSQL desechable.
- [X] T048 [US3] Escribir `ClienteWhatsApp`, la firma y la normalización en `backend/app/whatsapp.py`
  - `ClienteWhatsApp.mandar_texto` y `mandar_plantilla` según [webhook-whatsapp.md](contracts/webhook-whatsapp.md) §5; `ErrorWhatsApp` con el código de Meta y sin el token.
  - `firma_valida(cuerpo, encabezado, secreto)` con `hmac.compare_digest`; `normalizar_wa_id` (R-7).
  - **RF**: RF-013, RF-020, RF-053
  - **Dep.**: T046
  - **Hecho cuando**: las pruebas de cliente de T044 pasan.
- [X] T049 [US2] Agregar `GET` y `POST /webhooks/whatsapp` a `backend/app/main.py` y `whatsapp_configurado` a `/salud`
  - Comportamiento de [webhook-whatsapp.md](contracts/webhook-whatsapp.md) §4 y §6; deduplicación en `avisos_webhook` con tipo `whatsapp.mensaje` (DP-9); límite de 20 por minuto por teléfono en memoria.
  - **RF**: RF-011 a RF-018, RF-055
  - **Dep.**: T047, T048
  - **Hecho cuando**: T043 pasa.
- [X] T050 [US3] Escribir `MensajeroWhatsApp` en `backend/app/whatsapp.py` y conectarlo en `backend/app/a_distancia.py`, `backend/app/main.py` y `backend/app/canal.py`
  - Texto libre o plantilla según la ventana; estados `enviado` y `no_llego` con su `wamid`; evento `whatsapp` del canal.
  - Oyente de `registrar_pago` que confirma solo en el primer pago (`cobros.agregar_oyente`, junto al notificador, DP-8).
  - En `a_distancia.py`: aviso después de un push aceptado; enlace por WhatsApp al crear el enlace; filtro de direcciones de DP-16 antes de los topes.
  - **RF**: RF-019 a RF-027, RF-063, RF-065, RF-066
  - **Dep.**: T048, T049
  - **Hecho cuando**: T044 y T045 pasan.
- [X] T063 [US2] Escribir `web/privacidad.html` con su prueba primero en `backend/tests/test_web_desde_el_servidor.py` (C-20)
  - Página estática, sin JavaScript y con la misma CSP que `pago-listo.html`. Texto aprobado por Hugo el 2026-12-08: qué datos se guardan, para qué, con quién se comparten (pey y Meta), cuánto tiempo, el correo para borrarlos y la fecha.
  - `test_la_politica_de_privacidad_es_publica_y_estatica`: `GET /privacidad.html` responde 200 en HTML, sin `<script`, con el correo de contacto, y no pide sesión.
  - **RF**: RF-085
  - **Dep.**: T049 (TK-17)
  - **Hecho cuando**: la prueba pasa y la regla 5 sigue en verde.
- [X] T064 [US2] Publicar la app de Meta con la URL de la política (Hugo) (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - En Meta: Configuración de la aplicación → Información básica → URL de la política de privacidad; después, Publicar. La URL tiene que estar en línea cuando Meta la revise.
  - **RF**: RF-085, RF-011 a RF-018 (prerrequisito)
  - **Dep.**: T063
  - **Hecho cuando**: el panel muestra la app publicada y la guía de F5 lo dice.
- [X] T051 [US2] Prueba de humo real con Meta por el Funnel (Hugo) (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - El servidor de la rama corre como servidor de desarrollo (`backend/.env`, puerto 8001, `docs/operacion-demo.md`) y sale por el **puerto 8443** del mismo Funnel: `tailscale funnel --bg --https=8443 8001`. La demo pública del puerto 443 sigue sirviendo `main` (QT-3).
  - En el panel de Meta, la URL del webhook es la del túnel con `:8443` y la ruta `/webhooks/whatsapp`. Se verifica el webhook, se escribe "hola" desde un teléfono registrado y se comprueba el formato del `wa_id` (R-5, R-7). Si el formato o el cuerpo difieren, se anota como `TK-n` antes de seguir.
  - Esta prueba de humo se movió de F0 a F5 (`plan.md §14`, TK-1).
  - **RF**: RF-011, RF-015, CE-003 (prerrequisito)
  - **Dep.**: T001, T049, T064 (TK-17)
  - **Hecho cuando**: llega la respuesta fija al teléfono y la guía de F5 dice el resultado, sin celulares completos.
- [X] T052 Cierre de F5: pruebas en verde (regla 5, con PostgreSQL desechable), sección F5 en `verification-guide.md` y commit sugerido
  - Commit sugerido: `feat(007): canal de WhatsApp con aviso y confirmación del cobro (F5)`.
  - **RF**: —
  - **Dep.**: T046 a T051, T063 y T064
  - **Hecho cuando**: la regla 5 se cumple completa.

---

## Fase 6 (F6): WhatsApp en la web (`#48`, C2 · mié 9 – jue 10 dic · Historia 3 en la web)

**Propósito**: la casilla "Avisar también por WhatsApp" y el estado del aviso y de la confirmación.

**Prueba independiente**: con el servidor simulado, la casilla viene marcada, el cobro manda `avisar_whatsapp: true` y la vista dice si el mensaje llegó; un pagado sin confirmación dice "Pagado, sin confirmar al cliente".

- [X] T053 [US3] Pruebas de la web en `web/tests/test_whatsapp_web.py` (nuevo), con `web/tests/servidor_simulado.py` ampliado
  - El simulado acepta `avisar_whatsapp`, devuelve `whatsapp` en el objeto, emite el evento `whatsapp` y programa el 422 del filtro.
  - `test_la_casilla_viene_marcada_junto_a_enviar_al_celular`; `test_desmarcada_manda_avisar_whatsapp_falso`.
  - `test_la_espera_dice_si_el_aviso_se_envio_o_no_llego` (también al llegar el evento `whatsapp`).
  - `test_un_pagado_sin_confirmacion_dice_pagado_sin_confirmar_al_cliente`.
  - `test_el_mensaje_del_filtro_de_direcciones_se_muestra`.
  - **RF**: RF-023, RF-025, RF-065, RF-066
  - **Dep.**: T034 (y el contrato de F5)
  - **Hecho cuando**: las pruebas existen y fallan porque la web no tiene la casilla.
  - **Línea base (2026-12-09)**: `uv run --directory backend pytest ../web/tests/test_whatsapp_web.py -q --tb=short` dio `24 failed, 1 warning in 132.45s` (12 fallos por navegador). Faltan la casilla y los textos en espera y en el recibo. Los dos 422 se muestran en ambos idiomas y el reintento falla al buscar la casilla. El pago abre el recibo y conserva el canal abierto, pero el evento `whatsapp` posterior no actualiza la confirmación. T030 dio `60 passed, 1 warning`.
- [X] T054 [US3] Agregar la casilla y el estado de WhatsApp en `web/js/a_distancia.js`, `web/js/servidor.js`, `web/js/vistas.js` y `web/estilos.css`
  - **RF**: RF-023, RF-025, RF-065, RF-066
  - **Dep.**: T053
  - **Hecho cuando**: T053 pasa en Chromium y WebKit, y T030 sigue en verde.
  - **Verificación (2026-12-09)**: 24 casos de WhatsApp y 60 de T030 aprobados en Chromium y WebKit. La prueba ajustada de confirmación tardía falló primero en sus ocho casos al esperar el estado pendiente. Pasó después con el evento `whatsapp`, incluidos los casos de confirmación fallida. La revisión de traducciones dio 8 aprobadas y 1 omitida por ser exclusiva de Chromium.
- [X] T055 Cierre de F6: pruebas en verde (regla 5), sección F6 en `verification-guide.md` y commit sugerido
  - Commit sugerido: `feat(007): casilla y estado del aviso por WhatsApp en la web (F6)`.
  - **RF**: —
  - **Dep.**: T054
  - **Hecho cuando**: la regla 5 se cumple completa.
  - **Evidencia**: [F6 WhatsApp en la web](verification-guide.md#f6-whatsapp-en-la-web).

---

## Fase 7 (F7): Cierre del corte 2 con $0.01 real (`#46`, C2 · jue 10 dic, noche)

**Propósito**: comprobar C2 en la demo con dinero real y cerrar `#46`.

**Prueba independiente**: CE-003 y CE-004 comprobados.

- [X] T056 [US2] "hola" 10 veces desde un teléfono registrado (CE-003) (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - [quickstart.md](quickstart.md) §4.1, con la rama de C2 desplegada en la demo y `whatsapp_configurado: true` en `/salud`.
  - Antes, Hugo cambia en el panel de Meta la URL del webhook a la de la demo (sin `:8443`), la verifica y quita el Funnel del 8443 con `tailscale funnel --https=8443 off` (QT-3).
  - **RF**: RF-015, CE-003
  - **Dep.**: T052, T055
  - **Hecho cuando**: al menos 9 de 10 respuestas llegan en menos de 5 s.
- [ ] T057 [US3] Cobro real de $0.01 con aviso y confirmación por WhatsApp, con autorización de Hugo (CE-004) (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - [quickstart.md](quickstart.md) §4.2.
  - **RF**: RF-019, RF-024, CE-004
  - **Dep.**: T003, T056
  - **Hecho cuando**: llegan el push y el mensaje; al pagar, la confirmación llega en menos de 10 s y la web muestra "Pago recibido".
  - **Cierre**: bloqueada por pey (TK-28). El aviso por WhatsApp real llegó, pero el push no llegó a BBVA (TK-12) y sin pago no hubo confirmación. Hugo eligió cerrarla como límite de pey el 2026-12-11; la confirmación queda probada con las pruebas automáticas.
- [X] T058 [US3] Revisar en la demo los casos de [quickstart.md](quickstart.md) §4.3 (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - **RF**: RF-013, RF-022, RF-023, RF-063, RF-066, CE-005
  - **Dep.**: T056
  - **Hecho cuando**: cada caso da lo esperado o queda como `TK-n`.
  - **Cierre**: los seis casos dieron lo esperado entre el 2026-12-11 y el 2026-12-13. Dos variantes quedaron solo con pruebas automáticas (TK-29).
- [X] T059 Cierre de C2: sección F7 en `verification-guide.md`, commit sugerido y PR de la rama de F7 con `Refs #46` y `Refs #48` (TK-26: el #46 ya lo cerró el PR #195)
  - Agrega a `docs/operacion-demo.md` una sección de WhatsApp (QT-5): la URL del webhook de Meta; qué significa `whatsapp_configurado` en `/salud`; qué hacer si el token vence (error 190 en el registro: token nuevo del usuario del sistema en `backend/.env.demo` y reinicio) o si falta una plantilla aprobada; y cómo quitar el Funnel del 8443. Sin secretos ni celulares completos.
  - Commit sugerido: `docs(007): cierre del corte 2 con cobro real por WhatsApp (F7)`.
  - Claude deja un comentario en `#46` y otro en `#48` con lo que quedó cubierto y su evidencia; en `#48`, además, lo que queda para el corte 3 (#47, #169). Hugo lo decidió el 2026-12-11 (TK-26); el texto se le muestra antes de publicarlo.
  - **RF**: RF-055
  - **Dep.**: T057, T058
  - **Hecho cuando**: la guía tiene F5 a F7, `docs/operacion-demo.md` tiene la sección de WhatsApp y Hugo abrió el PR.

---

## Fase N (FN): Cierre de la spec (vie 11 – sáb 12 dic)

**Propósito**: cerrar la spec con los cortes entregados antes de la entrega del 12 de diciembre a las 23:59. El viernes 11 también es para el video (#54).

- [X] T060 Revisión de seguridad de C1 y C2 (secretos, firmas de pey y de Meta, entradas, topes, celular completo y filtro de direcciones) (evidencia en `specs/007-cobro-a-distancia-whatsapp/verification-guide.md`)
  - Búsqueda por patrones, sin leer los valores de los secretos (regla 8, QT-2). Solo se listan los archivos (`-l`), así que una coincidencia no imprime el valor; `git grep` solo mira archivos versionados y nunca abre `backend/.env` ni `backend/.env.demo`:
    - `git grep -lE "EAA[A-Za-z0-9]{20,}"` (forma de los tokens de Meta);
    - `git grep -lE "(PEY_API_KEY|PEY_WEBHOOK_SECRET|WHATSAPP_TOKEN|WHATSAPP_APP_SECRET|WHATSAPP_VERIFY_TOKEN)=[^[:space:]]"` (variable secreta con valor en un archivo versionado);
    - `git grep -lE "\b[0-9]{10}\b" -- specs docs` (posibles celulares completos; Hugo revisa cada archivo de la lista).
  - Ninguna búsqueda debe listar archivos, salvo los celulares que Hugo confirme que no lo son. Después, revisión de `plan.md §10` punto por punto.
  - **RF**: RF-010, RF-053, RF-054, RF-083, CE-005
  - **Dep.**: T041 (y T059 si C2 llegó)
  - **Hecho cuando**: la sección FN de la guía dice qué se revisó y no queda ningún hallazgo abierto.
- [X] T061 Comprobar los criterios de finalización de `spec.md §9` y actualizar el estado de la spec
  - CE-001 a CE-005 y CE-011 con su evidencia; si C2 no llegó, C2 se escribe como limitación; C3 se escribe como limitación aceptada con #47 y #169 (spec §1.2).
  - **RF**: CE-001 a CE-005, CE-011
  - **Dep.**: T060
  - **Hecho cuando**: `spec.md` y `plan.md` dicen qué cortes se entregaron y Hugo lo revisó.
- [X] T062 Cierre de FN: pruebas en verde (regla 5, con PostgreSQL desechable), sección FN en `verification-guide.md` y commit sugerido
  - Commit sugerido: `docs(007): cierre de la spec con los cortes 1 y 2 (FN)`.
  - **RF**: —
  - **Dep.**: T061
  - **Hecho cuando**: la regla 5 se cumple completa.

---

## Dependencias y orden de ejecución

```text
F0 (Hugo, en paralelo con todo) ───────────────────────────────┐
                                                               ▼
F1 ──▶ F2 ──┐                                      T051 (humo real) ─▶ F5
F3 (con contratos, en paralelo con F2) ──┴──▶ F4 ──▶ F5 ──┐
                                                  F6 (con contratos) ┴──▶ F7 ──▶ FN
```

- **F1 bloquea F2.** F3 empieza con los contratos y el servidor simulado.
- **F4 necesita F1 a F3** y el celular con CoDi (T003).
- **F5 empieza cuando `#36` está unido en `main`** (T041, QT-4) y, para la prueba real T051, necesita F0.
- **F6 necesita F3** y el contrato de F5.
- **F7 necesita F5, F6 y F0.**
- **FN** va después de F7, o después de F4 si C2 no llega.

### Paralelo dentro de cada fase

- F1: T005, T006, T007, T008 y T010 a la vez; T009 después de T008. Implementación: T011 y T014 a la vez; T012 antes de T013.
- F2: T018 a T022 a la vez; T027 en paralelo con T023 a T026.
- F3: T029 y T031 en paralelo con F2.
- F5: T043, T044 y T045 a la vez después de T042.

---

## Estrategia

- **MVP = Historia 1 (corte 1, F1 a F4):** cobrar a distancia con push CoDi y enlace de respaldo. Cierra el miércoles 9 en la mañana y ya suma en el criterio de CoDi.
- **Incremento 2 = Historias 2 y 3 (corte 2, F5 a F7):** WhatsApp. Cierra el jueves 10 en la noche; si no llega, el video muestra C1.
- **Corte 3:** fuera de este `tasks.md`; se planea solo cuando F7 cierre (plan, DP-12).

---

## Trazabilidad

| Requisito | Tareas |
|---|---|
| RF-001 | T008, T014, T018, T024, T025, T031, T037 |
| RF-002 | T008, T014, T020, T024, T025, T031, T038 |
| RF-003 | T018, T024, T025 |
| RF-004 | T018, T024, T025, T030, T039 |
| RF-005 | T005, T007, T011, T013, T018, T024, T035 |
| RF-006 | T009, T015, T018, T037, T038 |
| RF-007 | T008, T009, T010, T014, T015, T016, T018 |
| RF-008 | T008, T018, T024, T025 |
| RF-009 | T006, T012, T030, T032, T037 |
| RF-010 | T006, T012, T018, T030, T039, T060 |
| RF-011 a RF-014 | T043, T049, T051 (RF-011), T048 (RF-013) |
| RF-015 | T043, T049, T051, T056 |
| RF-016 | T005, T011, T042, T043, T047, T049 |
| RF-017, RF-018 | T043, T049 |
| RF-019 | T045, T050, T057 |
| RF-020 | T044, T048, T050 |
| RF-021, RF-022 | T044, T050, T058 (RF-022) |
| RF-023 | T042, T043, T044, T045, T047, T050, T053, T054, T058 |
| RF-024 | T045, T050, T057 |
| RF-025 | T042, T044, T045, T047, T050, T053, T054 |
| RF-026, RF-027 | T045, T050 |
| RF-028 a RF-052 | Corte 3: fuera de este `tasks.md` (DP-12) |
| RF-053 | T001, T044, T045, T046, T048, T060 |
| RF-054 | T009, T015, T018, T024, T036, T060 |
| RF-055 | T045, T046, T049, T059 |
| RF-056 | T007, T013, T019, T023, T039 |
| RF-057 | T030, T032, T033 |
| RF-058 | T018, T024 |
| RF-059 | T008, T014, T020, T024 |
| RF-060 | T005, T006, T007, T008, T009, T011, T012, T013, T014, T015, T030, T033 |
| RF-061 | T005, T006, T009, T011, T012, T015, T030, T033 |
| RF-062 | T018, T020, T024, T025, T030, T032 |
| RF-063 | T002, T045, T050, T058 |
| RF-064 | T018, T024 |
| RF-065, RF-066 | T045, T050, T053, T054, T058 (RF-066) |
| RF-067 | T018, T024, T030, T032, T039 |
| RF-068 | T007, T013, T019, T023, T039 |
| RF-069 | T021, T023, T026, T039 |
| RF-070 | T006, T007, T013, T021, T026, T040 |
| RF-071 | T007, T013, T019, T023, T040 |
| RF-072 | T019, T021, T023, T026 |
| RF-073 | T020, T024, T025 |
| RF-074, RF-075, RF-076 | T008, T009, T014, T015 |
| RF-077 | T022, T027, T038 |
| RF-078 | T030, T032, T039 |
| RF-079 | T009, T015, T018, T030, T032, T039 |
| RF-080 | T006, T012, T030, T033 |
| RF-081 | T018, T024, T030, T032, T039 |
| RF-082 | T005, T011 |
| RF-083 | T006, T012, T018, T025, T060 |
| RF-084 | T022, T027 |
| RF-085 | T063, T064 |
| CE-001, CE-002 | T037, T038 |
| CE-003 | T056 |
| CE-004 | T057 |
| CE-005 | T058, T060 |
| CE-011 | T019, T039 |
| CE-006 a CE-010 | Corte 3: fuera de este `tasks.md` |

---

## Revisión QA de tasks

QA en una sola pasada del 2026-12-06 (Claude). Lo que aparezca después va como TK-n. Los números de tarea de esta sección ya siguen la numeración final: al aplicar QT-1 entró la tarea T040 y las tareas desde el antiguo T040 subieron un número (62 tareas en total).

| # | Tipo | Hallazgo | Requisitos | Recomendación | Decisión |
|---|---|---|---|---|---|
| QT-1 | Hueco | La spec dice que se crea un usuario de prueba para los jueces aunque C3 no llegue (spec §7) y que puede ser Premium (QA-5). Ninguna tarea lo crea ni lo marca Premium, y las instrucciones de prueba (#55) lo necesitan | RF-070, RF-071, spec §7 | Tarea nueva en F4: Hugo crea en la demo la cuenta de los jueces, la marca Premium a mano (`update negocios set plan = 'premium'` sobre esa cuenta) y la contraseña solo va en las instrucciones de prueba (#55), nunca en el repositorio | Aceptada (2026-12-06): tarea nueva en F4 |
| QT-2 | Seguridad | T060 pide buscar en el repositorio "valores de los secretos". Para buscarlos hay que leerlos, y la regla 8 lo prohíbe | RF-053, regla 8 | Buscar por patrones, sin leer valores: `git grep -nE "EAA[A-Za-z0-9]{20,}"` (forma de los tokens de Meta), `git grep -nE "(PEY_API_KEY\|PEY_WEBHOOK_SECRET\|WHATSAPP_[A-Z_]+)=.+"` en archivos versionados y `git grep -nE "\b[0-9]{10}\b" -- specs docs` para celulares completos | Aceptada (2026-12-06): búsqueda por patrones |
| QT-3 | Construibilidad | T051 corre la rama de F5 "detrás del túnel": el túnel es la demo pública, así que el miércoles y el jueves la demo serviría código sin unir. Además, mover la prueba de humo de F0 a F5 cambia el plan (§8) sin dejarlo anotado | RF-011, RF-015, plan §8 | Correr la rama en el puerto `8443` del mismo Funnel (Tailscale lo permite en 443, 8443 y 10000) y apuntar ahí el webhook de Meta durante F5; en F7 se apunta a la demo normal. Anotar el cambio de F0 a F5 como `TK-1` en `plan.md §14` | Aceptada (2026-12-06): puerto 8443 y TK-1 |
| QT-4 | Contradicción | T042 depende de "T041 (o T017 si F5 empieza antes de cerrar F4)", pero la rama `feature/46-canal-whatsapp` "sale de `main` tras unir `#36`": si F5 empieza antes, no hay de dónde sacar la rama | Reparto, ramas | F5 empieza solo después de unir `#36` (T041). F4 cierra el miércoles en la mañana, así que se pierde medio día como mucho. Quitar "o T017" | Aceptada (2026-12-06): F5 después de unir #36 |
| QT-5 | Hueco | `docs/operacion-demo.md` dice cómo operar la demo (migraciones, salud, túnel), pero ninguna tarea agrega WhatsApp: dónde está el webhook de Meta, qué dice `whatsapp_configurado`, qué hacer si el token vence o falta una plantilla | RF-055, QP-7 | Agregar a T059 una sección de WhatsApp en `docs/operacion-demo.md`, sin secretos ni celulares | Aceptada (2026-12-06): sección en T059 |
**Bloques de la pasada:**

1. **Coherencia interna**: 61 tareas numeradas seguidas, con casilla, RF, dependencias y «Hecho cuando» (comprobado con un script); el ejemplo de la sección de formato no cuenta. Todas llevan ruta (las manuales, la de la guía de verificación). Las pruebas van antes de su implementación en F1, F2, F3, F5 y F6. Cada fase termina con su cierre. La trazabilidad cubre los 59 RF de C1 y C2 y los CE de esos cortes. QT-4.
2. **Otras specs, el plan y las reglas**: fases, fechas (QP-8), ramas (§8.1), DP-1 a DP-16 y QP-1 a QP-9 están en sus tareas; el cambio de la prueba de humo no está en el plan (QT-3). Spec 003: el comando de la demo usa `--env-file .env.demo` (errata 1). Spec 005: el dispositivo (QP-3) entra en T009, T018 y T030. Usuario de los jueces: QT-1. Issues #36 y #46 se cierran en F4 y F7.
3. **Código**: existen `cuenta_autenticada`, `cargar_por_id`, `Difusor.publicar` (para el evento `whatsapp`), `ReintentosDeAvisos`, `PeySimulado`, `web/tests/servidor_simulado.py` y los archivos de prueba citados. `ZoneInfo("America/Mexico_City")` ya se usa en `backend/app/notificaciones.py:28`, así que no es una dependencia nueva. `ErrorPey` con `estado` 0 cubre tiempo agotado y falta de conexión (`backend/app/pey.py:73-77`), como pide T024. Pruebas: 330 pasan y 50 se omiten.
4. **API de pey**: las tareas usan `metadata.externalMetadata`, `transactions[].datePaid`, `id` y `url` del enlace y los errores de `POST /codi/pn` como dice el plan aprobado. Sin hallazgos nuevos.
5. **Fuentes y dependencias externas**: todas en la tabla de dependencias con dueño y estado; falta la operación de WhatsApp en la demo (QT-5).
6. **Casos límite**: vacío, cero, máximo, celular con espacios o `+52`, repetidos, tardíos, desconocidos, dudosos, simultáneos, medianoche de la Ciudad de México, 320 px y WebKit tienen prueba.
7. **Seguridad y rendimiento**: secretos (QT-2), firmas, `Origin`, topes, celular completo y filtro de direcciones tienen prueba; los tiempos de CE-001, CE-003 y CE-004 se miden en T037, T056 y T057.
8. **Construibilidad y reparto**: F1 es la fase más grande y cabe en un día solo con Grok; F3 y F6 van en paralelo con sus contratos; la demo no debe servir código sin unir (QT-3).

**Erratas (sin efecto en el comportamiento; corregidas el 2026-12-06):**

1. T035 migra la demo sin `--env-file .env.demo`: el comando es `uv run --directory backend --env-file .env.demo python -m app.migraciones aplicar` (y `estado`), como en `docs/operacion-demo.md:32-33`.
2. T044: `test_la_confirmacion_lleva_el_palomita` → `test_la_confirmacion_lleva_la_palomita`.
