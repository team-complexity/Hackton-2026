# Operación de la demo

Guía para encender y apagar la demo de PAGO FÁCIL en la Mac de Hugo (spec 003, RF-058). La dirección pública, fija desde F0 (TK-1), es:

`https://pago-facil.tail8d44cb.ts.net`

Cubre el servidor, el túnel y la base de datos de la demo.

## 1. Cuándo está encendida

La demo solo está encendida en los momentos que el equipo acordó (RF-060): pruebas, grabación del video, demos con negocios piloto y las pruebas de Leonel antes de cada puerta. Desde la entrega del 12 de diciembre hasta el anuncio del 14 de diciembre no se apaga.

Fuera de esos momentos se apaga. En cuanto la dirección tuvo HTTPS, llegaron escáneres automáticos (F0).

Además, se enciende y se comprueba la salud al menos una vez cada 5 días, y el día antes de cada momento acordado, para que Supabase no pause el proyecto (RF-050). Si ya está pausado, la sección 8 dice cómo reactivarlo. Esos días la Mac va con la corriente conectada y con las actualizaciones automáticas de macOS en pausa.

## 2. Antes de encender

En la raíz del repositorio, con `main` al día:

```bash
git switch main
git pull
uv sync --locked --directory backend
```

Antes de arrancar el servidor, saca una copia de la base de la demo. El plan gratuito de Supabase no tiene respaldos (RF-051): en el panel del proyecto, exporta cada tabla a CSV. La base de la demo es el proyecto `pago-fácil-para-demos` de la organización `demos-pago-facil`, no el `pago-facil` de desarrollo (spec 005, F6).

Sigue en la raíz. Mira las migraciones y aplica las que falten, contra la base de la demo:

```bash
uv run --directory backend --env-file .env.demo python -m app.migraciones estado
uv run --directory backend --env-file .env.demo python -m app.migraciones aplicar
```

Sin `--env-file` el comando usa la base de desarrollo, la de `backend/.env`. La ruta es `.env.demo`, no `backend/.env.demo`: `uv` entra primero a `backend` por `--directory` y busca el archivo desde ahí.

### Llaves de las notificaciones de pago (spec 005)

Se hace **una sola vez**. Ya está hecho desde el 30 nov. Desde la raíz, el script escribe las dos llaves VAPID en `backend/.env.demo` sin imprimir la privada:

```bash
uv run --directory backend python scripts/generar_llaves_vapid.py --archivo .env.demo
```

Si el archivo ya tiene llaves, se detiene. No las cambies sin necesidad: con `--reemplazar` las suscripciones de los teléfonos dejan de servir. Después Hugo escribe a mano `VAPID_CONTACTO` en `backend/.env.demo`, con `mailto:` o `https:`. Nadie más lee ni copia esas líneas (sección 9).

## 3. Encender

Si la Mac se acaba de prender, primero abre la app de Tailscale. Funnel no vuelve hasta que la app está abierta; la configuración guardada con `--bg` sí vuelve sola (TK-5).

```bash
open -a Tailscale
```

Después el servidor, en `backend/`, con un solo proceso y **sin `--host`**. uvicorn se queda en `127.0.0.1` (RF-056):

```bash
uv run --directory backend uvicorn app.main:app --env-file .env.demo --workers 1 --port 8000
```

En otra terminal, desde la raíz del repositorio:

```bash
tailscale funnel --bg 8000
caffeinate -is -w $(lsof -nP -iTCP:8000 -sTCP:LISTEN -t)
```

`lsof` da el PID del servidor y `caffeinate` mantiene la Mac despierta mientras ese proceso siga vivo. Se queda en primer plano y ocupa esa terminal; para dejarla libre, ábrelo en su propia terminal o agrégale `&` al final.

Si reinicias el servidor, el PID cambia y ese `caffeinate` termina solo: vuelve a lanzar el último comando. Escribe el comando tal cual, sin cambiar nada: no hay un número que reemplazar.

## 4. Comprobar desde fuera

Desde un celular con datos móviles (no desde la wifi de la Mac), abre:

`https://pago-facil.tail8d44cb.ts.net/salud`

Se espera HTTPS sin advertencias y sin páginas intermedias, y un JSON con `"estado": "ok"`. `llave_pey` y `secreto_aviso_pey` son booleanos: dicen si el valor está puesto, no cuál es. Con la demo lista, los dos valen `true` y `"base_de_datos"` dice `"responde"`.

`"sin configurar"` en la demo es un error: el servidor estaría guardando los cobros en memoria (DP-16). La excepción es mientras `DATABASE_URL` de `backend/.env.demo` siga vacía, que es lo esperado antes de poner la de la demo (DP-44, T071).

La pantalla de cobro es la misma dirección, en `/`: se lee «PAGO FÁCIL» y se ve el teclado.

Para las notificaciones de pago, comprueba sin ver los valores que las llaves VAPID están puestas:

`https://pago-facil.tail8d44cb.ts.net/api/avisos/llave`

Se espera `200` con `llave_publica`. Un `503` dice que falta una llave o que `VAPID_CONTACTO` no empieza con `mailto:` o `https:`: la demo cobra igual, pero no manda notificaciones.

Desde la propia Mac el nombre se resuelve por dentro del tailnet y no pasa por Funnel. Para salir a internet y entrar como un celular, usa la IP pública del relay que da `dig +short @1.1.1.1 pago-facil.tail8d44cb.ts.net`:

```bash
curl --resolve pago-facil.tail8d44cb.ts.net:443:<IP pública del relay> https://pago-facil.tail8d44cb.ts.net/salud
```

## 5. Aviso de pey

El aviso de la llave de la demo se da de alta **una sola vez** en el portal de pey, en:

`https://pago-facil.tail8d44cb.ts.net/webhooks/pey`

El secreto que entrega el portal va solo a `backend/.env.demo`. La dirección no cambia al reiniciar el servidor, el túnel o la Mac (RF-030). Si cambiara el nombre de la máquina o el del tailnet, cambiaría la dirección: habría que actualizar `WEB_ORIGIN`, este aviso y esta guía (TK-1).

## 6. Desarrollo a la vez

El servidor de desarrollo usa `backend/.env` (la segunda llave y, desde F5, la base de desarrollo) y el puerto **8001**, para no chocar con la demo en el 8000 (QP-14).

## 7. Apagar

```bash
tailscale funnel reset
```

Para el servidor con su PID exacto (`kill <PID>`). No uses `pkill` ni `killall`. `caffeinate` termina solo porque se arrancó con `-w`.

Comprueba que no quedó túnel: `tailscale funnel status` dice `No serve config`.

## 8. Si algo falla

- **Sin internet, o la Mac se suspendió.** Vuelve a encender con la sección 3. La dirección no cambia.
- **El túnel no responde.** `tailscale funnel status`. Si la Mac se reinició, abre antes la app de Tailscale (sección 3).
- **Límites por IP.** F0 mostró la IP real del celular, así que se quedan en 30 cobros por minuto y 30 canales por IP (DP-36, TK-5). Si una comprobación viera `127.0.0.1` en el registro, pasarían a 60 (DP-40).
- **El canal de un cobro se corta antes de tiempo, o los eventos llegan todos juntos al final.** Se para y Hugo decide el plan B (research R-1). En F0 no pasó.
- **Supabase pausado.** `/salud` dice `"base_de_datos": "no responde"`. En el panel de Supabase, abre el proyecto de la demo y reactívalo. Vuelve a pedir `/salud` hasta que diga `"responde"`. Encender la demo al menos cada 5 días evita que se pause (RF-050).
- **`/salud` dice `"no responde"` y el proyecto no está pausado.** Desde la raíz:

  ```bash
  uv run --directory backend --env-file .env.demo python -m app.migraciones estado
  ```

  El motivo sale sin la dirección de la base. Puede ser que la contraseña haya cambiado: pasó el 25 nov con la de desarrollo.

- **No llega ninguna notificación de pago.** Revisa `GET /api/avisos/llave` (sección 4) y el registro del servidor («Notificación cobro=… resultado=…»). Después, en la web instalada, «Probar aviso». Si el iPhone dejó de recibir, abre la web instalada para que confirme su suscripción y prueba de nuevo.

## 9. Secretos

`backend/.env.demo` no se comparte ni se sube. La sesión de Tailscale vive en su app, fuera del repositorio (RF-059). `DATABASE_URL` y `VAPID_LLAVE_PRIVADA` de la demo solo viven en `backend/.env.demo`.

Cada variable que la demo necesita va en `backend/.env.demo`, aunque el valor esté vacío: lo que falta se toma de `backend/.env`, que es el de desarrollo (DP-44). La plantilla, sin secretos, es [`backend/.env.demo.example`](../backend/.env.demo.example) (TK-4). Se actualiza cuando se agrega una variable. Con la demo encendida, `GET /salud` dice si cada credencial está puesta.

## 10. Pruebas de Leonel

Leonel abre `https://pago-facil.tail8d44cb.ts.net` desde su red y sus celulares (N-17). Si algo falla, se lo dice a Hugo.

Leonel **no necesita** `backend/.env` ni `backend/.env.demo` para esto: solo el enlace. Esos archivos, y las llaves de pey que guardan, solo viven en la Mac de Hugo (sección 9). Quien quiera correr el proyecto en local usa `backend/.env.example` y `docs/` según [backend/README.md](../backend/README.md).

La demo solo está encendida cuando Hugo la enciende (sección 1), así que Leonel le avisa cuándo quiere probar, y Hugo la enciende y se la deja lista. La prueba, sin pagar nada:

1. **Abre el enlace con HTTPS.** Desde su red (wifi) y desde datos móviles. Debe cargar la pantalla de cobro, con «PAGO FÁCIL» y el teclado, sin advertencias del navegador ni páginas intermedias.
2. **Crea un cobro de `0.01`** y mide de «Cobrar» a que se ve el QR. La meta es 5 segundos o menos (C-10). Hazlo 10 veces, anota los tiempos y no pagues ninguno.
3. **Reporta** en el [issue #105](https://github.com/team-complexity/Hackton-2026/issues/105): sistema y navegador de cada celular, los tiempos y lo que falle.

La medición de Hugo del 22 de nov dio entre 3 y 5 segundos (spec 003, guía de verificación, T029), y es lo que llevó a poner la meta en 5 segundos. Esta prueba da un dato de otra red y de otros celulares.

## 11. WhatsApp (spec 007)

La demo contesta los mensajes que llegan al número de prueba de WhatsApp. También manda por WhatsApp el aviso de cobro, el enlace de pago y la confirmación del pago. Usa la API de WhatsApp de Meta con la app `PAGO FÁCIL` del panel de desarrolladores.

### Credenciales

Los cuatro valores obligatorios viven solo en `backend/.env.demo`, igual que las llaves de pey (sección 9): `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN` y `WHATSAPP_APP_SECRET`. Nadie los lee en voz alta ni los copia. Los nombres de las plantillas y el idioma tienen valores por defecto. Todas las variables de WhatsApp están en [`backend/.env.demo.example`](../backend/.env.demo.example).

En `/salud` (sección 4), `whatsapp_configurado` es un booleano:

- `true`: los cuatro valores están puestos. No dice que Meta los acepte: un token revocado sigue dando `true`.
- `false`: falta al menos uno. La demo cobra igual, pero no contesta en WhatsApp ni manda avisos.

### Webhook de Meta

Se configura **una sola vez** en el panel de Meta. Desde el 11 dic apunta a:

`https://pago-facil.tail8d44cb.ts.net/webhooks/whatsapp`

Está en developers.facebook.com, app `PAGO FÁCIL`, **Casos de uso**. En «Conecta con los clientes a través de WhatsApp», pulsa **Personalizar** y luego **«Paso 2. Configuración de producción»** y **«Configurar Webhooks»**. El campo `messages` debe decir «Suscrito».

Al verificar la URL, el panel pide el token de verificación: es `WHATSAPP_VERIFY_TOKEN`, y lo escribe Hugo. Con la demo encendida, el registro del servidor muestra `GET /webhooks/whatsapp` con 200. Igual que el aviso de pey (sección 5), la dirección no cambia al reiniciar.

### Destinatarios del número de prueba

Mientras la app use el número de prueba de Meta, solo puede mandar mensajes a los números de su lista de destinatarios, con un máximo de 5. La lista está en **Personalizar**, **«Paso 1. Probar»**, bloque «Envía un mensaje desde tu número de prueba», lista «Destinatario» y **«Administrar lista de números de teléfono»**. Agregar un número manda un código por WhatsApp a ese celular, así que solo se pueden agregar celulares con WhatsApp.

En esa pantalla no se toca «Enviar mensaje» ni «Generar identificador»: mandan un mensaje o crean un token.

### Ventana de 24 horas

Si el cliente le escribió al número en las últimas 24 horas, la demo manda texto libre. Si no, usa una plantilla aprobada: `aviso_de_cobro`, `enlace_de_pago` o `pago_confirmado`, en `es_MX`. Para probar una plantilla con un celular del equipo, ese celular no debe escribirle al número durante 24 horas.

### Si algo falla

Los fallos salen en el registro del servidor con el código de Meta y solo los últimos 4 dígitos del celular:

- **`Configuración de WhatsApp rechazada … codigo=190`.** Meta no acepta el token: se revocó, se cambió o venció. El token de la demo es de un usuario del sistema y no vence, pero se puede revocar. Hugo genera uno nuevo para ese usuario del sistema en el portafolio empresarial de Meta y lo escribe en `WHATSAPP_TOKEN` de `backend/.env.demo`. Después reinicia el servidor (sección 3) y comprueba `/salud`.
- **`Mensaje de WhatsApp fallido … codigo=131030`.** El celular no está en la lista de destinatarios del número de prueba. Si es del equipo y tiene WhatsApp, se agrega a la lista.
- **`Mensaje de WhatsApp fallido … codigo=132001`.** La plantilla no existe o no está aprobada en ese idioma. Revisa en WhatsApp Manager, en las plantillas de mensajes, que esté aprobada con el mismo nombre y en `es_MX`. Mientras no lo esté, los mensajes fuera de la ventana de 24 horas no llegan. El cobro sale igual y la web dice que el mensaje no llegó.
- **Nadie recibe la respuesta fija.** Revisa en el registro que lleguen `POST /webhooks/whatsapp` con 200. Si no llegan, revisa la URL y la suscripción a `messages` en el panel. Si llegan con 401, la firma no coincide: `WHATSAPP_APP_SECRET` no es el de la app.

### Puerto 8443

Durante F5 el webhook usó un segundo Funnel en el puerto 8443 (TK-1). Desde el 11 dic ya no existe. Si alguna vez vuelve a aparecer en `tailscale funnel status`, se quita así y el webhook sigue en el 443:

```bash
tailscale funnel --https=8443 off
```
