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

## F3 Cobro al celular en la web

Codex implementó esta fase el 2026-12-07 en `feature/36-cobro-a-distancia` para el issue `#36`.

«Enviar al celular» toma el monto, concepto y duración de la pantalla de cobro y manda el identificador del dispositivo. Después de crear el cobro, la pantalla de espera muestra el monto y los últimos cuatro dígitos. Desde esa pantalla se puede pedir, copiar y compartir el enlace de respaldo. Si pey rechaza el push, el formulario ofrece crear el mismo cobro directamente con enlace cuando el servidor lo permite. La escucha del QR también presenta los pagos, vencimientos y cancelaciones de los cobros al celular. El pago y el aviso de un cobro anterior muestran «al celular», el método y «Pagado dos veces» cuando corresponde.

### Línea base y pruebas primero

Después de agregar las dos rutas al servidor simulado (T029), la suite web existente pasó **569** pruebas y omitió **98** en Chromium y WebKit.

```bash
uv run --directory backend pytest ../web/tests/test_cobro_al_celular.py -q --tb=short
```

Antes de implementar la web, T030 dio **60 fallos** en **78.84 s**. En cada motor, **27** pruebas de pantalla fallaron porque faltaba «Enviar al celular» y **3** del cliente HTTP porque faltaba la función `crear_cobro_al_celular`.

En la primera corrida de toda la web, la prueba de precarga falló porque el módulo nuevo faltaba en `index.html`. Se agregó su precarga como módulo externo y la prueba pasó (TK-11).

### Cierre del backend

```bash
uv run --directory backend pytest -q
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

La suite se ejecutó en una copia sin archivos locales de entorno. Pasaron **460** pruebas y se omitieron **78** que requieren PostgreSQL. Ruff aprobó lint y formato. Comprobó el formato de **55** archivos del backend. Pytest emitió el aviso de deprecación de Starlette sobre `TestClient`.

### Cierre de la web

```bash
uv run --directory backend pytest ../web/tests/test_cobro_al_celular.py -q
uv run --directory backend pytest ../web -q
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
```

Las **60** pruebas de F3 pasaron en Chromium (Pixel 7) y WebKit (iPhone 13), **30** por motor. Incluyen el foco de los controles, 320 px de ancho y zoom CSS del 200 % sobre el área de cobro. La suite completa pasó **629** pruebas y omitió **98** en **342.71 s**. Pytest emitió el aviso de deprecación por una fixture de clase. Ruff aprobó lint y formato en la web y comprobó el formato de **26** archivos.

### Qué mirar a mano, sin secretos

Arranca el servidor simulado desde la raíz y deja abierta su consola de Python.

```bash
PYTHONPATH=../web/tests UV_NO_ENV_FILE=1 uv run --directory backend python -i -c \
  'from servidor_simulado import ServidorSimulado; servidor = ServidorSimulado(); servidor.arrancar(); print(servidor.origen)'
```

- Abre la dirección que imprime el simulado en la vista móvil del navegador. Si pruebas en un Android conectado por USB, reenvía ese puerto al teléfono. Repite con 320 px de ancho y con zoom del navegador al 200 %. Comprueba que puedes alcanzar los botones y el campo del enlace sin desplazarte horizontalmente.
- Teclea `$1.50` y escribe `Pastel` como concepto. Comprueba que «Enviar al celular» queda junto a «Cobrar». Borra el monto o escribe cero para comprobar que se desactiva. Pon un monto y selecciona «Sin vencimiento» para comprobar que aparece «Elige una duración».
- Elige 30 min y toca «Enviar al celular». El foco pasa al campo «Celular». Envía solo cuatro dígitos para ver el mensaje del servidor. Después usa el ficticio que se forma con seis ceros seguidos de `4321`. Comprueba que la espera muestra el monto, el concepto y solo el sufijo. Recarga y verifica que se recupera la espera.
- Pide el enlace y comprueba que el foco pasa a su dirección. Usa «Copiar enlace» y «Compartir enlace». En un teléfono con menú nativo, comprueba que se abre y que puedes cerrarlo. Si el navegador carece de menú nativo, «Compartir enlace» intenta copiar la dirección.
- Con el enlace ya creado, ejecuta `id_cobro = next(reversed(servidor.cobros))` y `servidor.agregar_pago(id_cobro, 1.50)` en la consola del simulado. Comprueba la vista verde y el sonido. Un segundo pago simulado con `servidor.agregar_pago(id_cobro, 1.50, metodo="CARD")` debe mostrar «Tarjeta» y «Pagado dos veces». Si ya pulsaste «Nuevo cobro», comprueba estas marcas en el aviso del cobro anterior.
- En otro cobro, toca «Cancelar cobro» y comprueba que vuelves al teclado. Para ver el vencimiento de un cobro nuevo, fija la hora del simulado en su `expira_en` y emite `vencido` con ese objeto. En «Cobro vencido», toca «Nuevo cobro» y comprueba que vuelve el teclado vacío.
- Programa un rechazo del push con `servidor.responder_celular(502, {"detail": "No se pudo enviar el cobro a ese celular.", "puede_usar_enlace": True})`. En el siguiente intento, comprueba que «Crear enlace de pago» abre una espera con la dirección lista. Programa `servidor.responder_celular(502)` para ver el caso dudoso. El formulario debe mostrar solo el mensaje del servidor. Los cobros de dinero real se verifican en F4.

### Commit sugerido

```text
feat(007): enviar al celular desde la pantalla de cobro (F3)
```

## F4 Cierre del corte 1 en la demo

### T035 Migración de la demo

El 2026-12-07 Hugo exportó a CSV las tablas del proyecto `pago-fácil-para-demos` en Supabase. Después Claude aplicó las migraciones pendientes contra la base de la demo:

```bash
uv run --directory backend --env-file .env.demo python -m app.migraciones aplicar
uv run --directory backend --env-file .env.demo python -m app.migraciones estado
```

Faltaban dos: la `0006` (cuentas y sesiones, issue #24), que nunca se había aplicado en la demo, y la `0007`. Hugo decidió aplicarlas sin esperar la revisión de Juan de la `0007`, porque las dos solo agregan tablas y columnas y la `0007` pasó la suite con PostgreSQL 17 en F1. `estado` dice `Aplicadas: 0001, 0002, 0003, 0004, 0005, 0006, 0007` y `Pendientes: ninguna`.

Comprobación del esquema, sin imprimir la conexión:

- Los 116 cobros que ya había quedaron con `canal = 'qr'`.
- `negocios`, `sesiones_autenticacion` y `contactos_whatsapp` tienen RLS activado, y `anon` no puede leer `contactos_whatsapp`.
- La vista `cobros_con_estado` tiene la columna `pagado_dos_veces`.

Los cobros anteriores a la `0006` quedaron sin `negocio_id`, así que ninguna cuenta los ve en la web. Siguen en la base.

### T036 Demo con la rama de C1

El 2026-12-07 la demo se encendió desde `feature/36-cobro-a-distancia` (commit `402298e`), con `uvicorn` en `127.0.0.1:8000`, `.env.demo`, un solo proceso, Funnel en `https://pago-facil.tail8d44cb.ts.net` y `caffeinate` atado al PID del servidor (`docs/operacion-demo.md` §3).

`GET /salud` respondió `{"estado":"ok","llave_pey":true,"secreto_aviso_pey":true,"base_de_datos":"responde"}`, en local y desde fuera por la IP pública del relay (HTTP 200). El primer origen de `WEB_ORIGIN` es la dirección HTTPS del túnel, que es la condición para que el enlace no responda 503. El enlace real se crea en T038.

### T037 Primer intento: el push no llegó a BBVA

El 2026-12-07, con autorización de Hugo, se creó en la demo un cobro al celular de $0.01, 10 min, al celular de Hugo (BBVA, terminado en 8304). Hugo se registró antes en la demo, con la sesión y las notificaciones activas.

- El servidor registró `Push creado cobro=a_1HCGpeZGAu … celular_ultimos4=8304` y `POST /api/cobros/celular` respondió 201. La web mostró la espera y abrió su canal de eventos.
- Hugo abrió la app de BBVA y no le llegó ninguna solicitud de cobro.
- `GET /transaction/{id}` en pey respondió `status: PENDING`, `payableType: API_CODI_PN`, `amount: 0.01`. pey no dice si el banco entregó la solicitud.
- No llegó ningún aviso de pey y la consulta de respaldo dio `pagos_nuevos=0`. El cobro venció sin pago, así que no hubo cargo.

Queda como TK-12. CE-001 sigue sin comprobar.

### T037 Segundo y tercer intento en BBVA

Hugo pidió repetir el push en BBVA. Con su autorización se crearon dos cobros más de $0.01 al mismo celular (`PjciexCIqVvh` y `Gud_ut9TmTdV`). pey aceptó los dos (`Push creado`, 201) y los dejó en `PENDING`, igual que el primero. No llegó ningún aviso de pey ni ningún pago, y no hubo cargo.

Con estos tres, ese celular llegó al tope diario de 3 cobros (RF-068). Un cuarto intento hoy responde 429. TK-12 sigue abierto y CE-001 sigue sin comprobar.

### T038 Primer intento con el enlace del tercer cobro

El 2026-12-07 la demo se volvió a encender (servidor, Funnel y `caffeinate`) y Hugo pidió el enlace del cobro `Gud_ut9TmTdV` desde la espera, antes de que venciera. El enlace se guardó a las 01:26:09 UTC (`enlace_id` presente). Hugo abrió el enlace y eligió CoDi, pero a la app de BBVA no le llegó la solicitud. El cobro venció a las 01:31:42 UTC sin pago.

`GET /payment-link/{id}` en pey dice `status: PENDING`, `remainingAmount: 0.01`, sin fecha de vencimiento y sin transacciones: el enlace se puede pagar todavía. Si se paga, el pago entra como pago tardío del cobro vencido.

### T039 Casos sin dinero en la demo

El 2026-12-07 Hugo probó los casos de `quickstart.md` §3.3 desde su teléfono. Claude revisó el registro del servidor y la base de la demo.

| Caso | Resultado |
|---|---|
| Monto vacío y *sin vencimiento* | Hugo vio "Enviar al celular" desactivado y, con *sin vencimiento*, «Elige una duración» |
| Celular mal escrito | `POST /api/cobros/celular` 422 y ningún `Push creado`: no se llamó a pey |
| Tope por celular | Un cuarto cobro al celular de Hugo respondió 429 sin llamar a pey (RF-068) |
| Celular oculto | El registro solo muestra `celular_ultimos4`; la espera solo enseña los últimos 4 dígitos |
| Cancelar y vencer | No se pudieron probar al celular. pey rechazó los dos push al ficticio `0000004321` (`pey no confirmó el push … celular_ultimos4=4321`, 502). El servidor descartó esos cobros, como pide DP-2 para un rechazo, y ofreció el enlace. La lógica es la misma del QR y la cubren las pruebas automáticas (T018 y T030). Queda para la prueba con el banco de otra persona del equipo |
| Pago tardío tras cancelar y notificación con la web cerrada | Necesitan un pago que llegue. Quedan para la misma prueba |
| Topes por cuenta y de registros | Cubiertos por las pruebas automáticas (CE-011, T019 y T021) |

Al entrar con otra cuenta, la web pidió un cobro QR de la cuenta anterior que tenía en memoria y el servidor respondió 404. Es lo esperado: una cuenta no ve los cobros de otra.

### T040 Cuenta de los jueces

Hugo registró en la demo la cuenta «Jueces Pey» con datos ficticios y entró con ella. Claude la marcó Premium en la base de la demo, por su id y su nombre (`update negocios set plan = 'premium' …`). La comprobación dice `('Jueces Pey', 'premium')`. El correo y la contraseña van solo en las instrucciones para los jueces (#55).

### T037 Cuarto y quinto intento, al día siguiente

El 2026-12-08, con el tope por celular ya reiniciado y con autorización de Hugo, la demo se volvió a encender y se crearon dos cobros al celular de $0.01 a su BBVA (`hGw-79IcCzt7` a las 10:59 y `zGSl9CVHk3jN` a las 11:02, hora de la Ciudad de México). pey aceptó los dos push y `GET /transaction/{id}` los deja en `PENDING`. A la app de BBVA no le llegó ninguno, no hubo aviso de pey ni pago, y no hubo cargo.

Son cinco push en dos días con el mismo resultado. Nuestro lado funciona: el push se crea, el cobro queda en espera y la consulta a pey responde. Lo que no ocurre es la entrega de pey al banco (TK-12).

### T041 Cierre de C1

Hugo cerró el corte 1 el 2026-12-08 sin el pago real de push y enlace (TK-14).

| Qué | Estado |
|---|---|
| Código de C1 (F1 a F3) | Hecho y revisado. 460 pruebas del backend y 629 de la web en verde |
| Demo con la `0007` y la rama de C1 (T035, T036) | Hecho |
| Push y enlace creados con pey real | Hecho: pey aceptó 5 push y 1 enlace; la espera, el canal de eventos, la consulta de respaldo y el tope por celular funcionaron |
| Pago real por push (T037, CE-001) | Sin comprobar: las solicitudes de CoDi no llegan a BBVA (TK-12) |
| Pago real por enlace (T038, CE-002) | Sin comprobar: el pago con CoDi tampoco llegó a BBVA |
| Casos sin dinero (T039) | Hecho, salvo cancelar y vencer al celular (TK-13) |
| Cuenta Premium de los jueces (T040) | Hecha |

Pendiente para F7 (T057): repetir el push y el enlace con el celular y el banco de otra persona del equipo, con autorización de Hugo, y comprobar ahí lo de TK-13. También conviene preguntar al soporte de pey por qué las solicitudes de CoDi no llegan a BBVA.

### Commit sugerido

```text
docs(007): cierre del corte 1 con push y enlace bloqueados por pey en BBVA (F4, TK-14)
```

## F5 WhatsApp en el servidor

Fecha de implementación: 2026-12-08. Codex en `feature/46-canal-whatsapp` para los issues `#46` y `#48`. T042 a T050 cubren la implementación del servidor.

El webhook verifica la firma de Meta, registra la hora del último mensaje del cliente y contesta con el texto fijo una sola vez por `wamid`, hasta 20 mensajes nuevos por minuto y celular (TK-15). Con aviso por WhatsApp, el servidor aplica DP-16 antes de los topes y envía el mensaje al aceptar pey el push o al crear el enlace de respaldo. La ventana de 24 horas decide si usa texto libre o una plantilla. El primer pago, incluso tardío, dispara la confirmación por WhatsApp en segundo plano y el evento de pago de la web. Un fallo de entrega actualiza `whatsapp.aviso` o `whatsapp.confirmacion` y publica el cambio en el canal.

### Línea base y pruebas primero

T042 dio **2 fallos y 2 omitidas** sin PostgreSQL y **4 fallos** con PostgreSQL. En ambos almacenes faltaban `ultimo_mensaje` y `guardar_estado_whatsapp`. T043 dio **22 fallos** porque faltaban las rutas. Los **13 casos** de T044 quedaron en error de preparación porque faltaba `app.whatsapp`. T045, junto con la comprobación previa del cuerpo de `/salud`, dio **24 fallos y 4 aprobadas**. Faltaban el aviso, la confirmación, el filtro de direcciones, el evento del canal y el indicador de configuración. Los casos que solo ejercían el flujo de C1 ya pasaban.

### Cierre del backend

Las pruebas se ejecutaron en una copia local aislada de los archivos de entorno. `$D` es el directorio del socket privado de PostgreSQL 17 desechable.

```bash
uv run --directory backend pytest -q
PRUEBAS_DATABASE_URL="postgresql://prueba@/postgres?host=$D&port=55437" uv run --directory backend pytest -q
PRUEBAS_DATABASE_URL="postgresql://prueba@/postgres?host=$D&port=55437" uv run --directory backend pytest tests/test_migraciones_postgres.py tests/test_esquema_postgres.py tests/test_almacen.py -q
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

Sin PostgreSQL pasaron **524 pruebas** y se omitieron **80**. Con PostgreSQL pasaron **604**. La corrida de migraciones, esquema y almacén aprobó **113**. Las corridas de pytest emitieron el aviso de deprecación de Starlette sobre `TestClient`. Ruff aprobó lint y formato en **59 archivos**.

### Cierre de la web

```bash
uv run --directory backend pytest ../web -q
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
```

En Chromium y WebKit pasaron **629 pruebas** y se omitieron **98**. Pytest emitió un aviso de deprecación por una fixture de clase. Ruff aprobó lint y formato en **26 archivos**.

### Qué mirar a mano, sin secretos

- En `test_whatsapp_webhook.py`, revisa el desafío de verificación, el 401 ante una firma inválida, el reenvío del mismo `wamid` y el 503 ante un fallo de escritura. Comprueba cómo el siguiente reintento recupera el mensaje y cómo un `failed` posterior llega al canal.
- En `test_whatsapp_mensajes.py`, compara los mensajes de texto con sus plantillas. Revisa el límite exacto de 24 horas, el orden de los parámetros y que el código 190 se registre como error de configuración.
- En `test_cobro_por_whatsapp.py`, comprueba el 422 por direcciones con aviso, el 201 con el push aceptado y el aviso fallido, y el primer pago tanto por webhook como por consulta. En `GET /salud`, el único dato sobre Meta es el booleano `whatsapp_configurado`.

### Revisión de Claude

Claude revisó F5 el 2026-12-08 y volvió a correr todo: 524 pruebas del backend, 604 con PostgreSQL 17 desechable (113 en migraciones, esquema y almacén) y 629 de la web. Los resultados coinciden con los de Codex. Las 33 pruebas que pide `tasks.md` existen con su nombre exacto.

Encontró un riesgo de tiempos, que se corrigió después del commit de F5 (TK-16). El aviso por WhatsApp se manda antes de responder el cobro. Con los 10 s de pey y los 5 s por fase de httpx hacia Meta, la respuesta podía pasar de los 15 s que espera la web: el dueño veía un error aunque el push sí había salido. Ahora la llamada a Meta tiene un límite total de 3 s. Dos pruebas nuevas en `backend/tests/test_whatsapp_mensajes.py` lo cubren:

- `test_pey_y_meta_juntos_contestan_antes_de_que_la_web_se_rinda` comprueba que los 10 s de pey más los 3 s de Meta caben en los 15 s de `web/js/servidor.js`;
- `test_si_meta_no_termina_a_tiempo_el_aviso_queda_no_llego` usa un Meta que nunca contesta y un límite de 0 s, sin esperar tiempo real.

Las dos fallaron antes de la corrección: faltaban `ESPERA_META_SEGUNDOS` y el parámetro `espera_segundos` del cliente.

### T051 Prueba de humo con Meta (Hugo)

1. En la rama `feature/46-canal-whatsapp`, arranca el servidor de desarrollo con `backend/.env` en el puerto 8001. La demo pública de `main` sigue en el puerto 443.

   ```bash
   uv run --directory backend uvicorn app.main:app --env-file .env --workers 1 --port 8001
   ```

2. En otra terminal, publica el puerto de desarrollo en el Funnel del 8443.

   ```bash
   tailscale funnel --bg --https=8443 8001
   ```

3. En el panel de Meta, configura la URL HTTPS del túnel con el puerto `:8443` y la ruta `/webhooks/whatsapp`. Verifica el webhook y escribe «hola» desde un teléfono registrado. Comprueba que llega la respuesta fija al mismo chat.
4. Revisa en el aviso de Meta si el `wa_id` llega con `52` y diez dígitos o con `521` y diez dígitos. Anota el formato y si llegó la respuesta fija. Si el formato o el cuerpo difieren de R-5 y R-7, registra un TK antes de seguir.

### T051 Primer intento (2026-12-08)

Hugo y Claude, con el servidor de la rama en el puerto 8001 y el Funnel en el 8443. La demo del 443 estaba apagada.

| Qué | Resultado |
|---|---|
| `/salud` por el túnel | `whatsapp_configurado: true`, base de datos de desarrollo con `0007` |
| Verificación con un token falso / `POST` sin firma | 403 / 401 |
| Verificación de Meta (panel: Casos de uso → Conectar en WhatsApp → Paso 2 → Configurar Webhooks) | `GET` 200. Meta suscribió la app a `messages` y a los demás campos de WhatsApp (v27.0) |
| Aviso de prueba de `messages` desde el panel (Webhooks → Whatsapp Business Account → Test) | `POST` 200 con firma válida. El remitente de muestra no es mexicano: el servidor registró «Remitente de WhatsApp con formato inválido» y no contestó (R-7) |
| «hola» real desde el celular de Hugo (terminado en 8304) | No llegó al servidor |

Por qué no llegó el «hola»: el panel avisa que una app sin publicar solo recibe los avisos de prueba del panel, no los mensajes reales, ni siquiera los de sus administradores. Además, WhatsApp no deja abrir un chat con el número de prueba hasta que Meta le escribe primero al cliente; Hugo lo abrió mandándose `hello_world` desde Paso 1 · Probar.

No se pudo comprobar el formato real del `wa_id` (R-7) ni la respuesta fija en el teléfono. Queda pendiente hasta publicar la app (TK-17, propuesta `C-20`). Al terminar, el Funnel del 8443 y el servidor se apagaron.

### T063 Política de privacidad (C-20)

Hugo aprobó C-20 el 2026-12-08: la app de Meta se publica con una política de privacidad (RF-085). Claude escribió primero `test_la_politica_de_privacidad_es_publica_y_estatica` en `backend/tests/test_web_desde_el_servidor.py`, que falló con 404, y después `web/privacidad.html`: página estática, sin JavaScript, con la misma CSP que `pago-listo.html` y el texto que aprobó Hugo, con su correo como contacto.

Después del cambio pasan 527 pruebas del backend, con lint y formato limpios, y las pruebas de seguridad e instalación de la web (31 pasan y 9 se omiten).

Qué mirar a mano: abre `/privacidad.html` en el teléfono y comprueba que se lee bien a 320 px.

### T064 Publicar la app de Meta (hecho el 2026-12-08)

1. Arranca el servidor de la rama con la carpeta de la web, porque `backend/.env` no la sirve: `CARPETA_WEB=../web uv run --directory backend uvicorn app.main:app --env-file .env --workers 1 --port 8001`. Con el Funnel en el 8443, comprueba que `https://<túnel>:8443/privacidad.html` abre. El 2026-12-08 respondió 200.
2. En Meta: Configuración de la aplicación → Información básica → URL de la política de privacidad. Guarda los cambios.
3. En Publicar, publica la app.
4. Cuando `#46` se una a `main`, cambia la URL a la de la demo, sin `:8443`. Mientras la URL no responda, Meta puede marcar la app (riesgo de TK-17).

El 2026-12-09, después de unir #195 a `main`, Claude hizo el paso 4 con el permiso de Hugo:

- Hugo exportó las tablas de la base de la demo a CSV y pasó la Mac a `main` (`196b40e`).
- Claude aplicó `0008`, `0009` y `0010` a la base de la demo (estado: «Pendientes: ninguna»). Hacían falta porque los cupones se enganchan a cada pago.
- La demo corre en el puerto 8000 con su Funnel en el 443 y `caffeinate`. `/salud` responde con la base, pey y WhatsApp configurados, y `https://pago-facil.tail8d44cb.ts.net/privacidad.html` da 200 con la versión en dos idiomas.
- En Meta, las URL de la política y de las instrucciones para borrar datos son ahora `https://pago-facil.tail8d44cb.ts.net/privacidad.html`. La app sigue publicada.
- El servidor de desarrollo del 8001 y el Funnel del 8443 quedaron apagados.

El webhook de WhatsApp en Meta sigue apuntando al 8443 hasta F7, así que mientras tanto los mensajes de los clientes no llegan a ningún servidor.

El 2026-12-08, con el permiso de Hugo, Claude guardó en Meta la URL de la política (también como URL de eliminación de datos), con la categoría Empresa y páginas, y publicó la app. Mientras Meta revisaba la URL, el servidor registró varias peticiones `GET /privacidad.html` desde direcciones de Meta (`2a03:2880:…`), todas 200 o 206.

### T051 Segundo intento (2026-12-08)

Con la app publicada, el primer «hola» tampoco llegó. La cuenta de WhatsApp Business solo tenía suscrita una app interna de Meta: verificar el webhook no suscribe la cuenta a PAGO FÁCIL. Claude la suscribió con `POST /{cuenta}/subscribed_apps` en el Explorador de la API Graph (TK-18) y Hugo volvió a escribir.

| Qué | Resultado |
|---|---|
| `GET /{cuenta}/subscribed_apps` antes / después | Solo la app interna de Meta / PAGO FÁCIL y la app de Meta |
| «hola» real desde el celular de Hugo (terminado en 8304) | 4 `POST /webhooks/whatsapp` desde Meta, todos 200 |
| Base de desarrollo | `contactos_whatsapp` con el celular terminado en 8304, normalizado a diez dígitos; un aviso `whatsapp.mensaje` (el «hola») |
| Respuesta fija | Hugo la recibió en el chat; los otros 3 avisos son los estados de esa respuesta |
| Formato del `wa_id` (R-7) | El servidor no lo registra completo; la expresión de R-7 acepta `52` y `521` con diez dígitos y lo normalizó sin error, así que no hace falta TK |

Para F7 y para la demo: antes de probar con otro número o con la URL de la demo, comprueba que `subscribed_apps` incluye a PAGO FÁCIL y, con el número de prueba, que Meta le escribió primero al cliente (`hello_world`).

### T052 Cierre de F5 (2026-12-08)

Todo en verde con el código de la rama y la política de privacidad:

| Qué | Resultado |
|---|---|
| Backend con PostgreSQL 17 desechable | 607 pasan |
| Web (Chromium Pixel 7 y WebKit iPhone 13) | 629 pasan, 98 se omiten |
| `ruff check` y `ruff format --check`, backend y pruebas de la web | Limpios |

El PostgreSQL desechable tiene que ser 15 o más nuevo, porque la `0007` crea una vista con `security_invoker`. El `initdb` del PATH es el 14 de Homebrew; usa el 17 y deja `LC_ALL=C` también al arrancarlo:

```bash
B=/opt/homebrew/opt/postgresql@17/bin
LC_ALL=C $B/initdb -D $D/datos -U prueba --auth=trust --locale=C -E UTF8
LC_ALL=C $B/pg_ctl -D $D/datos -o "-k $D -p 55437 -c listen_addresses=''" -l $D/log start
PRUEBAS_DATABASE_URL="postgresql://prueba@/postgres?host=$D&port=55437" uv run --directory backend pytest -q
```

Queda una advertencia de Starlette sobre `httpx` en el cliente de pruebas; no viene de esta fase.

### Unión con `main` y los dos idiomas (2026-12-09, TK-19)

Antes de abrir el PR de #46, Hugo unió `main` en la rama. Entraron el rediseño en español e inglés (#194), los cupones (#188, migración `0009`) y el asistente (#175, migración `0008`). Git unió sin conflictos, pero el rediseño exige que todo texto tenga su inglés (NN-02) y F5 se escribió antes. Claude adaptó F5 con el flujo de `docs/frontend/FLUJO_DE_TRABAJO.md` §3, y Hugo aprobó el diseño y el texto en inglés:

- `web/js/textos_en.js` tiene el inglés de los dos mensajes 422 del aviso por WhatsApp.
- La respuesta fija de WhatsApp sale de la revisión de `test_idiomas.py`: va al chat, no a la pantalla.
- `web/privacidad.html` es una página aparte de texto largo (`.pagina-texto`, DF-29): el título va abajo en una cabecera con `--cielo` y la política sigue sobre negro con grano, completa en español y después en inglés. Sigue sin scripts. En inglés, «Hackatón México 2026» va como «Hackathon Mexico 2026», porque la tabla no admite acentos en inglés.
- `test_textos_traducidos.py` salta los correos, que son datos (`test_un_correo_es_un_dato_y_no_se_traduce`).
- `test_paginas_aparte.py` comprueba que el título cae en la parte oscura de la cabecera y que el texto empieza debajo de ella, en 390 × 844, 1440 × 720 y 1440 × 900. Esta prueba y la del correo fallaron antes del cambio.
- Documentos de frontend: DF-29 en `DECISIONES.md`, la página en `PANTALLAS.md` §4, `IDIOMAS.md` y `GLOSARIO.md`, y la vista `privacidad` en `capturar.py`.

| Puerta (`FLUJO_DE_TRABAJO.md` §4) | Resultado |
|---|---|
| `revisar_diseno.py web` | ok |
| Web | 723 pasan, 119 se omiten |
| Backend con PostgreSQL 17 | 601 pasan, 10 fallan; ninguna falla viene de esta rama (abajo) |
| `ruff check` y `ruff format --check`, backend, web y `capturar.py` | Limpios |
| Capturas de todas las vistas en 320, 390 y 1440 px, en los dos idiomas | Sin errores de consola; `privacidad` revisada a mano |
| Teclado en `privacidad.html` | El foco pasa por los dos correos en orden, con contorno de 3 px |

Las 10 fallas del backend vienen de `main`:

- 6 en `test_migraciones_postgres.py`: la lista fija de versiones llega hasta la `0007` y la ayuda de la prueba parte el SQL por `;`, que ahora aparece dentro de un texto de `datos_de_prueba.sql`. El CI no las ve porque el paso hace `pytest | tee` sin `pipefail`.
- 4 en `test_cupones.py`: `_config_prueba()` no pasa `_env_file=None`, así que con un `backend/.env` las pruebas usan la base de desarrollo real (la cuenta de prueba ya existía ahí y el registro devuelve 409). En el CI, sin `.env`, pasan.

Las dos quedan en un issue aparte.

Cuando el PR #195 ya estaba abierto, su CI falló en `web`: #192 (entregas a domicilio) entró a `main` con 7 mensajes del servidor sin inglés, y `main` ya estaba en rojo por eso. Hugo eligió traducirlos aquí (TK-20). Con los 7 ingleses en `textos_en.js`, `test_todo_mensaje_del_servidor_tiene_ingles` y `test_textos_traducidos.py` pasan y `revisar_diseno.py` da ok.

### Commit sugerido

El código de F5 ya está en `01c4a94` y `d56fd44`, y la política y el cierre en `29c0ddc`. Después del commit de la unión con `main`:

```text
fix(007): F5 en español e inglés y política de privacidad con el diseño nuevo (TK-19)
```

Y el de las traducciones de entregas:

```text
fix(007): inglés de los mensajes de entregas para el CI de #195 (TK-20)
```

## F6 WhatsApp en la web

Verificación del 2026-12-09 en `feature/48-whatsapp-web`, con el servidor simulado. La [ficha aprobada](ficha-f6.md) reúne los textos de los dos idiomas y el orden de los controles.

- **T053.** Las 24 pruebas de WhatsApp fallaron antes de implementar la casilla, el aviso y la confirmación. En la prueba del orden pago → `whatsapp`, el canal seguía abierto al mostrarse el pago. Los ocho casos de confirmación tardía fallaron al cambiar la prueba para esperar explícitamente la línea pendiente.
- **T054.** Pasaron las 24 pruebas de WhatsApp y las 60 de T030 en Chromium y WebKit. La casilla envía `true` o `false`. El aviso se actualiza en la espera y la confirmación se actualiza en el recibo, con un solo sonido por pago y sin mover el foco. Los dos 422 del filtro aparecen en el idioma elegido.
- **T055.** La revisión visual encontró menor contraste en el recibo móvil al agregar la línea de WhatsApp. Cuatro pruebas nuevas fallaron a 320 y 390 px, en ambos navegadores. El ajuste aplica `--cielo` al bloque de celebración y las cuatro pasan. El título queda en al menos 8.94:1 a 320 px, 10.72:1 a 390 px y 10.12:1 a 1440 px, tomando el menor valor medido en los dos idiomas (TK-24).
- **CI de #198.** La prueba de TK-24 falló dos veces en Chromium a 320 px en Linux, con los mismos números: el título quedó al 61.2 % del fondo y la prueba pedía 62 %. En local da 62.55 %. Esperar la fuente no lo cambió: el acomodo en Linux es otro. Ese 62 % era un sustituto del contraste; FE-09 pide 4.5:1 (3:1 en texto grande) en el punto más claro que toca el texto. Con la aprobación de Hugo, la prueba ahora mide eso en píxeles: compara una captura del título y del monto con otra sin ellos, toma el fondo más claro bajo la letra y exige 4.5:1. En local mide 9.0:1 en el título y 12.1:1 en el monto a 320 px; con un fondo claro forzado mide 1.47:1 y falla.
- **Aviso visible (TK-25).** Al revisar las capturas, Hugo pidió que los dos «no llegó» destacaran. La prueba `test_los_whatsapp_que_no_llegaron_usan_el_aviso_amarillo` falló primero en Chromium y WebKit (pendiente y enviado ya iban en gris; «no llegó» también). Con `data-estado` y la regla del aviso de «Monto distinto al pedido», pasa: solo los «no llegó» usan `--aviso-fondo` y `--aviso-texto`.

### Puertas

| Puerta | Resultado |
|---|---|
| `python3 .claude/skills/frontend-verificar/revisar_diseno.py web` | `diseño: ok` después del ajuste de contraste. |
| `uv run --directory backend pytest ../web -q` | 751 aprobadas y 119 omitidas en Chromium y WebKit. La corrida final tardó 394.79 s con la escritura de bytecode desactivada. |
| `uv run --directory backend pytest -q` | 535 aprobadas y 80 omitidas, en una copia sin `.env` ni `PRUEBAS_DATABASE_URL`. |
| Backend con PostgreSQL 17 desechable | 609 aprobadas y 6 fallas conocidas de `test_migraciones_postgres.py` (#196). |
| `uv run --directory backend ruff check .` | Aprobado. |
| `uv run --directory backend ruff format --check .` | 63 archivos ya formateados. |
| `uv run --directory backend ruff check --config pyproject.toml ../web` | Aprobado. |
| `uv run --directory backend ruff format --config pyproject.toml --check ../web` | 36 archivos ya formateados. |
| Capturas con `capturar.py` | 18 de `main` y 18 de F6, revisadas sin errores de consola. |
| Recorrido con teclado | Aprobado en Chromium y WebKit. |
| VoiceOver en Safari (2026-12-10) | Aprobado: se escuchan la primera línea de la espera y del recibo, y cada cambio. |

Las seis fallas de #196 corresponden a cinco comparaciones con la lista antigua de migraciones y a un error del separador SQL de la prueba. `test_cupones.py` pasó en la copia aislada. La variante con el `.env` de desarrollo se dejó fuera para evitar usar su base. Ambas corridas del backend emitieron una advertencia de Starlette sobre la deprecación de `httpx` con `TestClient`. La suite web emitió una advertencia de pytest sobre una fixture de sesión del complemento.

Una corrida web intermedia encontró un `.pyc` generado en la carpeta de `frontend-verificar` y falló al comparar las copias de la skill. Tras retirar ese archivo, pasaron las 21 pruebas de skills y la suite completa quedó en verde.

### Capturas

Se capturaron `celular`, `espera-celular` y `recibo-celular` desde `main` (`cd2ff40`) y desde F6, en español e inglés, a 320 × 640, 390 × 844 y 1440 × 900. Se usó `capturar.py` con movimiento reducido y un lanzador temporal que añadió los recorridos de espera y recibo **del cobro al celular**. En F6 ambos se capturaron con resultado `no_llego` para revisar las líneas más largas. Solo se ve el sufijo ficticio del celular.

Los PNG quedaron en `antes/` y `despues/` bajo `/private/tmp/pago-facil-f6.NUHXhi1V/capturas/`. Los tres archivos `comparativa-*.png` reúnen las vistas por ancho. La [lista de revisión](../../docs/frontend/LISTA_DE_REVISION.md#f6-whatsapp-en-la-web-2026-12-09) quedó marcada para F6.

### Recorrido manual

1. En el simulado, escribe un monto y abre «Enviar al celular». Comprueba que el foco está en «Celular». Con Tab pasa a «Avisar también por WhatsApp» y con Espacio desmarca y vuelve a marcar la casilla. Con otro Tab pasa a «Enviar cobro» y activa el botón con Enter. El anillo de foco de la casilla y del botón midió 3 px en ambos navegadores.
2. En «Cobro en espera», simula el aviso pendiente, enviado y no llegado. Comprueba que el último estado mantiene el cobro vigente. Con la casilla desmarcada, comprueba que la espera omite la línea y que el cobro se envía solo por CoDi.
3. Simula el pago primero. Comprueba el monto y «Confirmación por WhatsApp pendiente». Después emite `whatsapp` con `confirmacion: "no_llego"`. El recibo debe conservar el foco en el control activo y mostrar «Pagado, sin confirmar al cliente» sin repetir el sonido.
4. Con lector de pantalla, escucha la primera línea al abrir la espera y al aparecer el recibo. En Chromium y WebKit, la inspección detectó que cada región `status` queda expuesta con su primer texto ya escrito. Las actualizaciones posteriores sí cambian el texto de una región que ya está expuesta. El primer anuncio podía omitirse, y la sesión de automatización no tenía permiso de Accesibilidad de macOS para comprobarlo. El 2026-12-10 Hugo lo escuchó con VoiceOver en Safari, con el simulado: «Aviso por WhatsApp pendiente» al abrir la espera, después «enviado» y la línea completa de «no llegó»; en el recibo, «Confirmación por WhatsApp pendiente» y después «Pagado, sin confirmar al cliente». [Regiones activas de ARIA](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Guides/Live_regions#live_regions)

### Commit sugerido

```text
feat(007): casilla y estado del aviso por WhatsApp en la web (F6)
```

## F7 Cierre del corte 2 con $0.01 real

Rama `docs/48-cierre-f7`, que sale de `main` después de unir el #198 (5ed789d, TK-27). F7 solo cambia documentos; la demo corre el código de `main`.

### Preparación de la demo (2026-12-11)

| Paso | Resultado |
|---|---|
| Respaldo de `pago-fácil-para-demos` en CSV | Hecho por Hugo antes de encender. |
| `python -m app.migraciones estado` con `.env.demo` | `0001` a `0010` aplicadas, ninguna pendiente. |
| Servidor | uvicorn en `127.0.0.1:8000` con `.env.demo` y `--workers 1`, más `caffeinate -is -w <PID>`. |
| `/salud` por el Funnel | `estado: ok`, `llave_pey: true`, `secreto_aviso_pey: true`, `base_de_datos: responde`, `whatsapp_configurado: true`. |
| Puerto 8443 | Ya no existía en `tailscale funnel status`; el Funnel solo publica el 8000. |
| Webhook de Meta | Hugo cambió la URL a `https://pago-facil.tail8d44cb.ts.net/webhooks/whatsapp` en Casos de uso → Conecta con los clientes a través de WhatsApp → Paso 2. Configuración de producción → Configurar Webhooks. La demo respondió la verificación (`GET /webhooks/whatsapp` → 200 desde Meta). El campo `messages` sigue suscrito. |

Un primer servidor se arrancó un segundo antes del `git pull`, con el `main` anterior (`cd2ff40`): la web nueva pedía `/api/historial` y recibía 404. Con el permiso de Hugo se detuvo por su PID y se arrancó otra vez con `5ed789d`; después `/api/historial/corte` responde 401 sin sesión, como debe. Ese primer servidor también registró cuatro fallos seguidos de «Base de datos sin respuesta al latido» antes de tener `caffeinate`; después `/salud` dijo `base_de_datos: responde`. Para encender la demo hay que esperar a que termine el `git pull`.

### T056 Respuesta fija por WhatsApp (CE-003)

2026-12-11, de 19:49:53 a 19:50:46, desde el celular de Hugo terminado en 8304.

| Qué | Resultado |
|---|---|
| Mensajes guardados en `avisos_webhook` (`whatsapp.mensaje`) | 16 |
| Llamadas de Meta a `POST /webhooks/whatsapp` | 77, todas 200 (mensajes y estados de entrega) |
| Errores o avisos en el registro del servidor | Ninguno |
| Respuestas fijas recibidas en el teléfono | Todas; ninguna tardó más de 5 s (Hugo) |

CE-003 aprobado: 16 de 16 respuestas en menos de 5 s. El único tiempo que se puede cruzar: el último mensaje salió a las 19:50:44 según Meta y llegó a la demo a las 19:50:46.3. El servidor no guarda la hora de entrega que Meta manda en los estados, así que el tiempo de punta a punta es el que vio Hugo en el teléfono.

### T057 Cobro real de $0.01 con aviso por WhatsApp (CE-004)

2026-12-11, con autorización de Hugo para un solo cobro de $0.01. Celular del equipo terminado en 8304, con CoDi registrado en BBVA. Casilla «Avisar también por WhatsApp» marcada.

| Hora | Qué |
|---|---|
| 19:53:07.371 | pey aceptó el push (`Push creado cobro=ZC0FMeHkQ1nC celular_ultimos4=8304`) |
| 19:53:08.790 | `POST /api/cobros/celular` → 201 |
| 19:53:10.260 y 19:53:10.784 | Meta avisó dos estados del mensaje del aviso |

| Paso de §4.2 | Resultado |
|---|---|
| Llega el mensaje de WhatsApp con negocio, monto y concepto | Aprobado: llegó al teléfono de Hugo |
| La web dice que el aviso se envió | Aprobado |
| Llega el push de CoDi | No llegó a la app de BBVA |
| Al pagar, confirmación por WhatsApp en menos de 10 s y «Pago recibido» | Sin comprobar: sin push no hubo pago |

Lado del fallo: **pey o BBVA**, igual que TK-12. pey aceptó el push; la app del banco donde el celular tiene registrado CoDi nunca lo recibió. El cobro se queda sin pago hasta vencer.

Hugo decidió cerrarla como límite de pey (TK-28) en vez de reintentar con otro banco. La confirmación queda probada sin dinero real:

- `backend/tests/test_cobro_por_whatsapp.py`: `test_al_pagar_sale_una_sola_confirmacion`, `test_un_pago_tardio_tambien_confirma` y `test_si_la_confirmacion_falla_el_cobro_sigue_pagado_y_se_marca`;
- `backend/tests/test_whatsapp_mensajes.py`: `test_la_confirmacion_lleva_la_palomita`;
- `web/tests/test_whatsapp_web.py`: `test_la_confirmacion_por_whatsapp_se_actualiza_despues_del_pago` y `test_un_pagado_sin_confirmacion_dice_pagado_sin_confirmar_al_cliente`.

CE-004 queda comprobado en su parte del aviso; la parte del pago pasa a FN como limitación, junto con CE-001 y CE-002 (TK-14).

### T058 Casos de quickstart.md §4.3

Del 2026-12-11 al 2026-12-13, en la demo, con los celulares del equipo terminados en 8304 y 3891. Ningún cobro se pagó. Hugo creó por error un cobro con QR (`k0EALr_Cw-9N`, 21:03:49), que venció sin pago y no forma parte de la prueba.

| Caso | Evidencia | Resultado |
|---|---|---|
| Firma falsa | 19:56:59: `POST /webhooks/whatsapp` por el Funnel, sin firma y con un `X-Hub-Signature-256` inventado | Aprobado: 401 en los dos |
| Casilla desmarcada | 21:03:38: push al 8304 (`QO28Je_XYi8_`), `avisar_whatsapp = false` y sin estado de aviso; Meta no avisó de ningún mensaje | Aprobado: salió solo el push y no llegó WhatsApp |
| Enlace por WhatsApp | 21:04:04: push con aviso (`L6CU5f6JTn1X`, aviso `enviado`); 21:05:33: enlace creado y `POST /api/cobros/L6CU5f6JTn1X/enlace` → 200; 21:05:37: Meta avisó dos estados | Aprobado: el enlace llegó por WhatsApp como texto, dentro de la ventana de 24 h |
| Concepto con dirección, con la casilla | 2026-12-12, 08:30:23 y 08:34:03: `POST /api/cobros/celular` → 422, sin push creado ni llamada a pey | Aprobado: la web mostró «Para avisar por WhatsApp, el concepto no puede llevar direcciones de internet» |
| Concepto con dirección, sin la casilla | No se probó en la demo: el 8304 ya estaba en el tope el 2026-12-11 y repetirlo el 2026-12-12 crearía un cobro real | Cubierto por `test_sin_aviso_por_whatsapp_el_concepto_con_punto_se_acepta` en `backend/tests/test_cobro_por_whatsapp.py` |
| Teléfono sin WhatsApp o no registrado | 2026-12-12, otro celular del equipo terminado en 3891, que no tiene WhatsApp y por eso tampoco está en la lista de destinatarios del número de prueba de Meta. 08:45:22: pey rechazó el push con un 4xx; la demo descartó el cobro y respondió 502 con la opción de enlace. 08:45:51: enlace creado (`MiY0-NXWhobi`); 08:45:52: Meta rechazó el mensaje con el código 131030 y la demo guardó el aviso como `no_llego`; `POST /api/cobros/celular` → 201 | Aprobado, por la vía del enlace: el cobro siguió adelante y el WhatsApp no llegó. La variante con push aceptado no se probó, porque pey rechazó el push a ese celular |
| Fuera de la ventana de 24 h | 2026-12-13, con el 8304, cuyo último mensaje al número de prueba fue el 2026-12-11 a las 19:50:44 (T056). 18:14:41: pey aceptó el push con aviso (`aMXwYZsdZJat`); 18:14:49: enlace creado y `POST /api/cobros/aMXwYZsdZJat/enlace` → 200; 18:15:37: Meta avisó cuatro estados, todos con 200. Ningún «Mensaje de WhatsApp fallido» en el registro y el aviso quedó `enviado` | Aprobado: llegaron al 8304 las dos plantillas, `aviso_de_cobro` y `enlace_de_pago`, en `es_MX`. El 3891 no sirvió para este caso porque no tiene WhatsApp |

Antes, a las 08:38:27 y 08:43:11, el mismo intento fue por error de tecleo a un número terminado en 3981 que no es del equipo (`6OU3MbaHZNN2`). pey rechazó el push y Meta rechazó el mensaje con 131030, así que a ese número no le llegó nada. Ese enlace vence sin pago.

Con los cobros de T057, A y B, el 8304 llegó el 2026-12-11 al tope de 3 cobros por celular y día. A las 21:28:55 la demo rechazó un cuarto cobro con 429 y la web mostró «Ese celular ya recibió 3 cobros hoy. Prueba mañana o cobra con QR.»

### T059 Guía de operación y cierre

- [`docs/operacion-demo.md`](../../docs/operacion-demo.md) tiene la sección 11, WhatsApp (QT-5): credenciales y `whatsapp_configurado`, el webhook en el panel nuevo de Meta, la lista de destinatarios del número de prueba, la ventana de 24 horas y qué hacer ante los códigos 190, 131030 y 132001 o un webhook que no llega. También dice cómo quitar el Funnel del 8443, que ya no existe. No lleva secretos ni celulares.
- [`backend/.env.demo.example`](../../backend/.env.demo.example) lleva las variables de WhatsApp (TK-30).
- El código 132001 y la ruta de las plantillas en WhatsApp Manager no se vieron en la demo, porque las plantillas llegaron bien. Si una plantilla falla, se confirman con el error real.

Qué revisar:

- Lee la sección 11 de `docs/operacion-demo.md` contra el panel de Meta.
- Con la demo encendida, `/salud` sigue con `whatsapp_configurado: true`.

### Commit sugerido

```text
docs(007): cierre del corte 2 con cobro real por WhatsApp (F7)
```

## FN Cierre de la spec

### T060 Revisión de seguridad de C1 y C2

2026-12-13, sobre `main` en `82f47b1`, después de unir el PR #201. Ninguna búsqueda leyó `backend/.env` ni `backend/.env.demo`.

| Búsqueda | Archivos | Revisión |
|---|---|---|
| `git grep -lE "EAA[A-Za-z0-9]{20,}"` | `web/tests/servidor_simulado.py` | Falsa alarma: la coincidencia está dentro de una imagen PNG en base64 de la prueba, no es un token de Meta |
| Variable secreta con valor en un archivo versionado | `specs/003-infraestructura-demo/tasks.md` | Falsa alarma: es el texto de un comando `grep '^PEY_API_KEY=' …` que compara los archivos sin mostrar el valor |
| `git grep -lE "\b[0-9]{10}\b" -- specs docs` | Ninguno | Sin celulares completos en specs ni en docs |

Además, el registro de la demo del 2026-12-11 al 2026-12-13, con todas las pruebas reales de F7, no tiene ningún número de 10 dígitos: los celulares salen solo con sus últimos 4.

Revisión de `plan.md §10` contra el código:

| Punto | Dónde se cumple | Resultado |
|---|---|---|
| Secretos | `backend/app/config.py`: los tres valores de Meta son `SecretStr`; `/salud` solo da `whatsapp_configurado`; `test_ningun_registro_ni_respuesta_trae_los_secretos_de_meta` | Cumple |
| Firma de Meta | `backend/app/whatsapp.py` `firma_valida`: HMAC-SHA256 del cuerpo crudo con `hmac.compare_digest`; `POST /webhooks/whatsapp` responde 401 antes de leer el JSON. El token de verificación también se compara con `compare_digest`. En la demo, sin firma y con firma falsa: 401 (T058) | Cumple |
| Firma de pey | `POST /webhooks/pey` con Standard Webhooks, sin cambios | Cumple |
| Entradas | Celular: se quitan espacios y guiones y se exigen 10 dígitos (`backend/app/a_distancia.py`); texto de los mensajes recortado a 1 000 caracteres y nunca guardado | Cumple |
| Direcciones en el texto del dueño | `_DIRECCION` en `backend/app/a_distancia.py`, antes de pey y de los topes; en la demo, 422 con su mensaje (T058) | Cumple |
| Token de Meta | Usuario del sistema, sin vencimiento (F0); el código 190 se registra como «Configuración de WhatsApp rechazada», sin el token | Cumple |
| Abuso de la demo | Sesión obligatoria en `/api/cobros/celular` y en el enlace; límite por IP; topes diarios (en la demo, 429 al cuarto cobro al mismo celular, T058); 20 mensajes por minuto por teléfono; el número de prueba solo escribe a su lista de destinatarios (131030, T058) | Cumple |
| Datos personales | Los registros llevan `celular_ultimos4`; el texto de los clientes no se guarda ni se registra | Cumple |

No queda ningún hallazgo abierto.

### T061 Criterios de éxito y cortes entregados

| CE | Corte | Evidencia | Resultado |
|---|---|---|---|
| CE-001 | C1 | F4 (T037) y F7 (T057): pey aceptó cada push de $0.01 a celulares del equipo, pero la solicitud no llegó a la app del banco (TK-12, TK-14, TK-28). La reacción de la web al pago está cubierta por pruebas automáticas con pey simulado | Limitación de pey |
| CE-002 | C1 | F4 (T038): Hugo abrió el enlace de $0.01 y eligió CoDi, pero la solicitud no llegó a la app de BBVA; pey dejó el enlace en `PENDING`, sin transacciones (TK-14) | Limitación de pey |
| CE-003 | C2 | T056: 16 de 16 «hola» contestados en menos de 5 s | Cumple |
| CE-004 | C2 | T057: el aviso por WhatsApp de un cobro real de $0.01 llegó; el push no llegó al banco y no hubo pago, así que la confirmación real no se vio (TK-28). La confirmación está cubierta por pruebas automáticas (T057 en esta guía) | Cumple el aviso; el pago es limitación de pey |
| CE-005 | C1, C2 | pey: `test_webhook_sin_firma_valida_se_rechaza` y `test_un_aviso_sin_firma_valida_se_rechaza_sin_cambiar_nada` (`test_aviso_pey.py`). Meta: `test_un_aviso_de_whatsapp_sin_firma_se_rechaza_sin_leerlo` y, en la demo, 401 sin firma y con firma falsa (T058) | Cumple |
| CE-011 | C1 | `test_topes.py`: `test_el_sexto_cobro_del_dia_de_una_cuenta_gratuita_se_rechaza`, `test_una_cuenta_premium_pasa_del_quinto`, `test_el_cuarto_cobro_del_dia_al_mismo_celular_se_rechaza_aunque_sea_otra_cuenta`; `test_autenticacion.py`: `test_la_cuarta_cuenta_del_dia_desde_una_ip_se_rechaza`. En la demo, 429 al cuarto cobro al mismo celular (T058) | Cumple |

Cortes:

- **C1. Cobro a distancia**: entregado. El push y el enlace funcionan del lado de PAGO FÁCIL y pey los acepta; el pago real no se pudo ver por pey (CE-001 y CE-002).
- **C2. Cobro por WhatsApp**: entregado. El canal, la respuesta fija, el aviso, el enlace y las plantillas funcionan con Meta real; el pago real no se pudo ver por la misma razón.
- **C3. Asistente del giro**: no se entrega. Queda como limitación aceptada con #47 y #169 (spec §1.2), con sus dos dudas abiertas (spec §8.5).

Criterios de `spec.md §9`: cada RF de C1 y C2 tiene tareas en la trazabilidad de `tasks.md`; las únicas marcas `[NECESITA ACLARACIÓN]` son de C3; la revisión de seguridad es T060.

Hugo aprobó este cierre el 2026-12-13. La spec y el plan quedan **Cerrados** con los cortes 1 y 2 entregados (TK-31).

### T062 Pruebas y cierre (2026-12-13)

Las pruebas se corrieron en una copia de la rama sin archivos de entorno, con pey simulado y un PostgreSQL 17 desechable con socket privado (los comandos de T052).

| Qué | Resultado |
|---|---|
| Backend sin PostgreSQL | 546 pasan, 80 se omiten |
| Backend con PostgreSQL 17 desechable | 626 pasan |
| Web (Chromium Pixel 7 y WebKit iPhone 13) | 755 pasan, 121 se omiten |
| `ruff check` y `ruff format --check` del backend | Limpios, 65 archivos |
| `ruff check` y `ruff format --check` de las pruebas de la web | Limpios, 37 archivos |

Cada corrida de pytest dejó un aviso de deprecación, sin fallas. El del backend es el de Starlette sobre `httpx` en `TestClient`, que ya salía en fases anteriores.

La copia sin `.env` evita las fallas locales de `test_entregas.py`, que lee `backend/.env` (#196). En el CI, sin `.env`, pasan.

### Commit sugerido

```
docs(007): cierre de la spec con los cortes 1 y 2 (FN)
```
