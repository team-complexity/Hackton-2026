import { idioma, poner, t } from "./i18n.js";
import { icono } from "./iconos.js";
import { direccion, pedir_corte, pedir_historial } from "./servidor.js";
import { mostrar_solo } from "./vistas.js";

/**
 * Pantalla real de historial y corte del día (spec 006, RF-014 a RF-016).
 * El concepto lo escribe el negocio: nunca pasa por la traducción (i18n.js).
 */

const FILTROS = [
  [null, "todos", "Todos"],
  ["pagado", "pagado", "Pagados"],
  ["pendiente", "pendiente", "Pendientes"],
  ["vencido", "vencido", "Vencidos"],
  ["cancelado", "cancelado", "Cancelados"],
];
const TEXTOS_ESTADO = {
  pagado: "Pagado",
  pendiente: "Pendiente",
  vencido: "Vencido",
  cancelado: "Cancelado",
};
const TEXTOS_CANAL = {
  qr: "QR en caja",
  celular: "Cobro al celular",
  whatsapp: "WhatsApp",
};

let vista = null;
let nodos = null;
const consulta = { fecha: null, estado: null, cargando: false, hay_datos: false };

/** Hoy en hora de México (America/Mexico_City), `AAAA-MM-DD`. */
function hoy_en_mexico() {
  return new Date().toLocaleDateString("en-CA", { timeZone: "America/Mexico_City" });
}

/** Caja con clase y, si se dan, hijos. */
function caja(clase, ...hijos) {
  const nodo = document.createElement("div");
  nodo.className = clase;
  nodo.append(...hijos);
  return nodo;
}

/** Párrafo con texto traducible. */
function parrafo(texto, prueba, clase = "") {
  const nodo = document.createElement("p");
  if (clase) {
    nodo.className = clase;
  }
  if (prueba) {
    nodo.setAttribute("data-prueba", prueba);
  }
  poner(nodo, texto);
  return nodo;
}

function asegurar_vista() {
  if (vista) {
    return;
  }
  const raiz = document.getElementById("vistas");
  if (!raiz) {
    return;
  }
  vista = document.createElement("section");
  vista.setAttribute("data-prueba", "vista-historial");
  vista.tabIndex = -1;
  vista.hidden = true;
  vista.setAttribute("aria-labelledby", "titulo-historial");

  const titulo = document.createElement("h2");
  titulo.id = "titulo-historial";
  titulo.setAttribute("data-prueba", "historial-titulo");
  poner(titulo, "Historial y corte del día");
  const cabecera = caja(
    "cabecera-seccion",
    caja("ficha-seccion", icono("historial")),
    caja("cabecera-texto", titulo),
  );

  // Corte del día: el dato clave va primero y destacado (ficha de #39).
  const corte_titulo = document.createElement("h3");
  corte_titulo.className = "demo-card-titulo";
  poner(corte_titulo, "Corte del día");
  const total = parrafo("$0.00", "historial-corte-total", "historial-corte-total");
  const pagos = parrafo("", "historial-numero-pagos", "demo-card-detalle");
  const pendientes = parrafo("", "historial-pendientes", "demo-card-detalle");
  const vencidos = parrafo("", "historial-vencidos", "demo-card-detalle");
  const cancelados = parrafo("", "historial-cancelados", "demo-card-detalle");
  const ahorro = parrafo("", "historial-ahorro", "demo-card-detalle");
  const corte = document.createElement("article");
  corte.className = "demo-card destacada historial-corte";
  corte.append(
    icono("historial"),
    caja("demo-card-texto", corte_titulo, total, pagos, pendientes, vencidos, cancelados, ahorro),
  );

  // Selector de fecha y filtro por estado.
  const fecha = document.createElement("input");
  fecha.type = "date";
  fecha.setAttribute("data-prueba", "historial-fecha");
  fecha.addEventListener("change", () => {
    if (/^\d{4}-\d{2}-\d{2}$/.test(fecha.value)) {
      consulta.fecha = fecha.value;
      void cargar();
    }
  });
  const etiqueta_fecha = document.createElement("label");
  etiqueta_fecha.className = "demo-campo";
  const texto_fecha = document.createElement("span");
  poner(texto_fecha, "Fecha");
  etiqueta_fecha.append(texto_fecha, fecha);

  const filtros = caja("demo-filtros");
  filtros.setAttribute("data-prueba", "historial-filtros");
  for (const [valor, marca, etiqueta] of FILTROS) {
    const boton = document.createElement("button");
    boton.type = "button";
    boton.className = "boton-demo demo-filtro";
    boton.setAttribute("data-prueba", `historial-filtro-${marca}`);
    boton.setAttribute("aria-pressed", String(valor === consulta.estado));
    poner(boton, etiqueta);
    boton.addEventListener("click", () => {
      consulta.estado = valor;
      for (const otro of filtros.querySelectorAll("button")) {
        otro.setAttribute("aria-pressed", String(otro === boton));
      }
      void cargar();
    });
    filtros.append(boton);
  }
  const controles = caja("historial-controles", etiqueta_fecha, filtros);

  const cargando = parrafo("Cargando tu historial…", "historial-cargando", "demo-estado");
  cargando.setAttribute("role", "status");
  cargando.hidden = true;

  const error_texto = parrafo("", "historial-error-texto", "demo-estado");
  const reintentar = document.createElement("button");
  reintentar.type = "button";
  reintentar.className = "boton-demo";
  reintentar.setAttribute("data-prueba", "historial-reintentar");
  poner(reintentar, "Reintentar");
  reintentar.addEventListener("click", () => void cargar());
  const error = caja("historial-error", error_texto, reintentar);
  error.setAttribute("data-prueba", "historial-error");
  error.setAttribute("role", "alert");
  error.hidden = true;

  const sin_conexion = parrafo(
    "Sin conexión. Ves la última consulta que se cargó.",
    "historial-sin-conexion",
    "demo-estado",
  );
  sin_conexion.setAttribute("role", "status");
  sin_conexion.hidden = true;

  const vacio = parrafo(
    "No hay cobros en esta fecha con estos filtros.",
    "historial-vacio",
    "demo-estado",
  );
  vacio.setAttribute("role", "status");
  vacio.hidden = true;

  const lista = caja("historial-lista demo-lista-movimientos");
  lista.setAttribute("data-prueba", "historial-lista");

  const descargar = document.createElement("a");
  descargar.className = "boton-demo historial-descargar";
  descargar.setAttribute("data-prueba", "historial-descargar");
  descargar.setAttribute("download", "");
  poner(descargar, "Descargar CSV");

  const volver = document.createElement("button");
  volver.type = "button";
  volver.className = "boton-demo";
  volver.setAttribute("data-prueba", "historial-volver");
  poner(volver, "Volver al cobro");

  const hoja = caja(
    "hoja hoja-demo hoja-historial",
    corte,
    controles,
    cargando,
    error,
    sin_conexion,
    lista,
    vacio,
    descargar,
    volver,
  );
  vista.append(cabecera, hoja);
  raiz.append(vista);
  nodos = {
    fecha,
    total,
    pagos,
    pendientes,
    vencidos,
    cancelados,
    ahorro,
    cargando,
    error,
    error_texto,
    sin_conexion,
    vacio,
    lista,
    descargar,
  };
}

/** Un movimiento: monto y concepto del negocio en texto plano, estado traducido. */
function movimiento(fila) {
  const articulo = document.createElement("article");
  articulo.className = "demo-card historial-movimiento";
  articulo.setAttribute("data-prueba", "historial-movimiento");
  const estado = typeof fila.estado === "string" ? fila.estado : "pendiente";
  articulo.setAttribute("data-estado", estado);

  const titulo = document.createElement("h3");
  titulo.className = "demo-card-titulo";
  const concepto = typeof fila.concepto === "string" && fila.concepto ? fila.concepto : t("Sin concepto");
  const nodo_concepto = document.createElement("span");
  nodo_concepto.textContent = concepto;
  titulo.append(document.createTextNode("$" + fila.monto + " · "), nodo_concepto);

  const detalle = document.createElement("p");
  detalle.className = "demo-card-detalle";
  const instante = new Date(typeof fila.fecha === "string" ? fila.fecha : "");
  const fecha_texto = Number.isNaN(instante.getTime())
    ? ""
    : instante.toLocaleString(idioma() === "es" ? "es-MX" : "en-US", {
        timeZone: "America/Mexico_City",
        dateStyle: "medium",
        timeStyle: "short",
      });
  const partes = [];
  if (fecha_texto) {
    const nodo_fecha = document.createElement("span");
    nodo_fecha.textContent = fecha_texto;
    partes.push(nodo_fecha);
  }
  const nodo_estado = document.createElement("span");
  poner(nodo_estado, TEXTOS_ESTADO[estado] ?? "Pendiente");
  partes.push(nodo_estado);
  const canal = TEXTOS_CANAL[fila.canal];
  if (canal) {
    const nodo_canal = document.createElement("span");
    poner(nodo_canal, canal);
    partes.push(nodo_canal);
  }
  if (fila.uso_cupon) {
    const nodo_cupon = document.createElement("span");
    poner(nodo_cupon, "Con cupón");
    partes.push(nodo_cupon);
  }
  detalle.append(...partes.flatMap((nodo, indice) => (indice ? [" · ", nodo] : [nodo])));

  articulo.append(icono(estado === "pagado" ? "recibido" : "espera"), caja("demo-card-texto", titulo, detalle));
  return articulo;
}

function pintar_corte(corte, cobros) {
  nodos.total.replaceChildren(document.createTextNode("$" + corte.total_cobrado));
  poner(nodos.pagos, "{cantidad} pagos recibidos", { cantidad: corte.numero_de_pagos });
  poner(nodos.pendientes, "{cantidad} pendientes", { cantidad: corte.pendientes });
  poner(nodos.vencidos, "{cantidad} vencidos", { cantidad: corte.vencidos });
  poner(nodos.cancelados, "{cantidad} cancelados", { cantidad: corte.cancelados });
  poner(nodos.ahorro, "Ahorro estimado frente a tarjeta: {monto}", { monto: `$${corte.ahorro_estimado}` });
  nodos.lista.replaceChildren(...cobros.map(movimiento));
  nodos.vacio.hidden = cobros.length > 0;

  const parametros = new URLSearchParams({ fecha: consulta.fecha });
  if (consulta.estado) {
    parametros.set("estado", consulta.estado);
  }
  nodos.descargar.href = direccion(`/api/historial/exportar.csv?${parametros}`);
}

/** Consulta corte e historial y pinta; conserva lo último si falla la red. */
async function cargar() {
  if (!nodos || consulta.cargando) {
    return;
  }
  consulta.cargando = true;
  nodos.cargando.hidden = false;
  nodos.error.hidden = true;
  try {
    const [corte, historial] = await Promise.all([
      pedir_corte(consulta.fecha),
      pedir_historial(consulta.fecha, consulta.estado),
    ]);
    if (corte.datos && historial.datos) {
      const cobros = Array.isArray(historial.datos.cobros) ? historial.datos.cobros : [];
      pintar_corte(corte.datos, cobros);
      consulta.hay_datos = true;
      nodos.sin_conexion.hidden = true;
      return;
    }
    if (consulta.hay_datos) {
      nodos.sin_conexion.hidden = false;
      return;
    }
    poner(
      nodos.error_texto,
      corte.mensaje ?? historial.mensaje ?? "No se pudo cargar el historial. Inténtalo otra vez.",
    );
    nodos.error.hidden = false;
  } finally {
    consulta.cargando = false;
    nodos.cargando.hidden = true;
  }
}

/** Abre la pantalla real de historial y la carga (spec 006, RF-014). */
export function mostrar_historial() {
  asegurar_vista();
  if (!nodos) {
    return;
  }
  if (!consulta.fecha) {
    consulta.fecha = hoy_en_mexico();
    nodos.fecha.value = consulta.fecha;
  }
  mostrar_solo("vista-historial");
  void cargar();
}

/** Si el historial está abierto y llega un pago, lo vuelve a consultar (RF-015). */
export function refrescar_historial_si_abierto() {
  if (vista && !vista.hidden) {
    void cargar();
  }
}
