# Guía de verificación: 007 Cobro a distancia y WhatsApp

## F0 Trámites con Meta y CoDi

Fecha: 2026-12-06. Hugo la hizo en Meta, con Claude en Chrome para los pasos que no piden contraseña ni secretos. Corresponde al issue `#46`, corte 2.

Esta sección no tiene secretos ni celulares completos. Los valores de `WHATSAPP_TOKEN`, `WHATSAPP_APP_SECRET` y `WHATSAPP_VERIFY_TOKEN` solo están en `backend/.env`. El `WHATSAPP_PHONE_NUMBER_ID` no es secreto, pero tampoco se devuelve en `/salud` (plan §10).

### T001 App de Meta, número de prueba, teléfonos y variables

| Qué | Estado |
|---|---|
| App de Meta | **PAGO FÁCIL**, en modo de desarrollo, dentro del portafolio comercial gratuito *Golden Choice.*. Tiene el caso de uso "Conecta con los clientes a través de WhatsApp". Condiciones de WhatsApp Business y de la Cloud API aceptadas por Hugo el 2026-12-06 |
| Número de prueba | +1 555 639 8764, *Test Number*. `WHATSAPP_PHONE_NUMBER_ID` = `1580116638508240` |
| Cuenta de WhatsApp Business | *Test WhatsApp Account*, identificador `1674340230891445` |
| Destinatarios de prueba | 1 de 5: solo el celular de Hugo, registrado y confirmado por él |
| Usuario del sistema | `pago-facil-bot`, rol Admin, con acceso total a la app y a la cuenta de WhatsApp. Hugo aceptó la política de no discriminación de Meta para crearlo |
| Token | Permanente, del usuario del sistema. No hizo falta verificar la empresa (QP-7) |
| `backend/.env` | Las 4 variables tienen valor: `WHATSAPP_TOKEN` (198 caracteres), `WHATSAPP_PHONE_NUMBER_ID` (16), `WHATSAPP_VERIFY_TOKEN` (64, aleatorio con `openssl rand -hex 32`) y `WHATSAPP_APP_SECRET` (32) |
| `backend/.env.demo` | Las mismas 4 variables, con los mismos valores que `backend/.env` (comparado sin imprimirlos) |

Comprobación del token con Meta, el 2026-12-06. El script lee `backend/.env` sin imprimir el token y muestra solo lo que dice Meta:

- `GET /debug_token`: `is_valid: true`, `type: SYSTEM_USER`, `application: PAGO FÁCIL`, `expires_at: 0` (no vence), `data_access_expires_at: 0`, `scopes: ["whatsapp_business_messaging", "public_profile"]`.
- `GET /1580116638508240?fields=verified_name,display_phone_number,quality_rating`: `Test Number`, `+1 555-639-8764`, `quality_rating: UNKNOWN`. El token ya puede leer el número.

### T002 Plantillas

Las tres se enviaron el 2026-12-06 en `es_MX`, categoría *Servicio* (utilidad), con muestras ficticias. Estado: **En revisión**.

| Plantilla | Texto | Parámetros |
|---|---|---|
| `aviso_de_cobro` | «Hola, {{1}} te envió un cobro de {{2}} por {{3}}. Acéptalo en la app de tu banco, en CoDi.» | negocio, monto, concepto |
| `enlace_de_pago` | «Hola, {{1}} te envió un enlace para pagar {{2}} por {{3}}: {{4}} ¡Gracias!» | negocio, monto, concepto, enlace |
| `pago_confirmado` | «✅ Recibimos tu pago de {{1}} en {{2}}. ¡Gracias!» | monto, negocio |

Meta no acepta una plantilla que empiece o termine con una variable. Por eso dos textos cambiaron respecto de R-6 (TK-3 en `plan.md §14`). Los parámetros y su orden no cambian.

Dónde se ve: Administrador de WhatsApp → Plantillas de mensajes → Administrar plantillas. Si Meta rechaza alguna, aplica el plan B de la spec §7: el cliente escribe "hola" primero y todo va como texto libre.

### T003 CoDi en el celular de prueba

| Qué | Estado |
|---|---|
| Banco | BBVA |
| Celular | El de Hugo, terminado en 8304 |
| CoDi | Hugo confirmó el 2026-12-06 que está activo en la app de BBVA |

Hasta CE-001 (cierre de C1) no se sabe si el push de pey (`POST /codi/pn`) le llega a BBVA como cobro por notificación. Si no llega, se prueba con el banco de otra persona del equipo (`plan.md §11`).

### Prueba de humo del webhook de Meta

No va en F0. Se hace en T051 (F5), en el puerto 8443 del Funnel, cuando exista la ruta `GET/POST /webhooks/whatsapp` (TK-1). Ahí se confirma también el formato del `wa_id` (R-7).

### Revisión

Hugo revisó y aprobó esta sección el 2026-12-06 (T004). F0 queda cerrada. Lo único pendiente es anotar aquí la respuesta de Meta a las tres plantillas.

## F1 Migración 0007, almacén y confirmación de cobros a distancia

Fecha de implementación: 2026-12-06. Codex en `feature/36-cobro-a-distancia` para el issue `#36`. Pendiente la revisión de Juan de la migración `0007`.

El backend guarda los datos del cobro al celular en memoria y en PostgreSQL. Si dos escrituras intentan vincular enlaces distintos al mismo cobro, conserva el primero. Un aviso firmado puede registrar un push por `transactionId` o encontrarlo por la referencia de un cobro al celular que todavía no tenga id de push. Un enlace en `PAID` registra cada transacción con su método, monto base y fecha. Si falla la base a mitad del aviso, un reintento completa los pagos que faltan. El respaldo y la conciliación consultan a pey según el canal (TK-5).

### Línea base y pruebas primero

T005 a T010 se escribieron antes de implementar. En rojo se comprobó que faltaban la migración, los campos y los métodos, que el webhook ignoraba los avisos de push y enlace y que el respaldo y la conciliación solo consultaban QR. La revisión de Claude añadió las comprobaciones de monto inválido, referencia de un push que no corresponde y precedencia del id de pey (TK-4).

Al retomar F1, la suite con PostgreSQL 17 dio **425 aprobadas y 39 fallos**. Siete fallos eran de almacén, 29 de avisos y tres de respaldo y conciliación. T013, T015 y T016 resolvieron esos fallos en ese orden con las pruebas existentes.

### Cierre

Los comandos se ejecutaron en una copia del proyecto sin sus archivos locales de entorno. Las pruebas usaron pey simulado y un clúster desechable de PostgreSQL 17 con socket privado.

```bash
uv run --directory backend pytest -q
PRUEBAS_DATABASE_URL="postgresql://prueba@/postgres?host=$D&port=55437" uv run --directory backend pytest -q
PRUEBAS_DATABASE_URL="postgresql://prueba@/postgres?host=$D&port=55437" uv run --directory backend pytest tests/test_migraciones_postgres.py tests/test_esquema_postgres.py tests/test_almacen.py -q
```

`$D` es el directorio del clúster desechable. Sin PostgreSQL pasaron **386 pruebas** y se omitieron las **78** que lo requieren. Con PostgreSQL pasaron **464**. La verificación específica de migraciones, esquema y almacén pasó **109** pruebas. En las tres corridas apareció el mismo aviso de deprecación de Starlette sobre `TestClient`.

```bash
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
```

Ruff aprobó lint y formato. Revisó el formato de **48 archivos** del backend y **25** de la web.

```bash
uv run --directory backend pytest ../web -q
```

En Chromium y WebKit pasaron **569 pruebas** y se omitieron **98**. Pytest emitió un aviso de deprecación por una fixture de clase.

### Qué mirar a mano, sin secretos

- En la base desechable, comprueba que el comando de migraciones lista `0007` como aplicada, los cobros QR existentes quedan con `canal = 'qr'` y `contactos_whatsapp` tiene RLS y acceso revocado para `anon` y `authenticated`.
- En `test_aviso_pey_a_distancia.py`, revisa que un enlace en `PROCESSING` o `PARTIAL` queda pendiente, que un aviso reenviado no duplica el pago y que el reintento de un enlace completa la segunda transacción. El pago de tarjeta compara el importe base con el monto del cobro.
- En `test_modelo.py`, comprueba que el objeto público muestra el sufijo ficticio `4321`. En los registros del webhook, comprueba que aparecen el tipo, el id del cobro, los ids de transacción y el `requestId` si llega. Los datos de `metadata` quedan fuera del registro.
- Las pruebas con pey real pertenecen al cierre de C1 (F4).

### Commit sugerido

```text
feat(007): migración 0007, modelo y webhook de pey para push y enlace (F1)
```

## F2 Cobro al celular, enlace de respaldo y topes diarios

Fecha de implementación: 2026-12-06. Codex en `feature/36-cobro-a-distancia` para el issue `#36`.

El backend crea cobros al celular con push CoDi. Si pey lo rechaza con un 4xx, el cobro se descarta. Se puede volver a pedir solo con enlace, salvo cuando pey rechazó la llave o estaba ocupado (TK-7). Un push con respuesta dudosa se conserva cancelado para registrar un pago tardío y cuenta para los topes. El negocio puede pedir un enlace único mientras su cobro siga pendiente. Los topes diarios de cobro y registro usan la medianoche de la Ciudad de México. Las dos páginas de regreso son públicas y sirven texto estático sin cambiar el cobro.

### Línea base y pruebas primero

Se escribieron T018 a T022 antes de la implementación. Estos seis archivos dieron **73 fallos y 22 pruebas aprobadas**. Los POST a distancia devolvían 404 o 405 porque faltaban las rutas, el registro validaba el cuerpo sin aplicar el tope diario y ambas páginas devolvían 404. La prueba de la cuenta gratuita ya pasaba con F1.

```bash
uv run --directory backend pytest -q tests/test_cobro_al_celular.py tests/test_topes.py tests/test_enlace_de_respaldo.py tests/test_autenticacion.py tests/test_web_desde_el_servidor.py tests/test_origen_en_posts.py
```

Con F2, los mismos archivos pasaron **95 pruebas**.

### Cierre del backend

Los comandos se ejecutaron en una copia local sin archivos de entorno. Para la segunda corrida se inició un PostgreSQL 17 desechable con un socket privado en `$D`.

```bash
uv run --directory backend pytest -q
PRUEBAS_DATABASE_URL="postgresql://prueba@/postgres?host=$D&port=55437" uv run --directory backend pytest -q
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

Sin PostgreSQL pasaron **460 pruebas** y se omitieron **78** que lo requieren. Con PostgreSQL pasaron **538**. Ruff aprobó lint y formato en **55 archivos**. Las corridas de pytest emitieron el aviso de deprecación de Starlette sobre `TestClient`.

### Cierre de la web

```bash
uv run --directory backend pytest ../web -q
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
```

En Chromium y WebKit pasaron **569 pruebas** y se omitieron **98**. Pytest emitió el aviso de deprecación por una fixture de clase. Ruff aprobó lint y formato en **25 archivos**. En ambos motores verifiqué las páginas de regreso a 320 px y con zoom del 200 %, sin desbordamiento horizontal.

### Qué mirar a mano, sin secretos

- En `test_cobro_al_celular.py`, comprueba que un 201 muestra solo el sufijo del celular, que después de un rechazo del push queda disponible el respaldo, pero no con la llave rechazada ni con pey ocupado, y que con tiempo agotado, sin conexión o 500 queda `cancelado_en`. El último caso de cancelación comprueba que un aviso firmado sigue registrando el pago.
- En `test_topes.py` y `test_autenticacion.py`, revisa que el cuarto cobro al mismo celular y el sexto de una cuenta gratuita se rechazan. La cuenta premium conserva el tope por celular. El cuarto registro exitoso desde una misma IP se bloquea antes de leer el cuerpo. Los conteos cambian de día a medianoche de la Ciudad de México.
- En `test_enlace_de_respaldo.py`, comprueba que dos solicitudes simultáneas reciben la misma dirección y que pey simulado recibe una sola llamada. Un cobro QR, vencido, cancelado o pagado devuelve 409.
- En el servidor local con la carpeta web montada, abre `/pago-listo.html` y `/pago-sin-completar.html`. Prueba ambas a 320 px y con zoom al 200 %. Puedes añadir `?status=PAID` y comprobar que el texto se mantiene y que ningún cobro cambia. Para revisar la configuración del servidor sin exponer valores, usa `GET /salud`.
- Los cobros con dinero real se verifican en F4 con autorización de Hugo en ese momento.

### Revisión de Claude

Claude revisó F2 el 2026-12-07 y corrigió dos puntos que venían de su prompt para Codex, no del contrato:

- Con la llave rechazada (401 o 403) o pey ocupado (429), la respuesta del push trae `puede_usar_enlace: false` (TK-7).
- Los dos POST nuevos vuelven al filtro común de `Origin`: un origen ajeno recibe 403 antes de revisar la sesión (TK-8).

Primero se cambiaron las pruebas al contrato y fallaron siete. Después de corregir `a_distancia.py`, `origen.py` y `main.py`, la suite del backend pasó **460** pruebas y omitió **78**, y ruff aprobó lint y formato.

### Commit sugerido

```text
feat(007): cobro al celular con push CoDi, enlace de respaldo y topes diarios (F2)
```
