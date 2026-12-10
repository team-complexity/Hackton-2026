import { conectar_espera_celular, conectar_formulario_celular } from "./a_distancia.js";
import { identificar_dispositivo, iniciar_avisos } from "./avisos.js";
import { mostrar_acceso, mostrar_cuenta } from "./autenticacion.js";
import {
  desfase,
  es_sin_vencimiento,
  formato,
  puede_reabrir_qr,
  restante,
  restante_ventana,
} from "./cuenta.js";
import { anunciar, bocina_encendida, desbloquear_voz, fijar_bocina } from "./bocina.js";
import { descargar_qr } from "./descarga.js";
import { enlazar, montar_selector, poner, t, traducir_pagina } from "./i18n.js";
import { pintar_iconos } from "./iconos.js";
import { Escuchas } from "./escucha.js";
import { desbloquear, sonar } from "./sonido.js";
import { leer } from "./memoria.js";
import {
  cancelar_cobro,
  crear_cobro,
  crear_cobro_al_celular,
  crear_enlace,
  direccion,
  ver_cobro,
} from "./servidor.js";
import { aplicar_tecla, cobrar_activo, evaluar_expresion } from "./teclado.js";
import {
  fijar_mensaje_descarga,
  fijar_mostrar_qr,
  mostrar_activar_sonido,
  mostrar_aviso_anterior,
  mostrar_cobro_en_espera,
  mostrar_confirmacion_whatsapp,
  mostrar_demo,
  mostrar_error,
  mostrar_formulario_celular,
  mostrar_generando,
  mostrar_pagado,
  mostrar_qr,
  mostrar_reconectando,
  mostrar_recuperando,
  mostrar_teclado,
  mostrar_vencido,
  ocultar_espera,
} from "./vistas.js";

const servidor = window.PAGO_FACIL.servidor;
const dispositivo = identificar_dispositivo();
const AVISO_FIN_ESCUCHA =
  "Este QR sigue vigente, pero ya terminaron las 24 horas de avisos en vivo en esta pantalla.";
const ID_COBRO_VALIDO = /^[A-Za-z0-9_-]{1,32}$/;
const pagos_notificados = new Set();
const avisos_anteriores_por_pago = new Map();
let apertura_inicial = pago_de_la_url();

const estado = {
  vista: "teclado",
  monto: "",
  expresion: "",
  concepto: "",
  mensaje: "",
  en_pantalla: null,
  accion_en_curso: null,
  sonido_desbloqueado: false,
  qr_reabierto: false,
  duracion_segundos: 600,
};

/** @type {number} */
let cuenta_id = 0;

/** La escucha de 24 h de un QR sin vencimiento ya se cerró en esta pantalla. */
let escucha_sin_vencimiento_terminada = false;

/** @type {object | null} */
let cobro_actual = null;

/** @type {string | null} */
let cobro_error_id = null;

/** @type {object | null} */
let ultimo_pago = null;

/** @type {number} */
let diferencia_cuenta = 0;

/** @type {string} */
let mensaje_cancelar = "";
let mensaje_enlace = "";

let desbloqueo_pendiente = false;
let sonido_pendiente = false;
/** @type {Promise<boolean> | undefined} */
let ultimo_intento_sonoro;

/**
 * @param {object} cobro
 * @param {object} pago
 * @param {boolean} vigente
 * @returns {void}
 */
function pintar_pagado(cobro, pago, vigente) {
  mostrar_pagado({
    monto_recibido: pago.monto_recibido,
    concepto: typeof cobro.concepto === "string" ? cobro.concepto : "",
    monto_pedido: cobro.monto,
    monto_distinto: Boolean(pago.monto_distinto),
    numero: pago.numero,
    total: cobro.total_recibido,
    vigente,
    canal: cobro.canal,
    metodo: pago.metodo,
    pagado_dos_veces: cobro.pagado_dos_veces,
    whatsapp: cobro.whatsapp,
  });
}

const escuchas = new Escuchas({
  sonido: avisar_con_sonido,
  silenciado: (pago, cobro) => pagos_notificados.has(`${cobro.id}:${pago.numero}`),
  recuperado(cobro, en_pantalla) {
    if (!estado.sonido_desbloqueado) {
      mostrar_activar_sonido(true);
    }
    if (en_pantalla) {
      mostrar_cobro_recuperado(cobro);
    }
  },
  pagado: mostrar_pago_en_pantalla,
  whatsapp(cobro) {
    if (cobro_actual?.id !== cobro.id) {
      return;
    }
    const anterior = cobro_actual.whatsapp;
    const { whatsapp } = cobro;
    if (anterior?.aviso === whatsapp.aviso && anterior?.confirmacion === whatsapp.confirmacion) {
      return;
    }
    cobro_actual = { ...cobro_actual, whatsapp };
    if (estado.vista === "pago_recibido") {
      mostrar_confirmacion_whatsapp(whatsapp);
    } else if (estado.vista === "qr") {
      pintar_cobro_actual();
    }
  },
  anterior: mostrar_pago_anterior,
  cancelado() {
    if (estado.accion_en_curso === "cancelando") {
      return;
    }
    volver_al_teclado();
  },
  reconectando(visible) {
    mostrar_reconectando(visible);
  },
  vencido(cobro) {
    cobro_actual = cobro;
    estado.vista = "qr_vencido";
    mostrar_vencido(cobro, true);
  },
  error(id) {
    if (apertura_inicial?.cobro_id === id) {
      volver_al_teclado();
      return;
    }
    cobro_error_id = id;
    parar_cuenta();
    cobro_actual = null;
    estado.vista = "error";
    estado.en_pantalla = null;
    mostrar_error();
  },
  fin() {
    if (estado.vista === "recuperando") {
      volver_al_teclado();
    } else if (cobro_actual && es_sin_vencimiento(cobro_actual)) {
      terminar_escucha_sin_vencimiento();
    } else {
      ocultar_espera();
    }
  },
});

pintar_iconos();
traducir_pagina();
montar_selector(document.querySelector(".idiomas"));
conectar_mas();
void iniciar_aplicacion();
window.addEventListener("sesion-vencida", () => window.location.reload(), { once: true });

/** Solo inicia herramientas internas después de comprobar la sesión del negocio. */
async function iniciar_aplicacion() {
  try {
    const respuesta = await fetch(direccion("/api/auth/sesion"), {
      cache: "no-store",
      credentials: "include",
    });
    if (respuesta.status === 401) {
      mostrar_acceso();
      return;
    }
    if (!respuesta.ok) {
      throw new Error("No se pudo validar la sesión.");
    }
    mostrar_cuenta(await respuesta.json());
    iniciar_herramientas();
  } catch (_error) {
    mostrar_acceso("No se pudo validar tu sesión. Revisa tu conexión e inténtalo otra vez.");
  }
}

function iniciar_herramientas() {
  document.querySelector(".aplicacion")?.classList.add("autenticado");
  mostrar_teclado(estado);
  actualizar_panel("cobrar");
  conectar();
  if (apertura_inicial) {
    const consulta = ver_cobro(apertura_inicial.cobro_id);
    recuperar({ cobro_id: apertura_inicial.cobro_id, consulta });
    void abrir_pago(apertura_inicial, consulta).finally(() => { apertura_inicial = null; });
  } else {
    recuperar();
  }
  navigator.serviceWorker?.addEventListener("message", recibir_del_trabajador);
  document.addEventListener("click", activar_sonido_al_tocar, { capture: true });
  window.addEventListener("pageshow", preparar_desbloqueo);
  preparar_desbloqueo();
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
      preparar_desbloqueo();
    }
  });
  iniciar_avisos(document.getElementById("avisos"), dispositivo, registrar_trabajador());
  window.addEventListener("offline", avisar_sin_conexion);
  window.addEventListener("online", limpiar_sin_conexion);
  if (!navigator.onLine) {
    avisar_sin_conexion();
  }
  conectar_bocina(document.querySelector('[data-prueba="bocina"]'));
}

/**
 * El interruptor muestra la preferencia de la bocina y la guarda en este celular
 * (spec 005, RF-044, RF-045).
 *
 * @param {Element | null} control
 * @returns {void}
 */
function conectar_bocina(control) {
  if (!(control instanceof HTMLInputElement)) {
    return;
  }
  control.checked = bocina_encendida();
  control.addEventListener("change", () => fijar_bocina(control.checked));
}

/**
 * El destino identifica un pago público del servidor (spec 005, RF-033, QP-1).
 *
 * @param {unknown} cobro_id
 * @param {unknown} numero
 * @returns {{ cobro_id: string, numero: number } | null}
 */
function destino_del_pago(cobro_id, numero) {
  if (typeof cobro_id !== "string" || !ID_COBRO_VALIDO.test(cobro_id) ||
      !Number.isSafeInteger(numero) || numero < 1) {
    return null;
  }
  return { cobro_id, numero };
}

/** Lee el destino cuando la notificación abre una página nueva (spec 005, RF-033). */
function pago_de_la_url() {
  const consulta = new URLSearchParams(window.location.search);
  const pago = consulta.get("pago") ?? "";
  return /^\d+$/.test(pago) ? destino_del_pago(consulta.get("cobro"), Number(pago)) : null;
}

/**
 * Registra los pagos notificados solo para el sonido y abre los que se eligieron
 * (spec 005, RF-033 a RF-035, QT-1).
 *
 * @param {MessageEvent} evento
 * @returns {void}
 */
function recibir_del_trabajador(evento) {
  const datos = evento.data;
  const destino = destino_del_pago(datos?.cobro_id, datos?.numero);
  if (!destino) {
    return;
  }
  if (datos.tipo === "notificado") {
    pagos_notificados.add(`${destino.cobro_id}:${destino.numero}`);
  } else if (datos.tipo === "abrir_pago") {
    void abrir_pago(destino);
  }
}

/**
 * Consulta el pago que indica la notificación y lo muestra sin sonido ni vibración
 * (spec 005, RF-033 a RF-035).
 *
 * @param {{ cobro_id: string, numero: number }} destino
 * @param {ReturnType<typeof ver_cobro>} [consulta]
 * @returns {Promise<void>}
 */
async function abrir_pago(destino, consulta = ver_cobro(destino.cobro_id)) {
  pagos_notificados.add(`${destino.cobro_id}:${destino.numero}`);
  try {
    const { cobro } = await consulta;
    if (cobro?.id !== destino.cobro_id || !Array.isArray(cobro.pagos)) {
      return;
    }
    const pago = cobro.pagos.find((pago) => pago.numero === destino.numero);
    if (!pago) {
      return;
    }
    const en_escucha = cobro.hora_servidor < cobro.fin_ventana;
    if (en_escucha && escuchas.es_el_cobro_en_pantalla(cobro.id)) {
      mostrar_pago_en_pantalla(pago, cobro);
    } else {
      mostrar_pago_anterior(pago, cobro, true);
    }
  } finally {
    history.replaceState(null, "", "/");
  }
}

/**
 * Pinta un pago del cobro que sigue en pantalla (spec 002, RF-023; spec 005, RF-033).
 *
 * @param {object} pago
 * @param {object} cobro
 * @returns {void}
 */
function mostrar_pago_en_pantalla(pago, cobro) {
  cobro_actual = cobro;
  ultimo_pago = pago;
  estado.vista = "pago_recibido";
  estado.qr_reabierto = false;
  const ahora = Date.now() / 1000;
  pintar_pagado(cobro, pago, puede_reabrir_qr(cobro, diferencia_cuenta, ahora));
}

/**
 * Presenta el pago sin cambiar la vista ni sus controles (spec 005, RF-033, RF-034).
 *
 * @param {object} pago
 * @param {object} cobro
 * @param {boolean} [reabrir] al tocar la notificación se repone un aviso cerrado
 * @returns {void}
 */
function mostrar_pago_anterior(pago, cobro, reabrir = false) {
  const clave = `${cobro.id}:${pago.numero}`;
  const anterior = avisos_anteriores_por_pago.get(clave);
  if (anterior) {
    if (reabrir) {
      anterior.hidden = false;
    }
    return;
  }
  const aviso = mostrar_aviso_anterior(
    pago.monto_recibido,
    typeof cobro.concepto === "string" ? cobro.concepto : "",
    { canal: cobro.canal, metodo: pago.metodo, pagado_dos_veces: cobro.pagado_dos_veces },
  );
  if (aviso) {
    avisos_anteriores_por_pago.set(clave, aviso);
  }
}

/**
 * @returns {void}
 */
function conectar() {
  const raiz = document.getElementById("vistas");
  const navegacion = document.getElementById("navegacion-panel");
  if (!raiz) {
    return;
  }
  for (const boton of raiz.querySelectorAll('[data-prueba^="tecla-"]')) {
    boton.addEventListener("click", al_tecla);
  }
  for (const chip of raiz.querySelectorAll('[data-prueba^="duracion-"]')) {
    chip.addEventListener("click", () => {
      const nombre = chip.getAttribute("data-prueba") ?? "";
      const valor = Number(nombre.slice("duracion-".length));
      if (!Number.isInteger(valor)) {
        return;
      }
      estado.duracion_segundos = valor;
      mostrar_teclado(estado);
    });
  }
  const concepto = raiz.querySelector('[data-prueba="concepto"]');
  if (concepto instanceof HTMLInputElement) {
    concepto.addEventListener("input", () => {
      estado.concepto = concepto.value;
    });
  }
  const cobrar = raiz.querySelector('[data-prueba="cobrar"]');
  if (cobrar) {
    cobrar.addEventListener("click", () => {
      void al_cobrar();
    });
  }
  const boton_celular = raiz.querySelector('[data-prueba="enviar-al-celular"]');
  const limpiar_celular = conectar_formulario_celular(
    raiz.querySelector('[data-prueba="vista-celular"]'),
    {
      solicitar: pedir_cobro_al_celular,
      creado: poner_cobro_en_pantalla,
      volver() {
        estado.vista = "teclado";
        mostrar_teclado(estado);
        boton_celular.focus();
      },
    },
  );
  boton_celular.addEventListener("click", () => {
    if (estado.vista === "teclado" && !estado.accion_en_curso && !boton_celular.disabled) {
      limpiar_celular();
      estado.vista = "formulario_celular";
      mostrar_formulario_celular();
    }
  });
  conectar_espera_celular(raiz.querySelector('[data-prueba="vista-espera-celular"]'), {
    pedir_enlace: al_pedir_enlace,
    cancelar: al_cancelar,
    nuevo: al_nuevo,
  });
  for (const boton of raiz.querySelectorAll('[data-prueba="nuevo-cobro"]')) {
    boton.addEventListener("click", al_nuevo);
  }
  const reintentar = raiz.querySelector('[data-prueba="reintentar"]');
  if (reintentar) {
    reintentar.addEventListener("click", reintentar_cobro);
  }
  const libre = raiz.querySelector('[data-prueba="monto-libre"]');
  if (libre) {
    libre.addEventListener("click", () => {
      void pedir_cobro(null);
    });
  }
  const otra_vez = raiz.querySelector('[data-prueba="mostrar-qr"]');
  if (otra_vez) {
    otra_vez.addEventListener("click", al_mostrar_qr);
  }
  const descargar = raiz.querySelector('[data-prueba="descargar-qr"]');
  if (descargar) {
    descargar.addEventListener("click", al_descargar_qr);
  }
  const cancelar = raiz.querySelector('[data-prueba="cancelar"]');
  if (cancelar) {
    cancelar.addEventListener("click", () => {
      void al_cancelar();
    });
  }
  raiz.addEventListener("click", al_click_demo);
  navegacion?.addEventListener("click", al_click_demo);
  document.addEventListener("keydown", al_teclado_fisico);
}

/**
 * Nuevo cobro vacía el teclado y sigue escuchando el cobro como anterior
 * (spec 002, RF-041, RF-042, RF-043).
 *
 * @returns {void}
 */
function al_nuevo() {
  volver_al_teclado();
}

/** Reconsulta el mismo cobro y restaura la escucha tras un error recuperable. */
function reintentar_cobro() {
  const id = cobro_error_id;
  if (!id || estado.accion_en_curso) {
    return;
  }
  cobro_error_id = null;
  estado.vista = "recuperando";
  estado.en_pantalla = id;
  estado.mensaje = "";
  mostrar_recuperando();
  escuchas.reintentar_en_pantalla(id);
}

/**
 * Deja el cobro en pantalla como anterior y vuelve al teclado vacío
 * (spec 002, RF-042, RF-043, RF-048, RF-049, RF-074).
 *
 * @returns {void}
 */
function volver_al_teclado() {
  escuchas.pasar_a_anterior();
  parar_cuenta();
  cobro_actual = null;
  cobro_error_id = null;
  estado.vista = "teclado";
  estado.monto = "";
  estado.expresion = "";
  estado.concepto = "";
  estado.duracion_segundos = 600;
  estado.mensaje = "";
  estado.en_pantalla = null;
  estado.qr_reabierto = false;
  ultimo_pago = null;
  mensaje_cancelar = "";
  mensaje_enlace = "";
  if (estado.accion_en_curso === "pidiendo_enlace") {
    estado.accion_en_curso = null;
  }
  escucha_sin_vencimiento_terminada = false;
  mostrar_reconectando(false);
  fijar_mensaje_descarga("");
  mostrar_teclado(estado);
}

/**
 * Pide cancelar el cobro pendiente. Mientras responde, el botón no se repite
 * (spec 002, RF-047, RF-050, RF-072, RF-073).
 *
 * @returns {Promise<void>}
 */
async function al_cancelar() {
  if (escucha_sin_vencimiento_terminada) {
    return;
  }
  if (estado.accion_en_curso || estado.vista !== "qr" || !cobro_actual) {
    return;
  }
  if (cobro_actual.estado !== "pendiente") {
    return;
  }
  if (navigator.onLine === false) {
    mensaje_cancelar = "Sin conexión. Revisa tu internet.";
    pintar_cobro_actual();
    return;
  }
  const id = cobro_actual.id;
  estado.accion_en_curso = "cancelando";
  mensaje_cancelar = "";
  pintar_cobro_actual();
  const resultado = await cancelar_cobro(id);
  if (estado.accion_en_curso !== "cancelando") {
    return;
  }
  estado.accion_en_curso = null;
  if (resultado.cobro) {
    volver_al_teclado();
    return;
  }
  mensaje_cancelar = resultado.mensaje ?? "";
  if (estado.vista === "qr" && cobro_actual) {
    pintar_cobro_actual();
  }
}

/**
 * @param {Event} evento
 * @returns {void}
 */
function al_tecla(evento) {
  const boton = evento.currentTarget;
  if (!(boton instanceof HTMLElement)) {
    return;
  }
  const nombre = boton.getAttribute("data-prueba") ?? "";
  const actual = estado.expresion ?? estado.monto ?? "";
  const siguiente = aplicar_tecla(actual, nombre.slice("tecla-".length));
  estado.expresion = siguiente;
  estado.monto = siguiente;
  estado.mensaje = "";
  estado.vista = "teclado";
  mostrar_teclado(estado);
}

/**
 * Usa el teclado físico en la pantalla de cobro (issue #162).
 *
 * @param {KeyboardEvent} evento
 * @returns {void}
 */
function al_teclado_fisico(evento) {
  if (estado.vista !== "teclado") {
    return;
  }
  if (evento.ctrlKey || evento.altKey || evento.metaKey) {
    return;
  }
  const destino = evento.target;
  if (
    destino instanceof HTMLElement &&
    (destino.isContentEditable ||
      destino.tagName === "INPUT" ||
      destino.tagName === "TEXTAREA" ||
      destino.tagName === "SELECT")
  ) {
    return;
  }
  const tecla = tecla_fisica(evento);
  if (!tecla) {
    return;
  }
  if (
    tecla === "cobrar" &&
    destino instanceof HTMLElement &&
    (destino.tagName === "BUTTON" || destino.tagName === "A")
  ) {
    return;
  }
  evento.preventDefault();
  if (tecla === "cobrar") {
    al_cobrar();
    return;
  }
  const actual = estado.expresion ?? estado.monto ?? "";
  const siguiente = aplicar_tecla(actual, tecla);
  estado.expresion = siguiente;
  estado.monto = siguiente;
  estado.mensaje = "";
  estado.vista = "teclado";
  mostrar_teclado(estado);
}

/**
 * @param {KeyboardEvent} evento
 * @returns {string | null}
 */
function tecla_fisica(evento) {
  const { key } = evento;
  if (/^[0-9]$/.test(key)) {
    return key;
  }
  if (key === "." || key === ",") {
    return "punto";
  }
  if (key === "+") {
    return "mas";
  }
  if (key === "*" || key === "x" || key === "X") {
    return "por";
  }
  if (key === "Backspace") {
    return "borrar";
  }
  if (key === "Escape") {
    return "limpiar";
  }
  if (key === "Enter") {
    return "cobrar";
  }
  return null;
}

/**
 * Pide el cobro. El segundo toque se ignora mientras el primero no termina
 * (spec 002, RF-009, RF-010, RF-011, RF-014, RF-025).
 *
 * @returns {void}
 */
function al_cobrar() {
  const expresion = estado.expresion ?? estado.monto ?? "";
  const { monto_envio } = evaluar_expresion(expresion);
  // Cobrar no debe disparar Monto libre: pedir_cobro(null) es solo ese botón (QT-2).
  if (!cobrar_activo(expresion) || monto_envio === null) {
    return;
  }
  void pedir_cobro(monto_envio);
}

/**
 * Cobrar y Monto libre comparten el bloqueo mientras el servidor crea (spec 002, RF-008, RF-011).
 *
 * @param {number | null} monto
 * @returns {Promise<void>}
 */
async function pedir_cobro(monto) {
  if (estado.accion_en_curso) {
    return;
  }
  if (navigator.onLine === false) {
    estado.mensaje = "Sin conexión. Revisa tu internet.";
    estado.vista = "teclado";
    mostrar_teclado(estado);
    return;
  }
  if (!estado.sonido_desbloqueado) {
    estado.sonido_desbloqueado = true;
    void desbloquear();
  }
  estado.accion_en_curso = "creando";
  estado.vista = "generando";
  mostrar_generando(estado);
  const resultado = await crear_cobro(monto, estado.concepto, estado.duracion_segundos, dispositivo);
  estado.accion_en_curso = null;
  if (resultado.cobro) {
    poner_cobro_en_pantalla(resultado.cobro);
    return;
  }
  estado.mensaje = resultado.mensaje ?? "";
  estado.vista = "teclado";
  parar_cuenta();
  mostrar_teclado(estado);
}

/** Envía los datos del cobro y la elección de aviso (spec 007, RF-057, RF-065, RF-066; QP-3). */
async function pedir_cobro_al_celular(celular, respaldo, avisar_whatsapp) {
  const expresion = estado.expresion;
  if (
    estado.vista !== "formulario_celular" ||
    estado.accion_en_curso ||
    estado.duracion_segundos === 0 ||
    !cobrar_activo(expresion)
  ) {
    return {};
  }
  if (navigator.onLine === false) {
    return { mensaje: "Sin conexión. Revisa tu internet." };
  }
  estado.accion_en_curso = "creando_celular";
  const { monto_envio } = evaluar_expresion(expresion);
  const resultado = await crear_cobro_al_celular({
    monto: monto_envio,
    concepto: estado.concepto,
    celular,
    duracion_segundos: estado.duracion_segundos,
    dispositivo,
    respaldo,
    avisar_whatsapp,
  });
  estado.accion_en_curso = null;
  return resultado;
}

/** Inicia la misma cuenta y escucha para el QR y el cobro al celular (spec 007, RF-009). */
function poner_cobro_en_pantalla(cobro) {
  estado.en_pantalla = cobro.id;
  estado.vista = "qr";
  empezar_cuenta(cobro);
  escuchas.poner_en_pantalla(cobro);
}

/** Pide un enlace solo mientras el cobro al celular está en espera (spec 007, RF-002). */
async function al_pedir_enlace() {
  const actual = cobro_actual;
  if (
    estado.vista !== "qr" || estado.accion_en_curso ||
    actual?.canal !== "celular" || actual.estado !== "pendiente" || actual.enlace_url
  ) {
    return;
  }
  estado.accion_en_curso = "pidiendo_enlace";
  mensaje_enlace = "";
  pintar_cobro_actual();
  const resultado = await crear_enlace(actual.id);
  if (estado.accion_en_curso !== "pidiendo_enlace" || cobro_actual?.id !== actual.id) {
    return;
  }
  estado.accion_en_curso = null;
  if (estado.vista !== "qr") {
    return;
  }
  if (resultado.cobro?.enlace_url) {
    // Un evento puede actualizar el aviso mientras vuelve la respuesta del enlace.
    const whatsapp = cobro_actual.whatsapp === actual.whatsapp
      ? resultado.cobro.whatsapp
      : cobro_actual.whatsapp;
    cobro_actual = { ...cobro_actual, enlace_url: resultado.cobro.enlace_url, whatsapp };
  } else {
    mensaje_enlace = resultado.mensaje ?? "";
  }
  pintar_cobro_actual();
  return true;
}

/**
 * Guarda el PNG sin cerrar el QR ni la escucha (spec 004, RF-026, RF-027).
 *
 * @returns {void}
 */
function al_descargar_qr() {
  const actual = cobro_actual;
  if (!actual || estado.vista !== "qr") {
    return;
  }
  const imagen = typeof actual.qr_imagen === "string" ? actual.qr_imagen : "";
  const resultado = descargar_qr(imagen, actual);
  fijar_mensaje_descarga(resultado.ok ? "" : resultado.mensaje);
}

/**
 * Vuelve a la vista QR del mismo cobro mientras siga vigente (spec 002, RF-069, RF-070).
 *
 * @returns {void}
 */
function al_mostrar_qr() {
  const actual = cobro_actual;
  if (!actual || actual.canal === "celular" || !ultimo_pago || estado.vista !== "pago_recibido") {
    return;
  }
  const ahora = Date.now() / 1000;
  if (!puede_reabrir_qr(actual, diferencia_cuenta, ahora)) {
    return;
  }
  estado.qr_reabierto = true;
  estado.vista = "qr";
  pintar_cobro_actual();
}

/**
 * @returns {void}
 */
function parar_cuenta() {
  if (cuenta_id !== 0) {
    window.clearInterval(cuenta_id);
    cuenta_id = 0;
  }
}

/**
 * Pinta el QR o la espera al celular, con Cancelar cobro si sigue pendiente
 * (spec 002, RF-046, RF-050, RF-072).
 *
 * @returns {void}
 */
function pintar_cobro_actual() {
  const actual = cobro_actual;
  if (!actual) {
    return;
  }
  const sin_vencimiento = es_sin_vencimiento(actual);
  const terminada = sin_vencimiento && escucha_sin_vencimiento_terminada;
  let cuenta = "";
  if (sin_vencimiento) {
    cuenta = "Sin vencimiento";
  } else {
    const segundos = restante(actual, diferencia_cuenta, Date.now() / 1000);
    cuenta = segundos == null ? "" : formato(segundos);
  }
  const datos = {
    monto: actual.monto,
    concepto: typeof actual.concepto === "string" ? actual.concepto : "",
    cuenta,
    pendiente: terminada ? false : actual.estado === "pendiente",
    aviso_fin_escucha: terminada ? AVISO_FIN_ESCUCHA : "",
    cancelando: estado.accion_en_curso === "cancelando",
    mensaje_cancelar,
  };
  if (actual.canal === "celular") {
    mostrar_cobro_en_espera({
      ...datos,
      celular_ultimos4: actual.celular_ultimos4,
      enlace_url: actual.enlace_url,
      whatsapp: actual.whatsapp,
      pidiendo_enlace: estado.accion_en_curso === "pidiendo_enlace",
      mensaje_enlace,
    });
  } else {
    mostrar_qr({
      ...datos,
      qr_imagen: typeof actual.qr_imagen === "string" ? actual.qr_imagen : "",
    });
  }
}

/**
 * Cierra una sola vez la escucha de 24 h de un QR sin vencimiento
 * (spec 004, RF-022, RF-023).
 *
 * La bandera se marca antes de cerrar el canal: ese cierre vuelve a llamar a fin.
 *
 * @returns {void}
 */
function terminar_escucha_sin_vencimiento() {
  if (escucha_sin_vencimiento_terminada) {
    return;
  }
  escucha_sin_vencimiento_terminada = true;
  parar_cuenta();
  escuchas.cerrar_en_pantalla();
  if (estado.vista === "qr") {
    pintar_cobro_actual();
    return;
  }
  if (estado.vista === "pago_recibido") {
    fijar_mostrar_qr(false);
  }
}

/**
 * @param {object} cobro
 * @returns {boolean}
 */
function tiene_pagos(cobro) {
  return Array.isArray(cobro.pagos) && cobro.pagos.length > 0;
}

/**
 * Fija el desfase al recibir el cobro. Recalcularlo en cada tick dejaría la cuenta quieta
 * (spec 002, RF-018, RF-019, DP-8).
 *
 * @param {{ qr_imagen?: string, monto?: number | null, concepto?: string, expira_en: number, hora_servidor?: number | null }} cobro
 * @returns {void}
 */
function empezar_cuenta(cobro) {
  parar_cuenta();
  escucha_sin_vencimiento_terminada = false;
  cobro_actual = cobro;
  diferencia_cuenta = desfase(cobro, Date.now() / 1000);
  fijar_mensaje_descarga("");
  const pintar = () => {
    const actual = cobro_actual;
    if (!actual) {
      return;
    }
    const ahora = Date.now() / 1000;
    if (es_sin_vencimiento(actual)) {
      // null < 1 es true en JS: la ventana decide, no expira_en (spec 004, QT-2, QP-4).
      if (restante_ventana(actual, diferencia_cuenta, ahora) < 1) {
        terminar_escucha_sin_vencimiento();
        return;
      }
      if (estado.vista === "qr") {
        pintar_cobro_actual();
      }
      if (estado.vista === "pago_recibido") {
        fijar_mostrar_qr(puede_reabrir_qr(actual, diferencia_cuenta, ahora));
      }
      return;
    }
    const segundos = restante(actual, diferencia_cuenta, ahora);
    // 0:00 es lo que se ve cuando queda menos de un segundo (RF-035, RF-071).
    if (segundos < 1 && estado.qr_reabierto && ultimo_pago) {
      estado.qr_reabierto = false;
      estado.vista = "pago_recibido";
      pintar_pagado(actual, ultimo_pago, false);
      return;
    }
    if (segundos < 1 && !tiene_pagos(actual) && estado.vista === "qr") {
      parar_cuenta();
      estado.vista = "qr_vencido";
      mostrar_vencido(actual, true);
      return;
    }
    if (estado.vista === "qr") {
      pintar_cobro_actual();
    }
    if (estado.vista === "pago_recibido") {
      fijar_mostrar_qr(
        actual.canal !== "celular" && puede_reabrir_qr(actual, diferencia_cuenta, ahora),
      );
    }
  };
  pintar();
  cuenta_id = window.setInterval(pintar, 250);
}

/**
 * Muestra un cobro recuperado sin sonar (spec 002, RF-052, RF-053).
 *
 * @param {object} cobro
 * @returns {void}
 */
function mostrar_cobro_recuperado(cobro) {
  mostrar_reconectando(false);
  if (cobro.estado === "cancelado") {
    volver_al_teclado();
    return;
  }
  const pagos = Array.isArray(cobro.pagos) ? cobro.pagos : [];
  estado.en_pantalla = cobro.id;
  if (pagos.length > 0) {
    const pago = pagos[pagos.length - 1];
    ultimo_pago = pago;
    estado.vista = "pago_recibido";
    empezar_cuenta(cobro);
    const ahora = Date.now() / 1000;
    pintar_pagado(cobro, pago, puede_reabrir_qr(cobro, diferencia_cuenta, ahora));
    return;
  }
  if (cobro.estado === "vencido") {
    cobro_actual = cobro;
    estado.vista = "qr_vencido";
    mostrar_vencido(cobro, true);
    return;
  }
  estado.vista = "qr";
  empezar_cuenta(cobro);
}

/**
 * Avisa el resultado del intento más reciente, aunque dos pagos lleguen juntos, y
 * anuncia el monto del pago si su sonido sí se reprodujo (spec 002, RF-054; spec 005,
 * RF-041, RF-050).
 *
 * @param {{ monto_recibido: number }} [pago] sin pago cuando el toque repite el sonido
 * @returns {void}
 */
function avisar_con_sonido(pago) {
  const intento = sonar();
  ultimo_intento_sonoro = intento;
  void intento.then((iniciado) => {
    // El sonido repetido por el toque no trae pago: lo ya mostrado no se anuncia (RF-050).
    if (iniciado && pago) {
      anunciar(Math.round(Number(pago.monto_recibido) * 100));
    }
    if (intento === ultimo_intento_sonoro) {
      sonido_pendiente = !iniciado;
      mostrar_activar_sonido(sonido_pendiente);
    }
  });
}

/** Prepara el desbloqueo para el siguiente toque (spec 002, RF-054). */
function preparar_desbloqueo() {
  desbloqueo_pendiente = true;
}

/**
 * Inicia play desde el gesto para que el navegador lo permita (spec 002, RF-054, RF-055).
 *
 * @param {MouseEvent} evento
 * @returns {void}
 */
function activar_sonido_al_tocar(evento) {
  if (!evento.isTrusted || (!desbloqueo_pendiente && !sonido_pendiente)) {
    return;
  }
  desbloqueo_pendiente = false;
  estado.sonido_desbloqueado = true;
  escuchas.fijar_sin_sonido(false);
  if (sonido_pendiente) {
    sonido_pendiente = false;
    // Este toque también es el único gesto que deja hablar después en Safari (R-9).
    desbloquear_voz();
    avisar_con_sonido();
    return;
  }
  mostrar_activar_sonido(false);
  void desbloquear();
}

/**
 * Al abrir la página, recupera los cobros guardados en este celular
 * (spec 002, RF-051, RF-052, RF-056, RF-057, RF-076).
 *
 * @param {{ cobro_id: string, consulta: ReturnType<typeof ver_cobro> }} [apertura]
 * @returns {void}
 */
function recuperar(apertura) {
  const recordado = leer();
  if (!recordado || (!recordado.en_pantalla && recordado.anteriores.length === 0)) {
    return;
  }
  preparar_desbloqueo();
  escuchas.fijar_sin_sonido(true);
  if (recordado.en_pantalla) {
    estado.vista = "recuperando";
    mostrar_recuperando();
  }
  escuchas.recuperar(recordado, apertura);
}

/**
 * Registra el trabajador para que la web instalada tome la versión nueva.
 * Si el navegador no lo tiene, o el registro falla, el cobro sigue igual
 * (spec 005, RF-004).
 *
 * @returns {Promise<ServiceWorkerRegistration | null> | null}
 */
function registrar_trabajador() {
  const trabajador = navigator.serviceWorker;
  if (!trabajador || typeof trabajador.register !== "function") {
    return null;
  }
  try {
    return trabajador.register("/sw.js", {
      scope: "/",
      updateViaCache: "none",
    }).catch(() => null);
  } catch {
    return null;
  }
}

/**
 * Abre vistas demo/mock sin backend (issues #30,#39,#40,#93,#127,#129).
 *
 * @param {MouseEvent} evento
 * @returns {void}
 */
function al_click_demo(evento) {
  const objetivo = evento.target;
  if (!(objetivo instanceof Element)) {
    return;
  }
  const boton = objetivo.closest("button[data-prueba]");
  if (!(boton instanceof HTMLButtonElement)) {
    return;
  }
  const prueba = boton.getAttribute("data-prueba") ?? "";
  if (prueba === "panel-mas") {
    return;
  }
  if (boton.closest("#navegacion-panel")) {
    abrir_mas(false);
  }
  if (prueba === "demo-volver" || prueba === "demo-ir-cobro") {
    volver_al_teclado();
    actualizar_panel("cobrar");
    return;
  }
  const mapa = {
    "panel-inicio": "inicio",
    "demo-historial": "historial",
    "demo-ir-historial": "historial",
    "demo-cuentas": "cuentas",
    "demo-cupones": "cupones",
    "demo-premium": "premium",
    "demo-chatbot": "chatbot",
  };
  const nombre = mapa[prueba];
  if (nombre) {
    mostrar_demo(nombre);
    actualizar_panel(nombre);
    return;
  }
  manejar_accion_demo(prueba);
}

/** Actualiza el elemento activo y la ruta visible del panel. */
function actualizar_panel(vista) {
  const destinos = {
    inicio: ["panel-inicio", "Inicio"],
    cobrar: ["demo-ir-cobro", "Cobrar"],
    historial: ["demo-historial", "Historial"],
    cuentas: ["demo-cuentas", "Cuentas"],
    cupones: ["demo-cupones", "Cupones"],
    premium: ["demo-premium", "Premium"],
    chatbot: ["demo-chatbot", "Asistente"],
  };
  const [prueba_activa, etiqueta] = destinos[vista] ?? destinos.cobrar;
  const navegacion = document.getElementById("navegacion-panel");
  if (navegacion) {
    for (const boton of navegacion.querySelectorAll("[data-prueba]")) {
      const activo = boton.getAttribute("data-prueba") === prueba_activa;
      boton.classList.toggle("activo", activo);
      if (activo) {
        boton.setAttribute("aria-current", "page");
      } else {
        boton.removeAttribute("aria-current");
      }
    }
  }
  const migas = document.getElementById("breadcrumb");
  if (migas) {
    poner(migas, etiqueta);
  }
  const mas = document.querySelector('[data-prueba="panel-mas"]');
  mas?.classList.toggle(
    "activo",
    document.querySelector("#mas-secciones [aria-current]") !== null,
  );
}

/**
 * Abre o cierra Más: en el celular reúne las secciones que no caben en la barra.
 *
 * @param {boolean} abierto
 * @returns {void}
 */
function abrir_mas(abierto) {
  document.querySelector('[data-prueba="panel-mas"]')?.setAttribute("aria-expanded", String(abierto));
}

/** Enlaza el botón Más, la tecla Escape y el toque fuera del menú. */
function conectar_mas() {
  const mas = document.querySelector('[data-prueba="panel-mas"]');
  if (!(mas instanceof HTMLButtonElement)) {
    return;
  }
  mas.addEventListener("click", () => {
    abrir_mas(mas.getAttribute("aria-expanded") !== "true");
  });
  document.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape" && mas.getAttribute("aria-expanded") === "true") {
      // Escape solo cierra Más: no limpia el teclado ni cambia de vista.
      evento.stopImmediatePropagation();
      abrir_mas(false);
      mas.focus();
    }
  }, true);
  document.addEventListener("click", (evento) => {
    if (evento.target instanceof Element && !evento.target.closest("#navegacion-panel")) {
      abrir_mas(false);
    }
  });
}

/** Actualiza los filtros sobre los movimientos ficticios ya renderizados. */
function actualizar_historial_demo(filtro) {
  const botones = document.querySelectorAll('button[data-prueba^="demo-historial-filtro-"]');
  if (filtro) {
    for (const boton of botones) {
      boton.setAttribute(
        "aria-pressed",
        boton.getAttribute("data-prueba") === `demo-historial-filtro-${filtro}` ? "true" : "false",
      );
    }
  }
  const seleccionado = document.querySelector(
    'button[data-prueba^="demo-historial-filtro-"][aria-pressed="true"]',
  );
  const estado = seleccionado?.getAttribute("data-prueba")?.replace(
    "demo-historial-filtro-",
    "",
  ) ?? "todos";
  const campo = document.querySelector('[data-prueba="demo-historial-busqueda"]');
  const consulta = campo instanceof HTMLInputElement ? campo.value.trim().toLocaleLowerCase() : "";
  let cantidad = 0;
  for (const movimiento of document.querySelectorAll('[data-prueba="demo-movimiento"]')) {
    const coincide_estado = estado === "todos" || movimiento.getAttribute("data-estado") === estado;
    const coincide_texto = !consulta || movimiento.textContent.toLocaleLowerCase().includes(consulta);
    movimiento.hidden = !(coincide_estado && coincide_texto);
    cantidad += Number(!movimiento.hidden);
  }
  const resultados = document.querySelector('[data-prueba="demo-historial-resultados"]');
  if (resultados instanceof HTMLElement) {
    const frase = cantidad === 1
      ? "Mostrando {cantidad} movimiento de ejemplo."
      : "Mostrando {cantidad} movimientos de ejemplo.";
    poner(resultados, frase, { cantidad });
  }
  const vacio = document.querySelector('[data-prueba="demo-historial-vacio"]');
  if (vacio instanceof HTMLElement) {
    vacio.hidden = cantidad !== 0;
    poner(vacio, "Sin resultados de ejemplo para estos filtros.");
  }
}

/**
 * Interacciones locales para pantallas demo/mock.
 *
 * @param {string} prueba
 * @returns {void}
 */
function manejar_accion_demo(prueba) {
  if (prueba === "demo-cuenta-principal" || prueba === "demo-cuenta-sucursal") {
    const estado = document.querySelector('[data-prueba="demo-cuentas-estado"]');
    const cuenta = prueba === "demo-cuenta-principal" ? "Cuenta principal" : "Cuenta sucursal";
    if (estado instanceof HTMLElement) {
      enlazar(estado, () =>
        t("Demo: {cuenta} seleccionada; los cobros reales no cambian.", { cuenta: t(cuenta) }),
      );
    }
    for (const boton of document.querySelectorAll('button[data-prueba^="demo-cuenta-"]')) {
      boton.setAttribute("aria-pressed", boton.getAttribute("data-prueba") === prueba ? "true" : "false");
    }
    return;
  }
  if (prueba.startsWith("demo-historial-filtro-")) {
    actualizar_historial_demo(prueba.replace("demo-historial-filtro-", ""));
    return;
  }
  if (prueba === "demo-historial-buscar") {
    actualizar_historial_demo("");
    return;
  }
  if (prueba === "demo-historial-limpiar") {
    const campo = document.querySelector('[data-prueba="demo-historial-busqueda"]');
    if (campo instanceof HTMLInputElement) {
      campo.value = "";
    }
    actualizar_historial_demo("");
    return;
  }
  if (prueba === "demo-cupon-mostrar") {
    const estado = document.querySelector('[data-prueba="demo-cupon-estado"]');
    if (estado instanceof HTMLElement) {
      poner(
        estado,
        "Enlace ficticio: https://pago-facil.demo/cupon/demo. No está publicado ni asociado a pagos reales.",
      );
    }
    return;
  }
  if (prueba === "demo-premium-cta") {
    const estado = document.querySelector('[data-prueba="demo-premium-estado"]');
    if (estado instanceof HTMLElement) {
      poner(estado, "Demostración: no se inició compra, cobro ni suscripción.");
    }
    return;
  }
  if (prueba === "demo-chat-enviar") {
    const entrada = document.querySelector('[data-prueba="demo-chat-texto"]');
    const log = document.querySelector('[data-prueba="demo-chat-log"]');
    const validacion = document.querySelector('[data-prueba="demo-chat-validacion"]');
    const estado = document.querySelector('[data-prueba="demo-chat-estado"]');
    if (!(entrada instanceof HTMLInputElement) || !(log instanceof HTMLElement)) return;
    const texto = entrada.value.trim();
    if (!texto) {
      if (validacion instanceof HTMLElement) {
        poner(validacion, "Escribe un mensaje para probar la interacción local.");
        validacion.hidden = false;
      }
      return;
    }
    if (validacion instanceof HTMLElement) {
      poner(validacion, "");
      validacion.hidden = true;
    }
    const mensaje = document.createElement("p");
    mensaje.className = "demo-chat-mensaje";
    poner(mensaje, "Tú: {texto}", { texto });
    const respuesta = document.createElement("p");
    respuesta.className = "demo-chat-mensaje demo-chat-respuesta";
    poner(respuesta, "Respuesta ilustrativa: no se envió a una IA ni se guardó.");
    log.append(mensaje, respuesta);
    log.scrollTop = log.scrollHeight;
    entrada.value = "";
    if (estado instanceof HTMLElement) {
      poner(estado, "Mensaje mostrado solo en esta pantalla de demostración.");
    }
  }
}

/**
 * Avisa en todas las vistas cuando no hay conexión (issue #41).
 *
 * @returns {void}
 */
function avisar_sin_conexion() {
  const aviso = document.querySelector('[data-prueba="estado-conexion"]');
  if (aviso instanceof HTMLElement) {
    poner(aviso, "Sin conexión. La página intentará reconectarse cuando vuelva internet.");
    aviso.hidden = false;
  }
}

/**
 * Quita el aviso de sin conexión cuando vuelve internet (issue #41).
 *
 * @returns {void}
 */
function limpiar_sin_conexion() {
  const aviso = document.querySelector('[data-prueba="estado-conexion"]');
  if (aviso instanceof HTMLElement) {
    poner(aviso, "");
    aviso.hidden = true;
  }
  if (estado.vista !== "teclado") {
    return;
  }
  if (estado.mensaje !== "Sin conexión. Revisa tu internet.") {
    return;
  }
  estado.mensaje = "";
  mostrar_teclado(estado);
}

export { servidor };
