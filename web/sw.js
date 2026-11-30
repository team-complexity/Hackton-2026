importScripts("/js/sw_logica.js");

const NOMBRE_CACHE = "pago-facil-v1";
const ARCHIVOS = [
  "/sin_conexion.html",
  "/estilos.css",
  "/iconos/icono-192.png",
  "/iconos/icono-512.png",
  "/iconos/icono-512-maskable.png",
  "/iconos/icono-180.png",
  "/iconos/insignia-96.png",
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
            .filter((nombre) => nombre !== NOMBRE_CACHE)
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
