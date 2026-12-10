import {
  actualizar_boton_celular,
  crear_vista_celular,
  crear_vista_espera_celular,
  pintar_espera_celular,
} from "./a_distancia.js";
import { atributo, enlazar, poner, t, traducir_pagina } from "./i18n.js";
import { icono, pintar_iconos } from "./iconos.js";
import { cobrar_activo, evaluar_expresion, monto_libre_activo } from "./teclado.js";

const TEXTO_GENERANDO = "Generando QR…";
const TEXTO_CODI = "Escanéalo desde la app de tu banco, en la opción CoDi";
const TEXTO_ESPERA = "Si el cliente ya pagó, aquí te avisamos";
const TEXTO_ERROR =
  "Este cobro ya no se puede seguir. Revisa la app de tu banco para confirmar si llegó el pago.";
const CONFIRMACIONES_WHATSAPP = {
  pendiente: "Confirmación por WhatsApp pendiente",
  enviado: "Confirmación enviada por WhatsApp",
  no_llego: "Pagado, sin confirmar al cliente",
};
let listas = false;
const ESPACIO_SVG = "http://www.w3.org/2000/svg";

/** Crea un contenedor con clase y, si se dan, sus hijos. */
function caja(clase, ...hijos) {
  const nodo = document.createElement("div");
  nodo.className = clase;
  nodo.append(...hijos);
  return nodo;
}

/** Icono de estado dentro de su círculo, sobre el fondo de la vista. */
function sello(nombre) {
  return caja("sello-estado", icono(nombre));
}

/**
 * Deja en el DOM el Teclado y Generando QR, ocultos hasta que una vista los muestre
 * (spec 002, RF-001, RF-010).
 */
function asegurar() {
  if (listas) {
    return;
  }
  const raiz = document.getElementById("vistas");
  if (!raiz) {
    return;
  }
  listas = true;
  raiz.append(
    crear_teclado(),
    crear_vista_celular(),
    crear_generando(),
    crear_qr(),
    crear_vista_espera_celular(),
    crear_vencido(),
    crear_pagado(),
    crear_error(),
  );
}

/**
 * Da nombre accesible y destino de foco a cada vista principal.
 *
 * @param {HTMLElement} vista
 * @param {string} nombre
 * @param {boolean} [titulo_visible]
 * @returns {HTMLHeadingElement}
 */
function definir_region(vista, nombre, titulo_visible = false) {
  vista.tabIndex = -1;
  const titulo = document.createElement("h2");
  titulo.id = `${vista.getAttribute("data-prueba")}-titulo`;
  if (!titulo_visible) {
    titulo.className = "solo-lectores";
  }
  poner(titulo, nombre);
  vista.setAttribute("aria-labelledby", titulo.id);
  vista.prepend(titulo);
  return titulo;
}

/**
 * @returns {HTMLElement}
 */
function crear_teclado() {
  const vista = document.createElement("section");
  vista.setAttribute("data-prueba", "vista-teclado");
  const titulo = definir_region(vista, "Cobrar", true);
  titulo.className = "titulo-hoja";
  vista.hidden = true;

  const expresion = document.createElement("div");
  expresion.setAttribute("data-prueba", "expresion");
  expresion.className = "expresion";
  expresion.hidden = true;

  const monto = document.createElement("p");
  monto.setAttribute("data-prueba", "monto");

  const teclas = document.createElement("div");
  teclas.className = "teclas";
  for (const digito of ["1", "2", "3"]) {
    teclas.append(crear_tecla(`tecla-${digito}`, digito));
  }
  teclas.append(crear_tecla("tecla-mas", "+", "Sumar"));
  for (const digito of ["4", "5", "6"]) {
    teclas.append(crear_tecla(`tecla-${digito}`, digito));
  }
  teclas.append(crear_tecla("tecla-por", "×", "Multiplicar"));
  for (const digito of ["7", "8", "9"]) {
    teclas.append(crear_tecla(`tecla-${digito}`, digito));
  }
  teclas.append(crear_tecla("tecla-borrar", "⌫", "Borrar último carácter"));
  teclas.append(crear_tecla("tecla-punto", "."));
  teclas.append(crear_tecla("tecla-0", "0"));
  teclas.append(crear_tecla("tecla-limpiar", "C", "Limpiar todo", "tecla-limpiar"));

  const selector = document.createElement("div");
  selector.setAttribute("data-prueba", "selector-duracion");
  selector.className = "selector-duracion";
  selector.setAttribute("role", "radiogroup");
  atributo(selector, "aria-label", "Duración del QR");
  for (const [segundos, texto] of [
    [360, "6 min"],
    [600, "10 min"],
    [1800, "30 min"],
    [3600, "1 h"],
    [86400, "24 h"],
    [0, "Sin vencimiento"],
  ]) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.setAttribute("data-prueba", `duracion-${segundos}`);
    chip.setAttribute("role", "radio");
    chip.setAttribute("aria-checked", segundos === 600 ? "true" : "false");
    poner(chip, texto);
    selector.append(chip);
  }
  const concepto = document.createElement("input");
  concepto.type = "text";
  concepto.setAttribute("data-prueba", "concepto");
  concepto.setAttribute("maxlength", "40");
  atributo(concepto, "aria-label", "Concepto");
  atributo(concepto, "placeholder", "Concepto (opcional)");

  const rotulo = document.createElement("p");
  rotulo.className = "rotulo-duracion";
  rotulo.setAttribute("aria-hidden", "true");
  poner(rotulo, "Vence en");

  const cobrar = document.createElement("button");
  cobrar.type = "button";
  cobrar.setAttribute("data-prueba", "cobrar");
  poner(cobrar, "Cobrar");
  const enviar = crear_tecla("enviar-al-celular", "Enviar al celular");
  const aviso_duracion = document.createElement("p");
  aviso_duracion.id = "aviso-duracion-celular";
  aviso_duracion.hidden = true;
  aviso_duracion.setAttribute("role", "status");
  poner(aviso_duracion, "Elige una duración");

  const libre = document.createElement("button");
  libre.type = "button";
  libre.setAttribute("data-prueba", "monto-libre");
  poner(libre, "Monto libre");

  const mensaje = document.createElement("p");
  mensaje.setAttribute("data-prueba", "mensaje");
  mensaje.setAttribute("role", "status");

  const hoja = caja(
    "hoja hoja-cobro",
    titulo,
    rotulo,
    selector,
    concepto,
    caja("importe", expresion, monto),
    mensaje,
    teclas,
    // Cobrar y Enviar al celular van juntos (RF-057); el orden visual sigue al DOM.
    caja("acciones-cobro", cobrar, enviar, libre),
    aviso_duracion,
  );
  const avisos = document.getElementById("plantilla-avisos");
  if (avisos instanceof HTMLTemplateElement) {
    hoja.append(avisos.content.cloneNode(true));
    traducir_pagina(hoja);
    pintar_iconos(hoja);
  }
  vista.append(hoja);
  return vista;
}

/**
 * @param {string} nombre
 * @param {string} texto
 * @param {string} [etiqueta]
 * @param {string} [clase]
 * @returns {HTMLButtonElement}
 */
function crear_tecla(nombre, texto, etiqueta, clase) {
  const boton = document.createElement("button");
  boton.type = "button";
  boton.setAttribute("data-prueba", nombre);
  poner(boton, texto);
  if (etiqueta) {
    atributo(boton, "aria-label", etiqueta);
  }
  if (clase) {
    boton.className = clase;
  }
  return boton;
}

/**
 * @returns {HTMLElement}
 */
function crear_generando() {
  const vista = document.createElement("section");
  vista.setAttribute("data-prueba", "vista-generando");
  definir_region(vista, "Generando QR");
  vista.hidden = true;

  const texto = document.createElement("p");
  texto.setAttribute("data-prueba", "generando");
  texto.setAttribute("role", "status");
  texto.setAttribute("aria-live", "polite");
  texto.setAttribute("aria-atomic", "true");
  poner(texto, TEXTO_GENERANDO);

  const indicador = document.createElement("span");
  indicador.className = "cargando";
  indicador.setAttribute("aria-hidden", "true");
  vista.append(caja("escenario"), caja("hoja detalle", indicador, texto));
  return vista;
}

/**
 * @returns {HTMLElement}
 */
function crear_qr() {
  const vista = document.createElement("section");
  vista.setAttribute("data-prueba", "vista-qr");
  definir_region(vista, "Código QR para cobrar");
  vista.hidden = true;

  const imagen = document.createElement("img");
  imagen.setAttribute("data-prueba", "qr");
  atributo(imagen, "alt", "Código QR para cobrar");

  const monto = document.createElement("p");
  monto.setAttribute("data-prueba", "qr-monto");

  const concepto = document.createElement("p");
  concepto.setAttribute("data-prueba", "qr-concepto");

  const indicacion = document.createElement("p");
  indicacion.setAttribute("data-prueba", "indicacion-codi");
  poner(indicacion, TEXTO_CODI);

  const cuenta = document.createElement("p");
  cuenta.setAttribute("data-prueba", "cuenta");

  const aviso = document.createElement("p");
  aviso.setAttribute("data-prueba", "aviso-fin-escucha");
  aviso.setAttribute("role", "status");
  aviso.hidden = true;

  const descargar = document.createElement("button");
  descargar.type = "button";
  descargar.setAttribute("data-prueba", "descargar-qr");
  atributo(descargar, "aria-label", "Descargar imagen del QR");
  const rotulo_descarga = document.createElement("span");
  poner(rotulo_descarga, "Descargar QR");
  descargar.append(icono("descargar", { uno: true }), rotulo_descarga);

  const mensaje_descarga = document.createElement("p");
  mensaje_descarga.setAttribute("data-prueba", "mensaje-descarga");
  mensaje_descarga.setAttribute("role", "status");
  mensaje_descarga.hidden = true;

  const cancelar = document.createElement("button");
  cancelar.type = "button";
  cancelar.setAttribute("data-prueba", "cancelar");
  poner(cancelar, "Cancelar cobro");
  cancelar.hidden = true;

  const mensaje = document.createElement("p");
  mensaje.setAttribute("data-prueba", "mensaje-cancelar");
  mensaje.setAttribute("role", "alert");
  mensaje.hidden = true;

  vista.append(
    caja("escenario", caja("tarjeta-qr", imagen)),
    caja(
      "hoja detalle",
      monto,
      concepto,
      cuenta,
      indicacion,
      aviso,
      caja("acciones-secundarias", descargar, cancelar),
      mensaje_descarga,
      mensaje,
      crear_nuevo_cobro(),
    ),
  );
  return vista;
}

/**
 * @returns {HTMLElement}
 */
function crear_vencido() {
  const vista = document.createElement("section");
  vista.setAttribute("data-prueba", "vista-vencido");
  const titulo = definir_region(vista, "QR vencido", true);
  titulo.setAttribute("data-prueba", "vencido");
  vista.hidden = true;

  const monto = document.createElement("p");
  monto.setAttribute("data-prueba", "vencido-monto");

  const concepto = document.createElement("p");
  concepto.setAttribute("data-prueba", "vencido-concepto");

  const espera = document.createElement("p");
  espera.setAttribute("data-prueba", "vencido-espera");
  espera.setAttribute("role", "status");
  espera.setAttribute("aria-live", "polite");
  poner(espera, TEXTO_ESPERA);

  vista.append(
    caja("escenario", sello("espera")),
    caja("hoja detalle", titulo, monto, concepto, espera, crear_nuevo_cobro()),
  );
  return vista;
}

/**
 * @returns {HTMLElement}
 */
function crear_error() {
  const vista = document.createElement("section");
  vista.setAttribute("data-prueba", "vista-error");
  definir_region(vista, "Error de cobro");
  vista.hidden = true;

  const texto = document.createElement("p");
  texto.setAttribute("data-prueba", "error");
  texto.setAttribute("role", "alert");
  texto.setAttribute("aria-atomic", "true");
  poner(texto, TEXTO_ERROR);

  const reintentar = document.createElement("button");
  reintentar.type = "button";
  reintentar.setAttribute("data-prueba", "reintentar");
  poner(reintentar, "Reintentar");

  vista.append(
    caja("escenario", sello("alerta")),
    caja("hoja detalle", texto, reintentar, crear_nuevo_cobro()),
  );
  return vista;
}

/**
 * @returns {HTMLButtonElement}
 */
function crear_nuevo_cobro() {
  const boton = document.createElement("button");
  boton.type = "button";
  boton.setAttribute("data-prueba", "nuevo-cobro");
  poner(boton, "Nuevo cobro");
  return boton;
}

/**
 * @returns {HTMLElement}
 */
function crear_pagado() {
  const vista = document.createElement("section");
  vista.setAttribute("data-prueba", "vista-pagado");
  const titulo = definir_region(vista, "Pago recibido", true);
  titulo.setAttribute("data-prueba", "pagado");
  vista.hidden = true;

  const palomita = document.createElementNS(ESPACIO_SVG, "svg");
  palomita.setAttribute("data-prueba", "palomita-pago");
  palomita.setAttribute("viewBox", "0 0 24 24");
  palomita.setAttribute("aria-hidden", "true");
  palomita.setAttribute("focusable", "false");
  const trazo = document.createElementNS(ESPACIO_SVG, "path");
  trazo.setAttribute("d", "M5 12 L10 17 L20 7");
  trazo.setAttribute("pathLength", "24");
  palomita.append(trazo);

  const anuncio = document.createElement("p");
  anuncio.setAttribute("data-prueba", "anuncio-pago");
  anuncio.setAttribute("role", "status");
  anuncio.setAttribute("aria-live", "polite");
  anuncio.setAttribute("aria-atomic", "true");
  anuncio.className = "solo-lectores";

  const monto = document.createElement("p");
  monto.setAttribute("data-prueba", "pagado-monto");

  const concepto = document.createElement("p");
  concepto.setAttribute("data-prueba", "pagado-concepto");

  const detalles = document.createElement("p");
  detalles.setAttribute("data-prueba", "pagado-detalles-celular");
  detalles.hidden = true;

  const confirmacion = document.createElement("p");
  confirmacion.setAttribute("data-prueba", "confirmacion-whatsapp");
  confirmacion.setAttribute("role", "status");
  confirmacion.hidden = true;

  const distinto = document.createElement("p");
  distinto.setAttribute("data-prueba", "pagado-distinto");
  distinto.hidden = true;

  const numero = document.createElement("p");
  numero.setAttribute("data-prueba", "pagado-numero");
  numero.hidden = true;

  const total = document.createElement("p");
  total.setAttribute("data-prueba", "pagado-total");
  total.hidden = true;

  const otra_vez = document.createElement("button");
  otra_vez.type = "button";
  otra_vez.setAttribute("data-prueba", "mostrar-qr");
  poner(otra_vez, "Mostrar QR otra vez");
  otra_vez.hidden = true;

  vista.append(
    caja("celebracion", caja("sello-pago", palomita), titulo, anuncio, monto),
    caja(
      "hoja recibo",
      concepto,
      detalles,
      confirmacion,
      distinto,
      numero,
      total,
      otra_vez,
      crear_nuevo_cobro(),
    ),
  );
  return vista;
}

/**
 * @param {number | string | null | undefined} valor
 * @returns {string}
 */
function pesos(valor) {
  const numero = Number(valor);
  if (!Number.isFinite(numero)) {
    return "";
  }
  return `$${numero.toFixed(2)}`;
}

/**
 * @param {number | null | undefined} valor
 * @returns {string}
 */
function texto_monto(valor) {
  return typeof valor === "number" && Number.isFinite(valor) ? pesos(valor) : "Monto libre";
}

/**
 * @param {string | null} nombre
 */
function mostrar_solo(nombre) {
  const raiz = document.getElementById("vistas");
  if (!raiz) {
    return;
  }
  let vista_activa = null;
  let cambio = false;
  for (const nodo of raiz.children) {
    if (!(nodo instanceof HTMLElement)) {
      continue;
    }
    const prueba = nodo.getAttribute("data-prueba") ?? "";
    if (!prueba.startsWith("vista-")) {
      continue;
    }
    const visible = prueba === nombre;
    if (visible) {
      vista_activa = nodo;
      cambio = nodo.hidden;
    }
    nodo.hidden = !visible;
  }
  if (cambio && vista_activa instanceof HTMLElement && vista_activa.tabIndex === -1) {
    vista_activa.focus();
  }
}

/** Muestra la espera antes de recuperar el cobro en pantalla (spec 002, RF-051, RF-052). */
export function mostrar_recuperando() {
  mostrar_solo(null);
  mostrar_reconectando(true);
}

/**
 * Pinta la vista Teclado solo con texto y atributos fijos
 * (spec 002, RF-001, RF-002, RF-005, RF-006, RF-060, RF-077; spec 004, RF-031).
 *
 * Sin operadores el monto sigue el texto escrito. Con operadores, o si el total
 * no cabe, muestra el resultado ya calculado.
 *
 * @param {{ expresion?: string, monto?: string, concepto?: string, mensaje?: string }} estado
 * @returns {void}
 */
export function mostrar_teclado(estado) {
  asegurar();
  const expresion = estado.expresion ?? estado.monto ?? "";
  const evaluacion = evaluar_expresion(expresion);
  const nodo_expresion = document.querySelector('[data-prueba="expresion"]');
  const monto = document.querySelector('[data-prueba="monto"]');
  const concepto = document.querySelector('[data-prueba="concepto"]');
  const cobrar = document.querySelector('[data-prueba="cobrar"]');
  const mensaje = document.querySelector('[data-prueba="mensaje"]');
  if (nodo_expresion) {
    nodo_expresion.textContent = expresion;
    nodo_expresion.hidden = !evaluacion.tiene_operadores;
  }
  if (monto) {
    if (evaluacion.desbordado || evaluacion.tiene_operadores) {
      poner(monto, evaluacion.texto_total);
    } else {
      poner(monto, `$${expresion}`);
    }
  }
  if (concepto instanceof HTMLInputElement) {
    concepto.value = estado.concepto ?? "";
  }
  if (cobrar instanceof HTMLButtonElement) {
    cobrar.disabled = !cobrar_activo(expresion);
  }
  const libre = document.querySelector('[data-prueba="monto-libre"]');
  if (libre instanceof HTMLButtonElement) {
    libre.disabled = !monto_libre_activo(expresion);
  }
  if (mensaje) {
    poner(mensaje, estado.mensaje ?? "");
  }
  const duracion = estado.duracion_segundos ?? 600;
  actualizar_boton_celular(
    document.querySelector('[data-prueba="enviar-al-celular"]'),
    document.getElementById("aviso-duracion-celular"),
    expresion,
    duracion,
  );
  for (const chip of document.querySelectorAll('[data-prueba^="duracion-"]')) {
    const nombre = chip.getAttribute("data-prueba") ?? "";
    const valor = Number(nombre.slice("duracion-".length));
    chip.setAttribute("aria-checked", valor === duracion ? "true" : "false");
  }
  mostrar_solo("vista-teclado");
}

/** Abre el formulario de cobro al celular y enfoca el campo (spec 007, RF-057). */
export function mostrar_formulario_celular() {
  asegurar();
  mostrar_solo("vista-celular");
  document.getElementById("celular")?.focus();
}

/** Muestra el cobro a distancia en lugar del QR (spec 007, RF-009). */
export function mostrar_cobro_en_espera(datos) {
  asegurar();
  const vista = document.querySelector('[data-prueba="vista-espera-celular"]');
  pintar_espera_celular(vista, { ...datos, monto_formateado: texto_monto(datos.monto) });
  mostrar_solo("vista-espera-celular");
}

/**
 * Pinta Generando QR y oculta el resto (spec 002, RF-010, RF-077).
 *
 * @param {object} _estado
 * @returns {void}
 */
export function mostrar_generando(_estado) {
  asegurar();
  const generando = document.querySelector('[data-prueba="generando"]');
  if (generando) {
    poner(generando, TEXTO_GENERANDO);
  }
  mostrar_solo("vista-generando");
}

/**
 * Pinta la vista QR. La imagen solo usa el prefijo data de un PNG
 * (spec 002, RF-015, RF-016, RF-017, RF-018, RF-077; spec 004, RF-023, RF-025).
 *
 * @param {{
 *   qr_imagen?: string,
 *   monto?: number | null,
 *   concepto?: string,
 *   cuenta?: string,
 *   pendiente?: boolean,
 *   aviso_fin_escucha?: string,
 *   cancelando?: boolean,
 *   mensaje_cancelar?: string,
 * }} datos
 * @returns {void}
 */
export function mostrar_qr(datos) {
  asegurar();
  const imagen = document.querySelector('[data-prueba="qr"]');
  if (imagen instanceof HTMLImageElement) {
    const src = `data:image/png;base64,${datos.qr_imagen ?? ""}`;
    if (imagen.getAttribute("src") !== src) {
      imagen.setAttribute("src", src);
    }
  }
  const descargar = document.querySelector('[data-prueba="descargar-qr"]');
  if (descargar instanceof HTMLButtonElement) {
    const hay_imagen = typeof datos.qr_imagen === "string" && datos.qr_imagen !== "";
    descargar.hidden = !hay_imagen;
  }
  // La cuenta repinta el QR cada instante. El aviso de descarga se deja como está (RF-027).
  const monto = document.querySelector('[data-prueba="qr-monto"]');
  if (monto) {
    poner(monto, texto_monto(datos.monto));
  }
  const concepto = document.querySelector('[data-prueba="qr-concepto"]');
  if (concepto) {
    concepto.textContent = datos.concepto ?? "";
  }
  const indicacion = document.querySelector('[data-prueba="indicacion-codi"]');
  if (indicacion) {
    poner(indicacion, TEXTO_CODI);
  }
  const cuenta = document.querySelector('[data-prueba="cuenta"]');
  if (cuenta) {
    poner(cuenta, datos.cuenta ?? "");
  }
  const texto_aviso =
    typeof datos.aviso_fin_escucha === "string" ? datos.aviso_fin_escucha : "";
  const aviso = document.querySelector('[data-prueba="aviso-fin-escucha"]');
  if (aviso) {
    poner(aviso, texto_aviso);
    aviso.hidden = texto_aviso === "";
  }
  const cancelar = document.querySelector('[data-prueba="cancelar"]');
  if (cancelar instanceof HTMLButtonElement) {
    cancelar.hidden = !datos.pendiente || texto_aviso !== "";
    poner(cancelar, datos.cancelando ? "Cancelando…" : "Cancelar cobro");
  }
  const mensaje = document.querySelector('[data-prueba="mensaje-cancelar"]');
  if (mensaje) {
    const texto = datos.mensaje_cancelar ?? "";
    poner(mensaje, texto);
    mensaje.hidden = texto === "";
  }
  mostrar_solo("vista-qr");
}

/** Actualiza solo la confirmación del recibo abierto (spec 007, RF-025). */
export function mostrar_confirmacion_whatsapp(whatsapp) {
  const nodo = document.querySelector('[data-prueba="confirmacion-whatsapp"]');
  const estado = whatsapp ? (whatsapp.confirmacion ?? "pendiente") : "";
  const texto = CONFIRMACIONES_WHATSAPP[estado] ?? "";
  nodo.hidden = texto === "";
  nodo.dataset.estado = texto === "" ? "" : estado;
  poner(nodo, texto);
}

/**
 * Presenta los datos del pago (spec 002, RF-023, RF-026, RF-028, RF-077)
 * y reinicia su animación (spec 005, RF-038, RF-039).
 *
 * @param {{
 *   monto_recibido?: number,
 *   concepto?: string,
 *   monto_pedido?: number | null,
 *   monto_distinto?: boolean,
 *   numero?: number,
 *   total?: number,
 *   vigente?: boolean,
 *   whatsapp?: { confirmacion: string | null } | null,
 * }} datos
 * @returns {void}
 */
export function mostrar_pagado(datos) {
  asegurar();
  const detalles = detalles_del_pago(datos);
  const nodo_detalles = document.querySelector('[data-prueba="pagado-detalles-celular"]');
  enlazar(nodo_detalles, () => detalles.map((detalle) => t(detalle)).join(" · "));
  nodo_detalles.hidden = detalles.length === 0;
  mostrar_confirmacion_whatsapp(datos.whatsapp);
  const anuncio = document.querySelector('[data-prueba="anuncio-pago"]');
  if (anuncio) {
    let frase = "Se recibió un pago de {monto}.";
    if (datos.monto_distinto) {
      frase = "Se pidieron {pedido} y se recibieron {recibido}.";
    }
    if (Number(datos.numero) >= 2) {
      frase = "Pago {numero} recibido. Total acumulado: {total}.";
    }
    const valores = {
      monto: pesos(datos.monto_recibido),
      pedido: pesos(datos.monto_pedido),
      recibido: pesos(datos.monto_recibido),
      numero: datos.numero,
      total: pesos(datos.total),
    };
    enlazar(anuncio, () => [t(frase, valores), ...detalles.map((detalle) => t(detalle))].join(" "));
  }
  const titulo = document.querySelector('[data-prueba="pagado"]');
  if (titulo) {
    poner(titulo, "Pago recibido");
  }
  const monto = document.querySelector('[data-prueba="pagado-monto"]');
  if (monto) {
    monto.textContent = pesos(datos.monto_recibido);
  }
  const concepto = document.querySelector('[data-prueba="pagado-concepto"]');
  if (concepto) {
    concepto.textContent = datos.concepto ?? "";
  }
  const distinto = document.querySelector('[data-prueba="pagado-distinto"]');
  if (distinto) {
    if (datos.monto_distinto) {
      distinto.hidden = false;
      poner(distinto, "Pediste {pedido}, recibiste {recibido}", {
        pedido: pesos(datos.monto_pedido),
        recibido: pesos(datos.monto_recibido),
      });
    } else {
      distinto.hidden = true;
      poner(distinto, "");
    }
  }
  const numero = document.querySelector('[data-prueba="pagado-numero"]');
  const total = document.querySelector('[data-prueba="pagado-total"]');
  const segundo = Number(datos.numero) >= 2;
  if (numero) {
    numero.hidden = !segundo;
    poner(numero, segundo ? "Pago {numero}" : "", { numero: datos.numero });
  }
  if (total) {
    total.hidden = !segundo;
    poner(total, segundo ? "Total recibido: {total}" : "", { total: pesos(datos.total) });
  }
  const otra_vez = document.querySelector('[data-prueba="mostrar-qr"]');
  if (otra_vez) {
    otra_vez.hidden = !datos.vigente || datos.canal === "celular";
  }
  mostrar_solo("vista-pagado");
  const vista = document.querySelector('[data-prueba="vista-pagado"]');
  if (vista instanceof HTMLElement) {
    vista.classList.remove("pago-animado");
    // El navegador debe recalcular el estilo para reiniciar la animación con la vista abierta.
    void vista.offsetWidth;
    vista.classList.add("pago-animado");
  }
}

/**
 * Muestra el aviso si la descarga falló, o lo quita si el texto va vacío
 * (spec 004, RF-027).
 *
 * @param {string} texto
 * @returns {void}
 */
export function fijar_mensaje_descarga(texto) {
  const aviso = document.querySelector('[data-prueba="mensaje-descarga"]');
  if (!(aviso instanceof HTMLElement)) {
    return;
  }
  const mensaje = typeof texto === "string" ? texto : "";
  poner(aviso, mensaje);
  aviso.hidden = mensaje === "";
}

/**
 * Muestra u oculta Mostrar QR otra vez sin volver a pintar el pago (spec 002, RF-069).
 *
 * @param {boolean} visible
 * @returns {void}
 */
export function fijar_mostrar_qr(visible) {
  const otra_vez = document.querySelector('[data-prueba="mostrar-qr"]');
  if (otra_vez) {
    otra_vez.hidden = !visible;
  }
}

/**
 * Pinta QR vencido, sin la imagen del QR (spec 002, RF-035, RF-036, RF-037, RF-038, RF-077).
 *
 * @param {{ monto?: number | null, concepto?: string }} cobro
 * @param {boolean} con_espera
 * @returns {void}
 */
export function mostrar_vencido(cobro, con_espera) {
  asegurar();
  const titulo = document.querySelector('[data-prueba="vencido"]');
  if (titulo) {
    poner(titulo, cobro.canal === "celular" ? "Cobro vencido" : "QR vencido");
  }
  const monto = document.querySelector('[data-prueba="vencido-monto"]');
  if (monto) {
    poner(monto, texto_monto(cobro.monto));
  }
  const concepto = document.querySelector('[data-prueba="vencido-concepto"]');
  if (concepto) {
    concepto.textContent = cobro.concepto ?? "";
  }
  const espera = document.querySelector('[data-prueba="vencido-espera"]');
  if (espera) {
    poner(espera, TEXTO_ESPERA);
    espera.hidden = !con_espera;
  }
  mostrar_solo("vista-vencido");
}

/**
 * Quita el aviso de que el pago todavía puede llegar (spec 002, RF-038, RF-040).
 *
 * @returns {void}
 */
export function ocultar_espera() {
  const espera = document.querySelector('[data-prueba="vencido-espera"]');
  if (espera) {
    espera.hidden = true;
  }
}

/**
 * Pinta la vista Error (spec 002, RF-057, RF-077).
 *
 * @returns {void}
 */
export function mostrar_error() {
  asegurar();
  const texto = document.querySelector('[data-prueba="error"]');
  if (texto) {
    poner(texto, TEXTO_ERROR);
  }
  mostrar_solo("vista-error");
}

/**
 * Aviso de un pago de un cobro anterior, encima de la vista actual
 * (spec 002, RF-045, RF-077).
 *
 * @param {number | string | null | undefined} monto
 * @param {string} concepto
 * @param {object} [datos] canal, método y doble pago (spec 007, RF-060, RF-061, RF-080)
 * @returns {HTMLButtonElement | null}
 */
export function mostrar_aviso_anterior(monto, concepto, datos) {
  const raiz = document.getElementById("vistas");
  if (!raiz) {
    return null;
  }
  let caja = raiz.querySelector('[data-prueba="avisos-anteriores"]');
  if (!(caja instanceof HTMLElement)) {
    caja = document.createElement("div");
    caja.setAttribute("data-prueba", "avisos-anteriores");
    raiz.append(caja);
  }
  const aviso = document.createElement("button");
  aviso.type = "button";
  aviso.setAttribute("data-prueba", "aviso-anterior");
  const detalles = detalles_del_pago(datos);
  enlazar(aviso, () => {
    const frase = t("Pago de un cobro anterior: {monto}", { monto: pesos(monto) });
    return [`${frase} ${concepto}`.trim(), ...detalles.map((detalle) => t(detalle))].join(" · ");
  });
  aviso.addEventListener("click", () => {
    aviso.hidden = true;
  });
  caja.append(aviso);
  return aviso;
}

function detalles_del_pago({ canal, metodo, pagado_dos_veces } = {}) {
  if (canal !== "celular") {
    return [];
  }
  const detalles = ["al celular"];
  if (metodo === "CARD") {
    detalles.push("Tarjeta");
  } else if (metodo === "CODI") {
    detalles.push("CoDi");
  }
  if (pagado_dos_veces === true) {
    detalles.push("Pagado dos veces");
  }
  return detalles;
}

/**
 * Pide un toque tras recuperar cobros o cuando el navegador rechaza el sonido (spec 002, RF-054).
 *
 * @param {boolean} visible
 * @returns {void}
 */
export function mostrar_activar_sonido(visible) {
  const raiz = document.getElementById("vistas");
  if (!raiz) {
    return;
  }
  let aviso = raiz.querySelector('[data-prueba="activar-sonido"]');
  if (!(aviso instanceof HTMLElement)) {
    aviso = document.createElement("p");
    aviso.setAttribute("data-prueba", "activar-sonido");
    aviso.setAttribute("role", "status");
    raiz.append(aviso);
  }
  poner(aviso, "Toca para activar el sonido");
  aviso.hidden = !visible;
}

/**
 * Aviso encima de la vista del cobro en pantalla (spec 002, RF-032).
 *
 * @param {boolean} visible
 * @returns {void}
 */
export function mostrar_reconectando(visible) {
  const raiz = document.getElementById("vistas");
  if (!raiz) {
    return;
  }
  let aviso = raiz.querySelector('[data-prueba="reconectando"]');
  if (!(aviso instanceof HTMLElement)) {
    aviso = document.createElement("p");
    aviso.setAttribute("data-prueba", "reconectando");
    aviso.setAttribute("role", "status");
    aviso.setAttribute("aria-live", "polite");
    aviso.setAttribute("aria-atomic", "true");
    raiz.append(aviso);
  }
  poner(aviso, "Reconectando…");
  aviso.hidden = !visible;
}

/**
 * Vistas demo/mock para issues sin backend/mockups (#39,#40,#93,#127,#129,#118 parcial).
 * No reemplazan el flujo real de cobro.
 *
 * @param {string} nombre
 * @returns {void}
 */
export function mostrar_demo(nombre) {
  asegurar();
  const raiz = document.getElementById("vistas");
  if (!raiz) {
    return;
  }
  let vista = raiz.querySelector('[data-prueba="vista-demo"]');
  if (!(vista instanceof HTMLElement)) {
    vista = document.createElement("section");
    vista.setAttribute("data-prueba", "vista-demo");
    vista.tabIndex = -1;
    vista.hidden = true;
    raiz.append(vista);
  }
  vista.replaceChildren(...contenido_demo(nombre));
  vista.setAttribute("data-demo", nombre);
  const titulo = vista.querySelector('[data-prueba="demo-titulo"]');
  if (titulo instanceof HTMLElement) {
    titulo.id = "titulo-demo-activo";
    vista.setAttribute("aria-labelledby", titulo.id);
  }
  mostrar_solo("vista-demo");
}

/**
 * @param {string} nombre
 * @returns {HTMLElement[]}
 */
function contenido_demo(nombre) {
  const titulo = document.createElement("h2");
  titulo.setAttribute("data-prueba", "demo-titulo");
  const aviso = document.createElement("p");
  aviso.setAttribute("data-prueba", "demo-aviso");
  aviso.setAttribute("role", "note");
  aviso.className = "demo-aviso";
  poner(aviso, "Vista demo · Datos ficticios; no modifica cobros ni información real.");
  const volver = document.createElement("button");
  volver.type = "button";
  volver.setAttribute("data-prueba", "demo-volver");
  poner(volver, "Volver al cobro");
  const cuerpo = document.createElement("div");
  cuerpo.setAttribute("data-prueba", "demo-cuerpo");
  cuerpo.className = "demo-cuerpo";

  const defs = {
    historial: {
      t: "Historial y corte del día",
      c: demo_historial(),
    },
    cuentas: {
      t: "Varias cuentas",
      c: demo_cuentas(),
    },
    cupones: {
      t: "Cupones por pagar con QR",
      c: demo_cupones(),
    },
    premium: {
      t: "Plan Premium",
      c: demo_premium(),
    },
    chatbot: {
      t: "Chatbot Premium",
      c: demo_chatbot(),
    },
    inicio: {
      t: "Inicio / dashboard",
      c: demo_inicio(),
    },
  };
  const def = defs[nombre] || { t: "Pantalla demo", c: [texto_demo("Pantalla no disponible.")] };
  poner(titulo, def.t);
  if (nombre === "inicio") {
    titulo.className = "solo-lectores";
    // Inicio ya tiene "Ir a cobrar"; el regreso quedaría repetido.
    volver.hidden = true;
  }
  cuerpo.append(...def.c);
  if (nombre === "inicio" || !(nombre in ICONO_DE_SECCION)) {
    return [caja("hoja hoja-demo", titulo, aviso, cuerpo, volver)];
  }
  // Cada sección lleva su color en la cabecera (docs/frontend/COMPONENTES.md).
  const ficha = caja("ficha-seccion", icono(ICONO_DE_SECCION[nombre]));
  const cabecera = caja("cabecera-seccion", ficha, caja("cabecera-texto", titulo, aviso));
  return [cabecera, caja("hoja hoja-demo", cuerpo, volver)];
}

const ICONO_DE_SECCION = {
  historial: "historial",
  cuentas: "cuentas",
  cupones: "cupones",
  premium: "premium",
  chatbot: "asistente",
};

/** Texto fijo en español, o una función cuando lleva partes que se traducen por separado. */
function escribir(nodo, valor) {
  if (typeof valor === "function") {
    enlazar(nodo, valor);
  } else {
    poner(nodo, valor);
  }
}

function texto_demo(texto) {
  const p = document.createElement("p");
  p.className = "demo-texto";
  escribir(p, texto);
  return p;
}

function campo_demo(etiqueta, tipo, valor = "", prueba) {
  const l = document.createElement("label");
  l.className = "demo-campo";
  const nombre = document.createElement("span");
  poner(nombre, etiqueta);
  l.append(nombre);
  const i = document.createElement("input");
  i.className = "demo-input";
  i.type = tipo;
  i.value = valor;
  if (prueba) i.setAttribute("data-prueba", prueba);
  l.append(i);
  return l;
}

function boton_demo(texto, prueba, deshabilitado = false) {
  const b = document.createElement("button");
  b.type = "button";
  b.disabled = deshabilitado;
  b.className = "boton-demo";
  const rotulo = document.createElement("span");
  poner(rotulo, texto);
  b.append(rotulo);
  if (prueba) b.setAttribute("data-prueba", prueba);
  return b;
}

/**
 * @param {string} titulo
 * @param {string} detalle
 * @param {{ simbolo?: string, destacada?: boolean }} [opciones]
 */
function tarjeta_demo(titulo, detalle, { simbolo, destacada = false } = {}) {
  const d = document.createElement("article");
  d.className = destacada ? "demo-card destacada" : "demo-card";
  const h = document.createElement("h3");
  h.className = "demo-card-titulo";
  escribir(h, titulo);
  const p = document.createElement("p");
  p.className = "demo-card-detalle";
  escribir(p, detalle);
  if (simbolo) {
    d.append(icono(simbolo), caja("demo-card-texto", h, p));
  } else {
    d.append(h, p);
  }
  return d;
}

function contenedor_demo(clase) {
  const contenedor = document.createElement("div");
  contenedor.className = clase;
  return contenedor;
}

function movimiento_demo(hora, estado, detalle) {
  const movimiento = tarjeta_demo(() => `${hora} · ${t(estado)}`, detalle, {
    simbolo: estado === "Pagado" ? "recibido" : "espera",
  });
  movimiento.classList.add("demo-movimiento");
  movimiento.setAttribute("data-prueba", "demo-movimiento");
  movimiento.setAttribute("data-estado", estado.toLowerCase());
  return movimiento;
}

function demo_historial() {
  const filtros = contenedor_demo("demo-filtros");
  for (const [valor, etiqueta] of [
    ["todos", "Todos"],
    ["pagado", "Pagados"],
    ["pendiente", "Pendientes"],
  ]) {
    const boton = boton_demo(etiqueta, `demo-historial-filtro-${valor}`);
    boton.classList.add("demo-filtro");
    boton.setAttribute("aria-pressed", valor === "todos" ? "true" : "false");
    filtros.append(boton);
  }

  const busqueda = contenedor_demo("demo-busqueda");
  const campo = campo_demo("Buscar movimientos de ejemplo", "search", "", "demo-historial-busqueda");
  const entrada = campo.querySelector("input");
  if (entrada instanceof HTMLInputElement) {
    atributo(entrada, "placeholder", "Hora, concepto o estado");
    entrada.maxLength = 60;
  }
  busqueda.append(
    campo,
    boton_demo("Buscar", "demo-historial-buscar"),
    boton_demo("Limpiar", "demo-historial-limpiar"),
  );

  const resultados = texto_demo("3 movimientos de ejemplo");
  resultados.setAttribute("data-prueba", "demo-historial-resultados");
  resultados.className = "demo-estado";
  resultados.setAttribute("role", "status");
  resultados.setAttribute("aria-live", "polite");
  const movimientos = contenedor_demo("demo-lista-movimientos");
  movimientos.append(
    movimiento_demo("10:32", "Pagado", () => `$50.00 · ${t("Tacos")}`),
    movimiento_demo("10:45", "Pagado", () => `$25.00 · ${t("Agua")}`),
    movimiento_demo("11:10", "Pendiente", () => `$50.00 · ${t("Sin concepto")}`),
  );
  const vacio = texto_demo("No hay movimientos de ejemplo con esos filtros.");
  vacio.setAttribute("data-prueba", "demo-historial-vacio");
  vacio.setAttribute("role", "status");
  vacio.className = "demo-vacio";
  vacio.hidden = true;

  return [
    tarjeta_demo("Corte del día (ejemplo)", "$125.00 · 3 cobros · datos ficticios", {
      simbolo: "historial",
      destacada: true,
    }),
    filtros,
    busqueda,
    resultados,
    movimientos,
    vacio,
    texto_demo("El historial real, los filtros, el corte horario y la exportación requieren API."),
  ];
}

function demo_cuentas() {
  const estado = texto_demo(() =>
    t("Demo: {cuenta} seleccionada; los cobros reales no cambian.", { cuenta: t("Cuenta principal") }),
  );
  estado.setAttribute("data-prueba", "demo-cuentas-estado");
  estado.setAttribute("role", "status");
  estado.setAttribute("aria-live", "polite");
  estado.className = "demo-estado";
  const principal = boton_demo("Usar Cuenta principal", "demo-cuenta-principal");
  const sucursal = boton_demo("Usar Cuenta sucursal", "demo-cuenta-sucursal");
  principal.setAttribute("aria-pressed", "true");
  sucursal.setAttribute("aria-pressed", "false");
  const cuentas = contenedor_demo("demo-grid demo-cuentas-grid");
  cuentas.append(
    tarjeta_demo("Cuenta principal (ejemplo)", "Configuración ilustrativa · no conectada al cobro", {
      simbolo: "cuentas",
      destacada: true,
    }),
    tarjeta_demo("Cuenta sucursal (ejemplo)", "Pendiente de configuración real", {
      simbolo: "cuentas",
    }),
  );
  return [
    estado,
    cuentas,
    principal,
    sucursal,
    texto_demo("La selección solo cambia esta demostración; no altera la cuenta usada para cobrar."),
  ];
}

function demo_cupones() {
  const estado = texto_demo("Cupón de ejemplo disponible; no está vinculado a pagos reales.");
  estado.setAttribute("data-prueba", "demo-cupon-estado");
  estado.setAttribute("role", "status");
  estado.setAttribute("aria-live", "polite");
  estado.className = "demo-estado";
  return [
    tarjeta_demo("Descuento ilustrativo", "10% · Código PAGO10 · vigencia ficticia de 7 días", {
      simbolo: "cupones",
      destacada: true,
    }),
    boton_demo("Mostrar enlace ficticio", "demo-cupon-mostrar"),
    estado,
    texto_demo("No se publica una página real ni se aplican reglas de elegibilidad."),
  ];
}

function demo_premium() {
  const estado = texto_demo("Vista ilustrativa: no existe una suscripción activa.");
  estado.setAttribute("data-prueba", "demo-premium-estado");
  estado.setAttribute("role", "status");
  estado.setAttribute("aria-live", "polite");
  estado.className = "demo-estado";
  return [
    tarjeta_demo("Plan actual (ejemplo)", "Cobros QR y avisos básicos", { simbolo: "cobrar" }),
    tarjeta_demo("Premium (ejemplo)", "Historial, cuentas, cupones, asistente y reportes ilustrativos", {
      simbolo: "premium",
      destacada: true,
    }),
    boton_demo("Simular interés", "demo-premium-cta"),
    estado,
    texto_demo("No hay precio aprobado, compra ni suscripción disponible en esta demostración."),
  ];
}

function demo_chatbot() {
  const log = contenedor_demo("demo-chat-log");
  log.setAttribute("data-prueba", "demo-chat-log");
  log.setAttribute("role", "log");
  atributo(log, "aria-label", "Conversación de demostración");
  log.setAttribute("aria-live", "polite");
  log.setAttribute("aria-relevant", "additions");
  const inicio = texto_demo("Asistente de ejemplo. No es una respuesta generada por IA.");
  log.append(inicio);
  const entrada = campo_demo("Mensaje", "text", "", "demo-chat-texto");
  const input = entrada.querySelector("input");
  if (input instanceof HTMLInputElement) {
    input.maxLength = 240;
    atributo(input, "placeholder", "Escribe un mensaje");
    input.autocomplete = "off";
  }
  const enviar = boton_demo("Enviar", "demo-chat-enviar");
  const validacion = texto_demo("");
  validacion.setAttribute("data-prueba", "demo-chat-validacion");
  validacion.setAttribute("role", "alert");
  validacion.hidden = true;
  const estado = texto_demo("");
  estado.setAttribute("data-prueba", "demo-chat-estado");
  estado.setAttribute("role", "status");
  estado.setAttribute("aria-live", "polite");
  estado.className = "demo-estado demo-chat-estado";
  return [
    log,
    entrada,
    enviar,
    validacion,
    estado,
    texto_demo("Los mensajes solo se muestran en esta pantalla y no se guardan ni se envían."),
  ];
}

function demo_inicio() {
  const total = texto_demo("$75.00");
  total.className = "total";
  const nota = texto_demo("3 cobros hoy y $50.00 pendientes (ejemplo)");

  const mosaico = (texto, prueba, simbolo) => {
    const boton = boton_demo(texto, prueba);
    boton.className = "mosaico destacada";
    boton.prepend(icono(simbolo));
    return boton;
  };

  const encabezado = document.createElement("h3");
  poner(encabezado, "Movimientos de ejemplo");
  const lista = document.createElement("ul");
  lista.className = "lista-ejemplo";
  for (const [concepto, detalle, importe, estado, simbolo] of [
    ["Agua", "10:45", "$25.00", "Pagado", "recibido"],
    ["Tacos", "10:32", "$50.00", "Pagado", "recibido"],
    ["Sin concepto", "11:10", "$50.00", "Pendiente", "espera"],
  ]) {
    const fila = document.createElement("li");
    const nombre = document.createElement("span");
    const etiqueta = document.createElement("span");
    poner(etiqueta, concepto);
    nombre.append(etiqueta);
    const hora = document.createElement("small");
    hora.textContent = detalle;
    nombre.append(hora);
    const cifra = document.createElement("b");
    cifra.textContent = importe;
    const situacion = document.createElement("small");
    poner(situacion, estado);
    situacion.className = estado === "Pagado" ? "ok" : "";
    cifra.append(situacion);
    fila.append(icono(simbolo), nombre, cifra);
    lista.append(fila);
  }

  return [
    caja(
      "resumen",
      total,
      nota,
      caja(
        "mosaicos",
        mosaico("Ir a cobrar", "demo-ir-cobro", "cobrar"),
        mosaico("Ver historial demo", "demo-ir-historial", "historial"),
      ),
    ),
    caja("actividad", encabezado, lista),
  ];
}
