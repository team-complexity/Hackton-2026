/**
 * Nombre y descarga local del PNG del QR (spec 004, RF-026, RF-027, DP-6).
 */

const MENSAJE_ERROR = "No se pudo descargar el QR. Intenta de nuevo.";
const TOPE_CONCEPTO = 30;

/**
 * Deja el concepto en minúsculas, sin acentos ni símbolos (spec 004, RF-026, RF-043).
 *
 * @param {string} texto
 * @returns {string}
 */
function sanear_concepto(texto) {
  const plano = texto.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  const con_guiones = plano.replace(/[^a-z0-9]/g, "-").replace(/-+/g, "-");
  const recortado = con_guiones.replace(/^-+|-+$/g, "");
  return recortado.slice(0, TOPE_CONCEPTO).replace(/-+$/g, "");
}

/**
 * @param {number | null | undefined} monto
 * @returns {string}
 */
function parte_monto(monto) {
  if (monto === null) {
    return "monto-libre";
  }
  if (typeof monto === "number" && Number.isFinite(monto)) {
    return monto.toFixed(2).replace(".", "-");
  }
  return "";
}

/**
 * Arma `pago-facil-<monto-o-libre>-<concepto>.png` (spec 004, RF-026, DP-6).
 *
 * Sin monto finito ni concepto aprovechable, el nombre es `pago-facil-qr.png`.
 *
 * @param {{ monto?: number | null, concepto?: string } | null | undefined} cobro
 * @returns {string}
 */
export function nombre_archivo_qr(cobro) {
  const datos = cobro && typeof cobro === "object" ? cobro : {};
  const monto = parte_monto(datos.monto);
  const concepto = sanear_concepto(typeof datos.concepto === "string" ? datos.concepto : "");
  if (monto === "" && concepto === "") {
    return "pago-facil-qr.png";
  }
  const trozos = ["pago-facil"];
  if (monto !== "") {
    trozos.push(monto);
  }
  if (concepto !== "") {
    trozos.push(concepto);
  }
  return `${trozos.join("-")}.png`;
}

/**
 * Guarda el PNG que ya tiene la pantalla, sin pedir nada al servidor
 * (spec 004, RF-026, RF-027, DP-6).
 *
 * @param {string} qr_imagen
 * @param {{ monto?: number | null, concepto?: string }} cobro
 * @returns {{ ok: true, nombre: string } | { ok: false, mensaje: string }}
 */
export function descargar_qr(qr_imagen, cobro) {
  try {
    if (typeof qr_imagen !== "string" || qr_imagen === "") {
      return { ok: false, mensaje: MENSAJE_ERROR };
    }
    const binario = atob(qr_imagen);
    const bytes = Uint8Array.from(binario, (caracter) => caracter.charCodeAt(0));
    const blob = new Blob([bytes], { type: "image/png" });
    const url = URL.createObjectURL(blob);
    const nombre = nombre_archivo_qr(cobro);
    const enlace = document.createElement("a");
    enlace.href = url;
    enlace.download = nombre;
    // WebKit no guarda el archivo si el enlace no está en el documento (DP-6).
    document.body.append(enlace);
    enlace.click();
    enlace.remove();
    // Revocar en el acto cancela la descarga: el navegador aún lee el blob (DP-6).
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    return { ok: true, nombre };
  } catch {
    return { ok: false, mensaje: MENSAJE_ERROR };
  }
}
