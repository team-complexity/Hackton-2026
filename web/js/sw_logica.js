/**
 * Decide si el trabajador atiende una petición: mismo origen, GET y fuera de
 * /api/. El API y otros orígenes no se tocan (spec 005, RF-003, R-3, DP-7).
 *
 * @param {Request} peticion
 * @returns {boolean}
 */
function debe_atender(peticion) {
  if (peticion.method !== "GET") {
    return false;
  }
  let url;
  try {
    url = new URL(peticion.url);
  } catch (_error) {
    return false;
  }
  if (url.origin !== self.location.origin) {
    return false;
  }
  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) {
    return false;
  }
  return true;
}

/**
 * Decide si la respuesta de una petición puede guardarse.
 * Ninguna se guarda: el estado de los cobros sale siempre de la red
 * (spec 005, RF-003, R-3, DP-7).
 *
 * @param {Request} peticion
 * @returns {boolean}
 */
function debe_guardarse(peticion) {
  if (peticion.method !== "GET") {
    return false;
  }
  let url;
  try {
    url = new URL(peticion.url);
  } catch (_error) {
    return false;
  }
  if (url.origin !== self.location.origin) {
    return false;
  }
  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) {
    return false;
  }
  return false;
}

self.debe_atender = debe_atender;
self.debe_guardarse = debe_guardarse;
