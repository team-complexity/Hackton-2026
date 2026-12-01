import { mandar_suscripcion, pedir_llave, pedir_prueba } from "./servidor.js";

const CLAVE = "pago_facil_dispositivo";
const DISPOSITIVO_VALIDO = /^[A-Za-z0-9_-]{43}$/;
const PASOS_IPHONE = 'Para recibir avisos, toca Compartir y luego "Agregar a pantalla de inicio"';
const SIN_SOPORTE = "En este navegador solo te avisamos con la página abierta";
const BLOQUEADOS =
  "Los avisos están bloqueados. Actívalos en los ajustes del navegador para PAGO FÁCIL";
const EXPLICACION = "Para enterarte de tus pagos aunque la pantalla esté bloqueada";
const ACTIVADOS = "Avisos de pago activados";
const ERROR_ACTIVAR = "No se pudieron activar los avisos. Intenta de nuevo.";

/**
 * Conserva un identificador aleatorio por almacenamiento del navegador (spec 005, RF-051).
 *
 * @returns {string | null}
 */
export function identificar_dispositivo() {
  try {
    const guardado = localStorage.getItem(CLAVE);
    if (guardado !== null && DISPOSITIVO_VALIDO.test(guardado)) {
      return guardado;
    }
    const bytes = crypto.getRandomValues(new Uint8Array(32));
    const dispositivo = btoa(String.fromCharCode(...bytes))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
    localStorage.setItem(CLAVE, dispositivo);
    return dispositivo;
  } catch {
    return null;
  }
}

/**
 * Convierte la llave pública base64url a los bytes de PushManager (spec 005, RF-008).
 *
 * @param {string} publica
 * @returns {Uint8Array}
 */
function llave_para_suscribirse(publica) {
  const base64 = publica.replace(/-/g, "+").replace(/_/g, "/");
  const rellena = base64.padEnd(Math.ceil(base64.length / 4) * 4, "=");
  return Uint8Array.from(atob(rellena), (caracter) => caracter.charCodeAt(0));
}

/**
 * Confirma la suscripción guardada o crea otra si el navegador la retiró
 * (spec 005, RF-008, RF-012, QP-3).
 *
 * @param {string} dispositivo
 * @param {Promise<ServiceWorkerRegistration | null> | null} registro
 * @returns {Promise<boolean>}
 */
async function confirmar_suscripcion(dispositivo, registro) {
  if (!(await registro)) {
    return false;
  }
  const { pushManager } = await navigator.serviceWorker.ready;
  let suscripcion = await pushManager.getSubscription();
  if (!suscripcion) {
    const { llave_publica } = await pedir_llave();
    if (!llave_publica) {
      return false;
    }
    suscripcion = await pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: llave_para_suscribirse(llave_publica),
    });
  }
  const resultado = await mandar_suscripcion(dispositivo, suscripcion);
  return resultado.activo === true;
}

/**
 * Conecta el apartado y renueva la suscripción concedida sin pedir permiso al cargar
 * (spec 005, RF-006 a RF-016, QP-3).
 *
 * @param {HTMLElement | null} apartado
 * @param {string | null} dispositivo
 * @param {Promise<ServiceWorkerRegistration | null> | null} registro
 * @returns {void}
 */
export function iniciar_avisos(apartado, dispositivo, registro) {
  if (!apartado) {
    return;
  }
  const informacion = apartado.querySelector('[data-prueba="estado-avisos"]');
  const mensaje = apartado.querySelector('[data-prueba="mensaje-avisos"]');
  const activar = apartado.querySelector('[data-prueba="activar-avisos"]');
  const probar = apartado.querySelector('[data-prueba="probar-aviso"]');

  function mostrar_estado(texto, accion) {
    informacion.textContent = texto;
    activar.hidden = accion !== activar;
    probar.hidden = accion !== probar;
  }

  if (/iPhone|iPad|iPod/.test(navigator.userAgent) && navigator.standalone === false) {
    mostrar_estado(PASOS_IPHONE);
    return;
  }
  if (!dispositivo || !navigator.serviceWorker ||
      typeof PushManager !== "function" || typeof Notification !== "function") {
    mostrar_estado(SIN_SOPORTE);
    return;
  }
  if (Notification.permission === "denied") {
    mostrar_estado(BLOQUEADOS);
    return;
  }

  async function activar_avisos(por_toque) {
    activar.disabled = true;
    mensaje.textContent = "";
    try {
      let permiso = Notification.permission;
      if (por_toque && permiso === "default") {
        permiso = await Notification.requestPermission();
      }
      if (permiso === "denied") {
        mostrar_estado(BLOQUEADOS);
      } else if (permiso === "granted") {
        mostrar_estado("", activar);
        if (await confirmar_suscripcion(dispositivo, registro)) {
          mostrar_estado(ACTIVADOS, probar);
        } else if (por_toque) {
          mensaje.textContent = ERROR_ACTIVAR;
        }
      }
    } catch {
      if (por_toque) {
        mensaje.textContent = ERROR_ACTIVAR;
      }
    } finally {
      activar.disabled = false;
    }
  }

  activar.addEventListener("click", () => void activar_avisos(true));
  probar.addEventListener("click", async () => {
    probar.disabled = true;
    mensaje.textContent = "";
    const resultado = await pedir_prueba(dispositivo);
    mensaje.textContent = resultado.mensaje ?? "";
    probar.disabled = false;
  });

  mostrar_estado(Notification.permission === "default" ? EXPLICACION : "", activar);
  if (Notification.permission === "granted") {
    void activar_avisos(false);
  }
}
