/**
 * Español o inglés según el dispositivo, con elección manual (docs/frontend/IDIOMAS.md).
 *
 * El texto en español es la clave. Lo que se escribe con `poner` queda enlazado y cambia
 * de idioma sin recargar. Lo que escribe el negocio (concepto, nombre) nunca pasa por aquí.
 */
import { INGLES, PATRONES } from "./textos_en.js";

const CLAVE = "pago_facil_idioma";
const NOMBRES = { es: "Español", en: "English" };
/** @type {WeakMap<Element, Map<string, () => string>>} */
const enlaces = new WeakMap();

/** Solo un dispositivo en español ve español; cualquier otro idioma ve inglés. */
function del_dispositivo() {
  const primero = navigator.languages?.[0] || navigator.language || "es";
  return /^es([-_]|$)/i.test(primero) ? "es" : "en";
}

function elegido() {
  try {
    const guardado = localStorage.getItem(CLAVE);
    return guardado === "es" || guardado === "en" ? guardado : null;
  } catch {
    return null;
  }
}

let actual = elegido() ?? del_dispositivo();

/** @returns {"es" | "en"} */
export function idioma() {
  return actual;
}

/**
 * @param {string} texto en español
 * @param {Record<string, unknown>} [valores] para cada `{nombre}` del texto
 * @returns {string}
 */
export function t(texto, valores) {
  let salida = texto;
  if (actual === "en" && texto) {
    if (Object.hasOwn(INGLES, texto)) {
      salida = INGLES[texto];
    } else {
      const regla = PATRONES.find(([patron]) => patron.test(texto));
      salida = regla ? texto.replace(regla[0], regla[1]) : texto;
    }
  }
  if (!valores) {
    return salida;
  }
  return salida.replace(/\{(\w+)\}/g, (marca, nombre) =>
    Object.hasOwn(valores, nombre) ? String(valores[nombre]) : marca,
  );
}

function escribir(nodo, destino, valor) {
  if (destino === "texto") {
    if (nodo.textContent !== valor) {
      nodo.textContent = valor;
    }
  } else if (nodo.getAttribute(destino) !== valor) {
    nodo.setAttribute(destino, valor);
  }
}

/**
 * Escribe lo que devuelve `producir` y lo vuelve a escribir al cambiar de idioma.
 *
 * @param {Element} nodo
 * @param {() => string} producir
 * @param {string} [destino] "texto" o el nombre de un atributo
 */
export function enlazar(nodo, producir, destino = "texto") {
  let propios = enlaces.get(nodo);
  if (!propios) {
    propios = new Map();
    enlaces.set(nodo, propios);
    nodo.setAttribute("data-enlazado", "");
  }
  propios.set(destino, producir);
  escribir(nodo, destino, producir());
}

/** Texto de un nodo, en el idioma actual. */
export function poner(nodo, texto, valores) {
  enlazar(nodo, () => t(texto, valores));
}

/** Atributo (aria-label, placeholder, alt) en el idioma actual. */
export function atributo(nodo, nombre, texto) {
  enlazar(nodo, () => t(texto), nombre);
}

/** Enlaza el HTML escrito en español que lleva `data-i18n` o `data-i18n-atributos`. */
export function traducir_pagina(raiz = document) {
  document.documentElement.lang = actual;
  // js/idioma_inicial.js la ocultó para no mostrar el español mientras cargaba.
  document.documentElement.classList.remove("traduciendo");
  for (const nodo of raiz.querySelectorAll("[data-i18n]")) {
    nodo.removeAttribute("data-i18n");
    poner(nodo, nodo.textContent.trim());
  }
  for (const nodo of raiz.querySelectorAll("[data-i18n-atributos]")) {
    const nombres = nodo.getAttribute("data-i18n-atributos").split(" ");
    nodo.removeAttribute("data-i18n-atributos");
    for (const nombre of nombres) {
      atributo(nodo, nombre, nodo.getAttribute(nombre));
    }
  }
}

/** Lo que falla en un campo y su aviso, en el orden en que se revisa. */
const AVISOS_DE_CAMPO = [
  ["valueMissing", "Rellena este campo."],
  ["typeMismatch", "Escribe un correo válido."],
  ["tooShort", "Usa al menos {n} caracteres."],
  ["tooLong", "Usa como máximo {n} caracteres."],
];

/**
 * Los avisos nativos del formulario salen en el idioma del navegador: aquí se cambian
 * por los de la web. Se recalculan en cada intento, así siguen el idioma elegido.
 *
 * @param {HTMLFormElement} formulario
 */
export function validar_en_idioma(formulario) {
  formulario.addEventListener(
    "invalid",
    (evento) => {
      const campo = evento.target;
      campo.setCustomValidity("");
      const falla = AVISOS_DE_CAMPO.find(([estado]) => campo.validity[estado]);
      if (falla) {
        const limite = falla[0] === "tooShort" ? campo.minLength : campo.maxLength;
        campo.setCustomValidity(t(falla[1], { n: limite }));
      }
    },
    true,
  );
  // Un aviso propio deja el campo inválido hasta que se quita.
  formulario.addEventListener("input", (evento) => evento.target.setCustomValidity?.(""), true);
}

/** El trabajador no lee localStorage: la elección manual se le deja en una caché aparte. */
async function recordar_para_avisos(codigo) {
  try {
    const cache = await caches.open("pago-facil-idioma");
    await cache.put("/idioma-elegido", new Response(codigo));
  } catch {
    // Sin caché, la notificación usa el idioma del dispositivo.
  }
}

function marcar_selectores() {
  for (const boton of document.querySelectorAll(".idiomas button")) {
    boton.setAttribute("aria-pressed", String(boton.lang === actual));
  }
}

/** @param {"es" | "en"} codigo */
export function fijar_idioma(codigo) {
  actual = codigo;
  try {
    localStorage.setItem(CLAVE, codigo);
  } catch {
    // Sin almacenamiento la elección dura lo que dure la página.
  }
  void recordar_para_avisos(codigo);
  document.documentElement.lang = codigo;
  for (const nodo of document.querySelectorAll("[data-enlazado]")) {
    for (const [destino, producir] of enlaces.get(nodo) ?? []) {
      escribir(nodo, destino, producir());
    }
  }
  marcar_selectores();
}

/** Los botones ES y EN. Cada nombre va en su propio idioma. */
export function montar_selector(contenedor) {
  if (!contenedor || contenedor.childElementCount > 0) {
    return;
  }
  contenedor.setAttribute("role", "group");
  atributo(contenedor, "aria-label", "Idioma");
  for (const [codigo, nombre] of Object.entries(NOMBRES)) {
    const boton = document.createElement("button");
    boton.type = "button";
    boton.lang = codigo;
    boton.dataset.prueba = `idioma-${codigo}`;
    boton.textContent = codigo.toUpperCase();
    boton.setAttribute("aria-label", nombre);
    boton.addEventListener("click", () => fijar_idioma(codigo));
    contenedor.append(boton);
  }
  marcar_selectores();
}
