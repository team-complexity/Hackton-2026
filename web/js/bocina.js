import { idioma } from "./i18n.js";

const CLAVE = "pago_facil_bocina";
const MAXIMO_CENTAVOS = 99_999_999_999;
const ESPERA_DE_VOCES_MS = 2000;

// «un» y «veintiún» porque el número siempre va antes de pesos, centavos, mil o millones.
const HASTA_VEINTINUEVE = [
  "",
  "un",
  "dos",
  "tres",
  "cuatro",
  "cinco",
  "seis",
  "siete",
  "ocho",
  "nueve",
  "diez",
  "once",
  "doce",
  "trece",
  "catorce",
  "quince",
  "dieciséis",
  "diecisiete",
  "dieciocho",
  "diecinueve",
  "veinte",
  "veintiún",
  "veintidós",
  "veintitrés",
  "veinticuatro",
  "veinticinco",
  "veintiséis",
  "veintisiete",
  "veintiocho",
  "veintinueve",
];
const DECENAS = [
  "",
  "",
  "",
  "treinta",
  "cuarenta",
  "cincuenta",
  "sesenta",
  "setenta",
  "ochenta",
  "noventa",
];
const CENTENAS = [
  "",
  "ciento",
  "doscientos",
  "trescientos",
  "cuatrocientos",
  "quinientos",
  "seiscientos",
  "setecientos",
  "ochocientos",
  "novecientos",
];

/** @type {{ texto: string, lengua: "es" | "en" }[]} */
const cola = [];
/** @type {SpeechSynthesisUtterance | null} */
let actual = null;
/** @type {Record<string, SpeechSynthesisVoice | null>} */
const voces_recordadas = { es: null, en: null };
const PREFERIDA = { es: "es-mx", en: "en-us" };
let esperando_voces = false;

/**
 * @param {number} numero de 1 a 999
 * @returns {string}
 */
function hasta_mil(numero) {
  if (numero === 100) {
    return "cien";
  }
  const centena = Math.floor(numero / 100);
  const resto = numero % 100;
  const partes = [];
  if (centena > 0) {
    partes.push(CENTENAS[centena]);
  }
  if (resto > 0 && resto < 30) {
    partes.push(HASTA_VEINTINUEVE[resto]);
  } else if (resto >= 30) {
    const decena = DECENAS[Math.floor(resto / 10)];
    const unidad = resto % 10;
    partes.push(unidad > 0 ? `${decena} y ${HASTA_VEINTINUEVE[unidad]}` : decena);
  }
  return partes.join(" ");
}

/**
 * @param {number} numero de 1 a 999 999 999
 * @returns {{ texto: string, millones_exactos: boolean }}
 */
function entero(numero) {
  const millones = Math.floor(numero / 1_000_000);
  const miles = Math.floor((numero % 1_000_000) / 1000);
  const resto = numero % 1000;
  const partes = [];
  if (millones > 0) {
    partes.push(millones === 1 ? "un millón" : `${hasta_mil(millones)} millones`);
  }
  if (miles > 0) {
    partes.push(miles === 1 ? "mil" : `${hasta_mil(miles)} mil`);
  }
  if (resto > 0) {
    partes.push(hasta_mil(resto));
  }
  return { texto: partes.join(" "), millones_exactos: millones > 0 && miles === 0 && resto === 0 };
}

/**
 * El monto en pesos y centavos como se dice en México, sin centavos cuando son cero
 * (spec 005, RF-042, CE-014). Fuera de 1 a 99 999 999 999 centavos devuelve "".
 *
 * @param {number} centavos
 * @returns {string}
 */
export function monto_hablado(centavos) {
  if (!Number.isSafeInteger(centavos) || centavos < 1 || centavos > MAXIMO_CENTAVOS) {
    return "";
  }
  const pesos = Math.floor(centavos / 100);
  const sueltos = centavos % 100;
  const partes = [];
  if (pesos === 1) {
    partes.push("un peso");
  } else if (pesos > 1) {
    const { texto, millones_exactos } = entero(pesos);
    partes.push(millones_exactos ? `${texto} de pesos` : `${texto} pesos`);
  }
  if (sueltos === 1) {
    partes.push("un centavo");
  } else if (sueltos > 1) {
    partes.push(`${hasta_mil(sueltos)} centavos`);
  }
  return partes.join(" con ");
}

/**
 * El mismo monto en inglés. La voz lee bien las cifras, así que no se deletrean.
 *
 * @param {number} centavos
 * @returns {string}
 */
export function monto_en_ingles(centavos) {
  if (!Number.isSafeInteger(centavos) || centavos < 1 || centavos > MAXIMO_CENTAVOS) {
    return "";
  }
  const pesos = Math.floor(centavos / 100);
  const sueltos = centavos % 100;
  const partes = [];
  if (pesos > 0) {
    partes.push(`${pesos.toLocaleString("en-US")} ${pesos === 1 ? "peso" : "pesos"}`);
  }
  if (sueltos > 0) {
    partes.push(`${sueltos} ${sueltos === 1 ? "centavo" : "centavos"}`);
  }
  return partes.join(" and ");
}

/**
 * La bocina está encendida salvo que el dueño la haya apagado en este dispositivo
 * (spec 005, RF-044, RF-045).
 *
 * @returns {boolean}
 */
export function bocina_encendida() {
  try {
    return localStorage.getItem(CLAVE) !== "no";
  } catch {
    return true;
  }
}

/**
 * Guarda la elección del interruptor en este dispositivo (spec 005, RF-044).
 *
 * @param {boolean} encendida
 * @returns {void}
 */
export function fijar_bocina(encendida) {
  try {
    localStorage.setItem(CLAVE, encendida ? "si" : "no");
  } catch {
    // Sin almacenamiento la elección dura solo mientras la página siga abierta.
  }
}

/**
 * @returns {{ sintesis: SpeechSynthesis, Enunciado: typeof SpeechSynthesisUtterance } | null}
 */
function motor() {
  const sintesis = window.speechSynthesis;
  const Enunciado = window.SpeechSynthesisUtterance;
  if (!sintesis || typeof Enunciado !== "function") {
    return null;
  }
  return { sintesis, Enunciado };
}

/**
 * La primera voz es-MX (en-US en inglés); si no hay, la primera de ese idioma
 * (spec 005, RF-041, RF-043). Nunca se lee un texto con la voz de otro idioma.
 * Safari entrega la lista tarde y a ratos vacía, así que la voz que ya entregó se
 * recuerda (TK-17).
 *
 * @param {SpeechSynthesis} sintesis
 * @returns {{ voz: SpeechSynthesisVoice | null, informadas: boolean }}
 */
function buscar_voz(sintesis, lengua) {
  let voces = [];
  try {
    voces = Array.from(sintesis.getVoices() ?? []);
  } catch {
    return { voz: null, informadas: true };
  }
  if (voces.length === 0) {
    return { voz: voces_recordadas[lengua], informadas: false };
  }
  // Algunos Android reportan es_MX con guion bajo.
  const codigo = (voz) => String(voz?.lang ?? "").replace("_", "-").toLowerCase();
  const voz =
    voces.find((voz) => codigo(voz) === PREFERIDA[lengua]) ??
    voces.find((voz) => codigo(voz).startsWith(lengua)) ??
    null;
  voces_recordadas[lengua] = voz;
  return { voz, informadas: true };
}

/**
 * Espera hasta 2 s a que el dispositivo entregue sus voces; sin voz en español la cola
 * se vacía y queda solo el sonido (spec 005, RF-043, TK-17).
 *
 * @param {SpeechSynthesis} sintesis
 * @returns {void}
 */
function esperar_voces(sintesis, lengua) {
  esperando_voces = true;
  /** @type {ReturnType<typeof setTimeout> | undefined} */
  let plazo;
  const terminar = () => {
    sintesis.removeEventListener?.("voiceschanged", revisar);
    clearTimeout(plazo);
    esperando_voces = false;
    if (buscar_voz(sintesis, lengua).voz) {
      decir_siguiente();
    } else {
      cola.length = 0;
    }
  };
  // Mientras la lista siga vacía se sigue esperando: Safari la vacía y la vuelve a llenar.
  const revisar = () => {
    const { voz, informadas } = buscar_voz(sintesis, lengua);
    if (voz || informadas) {
      terminar();
    }
  };
  try {
    sintesis.addEventListener?.("voiceschanged", revisar);
  } catch {
    // Sin el evento solo queda el plazo.
  }
  plazo = setTimeout(terminar, ESPERA_DE_VOCES_MS);
}

/** Dice el siguiente anuncio de la cola, si queda alguno (spec 005, RF-046). */
function decir_siguiente() {
  const piezas = motor();
  if (cola.length === 0 || !piezas) {
    cola.length = 0;
    return;
  }
  const { lengua } = cola[0];
  const { voz, informadas } = buscar_voz(piezas.sintesis, lengua);
  if (!voz) {
    if (informadas) {
      cola.length = 0;
    } else {
      esperar_voces(piezas.sintesis, lengua);
    }
    return;
  }
  const { texto } = cola.shift();
  const enunciado = new piezas.Enunciado(texto);
  enunciado.voice = voz;
  enunciado.lang = voz.lang;
  let terminado = false;
  const terminar = () => {
    if (terminado) {
      return;
    }
    terminado = true;
    actual = null;
    decir_siguiente();
  };
  enunciado.onend = terminar;
  enunciado.onerror = terminar;
  // Chrome deja de avisar onend si el enunciado se libera de memoria mientras habla.
  actual = enunciado;
  try {
    piezas.sintesis.speak(enunciado);
  } catch {
    actual = null;
    cola.length = 0;
  }
}

/**
 * Pone en la cola «Recibiste <monto hablado>» si la bocina está encendida y hay voz en
 * español; espera el fin del anuncio anterior (spec 005, RF-041, RF-043, RF-046).
 *
 * @param {number} centavos
 * @returns {void}
 */
export function anunciar(centavos) {
  const lengua = idioma();
  const monto = lengua === "en" ? monto_en_ingles(centavos) : monto_hablado(centavos);
  const piezas = motor();
  if (!monto || !piezas || !bocina_encendida()) {
    return;
  }
  const { voz, informadas } = buscar_voz(piezas.sintesis, lengua);
  if (!voz && informadas) {
    return;
  }
  cola.push({ texto: lengua === "en" ? `You received ${monto}` : `Recibiste ${monto}`, lengua });
  if (actual === null && !esperando_voces) {
    decir_siguiente();
  }
}

/**
 * Dice un enunciado vacío dentro del toque, porque Safari pide un gesto antes de la
 * primera voz (spec 005, RF-050, R-9).
 *
 * @returns {void}
 */
export function desbloquear_voz() {
  const piezas = motor();
  if (!piezas) {
    return;
  }
  try {
    piezas.sintesis.speak(new piezas.Enunciado(""));
  } catch {
    // Sin voz el pago sigue avisando con el sonido (RF-043).
  }
  buscar_voz(piezas.sintesis, idioma());
}

/**
 * Pide las voces desde que abre la página y recuerda la de español en cuanto llega,
 * para tenerla lista cuando entre el pago (spec 005, RF-041, TK-17).
 *
 * @returns {void}
 */
function preparar_voces() {
  const piezas = motor();
  if (!piezas) {
    return;
  }
  const recordar = () => {
    buscar_voz(piezas.sintesis, "es");
    buscar_voz(piezas.sintesis, "en");
  };
  recordar();
  try {
    piezas.sintesis.addEventListener?.("voiceschanged", recordar);
  } catch {
    // Sin el evento, la voz se busca al anunciar.
  }
}

preparar_voces();
