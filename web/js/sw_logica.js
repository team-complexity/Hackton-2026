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

const OPCIONES_DE_BUSQUEDA = Object.freeze({ type: "window", includeUncontrolled: true });

/**
 * Una ventana que aún no controla el trabajador también cuenta (spec 005, RF-031, QP-7).
 *
 * @param {WindowClient[]} ventanas
 * @returns {boolean}
 */
function hay_ventana_a_la_vista(ventanas) {
  return ventanas.some((ventana) => ventana.visibilityState === "visible");
}

function datos_del_pago(mensaje, tipo) {
  return { tipo, cobro_id: mensaje.cobro_id, numero: mensaje.numero };
}

/**
 * Prepara el aviso del sistema con los datos públicos del pago (spec 005, RF-014, RF-031).
 *
 * @param {object} mensaje
 * @param {boolean} hay_ventana_visible
 * @returns {NotificationOptions & { titulo: string }}
 */
function opciones_de_notificacion(mensaje, hay_ventana_visible) {
  const es_pago = mensaje.tipo === "pago";
  return {
    titulo: mensaje.titulo,
    body: mensaje.cuerpo,
    tag: es_pago ? `pago-${mensaje.cobro_id}-${mensaje.numero}` : "prueba",
    icon: "/iconos/icono-192.png",
    badge: "/iconos/insignia-96.png",
    data: es_pago ? datos_del_pago(mensaje, "pago") : { tipo: "prueba" },
    silent: hay_ventana_visible,
    renotify: !es_pago,
  };
}

/**
 * Deja que el pago suene en la página si alguna ventana estaba a la vista
 * (spec 005, RF-031, RF-035, QT-1).
 *
 * @param {object} mensaje
 * @param {boolean} hay_ventana_visible
 * @returns {object | null}
 */
function mensaje_para_ventanas(mensaje, hay_ventana_visible) {
  return !hay_ventana_visible && mensaje.tipo === "pago"
    ? datos_del_pago(mensaje, "notificado")
    : null;
}

/**
 * Solo un pago tiene un destino en una ventana ya abierta (spec 005, RF-032).
 *
 * @param {object} mensaje
 * @returns {object | null}
 */
function mensaje_al_tocar(mensaje) {
  return mensaje?.tipo === "pago" ? datos_del_pago(mensaje, "abrir_pago") : null;
}

/**
 * Destino al tocar en un dispositivo sin ventanas abiertas (spec 005, RF-032, QP-1).
 *
 * @param {object} mensaje
 * @returns {string}
 */
function url_al_tocar(mensaje) {
  if (mensaje?.tipo !== "pago") {
    return "/";
  }
  const busqueda = new URLSearchParams({ cobro: mensaje.cobro_id, pago: mensaje.numero });
  return `/?${busqueda}`;
}

const MESES = {
  ene: "Jan", feb: "Feb", mar: "Mar", abr: "Apr", may: "May", jun: "Jun",
  jul: "Jul", ago: "Aug", sep: "Sep", oct: "Oct", nov: "Nov", dic: "Dec",
};

/**
 * Pasa a inglés el cuerpo que arma el servidor. El concepto que escribió el negocio no se
 * toca (docs/frontend/IDIOMAS.md).
 *
 * @param {string} cuerpo
 * @returns {string}
 */
function cuerpo_en_ingles(cuerpo) {
  if (cuerpo === "Aviso de prueba: así te avisaremos cuando te paguen") {
    return "Test alert: this is how we'll let you know when you get paid";
  }
  const partes = String(cuerpo).split(" · ");
  return partes
    .map((parte, indice) => {
      const fecha = parte.match(/^(\d{1,2}) (\p{L}{3})$/u);
      if (fecha && MESES[fecha[2]] && /^\d\d:\d\d$/.test(partes[indice + 1] ?? "")) {
        return `${MESES[fecha[2]]} ${fecha[1]}`;
      }
      return parte
        .replace(/^Recibiste (\$[\d,]+\.\d\d)$/, "You received $1")
        .replace(/^Pediste (\$[\d,]+\.\d\d)$/, "You asked for $1");
    })
    .join(" · ");
}

self.cuerpo_en_ingles = cuerpo_en_ingles;
self.debe_atender = debe_atender;
self.debe_guardarse = debe_guardarse;
self.OPCIONES_DE_BUSQUEDA = OPCIONES_DE_BUSQUEDA;
self.hay_ventana_a_la_vista = hay_ventana_a_la_vista;
self.opciones_de_notificacion = opciones_de_notificacion;
self.mensaje_para_ventanas = mensaje_para_ventanas;
self.mensaje_al_tocar = mensaje_al_tocar;
self.url_al_tocar = url_al_tocar;
