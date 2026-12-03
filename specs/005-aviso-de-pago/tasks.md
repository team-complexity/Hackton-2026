# Tasks: Aviso de pago en todas partes — web instalable, notificación y bocina

- **Spec**: [spec.md](spec.md), estado: Aprobada el 2026-11-29 (`E-1` a `E-7`, `QA-1` a `QA-9`; `C-15`, `C-16` y `C-17` aplicados en las specs 001, 002 y 003)
- **Plan**: [plan.md](plan.md), estado: Aprobado el 2026-11-29 (`DP-1` a `DP-17`, `QP-1` a `QP-8`)
- **Fecha**: 2026-11-29
- **Estado**: `Aprobado` · F1 y F2 terminadas (Grok, 2026-11-29). F1 incluye las correcciones de la revisión de Claude aplicadas por Gemini (TK-1, TK-2). F2 incluye las correcciones de la revisión de Claude aplicadas por Codex (TK-3 a TK-7). F3 terminada (Grok, 2026-11-29). F3 incluye las correcciones de la revisión de Claude aplicadas por Gemini (TK-8). F4 terminada (Codex, 2026-11-30). F4 incluye las correcciones de la revisión de Claude aplicadas por Codex y Gemini (TK-10). F5 terminada (Codex, 2026-11-30). F5 incluye las correcciones de pruebas de las revisiones de Claude y de Gemini, aplicadas por Claude (TK-11). F6 terminada (Hugo, con Claude, 2026-12-01). Pruebas reales en Android, iPhone y computadora, con TK-12 a TK-14. CE-013 queda pendiente de #33. F6 cerró antes del jueves 3, así que se cumple la condición de QP-6 y Hugo decidió construir F7 (T052, 2026-12-01). F7 terminada (Claude, con Hugo, 2026-12-02): T052 a T056 hechas el 2026-12-01, con TK-16. T057 con la verificación real en Android y iPhone, dos cobros reales de $0.01 y TK-17; el PR de #124 lo abre Hugo. FN terminada (Claude, 2026-12-02): T058 a T061, con TK-18. La regla 5 dio verde en local; PostgreSQL desechable, en el CI de `main` (`47036973873`). CE-003 no se cumple (límite aceptado por Hugo el 2026-12-01) y CE-013 espera el sonido de #33. Hugo decidió el 2026-12-03 cerrar la spec con esas dos excepciones. Hugo lo aprobó el 2026-11-29. Lo redactó Claude el mismo día. QA de tasks hecha el 2026-11-29: QT-1 a QT-4 decididos por Hugo y aplicados, con las 4 erratas.
- **Entrada**: los documentos de `specs/005-aviso-de-pago/`: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/` y `quickstart.md`

> **Notas para los comandos de spec-kit.**
> - Cada tarea sigue el formato obligatorio `- [ ] T001 [P] [US1] Descripción con ruta del archivo`.
> - `/speckit-implement` la marca como `[X]` al terminarla.
> - Los detalles van como sub-puntos sangrados debajo de la tarea.
> - `[P]` = se puede hacer en paralelo (otros archivos, sin dependencias pendientes).
> - `[US1]` … `[US6]` = historia de la spec (`Historia 1` = `US1` … `Historia 6` = `US6`). F1 es base común y sus tareas no llevan historia.
> - Las casillas van siempre en listas, nunca en tablas (en las tablas no se ven).
> - Todas las rutas son relativas a la raíz del repositorio. Los comandos se corren desde la raíz, salvo que la tarea diga otra cosa.
> - Las fases siguen el plan (`plan.md §8`): `F1` a `F6` son el **corte 1** y `F7` es el **corte 2** (bocina), que solo se construye si F6 cerró a más tardar el jueves 3 de diciembre (`QP-6`).

---

## Reglas de ejecución

1. **Las fases van en el orden del grafo de dependencias.** Cada fase la hace una sola persona o agente: Grok por defecto, o Claude, Codex o Gemini si Hugo lo decide. Claude revisa cada fase. Al empezar se anota en **Estado** (`"F1 en curso (Grok)"`) y al cerrar también (`"F1 terminada (Grok, AAAA-MM-DD)"`).
2. **Pruebas primero (principio V).** Se escriben las pruebas, se ven fallar por la razón esperada y después se implementa.
3. **Solo se hace la tarea pedida.** Nada de funciones sorpresa, retoques cosméticos ni refactorizaciones fuera de la tarea. `#118` (rediseño) y `#115` (framework del front) siguen fuera de alcance.
4. **Si el código obliga a cambiar algo**, se anota en el *Registro de implementación* del plan (`plan.md §14`) como `TK-n`. Si toca una spec aprobada, se presenta como cambio `C-n` (**el siguiente libre es `C-18`**), que Hugo aprueba por separado.
5. **Una fase cierra con tres cosas:**
   - todo en verde:
     - backend: `uv run --directory backend pytest -q`, `uv run --directory backend ruff check .` y `uv run --directory backend ruff format --check .`;
     - web: `uv run --directory backend pytest ../web -q`;
     - estilo del Python de las pruebas de la web: `uv run --directory backend ruff check --config pyproject.toml ../web` y `uv run --directory backend ruff format --config pyproject.toml --check ../web`;
     - PostgreSQL desechable (en F1, F2 y FN, o en CI): `PRUEBAS_DATABASE_URL="postgresql://postgres:postgres@127.0.0.1:5432/pago_facil_prueba" uv run --directory backend pytest tests/test_migraciones_postgres.py tests/test_esquema_postgres.py tests/test_almacen.py -q`;
   - su sección en `specs/005-aviso-de-pago/verification-guide.md`;
   - el mensaje de commit sugerido, con formato `tipo(005): descripción en español`.
   - El commit, el push, las ramas y el pull request los hace Hugo o el dueño de la rama. Los agentes usan Git solo en lectura. Cada PR usa `.github/pull_request_template.md`.
6. **Ninguna prueba automática llama al pey real, al servicio de notificaciones real ni espera tiempo real.** Usan `PeySimulado`, un servicio de notificaciones simulado con `httpx.MockTransport`, `RelojFalso` (`backend/app/reloj.py`, con `dormir` controlado), `AlmacenEnMemoria`, PostgreSQL desechable y `web/tests/servidor_simulado.py`. Las llaves VAPID de las pruebas las genera la propia prueba, nunca se leen de `.env`. Las pruebas de pantalla corren en Chromium (`Pixel 7`) y WebKit (`iPhone 13`); las de lógica pura y las del trabajador real llevan `@pytest.mark.only_browser("chromium")`.
7. **Dinero real**: solo cobros de `$0.01`, solo con cuentas propias y únicamente en F6 (`T050`) y F7 (`T057`), con la autorización de Hugo en ese momento.
8. **Secretos**: nadie lee, imprime, cita ni pega `PEY_API_KEY`, `PEY_WEBHOOK_SECRET`, `DATABASE_URL`, `VAPID_LLAVE_PRIVADA` ni el contenido de `backend/.env` o `backend/.env.demo`. Para saber si las llaves VAPID están puestas se usa `GET /api/avisos/llave` (200 o 503). `VAPID_CONTACTO` lo escribe Hugo.

---

## Reparto

| Fase | Issue · corte | Fecha meta | Quién la hace | Quién la revisa |
|---|---|---|---|---|
| F1 Llaves, migración `0005`, almacén y dispositivo del cobro | `#122` · C1 | lun 30 nov | Grok (dueño humano: Hugo; migración: Juan) | Claude; Juan revisa la migración |
| F2 Notificador y rutas de avisos | `#122` · C1 | mar 1 dic | Grok (Hugo) | Claude |
| F3 Web instalable | `#22` · C1 | mar 1 dic (en paralelo con F1 y F2) | Grok (Leonel) | Claude |
| F4 Avisos en la web y abrir desde la notificación | `#123` · C1 | mié 2 dic | Grok (Leonel) | Claude |
| F5 Animación y sonido de #33 | `#33` · C1 | mié 2 dic | Grok (Leonel · Miguel) | Claude |
| F6 Cierre del corte 1 con $0.01 real | `#22`, `#122`, `#123` · C1 | jue 3 dic | Hugo · Juan (QA) | Hugo (pagos reales) |
| F7 Bocina (solo si F6 cerró el jue 3) | `#124` · C2 | vie 4 dic | Grok (Leonel) | Claude |
| FN Cierre de la spec | 005 | sáb 5 dic, antes de la puerta S3 | Hugo | Claude; Juan y Leonel |

**Ramas y etiquetas (`plan.md §8.1`):**

| Issue | Fases | Rama | Etiqueta en el PR | Base y orden |
|---|---|---|---|---|
| `#133` | Spec, plan y `tasks.md` | `feature/133-spec-005-aviso-de-pago` | `Closes #133` | Sale de `main` y se une primero |
| `#122` | F1 y F2 (servidor y migración `0005`) | `feature/122-aviso-push-servidor` | `Refs #122` (cierra en F6) | Sale de `main` tras unir `#133`. Juan revisa la migración |
| `#22` | F3 (web instalable) | `feature/22-web-instalable` | `Refs #22` (cierra en F6) | Sale de `main`; en paralelo con `#122` |
| `#123` | F4 (avisos en la web) | `feature/123-aviso-en-la-web` | `Refs #123` (cierra en F6) | Sale tras unir `#22` y `#122` |
| `#33` | F5 (animación y sonido) | `feature/33-momento-del-pago` | `Refs #33` (cierra cuando Miguel entregue el sonido con su licencia) | Sale tras unir `#22`; puede ir en paralelo con `#123` si no tocan las mismas líneas de `web/js/vistas.js` y `web/estilos.css` |
| — | F6 (cierre del corte 1) | `docs/005-cierre-corte-1` | `Closes #22`, `Closes #122`, `Closes #123` | Tras unir F1 a F5 |
| `#124` | F7 (bocina) | `feature/124-bocina-de-cobro` | `Closes #124` | Solo si F6 cerró el jue 3 dic |
| — | FN | `docs/005-cierre-fn` | — | Tras F7, o tras F6 si la bocina se cortó |

---

## Dependencias externas

| Dependencia | Dueño | Qué bloquea | Estado |
|---|---|---|---|
| `uv sync --directory backend --locked` en la copia local | Quien implementa | Correr las pruebas desde F1 | Pendiente en cada copia |
| Demo pública con HTTPS y base de datos (spec 003) | Hugo | Instalar la web y recibir notificaciones (F3, F6) | Listo |
| `VAPID_CONTACTO` (con `mailto:` o `https:`) en `backend/.env` y `backend/.env.demo` | Hugo | Mandar notificaciones reales (F6) | Pendiente |
| Copia exportada de la base de la demo antes de aplicar `0005` (spec 003, RF-051) | Hugo | Migrar la demo (F6) | Pendiente |
| Android con Chrome, iPhone con iOS 16.4+ y computadora con Chrome o Edge | Equipo | CE-001, CE-002, CE-010, CE-012, CE-014 (F6, F7) | Por confirmar |
| CoDi activo en banco propio y autorización de Hugo para $0.01 | Hugo | `T050` y `T057` | CoDi activo; autorización al ejecutar |
| Sonido de pago con licencia (#33) | Miguel | Solo RF-037 con archivo y CE-013 con el sonido final; no bloquea C1 | Pendiente |
| Íconos de la identidad visual (#21) y lugar de los controles (#118) | Miguel | Nada: se usan provisionales (DP-12, DP-13) | Pendiente |
| PostgreSQL 17 desechable en local (`PRUEBAS_DATABASE_URL`) | Quien implementa | Pruebas SQL y de almacén en local (en CI siempre corren) | Opcional en local |

---

## Formato de cada tarea

```text
- [ ] T001 [P] [US1] Descripción con la ruta exacta del archivo
  - **RF**: RF-001, RF-002
  - **Dep.**: T000 (o "ninguna")
  - **Hecho cuando**: criterio verificable (prueba que pasa, comando y salida esperada)
```

---

## Fase 1 (F1): Llaves VAPID, migración `0005`, almacén y dispositivo del cobro (`#122`, C1 · lun 30 nov)

**Propósito**: dejar la base que necesitan todas las historias: la librería, la configuración y el script de llaves, la migración, los métodos del almacén y el campo `dispositivo` al crear un cobro.

**Prueba independiente**: con `PeySimulado` y `AlmacenEnMemoria` (y PostgreSQL desechable), un `POST /api/cobros` con `dispositivo` guarda solo su SHA-256, el cobro público no lo muestra, un valor mal formado se rechaza con 422 sin llamar a pey, y el almacén guarda, confirma y retira suscripciones y reserva una sola notificación por pago.

**⚠️ Ninguna historia del servidor (F2) empieza antes de cerrar esta fase.**

- [X] T001 Agregar `pywebpush` 2.x al backend con `uv add --directory backend "pywebpush>=2,<3"` en `backend/pyproject.toml` y `backend/uv.lock`
  - Decisión de Hugo del 2026-11-29 (`plan.md §9.2`, R-1): solo se usan `WebPusher.encode` y `py_vapid.Vapid`.
  - **RF**: RF-047 (prerrequisito)
  - **Dep.**: ninguna
  - **Hecho cuando**: `backend/uv.lock` fija `pywebpush` 2.x y `py-vapid`, y `uv run --directory backend pytest -q` sigue en 227 pasan y 35 se saltan.

### Pruebas de F1 (primero, deben fallar antes de implementar)

- [X] T002 [P] Pruebas de la configuración VAPID y del script de llaves en `backend/tests/test_notificaciones.py`
  - `test_los_avisos_quedan_activos_solo_con_las_tres_variables`: sin alguna de `VAPID_LLAVE_PRIVADA`, `VAPID_LLAVE_PUBLICA` o `VAPID_CONTACTO`, `Configuracion.avisos_activos` es falso.
  - `test_un_contacto_vapid_sin_mailto_ni_https_apaga_los_avisos` (QP-8): `"hugo@ejemplo.test"` o `"http://x"` apagan; `"mailto:prueba@ejemplo.test"` y `"https://ejemplo.test"` encienden (datos ficticios).
  - `test_la_llave_privada_no_sale_en_repr`: `repr(config)` no contiene el valor (es `SecretStr`).
  - `test_el_script_escribe_las_llaves_sin_imprimir_la_privada`: correr `generar_llaves_vapid.main(["--archivo", <tmp>/.env])` con `capsys`; el archivo trae las dos variables y la salida no contiene la privada.
  - `test_el_script_no_pisa_llaves_sin_reemplazar`: con llaves ya escritas, sale con error y no cambia el archivo; con `--reemplazar`, las cambia.
  - `test_la_llave_privada_en_base64url_firma_y_se_verifica` (QP-8): la privada son 43 caracteres base64url (32 bytes) y la pública 87 (65 bytes, sin comprimir); `Vapid.from_raw(privada)` firma unas `claims` y el JWT se verifica con la pública.
  - **RF**: RF-047
  - **Dep.**: T001
  - **Hecho cuando**: las pruebas existen y fallan porque faltan los campos de `config.py` y el script.
- [X] T003 [P] Pruebas del dispositivo del cobro en `backend/tests/test_dispositivo_del_cobro.py`
  - `test_el_dispositivo_se_guarda_con_hash_y_no_sale_en_el_cobro` (CE-015): `POST /api/cobros` con un `dispositivo` ficticio de 43 caracteres guarda `cobro.dispositivo_hash == sha256(dispositivo).hexdigest()`; ni el valor ni el hash aparecen en la respuesta 201, en `GET /api/cobros/{id}`, en `POST /api/cobros/{id}/cancelar`, en los eventos del canal ni en los registros (`caplog`).
  - `test_un_dispositivo_mal_formado_se_rechaza`: 42 o 44 caracteres, `+`, `/`, `=`, número, lista u objeto → 422 con `{"detail": "No se pudo identificar este dispositivo. Recarga la página."}`, cero solicitudes en `PeySimulado`, ningún cobro guardado y sin gastar el límite por IP.
  - `test_un_cobro_sin_dispositivo_se_crea_igual`: sin la clave o con `null` → 201 y `dispositivo_hash is None`.
  - `test_no_hay_forma_de_cambiar_el_dispositivo_de_un_cobro` (RF-053): `POST /api/cobros/{id}/cancelar` con un `dispositivo` en el cuerpo no lo cambia, y ni `RepositorioCobros` ni `Almacen` tienen un método que actualice `dispositivo_hash` de un cobro.
  - **RF**: RF-018, RF-051, RF-052, RF-053 (spec 001 RF-044 a RF-046; CE-015)
  - **Dep.**: T001
  - **Hecho cuando**: las pruebas existen y fallan porque `crear_cobro` ignora `dispositivo` y `Cobro` no tiene `dispositivo_hash`.
- [X] T004 [P] Pruebas del almacén de dispositivos y notificaciones en `backend/tests/test_almacen.py` (parametrizadas en memoria y Postgres)
  - `test_un_cobro_guarda_y_recupera_su_dispositivo_hash` (también después de `cargar_por_id` y `cargar_por_codi_qr`).
  - `test_guardar_un_dispositivo_lo_da_de_alta_y_confirmarlo_no_duplica`: segunda llamada con otro `endpoint` actualiza `endpoint`, llaves y `confirmado_en` y conserva `creado_en` (RF-012).
  - `test_retirar_un_dispositivo_lo_deja_sin_suscripcion_vigente` y `test_una_suscripcion_nueva_reactiva_un_dispositivo_retirado` (vacía `retirado_en`).
  - `test_reservar_una_notificacion_solo_funciona_una_vez`: la segunda reserva del mismo `transaccion_id` devuelve falso (RF-020).
  - `test_marcar_una_notificacion_cambia_estado_intentos_y_clase`: estados `pendiente`, `mandada`, `fallida`, `vencida`; `clase_error` en `temporal`, `rechazada` o `vencida`.
  - `test_las_pendientes_viejas_pasan_a_fallida_al_leerlas`: `notificaciones_pendientes(ahora)` devuelve las `pendiente` con `intentos < 4` y `creada_en` de hace menos de 24 h, y marca `fallida` las más viejas (data-model §3).
  - **RF**: RF-012, RF-020, RF-024 (spec 003 RF-062, RF-063)
  - **Dep.**: T001
  - **Hecho cuando**: las pruebas existen y fallan porque faltan los métodos del almacén.
- [X] T005 [P] Pruebas SQL de la migración `0005` en `backend/tests/test_esquema_postgres.py` y `backend/tests/test_migraciones_postgres.py`
  - Lo hace o lo revisa Juan.
  - `cobros.dispositivo_hash` es `char(64)` opcional con el check «`dispositivo_hash is null or dispositivo_hash ~ '^[0-9a-f]{64}$'`»: un valor con mayúsculas o de 63 caracteres se rechaza.
  - `dispositivos`: llave primaria `dispositivo_hash`; `endpoint`, `p256dh`, `auth`, `creado_en` y `confirmado_en` obligatorios; `retirado_en` opcional.
  - `notificaciones`: llave primaria `transaccion_id` con `references pagos (transaccion_id)`; `cobro_id` con `references cobros (id)`; `dispositivo_hash` con `references dispositivos (dispositivo_hash)`; `estado` solo `pendiente`, `mandada`, `fallida` o `vencida`; `intentos >= 0`; `clase_error` opcional.
  - RLS activado y `revoke all` para `anon` y `authenticated` en las dos tablas; `cobros_con_estado` sigue con `security_invoker` y ahora trae `dispositivo_hash`.
  - La migración corre una sola vez con el comando de la spec 003 y es la siguiente después de `0004`.
  - Actualizar `backend/tests/test_migraciones_postgres.py:194`, `:271`, `:307` y `:452` para que esperen `["0001", "0002", "0003", "0004", "0005"]`.
  - **RF**: RF-020 (spec 003 RF-018, RF-022, RF-062)
  - **Dep.**: T001
  - **Hecho cuando**: las pruebas existen y fallan (o se saltan en local sin `PRUEBAS_DATABASE_URL`, y fallan en CI) porque `0005` no existe.

### Implementación de F1

- [X] T006 Campos VAPID y `avisos_activos` en `backend/app/config.py`, y variables vacías en `backend/.env.example`
  - `vapid_llave_privada: SecretStr = SecretStr("")`, `vapid_llave_publica: str = ""`, `vapid_contacto: str = ""`.
  - Propiedad `avisos_activos`: verdadera solo si las tres tienen valor y el contacto empieza con `mailto:` o `https:` (QP-8).
  - `backend/.env.example`: un bloque comentado con `VAPID_LLAVE_PRIVADA=`, `VAPID_LLAVE_PUBLICA=` y `VAPID_CONTACTO=`, explicando que las llaves las genera el script y que el contacto lo pone Hugo.
  - **RF**: RF-047
  - **Dep.**: T002
  - **Hecho cuando**: las pruebas de configuración de T002 pasan.
- [X] T007 Script de llaves en `backend/scripts/generar_llaves_vapid.py`
  - Genera el par P-256 con `cryptography`: la privada como 32 bytes en base64url sin relleno y la pública como punto sin comprimir (65 bytes) en base64url sin relleno (QP-8, R-7).
  - Escribe `VAPID_LLAVE_PRIVADA` y `VAPID_LLAVE_PUBLICA` en el archivo de `--archivo` (por defecto `backend/.env`; en F6, `backend/.env.demo`). No toca las demás líneas ni `VAPID_CONTACTO`.
  - Si ya hay llaves, sale con un mensaje en español y código distinto de cero, salvo con `--reemplazar`.
  - Solo imprime «Llaves VAPID escritas en <archivo>». Nunca imprime la privada (AGENTS.md §7, DP-14).
  - Se corre con `cd backend && uv run python scripts/generar_llaves_vapid.py`.
  - **RF**: RF-047
  - **Dep.**: T002
  - **Hecho cuando**: las pruebas del script de T002 pasan.
- [X] T008 Migración `supabase/migraciones/0005_notificaciones.sql`
  - Lo hace Juan o la revisa Juan.
  - Columna, tablas, checks, llaves y RLS exactamente como `data-model.md` §1 a §3 y T005.
  - Vuelve a crear `cobros_con_estado` con `create or replace view … with (security_invoker = true)`, igual que `0004` (plan H-8), y repite `revoke all on cobros_con_estado from anon, authenticated`.
  - **RF**: RF-020 (spec 003 RF-018, RF-022, RF-062)
  - **Dep.**: T005
  - **Hecho cuando**: T005 pasa con PostgreSQL desechable.
- [X] T009 `Cobro.dispositivo_hash` en `backend/app/cobros.py` y su lectura y escritura en `backend/app/almacen.py` y `backend/app/almacen_postgres.py`
  - Campo `dispositivo_hash: str | None = None` en `Cobro`; parámetro `dispositivo_hash: str | None = None` en `RepositorioCobros.nuevo`. `Cobro.publico()` **no** lo incluye (RF-052).
  - Memoria: `_CobroPlano` y `_armar` lo guardan y lo leen. Postgres: el `insert into cobros` (`backend/app/almacen_postgres.py:30`) lo escribe y la carga desde `cobros` lo lee. No se agrega ningún `update` (RF-053).
  - **RF**: RF-018, RF-052, RF-053
  - **Dep.**: T003, T004, T008
  - **Hecho cuando**: las pruebas de dispositivo de T004 pasan.
- [X] T010 Métodos de dispositivos y notificaciones en `Almacen` y `AlmacenEnMemoria` (`backend/app/almacen.py`)
  - Firmas abstractas (con `espera: float = 5` como los demás): `guardar_dispositivo(dispositivo_hash, endpoint, p256dh, auth, ahora)`, `dispositivo_vigente(dispositivo_hash) -> Suscripcion | None`, `retirar_dispositivo(dispositivo_hash, ahora)`, `reservar_notificacion(transaccion_id, cobro_id, dispositivo_hash, ahora) -> bool`, `marcar_notificacion(transaccion_id, estado, intentos, clase_error, ahora)` y `notificaciones_pendientes(ahora) -> list[NotificacionPendiente]`.
  - `Suscripcion` y `NotificacionPendiente` son dataclasses pequeñas sin datos personales.
  - **RF**: RF-012, RF-020, RF-024 (spec 003 RF-062, RF-063)
  - **Dep.**: T004
  - **Hecho cuando**: T004 pasa en memoria.
- [X] T011 Los mismos métodos en `AlmacenPostgres` (`backend/app/almacen_postgres.py`)
  - `guardar_dispositivo` con `insert … on conflict (dispositivo_hash) do update` que vacía `retirado_en`; `reservar_notificacion` con `insert … on conflict do nothing` y devuelve si insertó; errores convertidos en `ErrorDeAlmacen` y `ErrorDeDatos` como el resto del archivo.
  - **RF**: RF-012, RF-020, RF-024 (spec 003 RF-062, RF-063)
  - **Dep.**: T008, T010
  - **Hecho cuando**: T004 pasa también con PostgreSQL desechable.
- [X] T012 Campo `dispositivo` en `crear_cobro` (`backend/app/main.py`)
  - `leer_solicitud` (`backend/app/main.py:121`) lee `cuerpo.get("dispositivo")`: `None` o ausente → sin dispositivo; si no es un string que cumpla `^[A-Za-z0-9_-]{43}$` → `HTTPException(422, "No se pudo identificar este dispositivo. Recarga la página.")`, antes de `limite.permitir(ip)` (`contracts/crear-cobro-dispositivo.md`).
  - Pasa `hashlib.sha256(dispositivo.encode()).hexdigest()` a `cobros.nuevo(..., dispositivo_hash=…)`. El valor nunca se escribe en los registros.
  - **RF**: RF-018, RF-051, RF-052 (spec 001 RF-044, RF-046)
  - **Dep.**: T003, T009
  - **Hecho cuando**: T003 pasa y toda la suite del backend sigue en verde.
- [X] T013 Cierre de F1: pruebas, ruff y PostgreSQL desechable en verde; crear `specs/005-aviso-de-pago/verification-guide.md` con la sección F1; commit sugerido
  - Commit sugerido: `feat(005): llaves VAPID, migración 0005, almacén de avisos y dispositivo del cobro (F1)`.
  - F1 y F2 van en la misma rama de `#122`; el PR se abre al cerrar F2.
  - **RF**: RF-012, RF-018, RF-020, RF-047, RF-051 a RF-053
  - **Dep.**: T006, T007, T011, T012
  - **Hecho cuando**: los comandos de la regla 5 dan verde, existe la sección F1 en la guía y el Estado registra F1 terminada.

**Punto de control**: el servidor sabe qué dispositivo creó cada cobro sin poder revelarlo, y la base guarda suscripciones y constancias de notificación.

---

## Fase 2 (F2): Notificador y rutas de avisos (`#122`, C1 · mar 1 dic · Historias 1 y 2 en el servidor)

**Objetivo**: cada pago nuevo, por cualquiera de las 4 vías, manda una sola notificación cifrada al dispositivo del cobro, con reintentos, retiro de suscripciones vencidas y retoma al reiniciar; y la web puede pedir la llave, suscribirse y pedir un aviso de prueba.

**Prueba independiente**: con `PeySimulado`, el servicio de notificaciones simulado y `RelojFalso`, un pago por aviso firmado, reintento, consulta de respaldo o conciliación genera exactamente un mensaje cifrado para el dispositivo del cobro y ninguno para otro; las rutas `/api/avisos/*` responden lo que dice `contracts/avisos-api.md`.

### Pruebas de F2 (primero, deben fallar antes de implementar)

- [X] T014 [P] [US1] Pruebas del texto y del mensaje en `backend/tests/test_notificaciones.py`
  - `test_texto_de_pago_con_miles_concepto_dia_y_hora_de_mexico`: $1,250.50, «Tacos», pagado el 2026-11-29 a las 18:41 UTC → título «PAGO FÁCIL» y cuerpo «Recibiste $1,250.50 · Tacos · 29 nov · 12:41».
  - `test_texto_de_pago_sin_concepto`: «Recibiste $150.00 · 29 nov · 12:41».
  - `test_texto_de_pago_con_monto_distinto`: pedido $25.50, recibido $20.00 → termina en « · Pediste $25.50»; un cobro de monto libre nunca lleva «Pediste».
  - `test_los_meses_salen_de_la_tabla_en_espanol`: los 12 meses (`ene` … `dic`) sin depender del *locale*.
  - `test_texto_de_pago_sin_datos_de_quien_paga` (CE-008): con `metadata` de pey con nombre, CLABE y banco ficticios, nada de eso aparece.
  - `test_el_concepto_va_como_texto`: `<script>alert(1)</script>` queda igual, sin interpretar.
  - `test_el_mensaje_de_pago_lleva_cobro_y_numero_sin_transaccion` (QP-1): `tipo`, `titulo`, `cuerpo`, `cobro_id` y `numero`, sin `transaccion_id` (`contracts/mensaje-push.md`).
  - `test_el_mensaje_de_prueba_no_tiene_monto_ni_recibiste`: tipo `prueba`, cuerpo «Aviso de prueba: así te avisaremos cuando te paguen», sin `cobro_id`, `numero` ni «Recibiste» (RF-015).
  - **RF**: RF-015, RF-026, RF-028, RF-029, RF-030 (CE-008)
  - **Dep.**: T013
  - **Hecho cuando**: las pruebas existen y fallan porque `notificaciones.py` no existe.
- [X] T015 [P] [US1] Pruebas del `Mensajero` en `backend/tests/test_notificaciones.py`
  - Servicio simulado con `httpx.MockTransport` que guarda las peticiones; una suscripción de prueba con su par de llaves generado en la prueba.
  - `test_el_mensaje_va_cifrado_con_los_encabezados_del_contrato`: `Content-Encoding: aes128gcm`, `TTL: 86400`, `Urgency: high`, `Authorization: vapid t=…,k=…`; el JWT trae `aud` igual al origen del `endpoint`, `exp` a 12 h o menos y `sub` igual a `VAPID_CONTACTO`; el cuerpo no contiene «Recibiste» en claro y, descifrado con la llave privada de la suscripción de prueba (`http_ece`), es el JSON del mensaje.
  - `test_las_respuestas_se_clasifican_como_dice_el_contrato`: 201 y 200 → mandada; 404 y 410 → vencida; 429, 500, 503 y 10 s sin respuesta → temporal; 400, 403 y 413 → rechazada.
  - **RF**: RF-023, RF-024, RF-047
  - **Dep.**: T013
  - **Hecho cuando**: las pruebas existen y fallan porque `Mensajero` no existe.
- [X] T016 [US1] Pruebas de integración del `Notificador` en `backend/tests/test_notificaciones.py`
  - Fijar: app de prueba con `PeySimulado`, `RelojFalso`, almacén en memoria, servicio simulado y un dispositivo suscrito.
  - Cómo esperar (QT-2): el `Notificador` de la prueba recibe una espera controlada (no `RelojFalso.dormir`, que adelantaría el reloj de toda la app), y la prueba espera los envíos con `cliente.portal.call(notificador.esperar_envios)`. Los 10 s sin respuesta se simulan con un manejador del transporte que adelanta `RelojFalso` 10 s y lanza `httpx.ReadTimeout`.
  - `test_un_pago_por_aviso_de_pey_se_notifica`, `test_un_pago_por_reintento_se_notifica`, `test_un_pago_por_consulta_de_respaldo_se_notifica` y `test_un_pago_por_conciliacion_se_notifica` (RF-017).
  - `test_un_pago_no_se_notifica_a_otro_dispositivo` (CE-006): dos dispositivos suscritos, el pago del cobro del primero solo llega al primero.
  - `test_un_pago_72_horas_despues_de_un_qr_sin_vencimiento_se_notifica` (CE-007) y `test_un_pago_tardio_de_un_cobro_que_vence_se_notifica`; también un cobro cancelado (RF-019).
  - `test_un_pago_repetido_por_aviso_y_consulta_se_notifica_una_vez` (CE-004): dos avisos con el mismo `transactionId` y la consulta de respaldo → un mensaje.
  - `test_un_aviso_sin_firma_no_notifica_nada` (CE-005).
  - `test_un_pago_sin_dispositivo_o_sin_suscripcion_no_crea_notificacion`: registro «Pago sin dispositivo suscrito cobro=…» y ninguna fila.
  - `test_si_el_servicio_falla_se_reintenta_tres_veces_en_60_segundos` (CE-011): con 500 siempre, intentos en 0, 5, 20 y 60 s de `RelojFalso` y después `fallida`; el pago sigue registrado y publicado en el canal.
  - `test_un_reintento_no_empieza_antes_de_que_termine_el_anterior` (DP-16): con el primer intento sin respuesta por 10 s, el segundo empieza a los 10 s, no a los 5.
  - `test_el_webhook_responde_sin_esperar_al_envio`: con el servicio simulado detenido hasta después de la respuesta, el webhook responde 200 antes del envío.
  - `test_una_suscripcion_410_se_retira_y_no_recibe_mas`: un 410 retira el dispositivo y el pago siguiente no intenta enviar.
  - `test_tras_reiniciar_se_manda_una_notificacion_pendiente` y `test_tras_reiniciar_no_se_repite_una_notificacion_mandada` (DP-16, spec 003 RF-063): con el almacén compartido entre dos apps; una pendiente de hace más de 24 h pasa a `fallida` sin mandarse.
  - `test_al_apagar_se_cancelan_los_envios_y_quedan_pendientes` (DP-16).
  - `test_el_registro_de_la_notificacion_no_tiene_endpoint_ni_datos_de_quien_paga`: «Notificación cobro=<id> resultado=<clase> intentos=<n> tras=<s>», donde `tras` son los segundos entre el registro del pago y la respuesta del servicio (QT-4).
  - `test_si_falla_la_reserva_el_pago_se_notifica_igual` (QT-3): con `reservar_notificacion` lanzando `ErrorDeAlmacen`, el mensaje sale igual, sin fila, y queda «Notificación sin constancia cobro=…».
  - `test_si_falla_marcar_la_notificacion_se_registra` (QT-3): con `marcar_notificacion` lanzando `ErrorDeAlmacen` después de un 201, se registra el fallo y el envío no se repite en esa corrida.
  - `test_un_error_en_un_oyente_no_rompe_el_registro_del_pago`.
  - **RF**: RF-017 a RF-025 (spec 001 RF-049, RF-051; spec 003 RF-063; CE-004 a CE-007, CE-011)
  - **Dep.**: T013
  - **Hecho cuando**: las pruebas existen y fallan porque no hay oyentes ni `Notificador`.
- [X] T017 [P] [US2] Pruebas de las rutas de avisos en `backend/tests/test_avisos_api.py`
  - `GET /api/avisos/llave`: 200 con `{"llave_publica": …}` de 87 caracteres; 503 sin llaves o con el contacto inválido; nunca la privada ni el contacto.
  - `POST /api/avisos/suscripcion`:
    - válida → 200 `{"activo": true}` sin el identificador ni el hash; confirmar la misma no duplica (`test_confirmar_una_suscripcion_la_actualiza_sin_duplicar`); reactiva una retirada;
    - `test_suscripcion_con_endpoint_fuera_de_la_lista_se_rechaza`: `http://fcm.googleapis.com/…`, `https://ejemplo.test/…`, `https://fcm.googleapis.com.ejemplo.test/…`, `https://fcm.googleapis.com@ejemplo.test/…` y uno de más de 2048 caracteres → 422 «La suscripción no es válida»; se aceptan `fcm.googleapis.com`, `web.push.apple.com`, `updates.push.services.mozilla.com` y `wns2-xx.notify.windows.com`;
    - `test_suscripcion_con_llaves_mal_formadas_se_rechaza` (`p256dh` distinto de 87, `auth` distinto de 22, caracteres fuera de base64url);
    - campos extra (`expirationTime`) se ignoran;
    - `test_una_suscripcion_de_mas_de_4_kb_se_rechaza` y `test_una_suscripcion_que_no_es_json_se_rechaza` → 422 «La suscripción no es válida» (DP-17);
    - `test_la_undecima_suscripcion_por_ip_se_rechaza` → 429 «Demasiados intentos. Espera un minuto.»;
    - `Origin` ajeno → 403; sin `Origin` sigue;
    - sin llaves → 503; los registros no traen `endpoint` ni llaves.
  - `POST /api/avisos/prueba`:
    - `test_probar_aviso_manda_solo_al_dispositivo_sin_monto` → 202 `{"enviado": true}` y un mensaje `prueba` solo a ese dispositivo; no crea fila en `notificaciones` ni se reintenta;
    - sin suscripción vigente → 404 «Activa los avisos de pago antes de probar»;
    - `test_el_cuarto_aviso_de_prueba_en_un_minuto_se_rechaza` y `test_el_undecimo_aviso_de_prueba_por_ip_se_rechaza` (con identificadores distintos) → 429 «Espera un minuto para volver a probar»;
    - `dispositivo` mal formado, cuerpo de más de 4 KB o que no es JSON → 422 «La solicitud no es válida»;
    - sin llaves → 503; `Origin` ajeno → 403;
    - `test_un_aviso_de_prueba_con_410_retira_la_suscripcion` (QP-7).
  - `test_crear_cobro_invalido_sigue_con_su_mensaje` (DP-17): los 422 de las rutas de cobros siguen diciendo lo de antes.
  - `test_ninguna_ruta_de_la_web_dispara_una_notificacion_de_pago` (RF-021): crear, cancelar, ver, canal y prueba nunca mandan un mensaje `pago`.
  - **RF**: RF-008, RF-012 a RF-016, RF-021, RF-024, RF-047 a RF-049, RF-052, RF-054 (spec 001 RF-047, RF-048, RF-050)
  - **Dep.**: T013
  - **Hecho cuando**: las pruebas existen y fallan porque las rutas no existen.

### Implementación de F2

- [X] T018 [US1] Texto y mensajes en `backend/app/notificaciones.py`
  - `texto_de_pago(cobro, pago) -> tuple[str, str]`: monto con separador de miles y dos decimales, concepto si lo hay, «d mmm · HH:MM» con `zoneinfo.ZoneInfo("America/Mexico_City")` desde `pago.pagado_en` y una tabla propia de meses, y « · Pediste $X» si `pago.monto_distinto` y el cobro tiene monto (R-8).
  - `mensaje_de_pago(cobro, pago) -> dict` con `tipo`, `titulo`, `cuerpo`, `cobro_id` y `numero` (QP-1); `mensaje_de_prueba() -> dict`.
  - **RF**: RF-015, RF-026, RF-028 a RF-030
  - **Dep.**: T014
  - **Hecho cuando**: T014 pasa.
- [X] T019 [US1] `Mensajero` en `backend/app/notificaciones.py`
  - Cifra con `WebPusher(suscripcion).encode(cuerpo, "aes128gcm")["body"]`; firma con `Vapid.from_raw(llave_privada).sign({"aud": origen, "exp": ahora + 12 h, "sub": contacto})` (QP-8); manda con un `httpx.AsyncClient` inyectable (10 s de espera) los 4 encabezados de `contracts/mensaje-push.md`.
  - Devuelve la clase: `mandada`, `vencida`, `temporal` o `rechazada`. Nunca registra el `endpoint` ni el cuerpo de la respuesta.
  - **RF**: RF-023, RF-024, RF-047
  - **Dep.**: T015, T018
  - **Hecho cuando**: T015 pasa.
- [X] T020 [US1] Oyentes de `registrar_pago` en `backend/app/cobros.py`
  - `RepositorioCobros.agregar_oyente(oyente)`, donde un oyente es `async (cobro, pago) -> None`.
  - En `registrar_pago` (`backend/app/cobros.py:284-336`), después de guardar el pago nuevo y **soltar el candado**, se espera a cada oyente dentro de `try/except Exception`; un error se registra («Oyente de pago falló cobro=%s») y no cambia lo que devuelve `registrar_pago` (DP-1).
  - **RF**: RF-017 (spec 001 RF-049)
  - **Dep.**: T016
  - **Hecho cuando**: `test_un_error_en_un_oyente_no_rompe_el_registro_del_pago` pasa y la suite anterior sigue en verde.
- [X] T021 [US1] `Notificador` en `backend/app/notificaciones.py`
  - Oyente: si `cobro.dispositivo_hash` tiene suscripción vigente, **espera** `reservar_notificacion` y solo si devolvió verdadero programa el envío con `asyncio.create_task` (DP-2, DP-16 regla 1). Si no hay dispositivo o suscripción, registra «Pago sin dispositivo suscrito cobro=…».
  - Si `reservar_notificacion` lanza `ErrorDeAlmacen` o `ErrorDeDatos`, programa el envío igual, sin constancia, y registra «Notificación sin constancia cobro=…». Si falla `marcar_notificacion` después de un envío, lo registra y sigue (QT-3).
  - Recibe una función de espera inyectable (por defecto `reloj.dormir`) y expone `esperar_envios()`, que espera sus tareas en curso, para las pruebas (QT-2).
  - Envío: intentos a los 0, 5, 20 y 60 s desde el primero, cada uno en el momento más tarde entre su marca y el fin del anterior, con `reloj.dormir` (DP-16 regla 2). `mandada` → `marcar_notificacion(mandada)`; `vencida` → `retirar_dispositivo` y `vencida`; `rechazada` o 4 intentos → `fallida`.
  - `arrancar()`: lee `notificaciones_pendientes(ahora)` y programa cada una con los reintentos que le queden (DP-16 regla 3). `apagar()`: cancela las tareas que guarda en un `set` y las deja en `pendiente` (DP-16 regla 4).
  - Registra «Notificación cobro=<id> resultado=<clase> intentos=<n> tras=<s>» sin `endpoint` (RF-025); `tras` son los segundos, con el reloj del servidor, entre el registro del pago y la respuesta del servicio (QT-4).
  - **RF**: RF-017 a RF-025 (spec 003 RF-063)
  - **Dep.**: T016, T019, T020, T011
  - **Hecho cuando**: T016 pasa.
- [X] T022 [US2] Rutas de avisos en `backend/app/avisos.py` y `aviso_de_prueba` en `backend/app/notificaciones.py`
  - Modelos de pydantic: `SuscripcionEntrada` (`dispositivo` con `^[A-Za-z0-9_-]{43}$`; `suscripcion.endpoint` https, máximo 2048 y anfitrión en la lista; `suscripcion.keys.p256dh` con `^[A-Za-z0-9_-]{87}$`; `suscripcion.keys.auth` con `^[A-Za-z0-9_-]{22}$`; campos extra ignorados) y `PruebaEntrada` (`dispositivo`) (DP-17).
  - Lista de anfitriones (DP-5): `fcm.googleapis.com`, `*.push.apple.com`, `updates.push.services.mozilla.com` y `*.notify.windows.com`, comparada contra `urlsplit(endpoint).hostname` y rechazando `userinfo` y puertos.
  - Middleware `TopeDeCuerpo` para `POST /api/avisos/*`: si `Content-Length` o el cuerpo leído pasa de 4096 bytes, responde 422 con el mensaje de la ruta (DP-17). Si lee el cuerpo, se lo vuelve a entregar a la ruta; si no, corta al pasar de 4096 bytes mientras lo recibe.
  - Límites con `LimitePorIp` (`backend/app/eventos.py:30`): 10 suscripciones por minuto por IP; avisos de prueba, 3 por minuto por hash de dispositivo y 10 por IP.
  - `aviso_de_prueba` usa el `Mensajero`; con `vencida` retira la suscripción (QP-7); no guarda fila ni reintenta.
  - Respuestas y mensajes exactamente como `contracts/avisos-api.md`.
  - **RF**: RF-008, RF-012 a RF-016, RF-024, RF-047 a RF-049, RF-052, RF-054
  - **Dep.**: T017, T019, T010
  - **Hecho cuando**: las pruebas de T017, salvo `Origin` y el mensaje de cobros, pasan.
- [X] T023 [US2] Revisión de `Origin` para `POST /api/avisos/*` en `backend/app/origen.py`
  - `_es_post_de_cobro` (`backend/app/origen.py:31-40`) también acepta `/api/avisos/suscripcion` y `/api/avisos/prueba` (DP-15), con su docstring actualizado.
  - **RF**: RF-049, RF-054
  - **Dep.**: T017
  - **Hecho cuando**: las pruebas de `Origin` de T017 y `backend/tests/test_origen_en_posts.py` pasan.
- [X] T024 Conexión en `backend/app/main.py`
  - `errores_de_validacion` (`backend/app/main.py:312-320`) elige el mensaje por `request.url.path`: «La suscripción no es válida» en `/api/avisos/suscripcion`, «La solicitud no es válida» en `/api/avisos/prueba` y el de siempre en las demás (DP-17).
  - Crea `Mensajero` y `Notificador` solo si `config.avisos_activos`, registra el oyente con `cobros.agregar_oyente`, agrega `TopeDeCuerpo` e incluye el router de `avisos.py` antes de montar `StaticFiles` (`main.py:530`).
  - `ciclo_de_vida`: `notificador.arrancar()` después de `almacen.abrir()` y `notificador.apagar()` antes de `almacen.cerrar()`.
  - **RF**: RF-017, RF-047, RF-048 (spec 003 RF-063)
  - **Dep.**: T021, T022, T023
  - **Hecho cuando**: T014 a T017 pasan y toda la suite del backend sigue en verde.
- [X] T025 Cierre de F2: regla 5 en verde, sección F2 en `verification-guide.md` y PR de `#122`
  - Commit sugerido: `feat(005): notificación de pago desde el servidor con reintentos y rutas de avisos (F2)`.
  - PR `feature/122-aviso-push-servidor` con `Refs #122` (cierra en F6, con el $0.01 real). Juan revisa la migración `0005`.
  - **RF**: RF-008, RF-012 a RF-030, RF-047 a RF-049, RF-054
  - **Dep.**: T024
  - **Hecho cuando**: los comandos de la regla 5 dan verde, existe la sección F2 y el Estado registra F2 terminada.

**Punto de control**: con el servicio simulado, cada pago se notifica una vez al dispositivo correcto y el aviso de prueba funciona.

---

## Fase 3 (F3): Web instalable (`#22`, C1 · mar 1 dic · en paralelo con F1 y F2 · Historia 3)

**Objetivo**: la web se instala con nombre e ícono, abre sin barra del navegador, siempre trae la versión nueva y muestra su página sin conexión.

**Prueba independiente**: en Playwright, el manifiesto y las metas cumplen `contracts/web-avisos.md` §1, la página registra `/sw.js` con `updateViaCache: "none"`, y con `trabajador_real` en Chromium la web sin conexión muestra «Sin conexión: no se puede cobrar. Revisa tu internet.».

### Pruebas de F3 (primero, deben fallar antes de implementar)

- [X] T026 [P] [US3] Dobles de las API del navegador en `web/tests/conftest.py` y pruebas de instalable en `web/tests/test_instalable.py`
  - `_ARRANQUE` suma dobles que registran lo pedido (R-10): `navigator.serviceWorker.register` (en `window.__trabajadores`), `ready`, `getRegistration`, `Notification` (con `permission` controlable y `requestPermission` contado), `PushManager.subscribe` y `getSubscription` (controlables). Activos por defecto, así que las pruebas de las specs 002 y 004 no cambian (QP-5).
  - `test_el_manifiesto_tiene_nombre_iconos_y_pantalla_completa`: `web/manifest.json` con `name` y `short_name` «PAGO FÁCIL», `start_url` y `scope` `/`, `display` `standalone`, `lang` `es-MX`, colores iguales a los de `web/estilos.css`, e íconos 192×192, 512×512 y 512×512 `maskable` que existen y son PNG de esos tamaños; existe la insignia de 96×96.
  - `test_la_pagina_trae_las_metas_de_instalacion`: `index.html` tiene `<link rel="manifest">`, `<meta name="theme-color">`, `<link rel="apple-touch-icon">` (180×180) y `<meta name="apple-mobile-web-app-capable" content="yes">`.
  - `test_la_pagina_registra_el_trabajador_sin_cache`: `register("/sw.js", {scope: "/", updateViaCache: "none"})`.
  - **RF**: RF-001, RF-002, RF-004
  - **Dep.**: ninguna (rama de `#22` desde `main`)
  - **Hecho cuando**: las pruebas existen y fallan porque no hay manifiesto, metas ni registro.
- [X] T027 [P] [US3] Pruebas puras de `debe_guardarse` en `web/tests/test_instalable.py` (`only_browser("chromium")`)
  - `test_el_trabajador_nunca_guarda_respuestas_de_la_api`: `debe_guardarse` es falso para `/api/…`, para otro origen y para todo lo que no sea `GET`; ninguna respuesta se guarda en ningún caso (RF-003).
  - **RF**: RF-003
  - **Dep.**: ninguna
  - **Hecho cuando**: la prueba existe y falla porque `web/js/sw_logica.js` no existe.
- [X] T028 [US3] Accesorio `trabajador_real` en `web/tests/conftest.py` y sus pruebas en `web/tests/test_instalable.py` (`only_browser("chromium")`, QP-5)
  - `trabajador_real` quita el doble de `serviceWorker` para esa página.
  - `test_el_trabajador_se_activa_sin_esperar_y_toma_las_paginas`: tras la primera carga, `navigator.serviceWorker.controller` existe sin recargar dos veces.
  - `test_sin_conexion_se_muestra_la_pagina_de_sin_conexion`: con `context.set_offline(True)`, una navegación a `/` muestra «Sin conexión: no se puede cobrar. Revisa tu internet.».
  - **RF**: RF-004, RF-005
  - **Dep.**: T026
  - **Hecho cuando**: las pruebas existen y fallan porque no hay trabajador.

### Implementación de F3

- [X] T029 [P] [US3] `web/manifest.json` e íconos provisionales en `web/iconos/` (DP-12)
  - Manifiesto con los campos de `contracts/web-avisos.md` §1.
  - PNG de 192, 512, 512 `maskable`, 180 (iPhone) y una insignia monocroma de 96: fondo verde de `estilos.css` con «PF» en blanco, hechos con cualquier editor (sin dependencias nuevas en el repositorio). Se reemplazan cuando Miguel entregue #21.
  - **RF**: RF-001, RF-002
  - **Dep.**: T026
  - **Hecho cuando**: las pruebas del manifiesto de T026 pasan.
- [X] T030 [P] [US3] Página `web/sin_conexion.html`
  - Con su propia `<meta>` de CSP igual a la de `index.html`, `estilos.css` y el texto «Sin conexión: no se puede cobrar. Revisa tu internet.».
  - **RF**: RF-005
  - **Dep.**: T028
  - **Hecho cuando**: existe y se ve a 320 px sin desplazamiento horizontal.
- [X] T031 [US3] Trabajador `web/sw.js` y `web/js/sw_logica.js`
  - `sw_logica.js` (script clásico, sin `export`, que expone sus funciones en `self`): `debe_guardarse(peticion)`.
  - `sw.js` hace `importScripts("/js/sw_logica.js")`. En `install`, guarda en la caché `pago-facil-v1` `sin_conexion.html`, `estilos.css` y los íconos, y llama `skipWaiting()`. En `activate`, borra otras cachés y llama `clients.claim()`. En `fetch` del mismo origen, `GET` y fuera de `/api/`, va a la red primero y, si una navegación falla, responde `sin_conexion.html`. Nunca guarda respuestas. A `/api/` y a otros orígenes no los toca (R-3, DP-7).
  - **RF**: RF-003, RF-004, RF-005
  - **Dep.**: T027, T028, T030
  - **Hecho cuando**: T027 y T028 pasan.
- [X] T032 [US3] Metas en `web/index.html` y registro del trabajador en `web/js/app.js`
  - Las 4 etiquetas de T026 en `<head>`, sin tocar la CSP (`web/index.html:6-9`).
  - `registrar_trabajador()` al cargar: si existe `navigator.serviceWorker`, `register("/sw.js", {scope: "/", updateViaCache: "none"})`; un fallo no rompe el cobro.
  - **RF**: RF-001, RF-002, RF-004
  - **Dep.**: T029, T031
  - **Hecho cuando**: T026 pasa y toda la suite de la web sigue en verde en Chromium y WebKit.
- [X] T033 Cierre de F3: regla 5 en verde, sección F3 en `verification-guide.md` y PR de `#22`
  - Verificación manual por el túnel (Leonel): instalar en Android, iPhone y computadora y abrir desde el ícono, sin barra del navegador (CE-010, `quickstart.md` §3 pasos 1 a 3).
  - Commit sugerido: `feat(005): web instalable con manifiesto, íconos provisionales y trabajador red primero (F3)`.
  - PR `feature/22-web-instalable` con `Refs #22` (cierra en F6).
  - **RF**: RF-001 a RF-005 (CE-010)
  - **Dep.**: T032
  - **Hecho cuando**: los comandos de la regla 5 dan verde, existe la sección F3 y el Estado registra F3 terminada.

**Punto de control**: la web se instala y abre como app en los tres sistemas.

---

## Fase 4 (F4): Avisos en la web y abrir el pago desde la notificación (`#123`, C1 · mié 2 dic · Historias 1, 2 y 4 en la web)

**Objetivo**: el dueño activa y prueba los avisos; el trabajador muestra cada notificación (en silencio si la página está a la vista); al tocarla se abre el pago, y un pago ya notificado no vuelve a sonar.

**Prueba independiente**: con los dobles y `servidor_simulado.py`, cada estado del apartado de avisos muestra lo de `contracts/web-avisos.md` §3; las funciones puras del trabajador arman la notificación y la URL; abrir `/?cobro=<id>&pago=<numero>` muestra el pago sin sonido.

### Pruebas de F4 (primero, deben fallar antes de implementar)

- [X] T034 [P] [US2] Rutas de avisos en `web/tests/servidor_simulado.py` y pruebas del apartado en `web/tests/test_avisos.py`
  - `servidor_simulado.py`: `POST /api/cobros` acepta `dispositivo` (422 con el mensaje del contrato si no cumple `^[A-Za-z0-9_-]{43}$`) y lo anota; `GET /api/avisos/llave`, `POST /api/avisos/suscripcion` y `POST /api/avisos/prueba` con respuestas controlables desde la prueba (200, 202, 404, 429, 503) y registro de lo recibido.
  - `test_el_identificador_se_crea_una_vez_y_viaja_en_cada_cobro` (RF-051): 43 caracteres base64url en `pago_facil_dispositivo`, igual en dos cobros y en las rutas de avisos; sin `localStorage` usable, el cobro se crea sin `dispositivo` y el apartado dice que en ese navegador no hay avisos.
  - `test_en_iphone_sin_instalar_se_muestran_los_pasos` (WebKit, `navigator.standalone === false`).
  - `test_navegador_sin_notificaciones_avisa_que_solo_hay_aviso_en_pagina`.
  - `test_permiso_rechazado_explica_como_activarlo_y_se_sigue_cobrando` y `test_sin_notificaciones_un_cobro_completo_funciona_como_en_la_002` (CE-009): monto, QR, pago y «Pago recibido» iguales que en la spec 002.
  - `test_el_permiso_solo_se_pide_al_tocar_activar_avisos`: con `default`, se ve el botón «Activar avisos de pago» y la frase, y `requestPermission` no se llama al cargar.
  - `test_al_aceptar_el_permiso_se_registra_la_suscripcion_y_se_ve_activados`: llave → `subscribe({userVisibleOnly: true, applicationServerKey})` → `POST /api/avisos/suscripcion` → «Avisos de pago activados» y «Probar aviso»; si algo falla, «No se pudieron activar los avisos. Intenta de nuevo.».
  - `test_un_dispositivo_suscrito_confirma_su_registro_al_abrir` (RF-012).
  - `test_con_permiso_y_sin_suscripcion_se_vuelve_a_suscribir_sin_preguntar` (QP-3): con `granted` y `getSubscription()` en `null`, se suscribe sin llamar `requestPermission`; si falla, aparece «Activar avisos de pago» y al tocarlo reintenta sin pedir el permiso.
  - `test_probar_aviso_muestra_el_mensaje_del_servidor`: 202 sin mensaje de error; 404 y 429 muestran el `detail`.
  - `test_los_controles_de_avisos_caben_en_320_px_y_tienen_nombre_accesible` (RF-055): sin desplazamiento horizontal a 320 px, nombres accesibles en español, y el apartado no aparece en las vistas QR ni Pago recibido.
  - **RF**: RF-006 a RF-016, RF-051, RF-055 (CE-009)
  - **Dep.**: T025, T033
  - **Hecho cuando**: las pruebas existen y fallan porque `avisos.js` y el apartado no existen.
- [X] T035 [P] [US1] Pruebas puras del trabajador en `web/tests/test_avisos.py` (`only_browser("chromium")`)
  - `test_con_ventana_a_la_vista_la_notificacion_es_silenciosa`: `opciones_de_notificacion(mensaje, true).silent === true`; con `false`, `silent === false`.
  - `test_el_trabajador_siempre_muestra_una_notificacion`: para `pago` y `prueba`, `opciones_de_notificacion` devuelve título, cuerpo, `icon`, `badge` y `data`, y el manejador de `push` de `sw.js` llama `showNotification` dentro de `event.waitUntil` (revisión del texto de `sw.js`).
  - `test_el_tag_identifica_el_pago_por_cobro_y_numero` (QP-1): `tag === "pago-<cobro_id>-<numero>"`; en la prueba, `tag === "prueba"`.
  - `test_el_aviso_de_prueba_vuelve_a_sonar_con_el_mismo_tag` (QP-7): la prueba lleva `renotify: true`.
  - `test_la_busqueda_de_ventanas_incluye_las_no_controladas` (QP-7): `OPCIONES_DE_BUSQUEDA` es `{type: "window", includeUncontrolled: true}`.
  - `test_la_url_al_tocar_lleva_cobro_y_numero` (QP-1): `url_al_tocar` da `/?cobro=<id>&pago=<numero>` en un pago y `/` en la prueba.
  - `test_notificado_solo_se_manda_sin_ventana_a_la_vista` (QT-1): `mensaje_para_ventanas(mensaje, true)` es `null`; con `false`, es `{tipo: "notificado", cobro_id, numero}`; en la prueba, siempre `null`.
  - **RF**: RF-014, RF-031, RF-032, RF-035
  - **Dep.**: T033
  - **Hecho cuando**: las pruebas existen y fallan porque esas funciones no existen.
- [X] T036 [P] [US4] Pruebas de abrir el pago en `web/tests/test_abrir_desde_notificacion.py`
  - `test_tocar_la_notificacion_del_cobro_en_pantalla_abre_pago_recibido`: cargar `/?cobro=<id>&pago=1` del cobro en pantalla, ya pagado → vista Pago recibido sin sonido ni vibración, y la URL queda en `/`.
  - `test_tocar_la_notificacion_de_un_cobro_anterior_muestra_su_aviso`: cobro anterior en escucha → aviso de spec 002 RF-045 sin sonido, sin cambiar la vista.
  - `test_tocar_la_notificacion_de_un_cobro_fuera_de_escucha_muestra_su_aviso`: cobro fuera de escucha → aviso de spec 002 RF-080 con monto y concepto, sin abrir un canal para ese cobro.
  - `test_un_cobro_que_no_existe_solo_limpia_la_url`: 404 → nada visible y URL `/`.
  - `test_el_mensaje_abrir_pago_hace_lo_mismo_con_la_pagina_abierta`: un `postMessage({tipo: "abrir_pago", cobro_id, numero})` simulado desde el doble de `serviceWorker` da los mismos resultados.
  - `test_un_pago_ya_notificado_no_vuelve_a_sonar` (RF-035): `postMessage({tipo: "notificado", cobro_id, numero})` y después el mismo pago por el canal → se muestra sin sonido ni vibración.
  - `test_un_pago_notificado_igual_se_muestra_al_llegar_por_el_canal` (QT-1): después de `notificado`, el pago del cobro en pantalla sigue llevando a Pago recibido; `notificado` no toca la marca de `Avisados`.
  - **RF**: RF-032 a RF-035 (spec 002 RF-029, RF-045, RF-075, RF-080; CE-003 en automático)
  - **Dep.**: T033
  - **Hecho cuando**: las pruebas existen y fallan porque la página no lee `?cobro&pago` ni escucha al trabajador.

### Implementación de F4

- [X] T037 [US2] Rutas nuevas en `web/js/servidor.js`
  - `crear_cobro` (`web/js/servidor.js:28`) agrega `dispositivo` si hay identificador.
  - Nuevas `pedir_llave()`, `mandar_suscripcion(dispositivo, suscripcion)` y `pedir_prueba(dispositivo)`, que devuelven el `detail` en los errores, igual que las existentes.
  - **RF**: RF-008, RF-012, RF-014, RF-051
  - **Dep.**: T034
  - **Hecho cuando**: las pruebas de T034 que dependen solo del servidor dejan de fallar por rutas.
- [X] T038 [US2] Módulo `web/js/avisos.js`
  - Identificador con `crypto.getRandomValues` (32 bytes, base64url, en `pago_facil_dispositivo`), creado una vez; si `localStorage` falla, sin identificador.
  - Estado del apartado según la tabla de `contracts/web-avisos.md` §3, en ese orden, incluida la fila «`granted` y sin suscripción» (QP-3).
  - «Activar avisos de pago» → `Notification.requestPermission()` solo al tocar; con `granted`, llave → `subscribe` → `mandar_suscripcion`. Confirmación en silencio al abrir. «Probar aviso» → `pedir_prueba` y su `detail`.
  - **RF**: RF-006 a RF-016, RF-051
  - **Dep.**: T034, T037
  - **Hecho cuando**: T034 pasa, salvo lo de diseño de T041.
- [X] T039 [US1] `push` y `notificationclick` en `web/sw.js` y `web/js/sw_logica.js`
  - `sw_logica.js`: `opciones_de_notificacion(mensaje, hay_ventana_visible)`, `mensaje_para_ventanas(mensaje, hay_ventana_visible)`, `url_al_tocar(mensaje)` y `OPCIONES_DE_BUSQUEDA` como en T035.
  - `push`: dentro de `event.waitUntil`, `clients.matchAll(OPCIONES_DE_BUSQUEDA)`, `showNotification` siempre y, solo si ninguna ventana estaba a la vista, `postMessage({tipo: "notificado", cobro_id, numero})` a cada ventana (contrato §2, QT-1).
  - `notificationclick`: cierra; si hay ventana, `focus()` y `postMessage({tipo: "abrir_pago", cobro_id, numero})`; si no, `clients.openWindow(url_al_tocar(mensaje))`. En la prueba, solo enfoca o abre `/`.
  - **RF**: RF-014, RF-031, RF-032, RF-035
  - **Dep.**: T035, T031
  - **Hecho cuando**: T035 pasa.
- [X] T040 [US4] Abrir desde la notificación y pagos notificados en `web/js/app.js`
  - Al cargar, si la URL trae `cobro` y `pago` (número entero), `ver_cobro(cobro)`: si es el cobro en pantalla → Pago recibido; si es un cobro anterior en escucha → `mostrar_aviso_anterior` (spec 002 RF-045); si no está en escucha → `mostrar_aviso_anterior` con el monto y el concepto de ese pago, sin abrir canal (spec 002 RF-080). Siempre sin sonido. Después `history.replaceState(null, "", "/")`. Con 404, solo limpia la URL.
  - `navigator.serviceWorker.addEventListener("message", …)`: `abrir_pago` hace lo mismo; `notificado` anota `"<cobro_id>:<numero>"` en un `Set` en memoria (QP-1, DP-9). No toca la marca de `Avisados`: el pago se sigue mostrando cuando llega por el canal o la consulta (QT-1).
  - Antes de sonar un pago nuevo, se revisa el `Set`: si está, se muestra sin sonido ni vibración (RF-035).
  - **RF**: RF-033, RF-034, RF-035 (spec 002 RF-029, RF-075, RF-080)
  - **Dep.**: T036, T039
  - **Hecho cuando**: T036 pasa y las pruebas de las specs 002 y 004 siguen en verde.
- [X] T041 [US2] Apartado «Avisos» en `web/index.html` y `web/estilos.css` (lugar provisional, DP-13)
  - Un `<details>` con `<summary>Avisos</summary>` debajo del teclado, con los controles de T038; oculto en las vistas QR y Pago recibido; usable a 320 px; texto con `textContent`.
  - **RF**: RF-006, RF-013, RF-055
  - **Dep.**: T038
  - **Hecho cuando**: toda la prueba T034 pasa en Chromium y WebKit.
- [X] T042 Cierre de F4: regla 5 en verde, sección F4 en `verification-guide.md` y PR de `#123`
  - Commit sugerido: `feat(005): activar y probar avisos, notificación en la web instalada y abrir el pago al tocarla (F4)`.
  - PR `feature/123-aviso-en-la-web` con `Refs #123` (cierra en F6).
  - **RF**: RF-006 a RF-016, RF-031 a RF-035, RF-051, RF-055
  - **Dep.**: T040, T041
  - **Hecho cuando**: los comandos de la regla 5 dan verde, existe la sección F4 y el Estado registra F4 terminada.

**Punto de control**: con la demo encendida, un dispositivo puede activar los avisos, recibir la prueba y abrir un pago desde la notificación.

---

## Fase 5 (F5): Animación y sonido de pago recibido (`#33`, C1 · mié 2 dic · Historia 5)

**Objetivo**: la vista Pago recibido tiene una animación corta que respeta "reducir movimiento", y el sonido de #33 se usa en cuanto Miguel lo entregue.

**Prueba independiente**: en Playwright, la vista Pago recibido trae la animación de 600 ms, sin movimiento con `reduced_motion="reduce"`, y suena el archivo de #33 solo si el servidor lo entrega.

- [X] T043 [P] [US5] Pruebas en `web/tests/test_animacion.py`
  - `servidor_simulado.py` permite reemplazar el texto de `/sonidos/sonidos.json`, programar los bytes y el estado de archivos en `/sonidos/` y comprobar las peticiones. Al reiniciar vuelve a servir los archivos de `web/sonidos/` (TK-11).
  - Se comprueban las animaciones de escala y trazo, anotadas al empezar con `animationstart`: una iteración, hasta 1.5 s contando el retraso, escala que empieza por debajo de 1 y termina en 1, trazo que empieza oculto y termina dibujado, estado final visible y reinicio de las dos en el segundo pago. La palomita es decorativa y cabe a 320 px.
  - Con `page.emulate_media(reduced_motion="reduce")`, la palomita se ve completa y el fondo cambia a verde sin movimiento.
  - Se lee la fuente del último `play()` audible con el doble de `_ARRANQUE`: el manifiesto con `{"pago": null}` explícito, las respuestas inválidas y los fallos de red conservan el WAV. Un nombre válido con respuesta 200 reproduce los bytes servidos mediante una URL `blob:`, en el `play()` silencioso del desbloqueo y en el audible del pago. La fuente cambia una sola vez, al empezar la siguiente reproducción y no al terminar la descarga.
  - **RF**: RF-036, RF-037, RF-038, RF-039
  - **Dep.**: T033
  - **Hecho cuando**: las pruebas existen y fallan porque no hay animación ni carga del archivo.
- [X] T044 [US5] Animación en `web/estilos.css` y `web/js/vistas.js`
  - `mostrar_pagado` (`web/js/vistas.js:534`) reinicia `pago-animado`. El CSS hace una escala de 0.9 a 1 y dibuja la palomita en 600 ms. Con `@media (prefers-reduced-motion: reduce)`, la palomita se ve completa desde el principio (R-11).
  - **RF**: RF-038, RF-039
  - **Dep.**: T043
  - **Hecho cuando**: las pruebas de animación de T043 pasan.
- [X] T045 [US5] Sonido de #33 en `web/js/sonido.js` y `web/sonidos/sonidos.json`
  - Al cargar lee `/sonidos/sonidos.json`, que se entrega con `{"pago": null}`. Si recibe 200 y un nombre simple `.mp3` o `.wav`, descarga ese archivo. Con 200 crea su URL `blob:` y la aplica al empezar la siguiente reproducción. Ante `null`, datos inválidos o un fallo conserva el WAV de dos tonos. Se mantienen las condiciones de la spec 002 (RF-054, RF-055).
  - **RF**: RF-036, RF-037
  - **Dep.**: T043
  - **Hecho cuando**: las pruebas de sonido de T043 pasan.
- [X] T046 [P] [US5] Componentes de terceros en `web/README.md`
  - Una sección que declare que el sonido de dos tonos se genera en el código y que la animación es CSS propia. Para entregar #33, se sube el archivo a `web/sonidos/`, se escribe su nombre en `sonidos.json` y se completa la fila con su autor, licencia que permita usarlo y enlace (RF-040).
  - **RF**: RF-040
  - **Dep.**: T043
  - **Hecho cuando**: la sección existe y Claude la revisa.
- [X] T047 Cierre de F5: regla 5 en verde, sección F5 en `verification-guide.md` y PR de `#33`
  - Commit sugerido: `feat(005): animación de pago recibido con reducir movimiento y sonido de #33 cuando llegue (F5)`.
  - PR `feature/33-momento-del-pago` con `Refs #33`.
  - **RF**: RF-036 a RF-040
  - **Dep.**: T044, T045, T046
  - **Hecho cuando**: los comandos de la regla 5 dan verde, existe la sección F5 y el Estado registra F5 terminada.

---

## Fase 6 (F6): Cierre del corte 1 con un pago real de $0.01 (C1 · jue 3 dic)

**Objetivo**: la demo pública manda notificaciones reales en Android y en iPhone instalado, medidas contra los CE.

**Prueba independiente**: la guía de `quickstart.md` §3 completa, con los tiempos anotados.

- [X] T048 Llaves VAPID de la demo en `backend/.env.demo` (Hugo)
  - `cd backend && uv run python scripts/generar_llaves_vapid.py --archivo .env.demo`; Hugo escribe `VAPID_CONTACTO` en `backend/.env.demo` (y en `backend/.env` si hace falta).
  - **RF**: RF-047
  - **Dep.**: T025, T042, T047
  - **Hecho cuando**: `GET /api/avisos/llave` en la demo responde 200, sin que nadie haya visto la llave privada.
- [X] T049 Migración `0005` en la base de la demo (Hugo · Juan)
  - Exportar antes la copia de la base de la demo (spec 003 RF-051) y aplicar `0005` con el comando de la spec 003 (RF-017).
  - **RF**: RF-020 (spec 003 RF-017, RF-018, RF-051, RF-054)
  - **Dep.**: T048
  - **Hecho cuando**: `GET /salud` responde bien y la migración figura como aplicada.
- [X] T050 Verificación real del corte 1 con `specs/005-aviso-de-pago/quickstart.md` §3 (Hugo · Juan), con la autorización de Hugo para cada $0.01
  - Los pasos 1 a 12 de `quickstart.md` §3 en Android, iPhone instalado y computadora. En iPhone, el cobro se crea desde la web instalada.
  - Anotar cada tiempo de CE-001 y CE-002 (9 de cada 10 en menos de 5 s), CE-003, CE-010, CE-012 y CE-013 (4 de 4 integrantes).
  - Cómo se mide CE-001 y CE-002 (QT-4): con cronómetro, desde que la app del banco confirma el pago hasta que aparece la notificación. Es una cota superior que incluye el tiempo de pey. Si un intento pasa de 5 s, se revisa el `tras=` de su registro para separar la parte del servidor.
  - **RF**: RF-001 a RF-040, RF-047 a RF-055 (CE-001 a CE-003, CE-010, CE-012, CE-013)
  - **Dep.**: T049
  - **Hecho cuando**: cada paso tiene su resultado anotado; lo que falle se anota como `TK-n` en `plan.md §14`.
- [X] T051 Cierre de F6 y del corte 1: sección F6 en `verification-guide.md`, entrega a Miguel y PR de cierre
  - Entregar `quickstart.md` y `verification-guide.md` a Miguel (`#87`) para la guía QA de `docs/qa/`; si no existe, anotarlo en el PR.
  - Anotar en el Estado la fecha de cierre de F6: decide si F7 se construye (QP-6).
  - Commit sugerido: `docs(005): cierre del corte 1 con notificación real en Android y iPhone (F6)`.
  - PR `docs/005-cierre-corte-1` con `Closes #22`, `Closes #122` y `Closes #123`.
  - **RF**: todos los `[C1]`
  - **Dep.**: T050
  - **Hecho cuando**: existe la sección F6, el PR está abierto y el Estado registra F6 terminada con su fecha.

**Punto de control (puerta del corte 1)**: el negocio se entera de un pago real con la pantalla bloqueada.

---

## Fase 7 (F7): Bocina de cobro (`#124`, C2 · vie 4 dic · Historia 6) — solo si F6 cerró a más tardar el jueves 3 de diciembre

**Objetivo**: con la página abierta, el celular dice «Recibiste ciento cincuenta pesos» después del sonido.

**Prueba independiente**: `monto_hablado` da los textos de CE-014, y con el doble de `speechSynthesis` cada pago con sonido se anuncia una vez y en orden.

- [X] T052 Revisar la condición de QP-6 en `specs/005-aviso-de-pago/tasks.md` y `specs/005-aviso-de-pago/plan.md`
  - Si F6 no cerró a más tardar el 2026-12-03: marcar T053 a T057 como cortadas, anotar `TK-n` en `plan.md §14` («F-12 cortada por §6.4 del flujo de construcción, QP-6») y pasar a FN.
  - **RF**: RF-041 a RF-046, RF-050
  - **Dep.**: T051
  - **Hecho cuando**: el Estado dice «F7 en curso» o «F7 cortada (QP-6)».
- [X] T053 [P] [US6] Doble de `speechSynthesis` en `web/tests/conftest.py` y pruebas en `web/tests/test_bocina.py`
  - Doble: `getVoices()` controlable, `speak()` que registra el texto y la voz y dispara `onend` a pedido.
  - `test_monto_hablado_*` (`only_browser("chromium")`, CE-014): 1 → «un centavo», 100 → «un peso», 2100 → «veintiún pesos», 15000 → «ciento cincuenta pesos», 15050 → «ciento cincuenta pesos con cincuenta centavos», 100000 → «mil pesos», 125050 → «mil doscientos cincuenta pesos con cincuenta centavos», 99999999 → «novecientos noventa y nueve mil novecientos noventa y nueve pesos con noventa y nueve centavos»; también 99999999999 (el máximo del contrato).
  - `test_la_bocina_viene_encendida`: sin `pago_facil_bocina`, un pago con sonido dice «Recibiste ciento cincuenta pesos».
  - `test_el_control_de_la_bocina_se_recuerda`: el interruptor «Anunciar pagos en voz alta» guarda `"si"` o `"no"` y, apagada, solo suena.
  - `test_se_prefiere_la_voz_de_mexico`: con `es-ES` y `es-MX`, usa `es-MX`; solo con `es-ES`, usa esa.
  - `test_sin_voz_en_espanol_no_se_habla`.
  - `test_los_anuncios_van_en_cola`: dos pagos seguidos; el segundo `speak` llega después del `onend` del primero.
  - `test_un_pago_mostrado_sin_sonido_no_se_anuncia`: sonido bloqueado, recuperados al abrir y ya notificados no se anuncian, ni después del toque que reactiva el sonido (RF-050).
  - `test_el_primer_toque_desbloquea_la_voz`: el toque que desbloquea el sonido dice un enunciado vacío.
  - **RF**: RF-041 a RF-046, RF-050 (CE-014)
  - **Dep.**: T052
  - **Hecho cuando**: las pruebas existen y fallan porque `bocina.js` no existe.
- [X] T054 [US6] Módulo `web/js/bocina.js`
  - `monto_hablado(centavos)` puro, en español de México, de 1 a 99 999 999 999 centavos; elección de voz, cola con `onend` y preferencia en `pago_facil_bocina` como `contracts/web-avisos.md` §6.
  - **RF**: RF-041 a RF-046
  - **Dep.**: T053
  - **Hecho cuando**: las pruebas de `monto_hablado`, voz y cola de T053 pasan.
- [X] T055 [US6] Conexión con el sonido en `web/js/sonido.js` y `web/js/app.js`
  - Después de un sonido de pago que sí se reprodujo, `anunciar(centavos)`. Los pagos mostrados sin sonido no se anuncian. `desbloquear()` (`web/js/sonido.js:149`) también dice un enunciado vacío.
  - **RF**: RF-041, RF-050
  - **Dep.**: T054
  - **Hecho cuando**: T053 pasa, salvo el control.
- [X] T056 [US6] Interruptor en el apartado «Avisos» de `web/index.html` y `web/estilos.css`
  - «Anunciar pagos en voz alta», con nombre accesible, usable a 320 px.
  - **RF**: RF-044, RF-045, RF-055
  - **Dep.**: T055
  - **Hecho cuando**: toda la prueba T053 pasa en Chromium y WebKit.
- [X] T057 Cierre de F7: regla 5 en verde, verificación real y PR de `#124`
  - `quickstart.md` §4 pasos 1 a 4 en Android y iPhone, incluido un cobro real de $0.01 con la autorización de Hugo, en el que se oye «Recibiste un centavo» (#124).
  - Commit sugerido: `feat(005): bocina de cobro que anuncia el monto en voz alta (F7)`.
  - PR `feature/124-bocina-de-cobro` con `Closes #124`.
  - **RF**: RF-041 a RF-046, RF-050 (CE-014)
  - **Dep.**: T056
  - **Hecho cuando**: los comandos de la regla 5 dan verde, existe la sección F7 y el Estado registra F7 terminada.

---

## Fase N (FN): Cierre de la spec (sáb 5 dic, antes de la puerta S3)

- [X] T058 [P] Documentación: `backend/README.md`, `web/README.md`, `docs/operacion-demo.md`, `specs/001-backend-mvp/contracts/crear-cobro.md` y `specs/003-infraestructura-demo/contracts/comando-migraciones.md`
  - `backend/README.md`: variables VAPID y cómo correr el script, sin valores.
  - `web/README.md`: web instalable, apartado «Avisos» y bocina.
  - `docs/operacion-demo.md`: llaves VAPID en `backend/.env.demo` y la comprobación con `GET /api/avisos/llave`.
  - Contrato de la 001: un enlace a `specs/005-aviso-de-pago/contracts/crear-cobro-dispositivo.md`. Contrato de la 003: la migración `0005`.
  - **RF**: RF-047 (spec 003 RF-018)
  - **Dep.**: T057, o T052 si la bocina se cortó
  - **Hecho cuando**: los cinco documentos están al día y Claude los revisa.
- [X] T059 [P] Revisión de seguridad de la spec 005, anotada en `specs/005-aviso-de-pago/verification-guide.md`
  - Ninguna llave privada en `web/` (prueba de CE-008), registros sin `endpoint`, identificador ni hash, lista de anfitriones, `Origin`, límites, tope de 4 KB, `/api/` fuera de la caché del trabajador y CSP sin cambios.
  - **RF**: RF-021, RF-025, RF-029, RF-047 a RF-049, RF-052, RF-054 (CE-008)
  - **Dep.**: T057, o T052 si la bocina se cortó
  - **Hecho cuando**: cada punto tiene su resultado en la sección FN de la guía.
- [X] T060 Revisar los CE y `quickstart.md` de punta a punta
  - Una tabla de CE-001 a CE-015 con su resultado y dónde se comprobó.
  - **RF**: todos (CE-001 a CE-015)
  - **Dep.**: T058, T059
  - **Hecho cuando**: cada CE tiene resultado, o está marcado como cortado si F7 no se construyó.
- [X] T061 Cierre de FN: regla 5 en verde (incluido PostgreSQL desechable), sección FN en `verification-guide.md` y commit sugerido
  - Commit sugerido: `docs(005): cierre de la spec 005 con revisión de seguridad y guía de verificación final (FN)`.
  - **RF**: todos
  - **Dep.**: T060
  - **Hecho cuando**: los comandos de la regla 5 dan verde y el Estado registra FN terminada.

---

## Dependencias y orden de ejecución

```text
F1 (#122) ──► F2 (#122) ──┐
                          ├──► F4 (#123) ──┐
F3 (#22) ─────────────────┤                ├──► F6 (cierre C1) ──► F7 (#124, solo si F6 ≤ jue 3) ──► FN
                          └──► F5 (#33) ───┘
```

- F3 corre en paralelo con F1 y F2: no comparte archivos con el servidor.
- F4 necesita F2 unido (rutas reales) y F3 (trabajador). F5 solo necesita F3.
- F4 y F5 tocan `web/estilos.css` y `web/tests/servidor_simulado.py`; si van a la vez, se coordinan para no editar las mismas partes.
- Dentro de cada fase, las tareas de prueba `[P]` se pueden escribir a la vez:
  - F1: T002, T003, T004 y T005.
  - F2: T014, T015 y T017 (T016 comparte archivo con T014 y T015).
  - F3: T026 y T027; en la implementación, T029 y T030.
  - F4: T034, T035 y T036.
  - F5: T043; después T046 en paralelo con T044 y T045.
  - FN: T058 y T059.

## Estrategia

1. **MVP primero**: F1 y F2 dejan la notificación lista en el servidor; con F3 y F4 se puede demostrar la historia 1 completa (pantalla bloqueada).
2. **Entrega incremental**: F5 suma el momento del pago sin depender de la notificación. F7 es lo primero que se corta (§6.4) si el corte 1 se atrasa.
3. **Revisión**: Claude revisa cada fase al cerrarla. Codex y Gemini pueden revisar a Claude cuando Hugo lo pida.

## Trazabilidad

| Requisito | Tareas |
|---|---|
| RF-001, RF-002 | T026, T029, T032, T033, T050 |
| RF-003 | T027, T031, T033 |
| RF-004 | T026, T028, T031, T032, T033, T050 |
| RF-005 | T028, T030, T031, T033, T050 |
| RF-006, RF-007 | T034, T038, T041, T042 |
| RF-008 | T017, T022, T034, T037, T038, T042 |
| RF-009 a RF-011 | T034, T038, T042 |
| RF-012 | T004, T010, T011, T017, T022, T034, T037, T038, T042 |
| RF-013 | T034, T038, T041, T042 |
| RF-014 | T017, T022, T034, T035, T037, T038, T039, T042, T050 |
| RF-015 | T014, T017, T018, T022 |
| RF-016 | T017, T022, T034, T038 |
| RF-017 | T016, T020, T021, T024, T050 |
| RF-018 | T003, T009, T012, T016, T021 |
| RF-019 | T016, T021 |
| RF-020 | T004, T005, T008, T010, T011, T016, T021, T049 |
| RF-021 | T017, T059 |
| RF-022 | T016 |
| RF-023 | T015, T016, T019, T021 |
| RF-024 | T004, T010, T011, T015, T016, T017, T019, T021, T022 |
| RF-025 | T016, T021, T059 |
| RF-026, RF-028, RF-030 | T014, T018 |
| RF-029 | T014, T018, T059 |
| RF-031 | T035, T039, T050 |
| RF-032 | T035, T036, T039 |
| RF-033, RF-034 | T036, T040 |
| RF-035 | T035, T036, T039, T040 |
| RF-036, RF-037 | T043, T045 |
| RF-038, RF-039 | T043, T044 |
| RF-040 | T046 |
| RF-041 | T053, T054, T055 |
| RF-042, RF-043, RF-046 | T053, T054 |
| RF-044, RF-045 | T053, T054, T056 |
| RF-050 | T053, T055 |
| RF-047 | T001, T002, T006, T007, T015, T017, T019, T022, T048, T058, T059 |
| RF-048 | T017, T022, T024, T059 |
| RF-049 | T017, T022, T023, T059 |
| RF-051 | T003, T012, T034, T037, T038 |
| RF-052 | T003, T009, T012, T017, T022, T059 |
| RF-053 | T003, T009 |
| RF-054 | T017, T022, T023, T059 |
| RF-055 | T034, T041, T056 |
| CE-001, CE-002, CE-003 | T050 (CE-003 también T036) |
| CE-004 a CE-007 | T016 (CE-006 también T003) |
| CE-008 | T014, T059 |
| CE-009 | T034 |
| CE-010 | T033, T050 |
| CE-011 | T016 |
| CE-012 | T017, T034, T050 |
| CE-013 | T050 |
| CE-014 | T053, T057 |
| CE-015 | T003 |
| Spec 001 RF-044 a RF-053 (`C-15`) | T003, T012, T016, T017, T021, T022 |
| Spec 003 RF-062, RF-063 | T004, T005, T008, T010, T011, T016, T021 |

## Revisión QA de tasks

Revisión en una sola pasada, 2026-11-29 (Claude). Hugo decidió los 4 hallazgos el mismo día, todos como se recomendaron. A pedido suyo quedaron aplicados ese mismo día, junto con las 4 erratas, en este archivo, `plan.md` (DP-9, §4 y §7), `contracts/web-avisos.md`, `data-model.md` y `quickstart.md`.

| # | Tipo | Hallazgo | Requisitos | Recomendación | Decisión |
|---|---|---|---|---|---|
| QT-1 | Contradicción | Con la página a la vista, el trabajador muestra la notificación en silencio y también manda `notificado` (`contracts/web-avisos.md` §2). Entonces T040 anota el pago y lo muestra sin sonido, y además sube la marca de `Avisados`. Si el `postMessage` llega antes que el canal, el pago queda como ya avisado y la página ni siquiera muestra Pago recibido. Eso contradice RF-031 y E-3 («dejará que suene el aviso en la página») | RF-031, RF-035; spec 002 RF-029 | El trabajador manda `notificado` solo cuando ninguna ventana estaba a la vista (la misma condición que decide `silent`). La página decide el sonido solo con su conjunto en memoria, sin subir la marca de `Avisados`. Se ajustan `web-avisos.md` §2 y §4, DP-9, T035, T036, T039 y T040. Prueba nueva: `test_con_la_pagina_a_la_vista_un_pago_notificado_si_suena` | Aceptada (Hugo, 2026-11-29): `notificado` solo sin ventana a la vista |
| QT-2 | Hueco | Las pruebas de T016 no dicen cómo esperar los envíos de fondo. Con `TestClient`, las tareas de `asyncio.create_task` corren en el bucle del portal y siguen después de la respuesta. Además, `RelojFalso.dormir` adelanta el reloj de toda la app (`backend/app/reloj.py:33-36`): un reintento de 60 s haría vencer cobros a media prueba. Tampoco se dice cómo simular los 10 s sin respuesta | RF-023 (CE-011); DP-16 | El `Notificador` recibe una función de espera inyectable (por defecto `reloj.dormir`) y expone `esperar_envios()`, que espera sus tareas en curso. Las pruebas lo llaman con `cliente.portal.call(notificador.esperar_envios)`. Los 10 s sin respuesta se simulan con un manejador del transporte que adelanta `RelojFalso` 10 s y lanza `httpx.ReadTimeout`. Se ajustan T016 y T021 | Aceptada (Hugo, 2026-11-29): espera inyectable y `esperar_envios()` |
| QT-3 | Caso límite | T020 traga cualquier error del oyente. Si la base falla al **reservar**, el pago queda registrado y nunca se notifica. Si falla al **marcar** `mandada` después de un envío bueno, la fila queda `pendiente` y, tras un reinicio dentro de 24 h, se manda otra vez, lo que rompe RF-020. Ninguna tarea dice qué hacer en esos casos | RF-017, RF-020; spec 003 RF-063 | Si falla la reserva, se manda igual sin constancia y se registra «Notificación sin constancia cobro=…». No hay duplicado, porque `registrar_pago` ya deduplica dentro de la corrida y sin fila no hay retoma. Si falla marcar después de enviar, se registra y se acepta el riesgo, raro, de un duplicado tras reiniciar; queda anotado en la guía. Pruebas nuevas en T016: `test_si_falla_la_reserva_el_pago_se_notifica_igual` y `test_si_falla_marcar_la_notificacion_se_registra` | Aceptada (Hugo, 2026-11-29): mandar igual sin constancia |
| QT-4 | Ambigüedad | CE-001 y CE-002 miden «menos de 5 s después de que el servidor registra el pago», pero los registros no llevan hora (`configurar_registros`, formato `%(levelname)s %(name)s: %(message)s` en `backend/app/main.py:153`). T050 no dice cómo se mide | CE-001, CE-002 | En T050, medir con cronómetro desde que la app del banco confirma el pago hasta que aparece la notificación. Es una cota superior que incluye el tiempo de pey: si pasa de 5 s, se revisa el registro. Además, el registro de cada notificación suma `tras=<s>`, los segundos entre el registro del pago y la respuesta del servicio, medidos con el reloj del servidor. Se ajustan T021 y T050 | Aceptada (Hugo, 2026-11-29): cronómetro y `tras=` en el registro |

**Erratas sin efecto en el comportamiento** (corregidas el 2026-11-29):
1. T005 y T008: `backend/tests/test_migraciones_postgres.py:194`, `:271`, `:307` y `:452` comprueban que las versiones son exactamente `["0001", "0002", "0003", "0004"]`. Hay que sumar `"0005"` en las cuatro.
2. «Dependencias y orden»: F4 (T034) y F5 (T043) también tocan `web/tests/servidor_simulado.py`, no solo `web/estilos.css`.
3. T022: si `TopeDeCuerpo` lee el cuerpo, debe volver a entregarlo a la ruta (ASGI), o leer solo `Content-Length` y cortar al pasar de 4096 bytes mientras recibe.
4. Trazabilidad: falta la fila de los requisitos de `C-15` en la spec 001 (RF-044 a RF-053), que cubren T003, T012, T016, T017, T021 y T022.

**Lo que se comprobó, por bloque:**
- **1. Coherencia interna:** 61 tareas con número seguido, casilla, ruta, RF, dependencias y «Hecho cuando» (comprobado con un script). Las pruebas van antes que su implementación en F1 a F5 y F7, y cada fase cierra con su tarea de cierre. Cada RF (menos RF-027, retirado) y cada CE está en la trazabilidad. El siguiente `C-n` libre es `C-18`, y ningún hallazgo lo necesita.
- **2. Otras specs, plan del hackathon y reglas:** los RF citados de las specs 001, 002 y 003 existen (comprobado en la QA del plan). Las ramas y etiquetas siguen `plan.md §8.1` y el patrón de la 004 (`docs/004-cierre-fn`). La condición de QP-6 está en T052. Hay un cobro real de $0.01 en F6 y otro en F7 (#124). Sin choques con las fechas del 10 y el 12 de diciembre.
- **3. Código:** las rutas y líneas citadas existen (`main.py:121`, `:312-320`, `:530`; `origen.py:31-40`; `eventos.py:30`; `cobros.py:284-336`; `almacen_postgres.py:30`; `servidor.js:28`; `vistas.js:508`; `sonido.js:10-30` y `:119`). `pythonpath = ["."]` permite importar `scripts.generar_llaves_vapid` en las pruebas. El accesorio `configuracion` usa `_env_file=None`, así que las llaves de un `backend/.env` local no cambian las pruebas. Las pruebas de la migración se rompen al sumar `0005` (errata 1). Pruebas del backend: 227 pasan y 35 se saltan (2026-11-29).
- **4. API de pey:** las tareas no usan ningún campo ni ruta nueva de pey. `datePaid` llega en segundos (verificado en la QA del plan).
- **5. Fuentes y dependencias externas:** cada dependencia tiene dueño y estado. Sin llaves VAPID, los avisos quedan apagados y el cobro sigue igual (T024).
- **6. Ambigüedades y casos límite:** se revisaron página a la vista, en segundo plano y cerrada; reinicio; base caída; servicio caído; permiso en cada estado; 320 px y lector de pantalla. Salieron QT-1 y QT-3.
- **7. Seguridad y rendimiento:** T059 cubre secretos, registros, lista de anfitriones, `Origin`, límites y tope de cuerpo. La medición del tiempo está en QT-4.
- **8. Construibilidad y reparto:** las fechas de F1 a FN caben antes de la puerta S3. F3 va en paralelo con F1 y F2. F4 y F5 comparten archivos de la web (errata 2). Las tareas que tocan el teléfono real son de Hugo, Juan y Leonel.
