# Web — PAGO FÁCIL

Web del negocio como **PWA** (HTML, CSS, JavaScript). Se instala desde el navegador en Android, iPhone y computadora, sin pasar por tiendas de apps.

## Pantallas

- Registro e inicio de sesión del negocio.
- **Cobrar:** monto + concepto → QR CoDi en grande.
- **Pago recibido:** sonido + aviso visual a pantalla completa.
- **Cuentas:** alta, listado y estado de las cuentas del negocio; el dueño elige una cuenta activa para cada cobro.
- Historial, cupones, Premium y chatbot: prototipos UI marcados como demo.

## Acceso de negocio

Al abrir, el servidor valida la sesión. Sin una sesión vigente, la web presenta **Iniciar sesión** o **Crear una cuenta**; al terminar, abre el teclado de cobro y muestra el negocio activo. El botón **Salir** revoca la sesión y vuelve al acceso. Los endpoints y sus reglas están documentados en [backend/README.md](../backend/README.md).

Las contraseñas requieren al menos 12 caracteres. Para conservar cuentas, cobros y sesiones al reiniciar hace falta configurar `DATABASE_URL` y aplicar todas las migraciones, incluida `supabase/migraciones/0007_cuentas_bancarias.sql`; sin base de datos configurada el modo de desarrollo guarda todo en memoria.

La recuperación de contraseña y la verificación de correo aún no están implementadas.

## Reglas

- La web **nunca** llama directamente a pey ni guarda la API key: todo pasa por el backend.
- Debe verse bien primero en celular, porque es donde la usará el negocio.

## MVP

El flujo funcional actual cubre registro/inicio de sesión, cuentas de recepción, teclado, QR y aviso de pago. Desde la spec 005 se instala como app. El historial, los cupones, Premium y chatbot aparecen como prototipos navegables, pero aún no guardan ni consultan datos reales.

La spec 010 permite registrar cuentas a través del backend y consultar su estado con pey. La CLABE se transmite al servidor, no se conserva en la web ni en la base de datos, y solo se muestran los últimos cuatro dígitos. La cuenta debe estar `ACTIVE` para seleccionarse; al crear el QR, el servidor valida que pertenece al negocio y envía su ID a pey.

Hay dos cortes:

- **Corte 1.** Teclado con monto fijo, QR con cuenta regresiva, sonido y "Pago recibido", respaldo si se corta el canal, QR vencido, Nuevo cobro y pantalla encendida mientras hay un cobro en escucha.
- **Corte 2.** Monto libre, "Pago n" y el total, Mostrar QR otra vez, cobros anteriores, Cancelar cobro y recuperar los cobros al recargar.

Sobre esa pantalla, la spec 004 añade la calculadora del teclado (`+`, `×`, `⌫` y `C`), el selector de duración (6 min, 10 min, 30 min, 1 h, 24 h y **Sin vencimiento**), el botón **Descargar QR** (`web/js/descarga.js`), el aviso de que terminaron los avisos en vivo a las 24 horas de un QR sin vencimiento, y la escucha acotada a 20 minutos cuando un cobro de más de 1 hora queda como cobro anterior.

### Spec 005: web instalable, avisos y bocina

- **Web instalable.** `manifest.json` y el trabajador `sw.js` dejan instalarla y abrirla desde su ícono como PAGO FÁCIL, sin barra del navegador, en Android (Chrome), iPhone (Safari → Compartir → Agregar a pantalla de inicio) y computadora (Chrome o Edge). En Safari sin instalar se ven esos pasos. El trabajador va a la red primero: solo guarda la página «Sin conexión» (`sin_conexion.html`), la hoja de estilo y los íconos, y nunca atiende `/api/`. Al publicar una versión nueva, la web instalada la toma a más tardar en la segunda apertura. Los íconos son provisionales hasta #21.
- **Apartado «Avisos».** «Activar avisos de pago» pide el permiso y suscribe el dispositivo. «Probar aviso» manda «Aviso de prueba» solo a ese dispositivo, como máximo 3 veces por minuto. Cada cobro lleva el identificador del dispositivo (`web/js/avisos.js`), y la notificación de cada pago llega aunque la pantalla esté bloqueada o la web cerrada. Al tocarla, la web abre en el aviso de ese pago y no vuelve a sonar. Sin permiso, o en un navegador sin notificaciones, el cobro funciona igual que antes. En iPhone hace falta iOS 16.4 o posterior y la web instalada.
- **Pago recibido.** Animación propia que respeta «Reducir movimiento» y el sonido de `web/js/sonido.js`, o el de #33 cuando llegue (ver abajo). Al abrir la web solo salen las tarjetas de los pagos que no se habían mostrado (`pago_facil_avisados`).
- **Bocina.** Con la página abierta, después del sonido de un pago nuevo, dice «Recibiste \<monto\>» con una voz en español de México, o la primera en español. Sin voz en español solo suena. El interruptor «Anunciar pagos en voz alta», en «Avisos», viene encendido y se recuerda en el dispositivo (`pago_facil_bocina`). Un pago que se muestra sin sonido no se anuncia.

Las notificaciones solo funcionan con HTTPS y con las llaves VAPID puestas en el servidor ([backend/README.md](../backend/README.md)). El recorrido completo está en [specs/005-aviso-de-pago/quickstart.md](../specs/005-aviso-de-pago/quickstart.md).

Los comandos de abajo se corren desde la raíz del repositorio. El recorrido completo está en [specs/002-web-mvp/quickstart.md](../specs/002-web-mvp/quickstart.md).

### Configurar

`web/config.js` tiene un solo valor, `servidor`:

- `""` — el mismo origen. Es el valor del repositorio. Sirve para las pruebas y para cuando el propio backend entregue la web.
- `"http://localhost:8000"` — la pantalla en esta computadora, contra el servidor local.
- `"https://<dominio del servidor>"` — sitio estático publicado aparte.

### Correr en local

El servidor entrega la web en el mismo origen (spec 003, DP-21). En `backend/.env`: `CARPETA_WEB=../web` y `WEB_ORIGIN=http://localhost:8000`. `web/config.js` se queda con `servidor: ""`.

```bash
cd backend && uv run uvicorn app.main:app --port 8000
```

Abre `http://localhost:8000`. Crea una cuenta para entrar al teclado de cobro. Con el modo de desarrollo sin `DATABASE_URL`, la cuenta se pierde cuando el servidor se reinicia.

En `http://localhost` el celular no mantiene la pantalla encendida: el navegador solo lo permite con HTTPS, o en `localhost` de la propia máquina.

### Probar

La primera vez, instala los navegadores de las pruebas:

```bash
uv run --directory backend playwright install chromium webkit
```

```bash
uv run --directory backend pytest ../web -q
uv run --directory backend ruff check --config pyproject.toml ../web
uv run --directory backend ruff format --config pyproject.toml --check ../web
```

Esas pruebas usan un servidor simulado. No llaman a pey, al servidor real ni a un servicio de notificaciones. Corren en Chromium (Pixel 7) y WebKit (iPhone 13).

### Publicar

Lo publica el issue #65. Se suben los archivos de `web/` sin `tests/` ni este `README.md`. Hay dos formas:

| Forma | `web/config.js` | En el servidor |
|---|---|---|
| Sitio estático aparte, con HTTPS | `servidor: "https://<dominio del servidor>"` | Agregar el origen exacto de la web a `WEB_ORIGIN`; el backend debe usar HTTPS para la cookie de sesión |
| Servida por el backend | `servidor: ""` | Ya lo hace el servidor con `CARPETA_WEB` (spec 003, DP-21). No hace falta un cambio a la spec 001 |

La política de `web/index.html` limita `connect-src` al mismo origen. Si se publica la web aparte del backend, hay que permitir en esa directiva únicamente el origen exacto del servidor (nunca `https:` completo); CORS acepta credenciales solo desde `WEB_ORIGIN` y el navegador debe admitir cookies `SameSite=None; Secure`.

Después de publicar hay que comprobar tres cosas: la web abre con HTTPS, el navegador no muestra errores de CORS al crear un cobro, y el canal de avisos se mantiene abierto porque el proxy no retiene los eventos.

## Componentes de terceros

El sonido de dos tonos se genera en [`web/js/sonido.js`](js/sonido.js) y no tiene licencia que declarar. La animación de Pago recibido es CSS propia.

Cuando Miguel entregue el sonido de #33, sube el archivo a `web/sonidos/` y sustituye `null` en [`sonidos.json`](sonidos/sonidos.json) por el nombre del archivo entre comillas. El nombre debe tener de 1 a 40 letras minúsculas de la a a la z, dígitos, guiones o guiones bajos antes de la extensión `.mp3` o `.wav`.

Completa la fila con el autor, la licencia y el enlace del sonido. La licencia debe permitir usarlo en el proyecto (spec 005, RF-040).

| Archivo | Autor | Licencia | Enlace |
|---|---|---|---|
| | | | |
