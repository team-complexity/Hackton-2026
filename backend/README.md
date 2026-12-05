# Backend — PAGO FÁCIL

API en **Python (FastAPI)**. Es la única parte que habla con pey y la única que conoce la llave.

La fuente del contrato con la web es [`specs/001-backend-mvp/contracts/`](../specs/001-backend-mvp/contracts/). Este archivo resume el corte 2: ventana de gracia, monto libre y cancelación. Si algo no coincide, manda el contrato.

## Arranque

Un solo comando, un solo proceso (sin `--workers`):

```bash
cd backend && uv run uvicorn app.main:app --port 8000
```

Antes, una vez: [uv](https://docs.astral.sh/uv/) instalado, `uv sync` y un `backend/.env` copiado de `.env.example`. Los secretos se rellenan ahí, en la máquina, y `.env` no se sube a Git.

`GET http://localhost:8000/salud` responde sin mostrar credenciales:

```json
{ "estado": "ok", "llave_pey": true, "secreto_aviso_pey": false, "base_de_datos": "responde" }
```

`llave_pey` y `secreto_aviso_pey` son booleanos: dicen si el valor está configurado, no cuál es. `base_de_datos` es `responde`, `no responde` o `sin configurar` (sin `DATABASE_URL`).

## Variables de entorno

Sin valores de secretos. Los nombres y los valores por defecto del corte 2:

| Variable | Para qué | Por defecto |
|---|---|---|
| `PEY_API_KEY` | Llave de pey. Solo en `.env` o en el hosting | vacío |
| `PEY_WEBHOOK_SECRET` | Secreto con el que se firma el aviso de pey | vacío |
| `DATABASE_URL` | URL del *pooler* de Supabase en modo sesión. Sin ella, cuentas y cobros quedan solo en memoria y se pierden al reiniciar | vacío |
| `WEB_ORIGIN` | Orígenes CORS, separados por coma | `http://localhost:5173` |
| `CARPETA_WEB` | Carpeta de la web que entrega el servidor en `/` | vacío |
| `PROXIES_CONFIABLES` | De quién se acepta `X-Forwarded-For` | `127.0.0.1` |
| `LIMITE_COBROS_POR_MINUTO` | Cobros por IP | `10` |
| `CANALES_POR_IP` | Canales de avisos abiertos a la vez por IP | `10` |
| `MONTO_MAXIMO` | Tope del monto en la demo | `100` |
| `EXPIRACION_SEGUNDOS` | Duración por defecto del QR si la petición no trae `duracion_segundos` | `600` |
| `GRACIA_SEGUNDOS` | Escucha después del vencimiento (corte 2, F6). Con `0` el canal cierra al vencer, como en el corte M0 | `600` |
| `VAPID_LLAVE_PRIVADA` | Llave privada de las notificaciones de pago (spec 005). La escribe el script de abajo. Solo en `.env` o `.env.demo` | vacío |
| `VAPID_LLAVE_PUBLICA` | Su llave pública. La escribe el mismo script | vacío |
| `VAPID_CONTACTO` | Contacto para los servicios de notificaciones, con `mailto:` o `https:`. Lo pone Hugo | vacío |

Si falta alguna de las tres variables VAPID, o el contacto no empieza con `mailto:` o `https:`, los avisos de pago quedan apagados y lo demás funciona igual.

Con el túnel, `PROXIES_CONFIABLES` es `127.0.0.1`. El arranque no usa varios workers: con `DATABASE_URL`, los cobros, pagos, cuentas y sesiones se guardan en PostgreSQL; sin ella se usa memoria para desarrollo. Los límites por IP y los canales siguen en memoria.

## Llaves de las notificaciones de pago

El script genera el par de llaves VAPID y lo escribe en el archivo, **sin imprimir la privada**:

```bash
cd backend && uv run python scripts/generar_llaves_vapid.py
```

- Sin opciones escribe en `backend/.env`. Para la demo: `--archivo .env.demo`.
- Si el archivo ya tiene llaves, se detiene. Para cambiarlas: `--reemplazar`. Al cambiarlas, las suscripciones que ya existen dejan de servir.
- Solo toca las dos llaves. `VAPID_CONTACTO` se escribe a mano.

Para saber si quedaron bien sin ver los valores, `GET /api/avisos/llave` responde `200` con la llave pública, o `503` si falta algo.

## Probar la conexión con pey

Crea un cobro CoDi **real** de $0.01 y guarda el QR en `.tmp/qr-prueba.png`:

```bash
uv run python scripts/probar_pey.py --esperar
```

Escanea la imagen con la app del banco, en la opción CoDi. Con `--esperar`, el script consulta a pey hasta ver el pago. El dinero enviado a la CLABE de prueba de pey no se devuelve: usa solo $0.01 y solo con autorización de Hugo.

## Contrato con la web

| Método y ruta | Qué hace |
|---|---|
| `POST /api/auth/registro` | Crea una cuenta de negocio. Cuerpo `{"nombre": "Tienda", "correo": "tienda@example.com", "contrasena": "..."}`. Inicia sesión al registrarse. |
| `POST /api/auth/iniciar-sesion` | Verifica correo y contraseña e inicia una sesión. |
| `GET /api/auth/sesion` | Devuelve nombre y correo de la sesión vigente. |
| `POST /api/auth/cerrar-sesion` | Revoca la sesión y elimina la cookie. |
| `GET /api/cuentas` | Lista las cuentas del negocio autenticado con alias, banco, últimos cuatro dígitos y estado; nunca devuelve la CLABE ni el nombre legal. |
| `POST /api/cuentas` | Registra una cuenta propia con alias, banco, nombre del titular, tipo de titular y CLABE. La CLABE va a pey, no se guarda. Responde `201` solo con el ID, metadatos enmascarados y estado. |
| `POST /api/cobros` | Cuerpo `{"monto": 0.01, "concepto": "Tacos", "duracion_segundos": 600, "cuenta_bancaria_id": "id-pey"}`. Crea el cobro en pey y responde `201` con el objeto cobro. La cuenta es opcional solo si el negocio no ha registrado cuentas; de lo contrario debe pertenecer al negocio y estar `ACTIVE`. Sin `monto`, con `null` o con `0`, el cobro es de **monto libre**: `"monto": null`, `"monto_libre": true`, y el cliente escribe la cantidad en su banco. `duracion_segundos` acepta de 360 a 86400 segundos; si falta, son 600. `0` es un QR sin vencimiento. |
| `GET /api/cobros/{id}` | Requiere sesión del negocio propietario. Devuelve el objeto y, si sigue en ventana, pregunta a pey como respaldo del aviso. |
| `POST /api/cobros/{id}/cancelar` | Requiere sesión propietaria. Sin cuerpo. Cancela un cobro pendiente y responde el objeto con `estado: "cancelado"`. El QR sigue pagable en el banco. 404 si no existe o pertenece a otro negocio; 409 si ya está pagado, vencido o cancelado. |
| `GET /api/cobros/{id}/eventos` | Requiere sesión propietaria. Server-Sent Events. Ver eventos abajo. |
| `POST /webhooks/pey` | Solo para pey. Verifica la firma antes de leer el JSON. |
| `GET /api/avisos/llave` | Llave pública VAPID para suscribirse. `503` si los avisos no están configurados. |
| `POST /api/avisos/suscripcion` | Registra o confirma la suscripción del dispositivo a las notificaciones de pago. |
| `POST /api/avisos/prueba` | Manda «Aviso de prueba» solo al dispositivo que lo pide. Máximo 3 por minuto por dispositivo. |
| `GET /salud` | Comprobación de vida, sin valores de credenciales. |

Un cobro se ve así (nombres en `snake_case`; los pagos van numerados):

```json
{
  "id": "Xk3vQ9aZ1bNc",
  "codi_qr_id": "ab12cd34ef",
  "monto": 0.01,
  "monto_libre": false,
  "concepto": "Tacos",
  "estado": "pendiente",
  "qr": "{\"TYP\":19,\"v\":{\"DEV\":\"...\"}}",
  "qr_imagen": "iVBORw0KGgo...",
  "creado_en": 1794700000,
  "duracion_segundos": 600,
  "expira_en": 1794700600,
  "fin_ventana": 1794701200,
  "numero_de_pagos": 0,
  "total_recibido": 0,
  "pagado_en": null,
  "pagos": [],
  "hora_servidor": 1794700009
}
```

## Cuentas y sesiones

- La contraseña exige de 12 a 128 caracteres y se almacena como hash `scrypt`; nunca se devuelve ni se guarda en texto plano.
- El backend crea un token aleatorio por sesión y guarda solo su hash. La cookie `pago_facil_sesion` es `HttpOnly`, dura 14 días y se revoca al cerrar sesión. Se usa `SameSite=Lax` en el mismo sitio y `SameSite=None; Secure` para un frontend en otro sitio.
- CORS acepta únicamente los valores de `WEB_ORIGIN` y habilita credenciales; los POST también pasan la comprobación de origen.
- Los cobros solo se consultan o cancelan desde la cuenta propietaria. Una cuenta ajena recibe `404`.
- Las cuentas bancarias también quedan vinculadas al negocio autenticado. pey devuelve su CLABE completa en la consulta privada; el backend comprueba sus últimos cuatro dígitos y descarta la respuesta, sin guardarla ni exponerla. Solo las cuentas `ACTIVE` pueden recibir un QR. La llave de pey debe corresponder al titular registrado; el alta puede tardar hasta cinco días hábiles.
- Para persistencia entre reinicios, configura `DATABASE_URL` y aplica la migración con `uv run --directory backend python -m app.migraciones aplicar --entorno local`. Sin base configurada el almacén en memoria sirve para desarrollo/pruebas, pero no conserva cuentas ni cobros.
- Las respuestas de acceso y los datos privados de cobro llevan `Cache-Control: no-store`; el acceso se limita a 12 intentos por IP y minuto.

Cada elemento de `pagos` trae `numero` (1, 2, 3…), `monto_recibido`, `monto_distinto` y `pagado_en`. `hora_servidor` es la hora del servidor al armar la respuesta o el evento, para que la web no dependa del reloj del celular (C-2). `duracion_segundos` es la vigencia pedida: de 360 a 86400 segundos, 600 si se omite, o 0 si el QR no vence. Con 0, `expira_en` es `null` y `fin_ventana` es `creado_en` más 86400. Ese caso lo permite la migración `supabase/migraciones/0004_cobros_sin_vencimiento.sql`. `estado` vale `pendiente`, `pagado`, `vencido` o `cancelado`. Un cobro sin vencimiento no pasa a `vencido`.

- `qr_imagen`: PNG en base64 (`<img src="data:image/png;base64,...">`). Puede ser `null`; en ese caso la web muestra "No se pudo mostrar el QR. Intenta de nuevo." y no dibuja el QR.
- `dispositivo` (opcional en `POST /api/cobros`): identificador de 43 caracteres base64url del navegador que crea el cobro. Los pagos de ese cobro se notifican solo a ese dispositivo. El servidor guarda su hash, no lo devuelve en ninguna respuesta y no deja cambiarlo. Contrato: [crear-cobro-dispositivo](../specs/005-aviso-de-pago/contracts/crear-cobro-dispositivo.md).
- Errores: `401` sesión ausente o credenciales incorrectas, `403` origen no permitido, `404` cobro inexistente o ajeno, `409` correo duplicado o cobro no cancelable, `422` monto, concepto o duración inválidos ("Elige una duración entre 6 minutos y 24 horas, o sin vencimiento"), `429` demasiados intentos/accesos, `502`/`503` pey o base falló. El campo `detail` trae un mensaje para mostrar. La duración inválida responde `422` antes del límite por IP y antes de llamar a pey.

En la web, al recibir `fin` hay que cerrar el canal. Si no, el navegador se reconecta:

```js
const eventos = new EventSource(`${API}/api/cobros/${cobro.id}/eventos`);
eventos.addEventListener("estado", (e) => mostrar(JSON.parse(e.data)));
eventos.addEventListener("pago", (e) => mostrarPago(JSON.parse(e.data)));
eventos.addEventListener("vencido", (e) => mostrar(JSON.parse(e.data)));
eventos.addEventListener("cancelado", (e) => mostrar(JSON.parse(e.data)));
eventos.addEventListener("fin", () => eventos.close());
```

`pago` trae `{"pago": {"numero": 1, ...}, "cobro": { ... }}`. `estado`, `vencido`, `cancelado` y `fin` traen el objeto cobro. Cada 15 s sin otro evento manda el comentario `: sigo conectado`.

Con `GRACIA_SEGUNDOS` en 600, `vencido` no cierra el canal: sigue abierto hasta `fin_ventana` (10 minutos después de vencer) y un pago tardío llega como `pago`. Un cobro sin vencimiento no emite `vencido`; a las 24 horas cierra con `fin`. `cancelado` tampoco lo cierra. Solo `fin` cierra. El contrato completo está en [canal-avisos](../specs/001-backend-mvp/contracts/canal-avisos.md).

## Reglas que cumple

- La llave y el secreto solo se leen de las variables de entorno. No aparecen en el código, en respuestas ni en registros.
- Un aviso sin firma válida se rechaza con `401` y no cambia ningún cobro.
- El mismo pago no se registra dos veces (por `transactionId`).
- Monto fijo mayor a 0, con máximo 2 decimales y tope de `MONTO_MAXIMO`; vacío o 0 es monto libre. En un cobro de monto libre no aplica «monto distinto».
- CORS con credenciales limitado a `WEB_ORIGIN`, con métodos `GET` y `POST`.
- Un POST que traiga `Origin` solo pasa si ese origen está en `WEB_ORIGIN` o es el mismo host y puerto del servidor. Si no, responde `403`.
- Como máximo 10 cobros por minuto y 10 canales abiertos por IP del cliente.
- Las cuentas de recepción usan `GET/POST /api/cuentas` y pey; Historial, Cupones, Premium y Chatbot siguen siendo prototipos UI.
- Notificaciones de pago (spec 005): una por pago nuevo, por cualquier vía de registro y sin límite de tiempo, solo al dispositivo del cobro, con hasta 3 reintentos. El texto lleva monto, concepto, día y hora, nunca datos de quien paga. Solo se mandan a los anfitriones de Google, Apple, Mozilla y Microsoft. Los registros no llevan el `endpoint`, el identificador ni su hash.
- Rutas de avisos: cuerpo de hasta 4 KB, revisión de `Origin` en los POST, 10 suscripciones por minuto por IP y 10 avisos de prueba por minuto por IP. Los contratos están en [specs/005-aviso-de-pago/contracts/](../specs/005-aviso-de-pago/contracts/).

## Límites

- Con `DATABASE_URL`, cobros, pagos, avisos, cuentas y sesiones se guardan en la base de datos (spec 003). Los límites por IP y los canales siguen en memoria.
- Sin `DATABASE_URL`, las cuentas son solo de desarrollo y se pierden al reiniciar.
- Un solo proceso. No arrancar con `--workers`.

## Calidad

Desde la raíz del repositorio:

```bash
uv run --directory backend pytest
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

Las pruebas usan un pey y un servicio de notificaciones simulados. No llaman a pey ni usan llaves reales: las llaves VAPID las genera cada prueba.
