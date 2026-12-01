/**
 * Diferencia entre la hora del servidor y la del celular, en segundos.
 *
 * Sin hora_servidor vale 0 y avisa en consola (spec 002, RF-019).
 *
 * @param {{ hora_servidor?: number | null }} cobro
 * @param {number} ahora segundos Unix del celular
 * @returns {number}
 */
export function desfase(cobro, ahora) {
  if (cobro.hora_servidor == null) {
    console.warn("El cobro no trae hora_servidor; la cuenta usa el reloj del celular.");
    return 0;
  }
  return cobro.hora_servidor - ahora;
}

/**
 * Un QR sin hora de vencimiento, o con duración 0 (spec 004, RF-021).
 *
 * @param {{ expira_en?: number | null, duracion_segundos?: number }} cobro
 * @returns {boolean}
 */
export function es_sin_vencimiento(cobro) {
  return cobro.expira_en == null || cobro.duracion_segundos === 0;
}

/**
 * Segundos que le quedan al QR: expira_en menos el ahora ya corregido (spec 002, RF-018, RF-019).
 *
 * Sin vencimiento no hay cuenta: devuelve null para no tratar null como ya vencido.
 *
 * @param {{ expira_en?: number | null, duracion_segundos?: number }} cobro
 * @param {number} desfase segundos de desfase(cobro, ahora)
 * @param {number} ahora segundos Unix del celular
 * @returns {number | null}
 */
export function restante(cobro, desfase, ahora) {
  if (es_sin_vencimiento(cobro)) {
    return null;
  }
  return cobro.expira_en - (ahora + desfase);
}

/**
 * Segundos que le quedan a la ventana de escucha (spec 004, RF-022).
 *
 * @param {{ fin_ventana: number }} cobro
 * @param {number} desfase
 * @param {number} ahora
 * @returns {number}
 */
export function restante_ventana(cobro, desfase, ahora) {
  return cobro.fin_ventana - (ahora + desfase);
}

/**
 * El QR se puede volver a mostrar si aún queda al menos un segundo (spec 004, QP-4).
 *
 * @param {{ expira_en?: number | null, fin_ventana: number, duracion_segundos?: number }} cobro
 * @param {number} desfase
 * @param {number} ahora
 * @returns {boolean}
 */
export function puede_reabrir_qr(cobro, desfase, ahora) {
  if (es_sin_vencimiento(cobro)) {
    return restante_ventana(cobro, desfase, ahora) >= 1;
  }
  return restante(cobro, desfase, ahora) >= 1;
}

/**
 * Dos dígitos. Las horas de H:MM:SS no se rellenan.
 *
 * @param {number} valor
 * @returns {string}
 */
function dos_digitos(valor) {
  return valor < 10 ? `0${valor}` : String(valor);
}

/**
 * M:SS por debajo de una hora y H:MM:SS desde una hora. No baja de 0:00 (spec 004, RF-019, RF-020).
 *
 * @param {number} segundos
 * @returns {string}
 */
export function formato(segundos) {
  const enteros = Math.trunc(segundos);
  const seguro = enteros > 0 ? enteros : 0;
  const resto = seguro % 60;
  if (seguro >= 3600) {
    const horas = Math.floor(seguro / 3600);
    const minutos = Math.floor((seguro % 3600) / 60);
    return `${horas}:${dos_digitos(minutos)}:${dos_digitos(resto)}`;
  }
  const minutos = Math.floor(seguro / 60);
  return `${minutos}:${dos_digitos(resto)}`;
}
