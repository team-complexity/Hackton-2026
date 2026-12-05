import { cobrar_activo, evaluar_expresion, monto_libre_activo } from "./teclado.js";

const TEXTO_GENERANDO = "Generando QR…";
const TEXTO_CODI = "Escanéalo desde la app de tu banco, en la opción CoDi";
const TEXTO_ESPERA = "Si el cliente ya pagó, aquí te avisamos";
const TEXTO_ERROR =
  "Este cobro ya no se puede seguir. Revisa la app de tu banco para confirmar si llegó el pago.";
let listas = false;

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
    crear_generando(),
    crear_qr(),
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
  titulo.textContent = nombre;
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
  definir_region(vista, "Cobrar");
  vista.hidden = true;

  const expresion = document.createElement("div");
  expresion.setAttribute("data-prueba", "expresion");
  expresion.className = "expresion";
  expresion.hidden = true;

  const monto = document.createElement("p");
  monto.setAttribute("data-prueba", "monto");
  vista.append(expresion, monto);

  const plantilla_cuenta = document.getElementById("plantilla-selector-cuenta");
  if (plantilla_cuenta instanceof HTMLTemplateElement) {
    vista.append(plantilla_cuenta.content.cloneNode(true));
  }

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
  selector.setAttribute("aria-label", "Duración del QR");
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
    chip.textContent = texto;
    selector.append(chip);
  }
  vista.append(teclas, selector);

  const concepto = document.createElement("input");
  concepto.type = "text";
  concepto.setAttribute("data-prueba", "concepto");
  concepto.setAttribute("maxlength", "40");
  concepto.setAttribute("aria-label", "Concepto");
  concepto.setAttribute("placeholder", "Concepto (opcional)");
  vista.append(concepto);

  const cobrar = document.createElement("button");
  cobrar.type = "button";
  cobrar.setAttribute("data-prueba", "cobrar");
  cobrar.textContent = "Cobrar";
  vista.append(cobrar);

  const libre = document.createElement("button");
  libre.type = "button";
  libre.setAttribute("data-prueba", "monto-libre");
  libre.textContent = "Monto libre";
  vista.append(libre);

  const mensaje = document.createElement("p");
  mensaje.setAttribute("data-prueba", "mensaje");
  mensaje.setAttribute("role", "status");
  vista.append(mensaje);

  const avisos = document.getElementById("plantilla-avisos");
  if (avisos instanceof HTMLTemplateElement) {
    vista.append(avisos.content.cloneNode(true));
  }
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
  boton.textContent = texto;
  if (etiqueta) {
    boton.setAttribute("aria-label", etiqueta);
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
  texto.textContent = TEXTO_GENERANDO;

  const indicador = document.createElement("span");
  indicador.className = "cargando";
  indicador.setAttribute("aria-hidden", "true");
  vista.append(texto, indicador);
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
  imagen.alt = "Código QR para cobrar";

  const monto = document.createElement("p");
  monto.setAttribute("data-prueba", "qr-monto");

  const concepto = document.createElement("p");
  concepto.setAttribute("data-prueba", "qr-concepto");

  const indicacion = document.createElement("p");
  indicacion.setAttribute("data-prueba", "indicacion-codi");
  indicacion.textContent = TEXTO_CODI;

  const cuenta = document.createElement("p");
  cuenta.setAttribute("data-prueba", "cuenta");

  const aviso = document.createElement("p");
  aviso.setAttribute("data-prueba", "aviso-fin-escucha");
  aviso.setAttribute("role", "status");
  aviso.hidden = true;

  const descargar = document.createElement("button");
  descargar.type = "button";
  descargar.setAttribute("data-prueba", "descargar-qr");
  descargar.setAttribute("aria-label", "Descargar imagen del QR");
  descargar.textContent = "Descargar QR";

  const mensaje_descarga = document.createElement("p");
  mensaje_descarga.setAttribute("data-prueba", "mensaje-descarga");
  mensaje_descarga.setAttribute("role", "status");
  mensaje_descarga.hidden = true;

  const cancelar = document.createElement("button");
  cancelar.type = "button";
  cancelar.setAttribute("data-prueba", "cancelar");
  cancelar.textContent = "Cancelar cobro";
  cancelar.hidden = true;

  const mensaje = document.createElement("p");
  mensaje.setAttribute("data-prueba", "mensaje-cancelar");
  mensaje.setAttribute("role", "alert");
  mensaje.hidden = true;

  vista.append(
    imagen,
    monto,
    concepto,
    indicacion,
    cuenta,
    aviso,
    descargar,
    mensaje_descarga,
    cancelar,
    mensaje,
    crear_nuevo_cobro(),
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
  espera.textContent = TEXTO_ESPERA;

  vista.append(titulo, monto, concepto, espera, crear_nuevo_cobro());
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
  texto.textContent = TEXTO_ERROR;

  const reintentar = document.createElement("button");
  reintentar.type = "button";
  reintentar.setAttribute("data-prueba", "reintentar");
  reintentar.textContent = "Reintentar";

  vista.append(texto, reintentar, crear_nuevo_cobro());
  return vista;
}

/**
 * @returns {HTMLButtonElement}
 */
function crear_nuevo_cobro() {
  const boton = document.createElement("button");
  boton.type = "button";
  boton.setAttribute("data-prueba", "nuevo-cobro");
  boton.textContent = "Nuevo cobro";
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

  const espacio_svg = "http://www.w3.org/2000/svg";
  const palomita = document.createElementNS(espacio_svg, "svg");
  palomita.setAttribute("data-prueba", "palomita-pago");
  palomita.setAttribute("viewBox", "0 0 24 24");
  palomita.setAttribute("aria-hidden", "true");
  palomita.setAttribute("focusable", "false");
  const trazo = document.createElementNS(espacio_svg, "path");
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
  otra_vez.textContent = "Mostrar QR otra vez";
  otra_vez.hidden = true;

  vista.append(
    palomita,
    titulo,
    anuncio,
    monto,
    concepto,
    distinto,
    numero,
    total,
    otra_vez,
    crear_nuevo_cobro(),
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
      monto.textContent = evaluacion.texto_total;
    } else {
      monto.textContent = `$${expresion}`;
    }
  }
  if (concepto instanceof HTMLInputElement) {
    concepto.value = estado.concepto ?? "";
  }
  if (cobrar instanceof HTMLButtonElement) {
    cobrar.disabled = !cobrar_activo(expresion) || !puede_cobrar_con_cuenta(estado);
  }
  const libre = document.querySelector('[data-prueba="monto-libre"]');
  if (libre instanceof HTMLButtonElement) {
    libre.disabled = !monto_libre_activo(expresion) || !puede_cobrar_con_cuenta(estado);
  }
  if (mensaje) {
    mensaje.textContent = estado.mensaje ?? "";
  }
  const duracion = estado.duracion_segundos ?? 600;
  for (const chip of document.querySelectorAll('[data-prueba^="duracion-"]')) {
    const nombre = chip.getAttribute("data-prueba") ?? "";
    const valor = Number(nombre.slice("duracion-".length));
    chip.setAttribute("aria-checked", valor === duracion ? "true" : "false");
  }
  actualizar_selector_cuentas(estado);
  document.documentElement.dataset.cuentasCargadas = estado.cuentas_cargadas ? "true" : "false";
  mostrar_solo("vista-teclado");
}

/** @param {object} estado */
function puede_cobrar_con_cuenta(estado) {
  if (estado.cuentas_cargadas === false || estado.cuentas_error) {
    return false;
  }
  const cuentas = Array.isArray(estado.cuentas_bancarias) ? estado.cuentas_bancarias : [];
  if (cuentas.length === 0) {
    return true;
  }
  return cuentas.some(
    (cuenta) => cuenta.id === estado.cuenta_bancaria_id && cuenta.estado === "ACTIVE",
  );
}

/** @param {object} estado */
function actualizar_selector_cuentas(estado) {
  const cuentas = Array.isArray(estado.cuentas_bancarias) ? estado.cuentas_bancarias : [];
  const activas = cuentas.filter((cuenta) => cuenta.estado === "ACTIVE");
  const grupo = document.querySelector('[data-prueba="grupo-selector-cuenta"]');
  const selector = document.querySelector('[data-prueba="selector-cuenta-bancaria"]');
  const disponibilidad = document.querySelector('[data-prueba="cuenta-disponibilidad"]');
  if (grupo instanceof HTMLElement) {
    grupo.classList.toggle("selector-cuenta-oculto", cuentas.length === 0);
  }
  if (selector instanceof HTMLSelectElement) {
    const seleccionada = activas.some((cuenta) => cuenta.id === estado.cuenta_bancaria_id)
      ? estado.cuenta_bancaria_id
      : activas[0]?.id ?? "";
    estado.cuenta_bancaria_id = seleccionada || null;
    selector.replaceChildren();
    for (const cuenta of cuentas) {
      const option = document.createElement("option");
      option.value = cuenta.id;
      option.textContent = `${cuenta.alias} · ${cuenta.banco} · •••• ${cuenta.ultimos4}`;
      option.disabled = cuenta.estado !== "ACTIVE";
      selector.append(option);
    }
    selector.value = seleccionada;
    selector.disabled = activas.length === 0;
  }
  if (!(disponibilidad instanceof HTMLElement)) {
    return;
  }
  if (estado.cuentas_error) {
    disponibilidad.textContent = estado.cuentas_error;
  } else if (estado.cuentas_cargadas === false) {
    disponibilidad.textContent = "Consultando cuentas…";
  } else if (cuentas.length === 0) {
    disponibilidad.textContent = "No hay cuentas registradas; se usará la cuenta predeterminada de pey.";
  } else if (activas.length === 0) {
    disponibilidad.textContent = "No hay cuentas activas. Registra una cuenta o espera su validación.";
  } else {
    disponibilidad.textContent = "";
  }
  disponibilidad.classList.toggle("selector-cuenta-oculto", disponibilidad.textContent === "");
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
    generando.textContent = TEXTO_GENERANDO;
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
    monto.textContent = texto_monto(datos.monto);
  }
  const concepto = document.querySelector('[data-prueba="qr-concepto"]');
  if (concepto) {
    concepto.textContent = datos.concepto ?? "";
  }
  const indicacion = document.querySelector('[data-prueba="indicacion-codi"]');
  if (indicacion) {
    indicacion.textContent = TEXTO_CODI;
  }
  const cuenta = document.querySelector('[data-prueba="cuenta"]');
  if (cuenta) {
    cuenta.textContent = datos.cuenta ?? "";
  }
  const texto_aviso =
    typeof datos.aviso_fin_escucha === "string" ? datos.aviso_fin_escucha : "";
  const aviso = document.querySelector('[data-prueba="aviso-fin-escucha"]');
  if (aviso) {
    aviso.textContent = texto_aviso;
    aviso.hidden = texto_aviso === "";
  }
  const cancelar = document.querySelector('[data-prueba="cancelar"]');
  if (cancelar instanceof HTMLButtonElement) {
    cancelar.hidden = !datos.pendiente || texto_aviso !== "";
    cancelar.textContent = datos.cancelando ? "Cancelando…" : "Cancelar cobro";
  }
  const mensaje = document.querySelector('[data-prueba="mensaje-cancelar"]');
  if (mensaje) {
    const texto = datos.mensaje_cancelar ?? "";
    mensaje.textContent = texto;
    mensaje.hidden = texto === "";
  }
  mostrar_solo("vista-qr");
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
 * }} datos
 * @returns {void}
 */
export function mostrar_pagado(datos) {
  asegurar();
  const anuncio = document.querySelector('[data-prueba="anuncio-pago"]');
  if (anuncio) {
    let texto = `Se recibió un pago de ${pesos(datos.monto_recibido)}.`;
    if (datos.monto_distinto) {
      texto = `Se pidieron ${pesos(datos.monto_pedido)} y se recibieron ${pesos(datos.monto_recibido)}.`;
    }
    if (Number(datos.numero) >= 2) {
      texto = `Pago ${datos.numero} recibido. Total acumulado: ${pesos(datos.total)}.`;
    }
    anuncio.textContent = texto;
  }
  const titulo = document.querySelector('[data-prueba="pagado"]');
  if (titulo) {
    titulo.textContent = "Pago recibido";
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
      distinto.textContent = `Pediste ${pesos(datos.monto_pedido)}, recibiste ${pesos(datos.monto_recibido)}`;
    } else {
      distinto.hidden = true;
      distinto.textContent = "";
    }
  }
  const numero = document.querySelector('[data-prueba="pagado-numero"]');
  const total = document.querySelector('[data-prueba="pagado-total"]');
  const segundo = Number(datos.numero) >= 2;
  if (numero) {
    numero.hidden = !segundo;
    numero.textContent = segundo ? `Pago ${datos.numero}` : "";
  }
  if (total) {
    total.hidden = !segundo;
    total.textContent = segundo ? `Total recibido: ${pesos(datos.total)}` : "";
  }
  const otra_vez = document.querySelector('[data-prueba="mostrar-qr"]');
  if (otra_vez) {
    otra_vez.hidden = !datos.vigente;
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
  aviso.textContent = mensaje;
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
    titulo.textContent = "QR vencido";
  }
  const monto = document.querySelector('[data-prueba="vencido-monto"]');
  if (monto) {
    monto.textContent = texto_monto(cobro.monto);
  }
  const concepto = document.querySelector('[data-prueba="vencido-concepto"]');
  if (concepto) {
    concepto.textContent = cobro.concepto ?? "";
  }
  const espera = document.querySelector('[data-prueba="vencido-espera"]');
  if (espera) {
    espera.textContent = TEXTO_ESPERA;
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
    texto.textContent = TEXTO_ERROR;
  }
  mostrar_solo("vista-error");
}

/**
 * Aviso de un pago de un cobro anterior, encima de la vista actual
 * (spec 002, RF-045, RF-077).
 *
 * @param {number | string | null | undefined} monto
 * @param {string} concepto
 * @returns {HTMLButtonElement | null}
 */
export function mostrar_aviso_anterior(monto, concepto) {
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
  aviso.textContent = `Pago de un cobro anterior: ${pesos(monto)} ${concepto}`.trim();
  aviso.addEventListener("click", () => {
    aviso.hidden = true;
  });
  caja.append(aviso);
  return aviso;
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
  aviso.textContent = "Toca para activar el sonido";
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
  aviso.textContent = "Reconectando…";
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
  const titulo = vista.querySelector('[data-prueba="demo-titulo"]');
  if (titulo instanceof HTMLElement) {
    titulo.id = "titulo-demo-activo";
    vista.setAttribute("aria-labelledby", titulo.id);
  }
  mostrar_solo("vista-demo");
}

/** Muestra las cuentas propias con estado y formulario de registro (spec 010). */
export function mostrar_cuentas({ cuentas = [], cargando = false, mensaje = "" } = {}) {
  asegurar();
  const raiz = document.getElementById("vistas");
  if (!raiz) {
    return;
  }
  let vista = raiz.querySelector('[data-prueba="vista-cuentas"]');
  if (!(vista instanceof HTMLElement)) {
    vista = document.createElement("section");
    vista.setAttribute("data-prueba", "vista-cuentas");
    vista.hidden = true;
    raiz.append(vista);
  }

  const titulo = document.createElement("h2");
  titulo.textContent = "Cuentas para recibir pagos";
  const introduccion = document.createElement("p");
  introduccion.className = "cuentas-introduccion";
  introduccion.textContent = "Registra tus cuentas y elige una cuenta activa al crear cada cobro.";

  const estado = document.createElement("p");
  estado.setAttribute("data-prueba", "cuenta-estado");
  estado.setAttribute("role", "status");
  estado.setAttribute("aria-live", "polite");
  estado.textContent = cargando ? "Cargando tus cuentas…" : mensaje;

  const lista = document.createElement("div");
  lista.className = "cuenta-lista";
  if (!cargando && cuentas.length === 0) {
    const vacio = document.createElement("p");
    vacio.setAttribute("data-prueba", "cuentas-vacias");
    vacio.textContent = "Todavía no has registrado una cuenta.";
    lista.append(vacio);
  }
  for (const cuenta of cuentas) {
    lista.append(crear_tarjeta_cuenta(cuenta));
  }

  const formulario = crear_formulario_cuenta();
  const enviar = formulario.querySelector('[data-prueba="cuenta-registrar"]');
  if (enviar instanceof HTMLButtonElement) {
    enviar.disabled = cargando;
  }
  const volver = document.createElement("button");
  volver.type = "button";
  volver.setAttribute("data-prueba", "cuentas-volver");
  volver.textContent = "Volver al cobro";
  vista.replaceChildren(titulo, introduccion, estado, lista, formulario, volver);
  vista.tabIndex = -1;
  vista.setAttribute("aria-labelledby", "titulo-vista-cuentas");
  titulo.id = "titulo-vista-cuentas";
  mostrar_solo("vista-cuentas");
}

/** @param {object} cuenta @returns {HTMLElement} */
function crear_tarjeta_cuenta(cuenta) {
  const tarjeta = document.createElement("article");
  tarjeta.className = "cuenta-tarjeta";
  tarjeta.setAttribute("data-prueba", "cuenta-bancaria");
  const titulo = document.createElement("h3");
  titulo.textContent = cuenta.alias;
  const detalle = document.createElement("p");
  detalle.textContent = `${cuenta.banco} · •••• ${cuenta.ultimos4}`;
  const estado = document.createElement("p");
  estado.className = "cuenta-estado-banco";
  estado.textContent = texto_estado_cuenta(cuenta.estado);
  tarjeta.append(titulo, detalle, estado);
  return tarjeta;
}

/** @param {string} estado @returns {string} */
function texto_estado_cuenta(estado) {
  const textos = {
    PENDING: "Pendiente de validación",
    PROCESSING: "En proceso",
    ACTIVE: "Activa",
    ERROR: "No disponible",
    SIN_VERIFICAR: "No se pudo verificar",
  };
  return textos[estado] ?? "Estado no disponible";
}

/** @returns {HTMLFormElement} */
function crear_formulario_cuenta() {
  const formulario = document.createElement("form");
  formulario.className = "cuentas-formulario";
  formulario.setAttribute("data-prueba", "cuentas-form");
  const titulo = document.createElement("h3");
  titulo.textContent = "Registrar una cuenta";
  formulario.append(
    titulo,
    campo_cuenta("Alias para identificarla", "cuenta-alias", "alias", 80),
    campo_cuenta("Banco", "cuenta-banco", "banco", 80),
    campo_cuenta("Nombre del titular", "cuenta-titular", "nombre_titular", 255),
  );

  const tipo = document.createElement("label");
  tipo.className = "cuenta-campo";
  tipo.append(document.createTextNode("Tipo de titular"));
  const selector = document.createElement("select");
  selector.name = "tipo_titular";
  selector.setAttribute("data-prueba", "cuenta-tipo-titular");
  for (const [valor, etiqueta] of [["BUSINESS", "Empresa"], ["PERSON", "Persona"]]) {
    const opcion = document.createElement("option");
    opcion.value = valor;
    opcion.textContent = etiqueta;
    selector.append(opcion);
  }
  tipo.append(selector);
  formulario.append(tipo, campo_clabe());

  const privacidad = document.createElement("p");
  privacidad.className = "cuenta-privacidad";
  privacidad.textContent =
    "Registra solo una cuenta del titular de la llave de pey. " +
    "La CLABE se envía al backend para registrarla con pey; no se guarda en la web. " +
    "Solo se mostrarán sus últimos cuatro dígitos. La activación puede tardar hasta cinco días hábiles.";
  formulario.append(privacidad);

  const enviar = document.createElement("button");
  enviar.type = "submit";
  enviar.setAttribute("data-prueba", "cuenta-registrar");
  enviar.textContent = "Registrar cuenta";
  formulario.append(enviar);
  return formulario;
}

/** @param {string} etiqueta @param {string} prueba @param {string} nombre @param {number} maximo */
function campo_cuenta(etiqueta, prueba, nombre, maximo) {
  const campo = document.createElement("label");
  campo.className = "cuenta-campo";
  campo.append(document.createTextNode(etiqueta));
  const entrada = document.createElement("input");
  entrada.type = "text";
  entrada.name = nombre;
  entrada.maxLength = maximo;
  entrada.required = true;
  entrada.setAttribute("data-prueba", prueba);
  campo.append(entrada);
  return campo;
}

/** @returns {HTMLLabelElement} */
function campo_clabe() {
  const campo = document.createElement("label");
  campo.className = "cuenta-campo";
  campo.append(document.createTextNode("CLABE (18 dígitos)"));
  const entrada = document.createElement("input");
  entrada.type = "text";
  entrada.name = "clabe";
  entrada.inputMode = "numeric";
  entrada.autocomplete = "off";
  entrada.maxLength = 18;
  entrada.pattern = "[0-9]{18}";
  entrada.required = true;
  entrada.setAttribute("data-prueba", "cuenta-clabe");
  campo.append(entrada);
  return campo;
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
  aviso.textContent = "Vista demo · Datos ficticios; no modifica cobros ni información real.";
  const volver = document.createElement("button");
  volver.type = "button";
  volver.setAttribute("data-prueba", "demo-volver");
  volver.textContent = "Volver al cobro";
  const cuerpo = document.createElement("div");
  cuerpo.setAttribute("data-prueba", "demo-cuerpo");
  cuerpo.className = "demo-cuerpo";

  const defs = {
    historial: {
      t: "Historial y corte del día (#39)",
      c: demo_historial(),
    },
    cupones: {
      t: "Cupones por pagar con QR (#129)",
      c: demo_cupones(),
    },
    premium: {
      t: "Plan Premium (#40)",
      c: demo_premium(),
    },
    chatbot: {
      t: "Chatbot Premium (#93)",
      c: demo_chatbot(),
    },
    inicio: {
      t: "Inicio / dashboard (#118 demo)",
      c: demo_inicio(),
    },
  };
  const def = defs[nombre] || { t: "Pantalla demo", c: [texto_demo("Pantalla no disponible.")] };
  titulo.textContent = def.t;
  cuerpo.append(...def.c);
  return [titulo, aviso, cuerpo, volver];
}

function texto_demo(texto) {
  const p = document.createElement("p");
  p.className = "demo-texto";
  p.textContent = texto;
  return p;
}

function campo_demo(etiqueta, tipo, valor = "", prueba) {
  const l = document.createElement("label");
  l.className = "demo-campo";
  l.textContent = etiqueta;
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
  b.textContent = texto;
  if (prueba) b.setAttribute("data-prueba", prueba);
  return b;
}

function tarjeta_demo(titulo, detalle) {
  const d = document.createElement("article");
  d.className = "demo-card";
  const h = document.createElement("h3");
  h.className = "demo-card-titulo";
  h.textContent = titulo;
  const p = document.createElement("p");
  p.className = "demo-card-detalle";
  p.textContent = detalle;
  d.append(h, p);
  return d;
}

function contenedor_demo(clase) {
  const contenedor = document.createElement("div");
  contenedor.className = clase;
  return contenedor;
}

function movimiento_demo(hora, estado, detalle) {
  const movimiento = tarjeta_demo(`${hora} · ${estado}`, detalle);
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
    entrada.placeholder = "Hora, concepto o estado";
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
    movimiento_demo("10:32", "Pagado", "$50.00 · Tacos"),
    movimiento_demo("10:45", "Pagado", "$25.00 · Agua"),
    movimiento_demo("11:10", "Pendiente", "$50.00 · Sin concepto"),
  );
  const vacio = texto_demo("No hay movimientos de ejemplo con esos filtros.");
  vacio.setAttribute("data-prueba", "demo-historial-vacio");
  vacio.setAttribute("role", "status");
  vacio.className = "demo-vacio";
  vacio.hidden = true;

  return [
    tarjeta_demo("Corte del día (ejemplo)", "$125.00 · 3 cobros · datos ficticios"),
    filtros,
    busqueda,
    resultados,
    movimientos,
    vacio,
    texto_demo("El historial real, los filtros, el corte horario y la exportación requieren API."),
  ];
}

function demo_cupones() {
  const estado = texto_demo("Cupón de ejemplo disponible; no está vinculado a pagos reales.");
  estado.setAttribute("data-prueba", "demo-cupon-estado");
  estado.setAttribute("role", "status");
  estado.setAttribute("aria-live", "polite");
  estado.className = "demo-estado";
  return [
    tarjeta_demo("Descuento ilustrativo", "10% · Código PAGO10 · vigencia ficticia de 7 días"),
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
    tarjeta_demo("Plan actual (ejemplo)", "Cobros QR y avisos básicos"),
    tarjeta_demo("Premium (ejemplo)", "Historial, cupones, asistente y reportes ilustrativos"),
    boton_demo("Simular interés", "demo-premium-cta"),
    estado,
    texto_demo("No hay precio aprobado, compra ni suscripción disponible en esta demostración."),
  ];
}

function demo_chatbot() {
  const log = contenedor_demo("demo-chat-log");
  log.setAttribute("data-prueba", "demo-chat-log");
  log.setAttribute("role", "log");
  log.setAttribute("aria-label", "Conversación de demostración");
  log.setAttribute("aria-live", "polite");
  log.setAttribute("aria-relevant", "additions");
  const inicio = texto_demo("Asistente de ejemplo. No es una respuesta generada por IA.");
  log.append(inicio);
  const entrada = campo_demo("Mensaje", "text", "", "demo-chat-texto");
  const input = entrada.querySelector("input");
  if (input instanceof HTMLInputElement) {
    input.maxLength = 240;
    input.placeholder = "Escribe un mensaje";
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
  const resumen = contenedor_demo("demo-grid demo-dashboard-resumen");
  resumen.append(
    tarjeta_demo("Cobros hoy (ejemplo)", "3 · datos ficticios"),
    tarjeta_demo("Total recibido (ejemplo)", "$75.00"),
    tarjeta_demo("Pendiente (ejemplo)", "$50.00"),
  );
  const actividad = contenedor_demo("demo-grid demo-dashboard-actividad");
  actividad.append(
    tarjeta_demo("Último pago (ejemplo)", "10:45 · $25.00 · Agua"),
    tarjeta_demo("Cobro pendiente (ejemplo)", "11:10 · $50.00 · Sin concepto"),
  );
  return [
    resumen,
    texto_demo("Actividad reciente · datos de demostración"),
    actividad,
    boton_demo("Ir a cobrar", "demo-ir-cobro"),
    boton_demo("Ver historial demo", "demo-ir-historial"),
    texto_demo("El dashboard usa ejemplos; no representa ventas ni saldos de una cuenta real."),
  ];
}
