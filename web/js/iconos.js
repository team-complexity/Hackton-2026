/**
 * Iconos propios de PAGO FÁCIL (docs/frontend/ICONOGRAFIA.md).
 *
 * Cada icono es una lista de trazos sobre una retícula de 24 con su tono. Los
 * colores de cada tono los pone estilos.css; aquí no hay colores.
 *
 * Tonos: m principal, d profundo, l claro, k tinta, w corte blanco, g glifo de un
 * color (color del texto). Con prefijo s el trazo es una línea en vez de un relleno.
 */

const ESPACIO_SVG = "http://www.w3.org/2000/svg";

/** Cuadro redondeado de 7 de lado, para el icono de Más. */
const cuadro = (x, y) =>
  `M${x + 1.5} ${y}h4a1.5 1.5 0 0 1 1.5 1.5v4a1.5 1.5 0 0 1-1.5 1.5h-4a1.5 1.5 0 0 1-1.5-1.5v-4a1.5 1.5 0 0 1 1.5-1.5z`;

export const CATALOGO = {
  inicio: {
    familia: "navegación",
    trazos: [
      ["M5.5 10.5h13a1.5 1.5 0 0 1 1.5 1.5v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-7a1.5 1.5 0 0 1 1.5-1.5z", "l"],
      ["M10.7 3.4a2 2 0 0 1 2.6 0l7.8 6.6c.8.7.3 2-.8 2H3.7c-1.1 0-1.6-1.3-.8-2z", "m"],
      ["M9.75 21v-4.25a2.25 2.25 0 0 1 4.5 0V21z", "k"],
    ],
  },
  cobrar: {
    familia: "navegación",
    trazos: [
      ["M6 3h12a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3z", "m"],
      ["M12 6.8l5.2 5.2-5.2 5.2-5.2-5.2z", "w"],
      ["M12 9.9l2.1 2.1-2.1 2.1-2.1-2.1z", "k"],
    ],
  },
  historial: {
    familia: "navegación",
    trazos: [
      ["M12 2.5a9.5 9.5 0 1 1 0 19 9.5 9.5 0 0 1 0-19z", "m"],
      ["M12 5a7 7 0 1 1 0 14 7 7 0 0 1 0-14z", "l"],
      ["M12 7.5v4.7l3 1.9", "sk"],
    ],
  },
  mas: {
    familia: "navegación",
    trazos: [
      [cuadro(3, 3), "m"],
      [cuadro(14, 3), "l"],
      [cuadro(3, 14), "l"],
      [cuadro(14, 14), "k"],
    ],
  },
  cuentas: {
    familia: "navegación",
    trazos: [
      ["M5 9.5h3v8H5zM10.5 9.5h3v8h-3zM16 9.5h3v8h-3z", "l"],
      ["M11.1 2.4a2 2 0 0 1 1.8 0l7.6 3.9c1 .5.6 2-.5 2H4c-1.1 0-1.5-1.5-.5-2z", "m"],
      ["M3.5 19h17a1 1 0 0 1 1 1v.5a1 1 0 0 1-1 1h-17a1 1 0 0 1-1-1V20a1 1 0 0 1 1-1z", "k"],
    ],
  },
  cupones: {
    familia: "navegación",
    trazos: [
      ["M5 5h14a2 2 0 0 1 2 2v2.5a2.5 2.5 0 0 0 0 5V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-2.5a2.5 2.5 0 0 0 0-5V7a2 2 0 0 1 2-2z", "m"],
      ["M15.5 8v1M15.5 11.5v1M15.5 15v1", "sw"],
      ["M7.5 10h4M7.5 14h2.5", "sk"],
    ],
  },
  premium: {
    familia: "navegación",
    trazos: [
      ["M3.2 8.3c-.1-.8.8-1.3 1.4-.8l3.6 3 3-5.2c.4-.7 1.4-.7 1.8 0l3 5.2 3.6-3c.6-.5 1.5 0 1.4.8l-1.3 8.2H4.5z", "m"],
      ["M5 18h14a1 1 0 0 1 1 1v.5a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 19.5V19a1 1 0 0 1 1-1z", "k"],
      ["M12 10.6l1.8 1.8-1.8 1.8-1.8-1.8z", "w"],
    ],
  },
  asistente: {
    familia: "navegación",
    trazos: [
      ["M4 3.5h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-9.5l-4.6 3.6c-.7.5-1.6 0-1.6-.8v-2.8H4a2 2 0 0 1-2-2v-10a2 2 0 0 1 2-2z", "m"],
      ["M6.7 10.5a1.3 1.3 0 1 0 2.6 0 1.3 1.3 0 1 0-2.6 0zM10.7 10.5a1.3 1.3 0 1 0 2.6 0 1.3 1.3 0 1 0-2.6 0zM14.7 10.5a1.3 1.3 0 1 0 2.6 0 1.3 1.3 0 1 0-2.6 0z", "w"],
    ],
  },
  celular: {
    familia: "cobro",
    trazos: [
      ["M7.5 2h9A2.5 2.5 0 0 1 19 4.5v15a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 5 19.5v-15A2.5 2.5 0 0 1 7.5 2z", "k"],
      ["M8 5h8a.5.5 0 0 1 .5.5v10.5a.5.5 0 0 1-.5.5H8a.5.5 0 0 1-.5-.5V5.5A.5.5 0 0 1 8 5z", "l"],
      ["M12 7.6l2.6 2.6-2.6 2.6-2.6-2.6z", "m"],
      ["M11 19h2", "sw"],
    ],
  },
  descargar: {
    familia: "cobro",
    trazos: [
      ["M4 13h3.5l1.5 2h6l1.5-2H20a1 1 0 0 1 1 1v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-5a1 1 0 0 1 1-1z", "l"],
      ["M12 3v9.5M8 8.5l4 4 4-4", "sm"],
    ],
  },
  recibido: {
    familia: "cobro",
    trazos: [
      ["M12 2.5a9.5 9.5 0 1 1 0 19 9.5 9.5 0 0 1 0-19z", "l"],
      ["M15.5 8.5l-7 7M8.5 10v5.5H14", "sk"],
    ],
  },
  espera: {
    familia: "estado",
    trazos: [
      ["M7.5 4.5h9v2.2c0 1.6-.8 3-2.1 3.9L12.5 12l1.9 1.4c1.3.9 2.1 2.3 2.1 3.9v2.2h-9v-2.2c0-1.6.8-3 2.1-3.9l1.9-1.4-1.9-1.4c-1.3-.9-2.1-2.3-2.1-3.9z", "l"],
      ["M9 17.6c0-1 1.3-1.9 3-2.6 1.7.7 3 1.6 3 2.6v1.9H9z", "m"],
      ["M6 2.5h12a1 1 0 0 1 0 2H6a1 1 0 0 1 0-2zM6 19.5h12a1 1 0 0 1 0 2H6a1 1 0 0 1 0-2z", "k"],
    ],
  },
  alerta: {
    familia: "estado",
    trazos: [
      ["M10.3 3.6a2 2 0 0 1 3.4 0l7.9 13.7a2 2 0 0 1-1.7 3H4.1a2 2 0 0 1-1.7-3z", "m"],
      ["M12 8.5v5", "sw"],
      ["M11 16.8a1 1 0 1 0 2 0 1 1 0 1 0-2 0z", "w"],
    ],
  },
  campana: {
    familia: "estado",
    trazos: [
      ["M12 2.8a6 6 0 0 1 6 6V13l1.6 2.6c.5.8-.1 1.9-1 1.9H5.4c-.9 0-1.5-1.1-1-1.9L6 13V8.8a6 6 0 0 1 6-6z", "m"],
      ["M9.5 19h5a2.5 2.5 0 0 1-5 0z", "k"],
    ],
  },
  salir: {
    familia: "glifo",
    trazos: [["M10 4H6.5A2.5 2.5 0 0 0 4 6.5v11A2.5 2.5 0 0 0 6.5 20H10M14.5 8l4 4-4 4M18.5 12H9.5", "g"]],
  },
  atras: { familia: "glifo", trazos: [["M15 5l-7 7 7 7", "g"]] },
  cerrar: { familia: "glifo", trazos: [["M6 6l12 12M18 6L6 18", "g"]] },
};

/**
 * Crea un icono decorativo. Con `uno` toma el color del texto en todos sus tonos.
 *
 * @param {keyof typeof CATALOGO} nombre
 * @param {{ clase?: string, uno?: boolean }} [opciones]
 * @returns {SVGSVGElement}
 */
export function icono(nombre, { clase = "", uno = false } = {}) {
  const svg = document.createElementNS(ESPACIO_SVG, "svg");
  svg.setAttribute("data-icono", nombre);
  svg.setAttribute("class", ["ic", uno ? "uno" : "", clase].filter(Boolean).join(" "));
  dibujar(svg);
  return svg;
}

/**
 * Llena los `svg[data-icono]` escritos en el HTML.
 *
 * @param {ParentNode} raiz
 */
export function pintar_iconos(raiz = document) {
  for (const svg of raiz.querySelectorAll("svg[data-icono]")) {
    if (!svg.firstChild) {
      dibujar(svg);
    }
  }
}

function dibujar(svg) {
  const nombre = svg.getAttribute("data-icono") ?? "";
  const datos = CATALOGO[nombre];
  if (!datos) {
    console.warn(`Icono desconocido: ${nombre}`);
    return;
  }
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  svg.classList.add("ic");
  for (const [d, tono] of datos.trazos) {
    const trazo = document.createElementNS(ESPACIO_SVG, "path");
    trazo.setAttribute("d", d);
    trazo.setAttribute("class", `t-${tono}`);
    svg.append(trazo);
  }
}
