const CLAVE = "pago_facil_escucha";
const ID_VALIDO = /^[A-Za-z0-9_-]{1,32}$/;

const RESERVADAS = new Set(["__proto__", "constructor", "prototype"]);

/**
 * Guarda qué cobro está en pantalla y cuáles son anteriores.
 * Si el celular no deja escribir, no pasa nada (spec 002, RF-051, RF-076).
 *
 * El mapa de topes solo se escribe si tiene al menos un cobro largo (spec 004, QP-3).
 *
 * @param {string | null} en_pantalla
 * @param {string[]} anteriores
 * @param {Record<string, number>} [topes_anteriores]
 * @returns {void}
 */
export function guardar(en_pantalla, anteriores, topes_anteriores) {
  try {
    const datos = {
      en_pantalla: en_pantalla ?? null,
      anteriores: Array.isArray(anteriores) ? anteriores : [],
    };
    if (topes_anteriores && Object.keys(topes_anteriores).length > 0) {
      datos.topes_anteriores = topes_anteriores;
    }
    localStorage.setItem(CLAVE, JSON.stringify(datos));
  } catch {
    try {
      localStorage.removeItem(CLAVE);
    } catch {
      // Si el almacenamiento está bloqueado por completo, tampoco se puede borrar.
    }
  }
}

/**
 * Lee lo guardado. Si no tiene la forma exigida, devuelve null
 * (spec 002, RF-051, RF-076, RF-077).
 *
 * @returns {{
 *   en_pantalla: string | null,
 *   anteriores: string[],
 *   topes_anteriores?: Record<string, number>,
 * } | null}
 */
export function leer() {
  try {
    const texto = localStorage.getItem(CLAVE);
    if (typeof texto !== "string") {
      return null;
    }
    const datos = JSON.parse(texto);
    if (!forma_valida(datos)) {
      return null;
    }
    const leido = {
      en_pantalla: datos.en_pantalla,
      anteriores: datos.anteriores.slice(),
    };
    const topes = datos.topes_anteriores;
    if (topes && Object.keys(topes).length > 0) {
      leido.topes_anteriores = { ...topes };
    }
    return leido;
  } catch {
    return null;
  }
}

const CLAVES = new Set(["en_pantalla", "anteriores", "topes_anteriores"]);

/**
 * Solo se aceptan las claves conocidas y los ids. Lo demás se ignora entero (RF-077).
 *
 * @param {object} datos
 * @returns {boolean}
 */
function forma_valida(datos) {
  if (!es_plano(datos)) {
    return false;
  }
  const claves = Object.keys(datos);
  if (!claves.includes("en_pantalla") || !claves.includes("anteriores")) {
    return false;
  }
  if (claves.some((clave) => !CLAVES.has(clave))) {
    return false;
  }
  if (!(datos.en_pantalla === null || es_id(datos.en_pantalla))) {
    return false;
  }
  if (!Array.isArray(datos.anteriores) || !datos.anteriores.every(es_id)) {
    return false;
  }
  if ("topes_anteriores" in datos && !topes_validos(datos.topes_anteriores, datos.anteriores)) {
    return false;
  }
  return true;
}

/**
 * @param {object} valor
 * @returns {boolean}
 */
function es_plano(valor) {
  return Boolean(valor) && typeof valor === "object" && Object.getPrototypeOf(valor) === Object.prototype;
}

/**
 * Un mapa vacío se acepta y luego se omite. Cualquier tope malo descarta el recuerdo.
 *
 * @param {object} topes
 * @param {string[]} anteriores
 * @returns {boolean}
 */
function topes_validos(topes, anteriores) {
  if (!es_plano(topes) || Array.isArray(topes)) {
    return false;
  }
  const presentes = new Set(anteriores);
  for (const clave of Object.keys(topes)) {
    if (RESERVADAS.has(clave) || !es_id(clave) || !presentes.has(clave)) {
      return false;
    }
    const valor = topes[clave];
    if (typeof valor !== "number" || !Number.isSafeInteger(valor) || valor <= 0) {
      return false;
    }
  }
  return true;
}

/**
 * @param {unknown} valor
 * @returns {boolean}
 */
function es_id(valor) {
  return typeof valor === "string" && ID_VALIDO.test(valor);
}

const CLAVE_AVISADOS = "pago_facil_avisados";

/**
 * Lee, por cobro, el número del último pago ya mostrado. Si algo no tiene la
 * forma exigida, ignora todo (spec 002, RF-075, RF-077; spec 005, TK-15).
 *
 * @returns {Map<string, number>}
 */
export function leer_avisados() {
  try {
    const datos = JSON.parse(localStorage.getItem(CLAVE_AVISADOS) ?? "null");
    if (!es_plano(datos)) {
      return new Map();
    }
    const marcas = new Map();
    for (const [id, numero] of Object.entries(datos)) {
      if (RESERVADAS.has(id) || !es_id(id) || !Number.isSafeInteger(numero) || numero < 0) {
        return new Map();
      }
      marcas.set(id, numero);
    }
    return marcas;
  } catch {
    return new Map();
  }
}

/**
 * Guarda las marcas de pagos mostrados. Si el celular no deja escribir, no pasa
 * nada (spec 002, RF-076; spec 005, TK-15).
 *
 * @param {Map<string, number>} marcas
 * @returns {void}
 */
export function guardar_avisados(marcas) {
  try {
    localStorage.setItem(CLAVE_AVISADOS, JSON.stringify(Object.fromEntries(marcas)));
  } catch {
    // Sin almacenamiento, la marca solo dura mientras la página siga abierta.
  }
}
