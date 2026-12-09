importScripts("/js/sw_logica.js");

const NOMBRE_CACHE = "pago-facil-v1";
/** La escribe la página cuando alguien elige idioma (js/i18n.js). */
const CACHE_IDIOMA = "pago-facil-idioma";
const ARCHIVOS = [
  "/sin_conexion.html",
  "/tokens.css",
  "/estilos.css",
  "/fuentes/HostGrotesk.ttf",
  "/iconos/icono-192.png",
  "/iconos/icono-512.png",
  "/iconos/icono-512-maskable.png",
  "/iconos/icono-180.png",
  "/iconos/insignia-96.png",
  "/js/pagina_aparte.js",
  "/js/idioma_inicial.js",
  "/js/i18n.js",
  "/js/textos_en.js",
];

self.addEventListener("install", (evento) => {
  evento.waitUntil(
    caches
      .open(NOMBRE_CACHE)
      .then((cache) => cache.addAll(ARCHIVOS))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    caches
      .keys()
      .then((nombres) =>
        Promise.all(
          nombres
            .filter((nombre) => nombre !== NOMBRE_CACHE && nombre !== CACHE_IDIOMA)
            .map((nombre) => caches.delete(nombre)),
        ),
      )
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (evento) => {
  if (!self.debe_atender(evento.request)) {
    return;
  }
  evento.respondWith(ir_a_la_red(evento.request));
});

self.addEventListener("push", (evento) => {
  evento.waitUntil(mostrar_notificacion(evento.data));
});

self.addEventListener("notificationclick", (evento) => {
  evento.notification.close();
  evento.waitUntil(abrir_notificacion(evento.notification.data));
});

/**
 * Muestra el aviso del sistema y comunica a las páginas los pagos ya notificados
 * (spec 005, RF-031, RF-035, QT-1).
 *
 * @param {PushMessageData} entrada
 * @returns {Promise<void>}
 */
async function mostrar_notificacion(entrada) {
  const mensaje = entrada.json();
  const ventanas = await self.clients.matchAll(self.OPCIONES_DE_BUSQUEDA);
  const visible = self.hay_ventana_a_la_vista(ventanas);
  const { titulo, ...opciones } = self.opciones_de_notificacion(mensaje, visible);
  if ((await idioma_elegido()) === "en") {
    opciones.body = self.cuerpo_en_ingles(opciones.body);
  }
  await self.registration.showNotification(titulo, opciones);
  const datos = self.mensaje_para_ventanas(mensaje, visible);
  if (datos) {
    for (const ventana of ventanas) {
      ventana.postMessage(datos);
    }
  }
}

/** La elección guardada o, si nadie eligió, el idioma del dispositivo. */
async function idioma_elegido() {
  try {
    const guardado = await caches.match("/idioma-elegido");
    if (guardado) {
      return await guardado.text();
    }
  } catch (_error) {
    // Sin caché decide el dispositivo.
  }
  const dispositivo = self.navigator?.language ?? "es";
  return /^es([-_]|$)/i.test(dispositivo) ? "es" : "en";
}

/**
 * Enfoca la web abierta o abre la web con el pago indicado (spec 005, RF-032).
 *
 * @param {object} mensaje
 * @returns {Promise<void>}
 */
async function abrir_notificacion(mensaje) {
  const [ventana] = await self.clients.matchAll(self.OPCIONES_DE_BUSQUEDA);
  if (!ventana) {
    await self.clients.openWindow(self.url_al_tocar(mensaje));
    return;
  }
  await ventana.focus();
  const datos = self.mensaje_al_tocar(mensaje);
  if (datos) {
    ventana.postMessage(datos);
  }
}

/**
 * Red primero, sin guardar la respuesta en caché. Si una navegación falla,
 * responde la página sin conexión. Usa `cache: "no-cache"` para preguntar
 * siempre al servidor: si no cambió recibe 304 sin volver a bajarlo, y cada
 * apertura trae la versión nueva aunque el servidor no mande Cache-Control
 * (spec 005, RF-003, RF-004, RF-005).
 *
 * @param {Request} peticion
 * @returns {Promise<Response>}
 */
async function ir_a_la_red(peticion) {
  try {
    const respuesta = await fetch(peticion.url, {
      method: "GET",
      cache: "no-cache",
      credentials: "same-origin",
      redirect: "follow",
    });
    return respuesta;
  } catch (_error) {
    const cache = await caches.open(NOMBRE_CACHE);
    if (peticion.mode === "navigate") {
      const pagina = await cache.match("/sin_conexion.html");
      if (pagina) {
        return pagina;
      }
    }
    const copia = await cache.match(peticion);
    if (copia) {
      return copia;
    }
    throw _error;
  }
}
