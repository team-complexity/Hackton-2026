/**
 * Aplica una tecla al texto del monto.
 *
 * Teclas: "0" a "9", "punto", "borrar", "+" y "×". Ignora el tercer decimal,
 * el segundo punto y el sexto dígito entero (spec 002, RF-001, RF-003, RF-004, RF-066, RF-067, RF-068).
 *
 * @param {string} texto
 * @param {string} tecla
 * @returns {string}
 */
export function aplicar_tecla(texto, tecla) {
  if (tecla === "borrar") {
    return texto.slice(0, -1);
  }
  if (tecla === "punto") {
    if (texto.includes(".")) {
      return texto;
    }
    if (texto === "") {
      return "0.";
    }
    return `${texto}.`;
  }
  if (tecla === "clear") {
    return "";
  }
  if (tecla === "+" || tecla === "×") {
    // Si ya hay un operador, se evalúa la expresión acumulada primero.
    if (texto === "" || /[\+\×]$/.test(texto)) {
      return texto;
    }
    return `${texto} ${tecla} `;
  }
  if (!/^[0-9]$/.test(tecla)) {
    return texto;
  }
  if (texto === "0") {
    return tecla;
  }
  const punto = texto.indexOf(".");
  if (punto === -1) {
    // El tope es la parte entera: "12345" + punto sí queda "12345." (RF-068).
    if (texto.length >= 5) {
      return texto;
    }
    return texto + tecla;
  }
  const decimales = texto.length - punto - 1;
  if (decimales >= 2) {
    return texto;
  }
  return texto + tecla;
}

/**
 * Evalúa una expresión de monto simple (números y +/×).
 * Retorna el número resultante o el texto actual si la expresión es inválida.
 *
 * @param {string} texto
 * @returns {Decimal|string|undefined}
 */
export function evaluar_monto(texto) {
  if (texto.trim() === "") {
    return undefined;
  }
  // Reemplazamos × por * para evaluación
  const expresion = texto.trim().replace(/×/g, "*");
  try {
    const resultado = eval(expresion);
    if (Number.isFinite(resultado)) {
      return Decimal(resultado);
    }
  } catch (e) {
    // expresión inválida, se retorna el texto original
  }
  return texto;
}

/**
 * Formatea un valor numérico para mostrar en la pantalla.
 *
 * @param {Decimal|string|undefined} valor
 * @returns {string}
 */
export function formatear_monto(valor) {
  if (valor === undefined || valor === null) {
    return "";
  }
  if (typeof valor === "number") {
    return valor.toFixed(2);
  }
  // Es un string, intenta evaluarlo o mostrarlo tal cual
  const num = Number(valor);
  if (Number.isFinite(num)) {
    return num.toFixed(2);
  }
  return String(valor);
}
