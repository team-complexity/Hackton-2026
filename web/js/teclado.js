/**
 * Teclado de cobro: un monto o una cuenta con suma y multiplicación
 * (spec 002, RF-001; spec 004, RF-028, RF-029).
 *
 * Los centavos se calculan con BigInt. Number perdería 0.1 + 0.2 y el redondeo.
 */

const SEPARADOR_MAS = " + ";
const SEPARADOR_POR = " × ";
const TOPE_OPERANDOS = 20;
const TOPE_CENTAVOS = 99_999_999n;

/**
 * @param {string} expresion
 * @returns {boolean}
 */
function termina_en_operador(expresion) {
  return expresion.endsWith(SEPARADOR_MAS) || expresion.endsWith(SEPARADOR_POR);
}

/**
 * Separa el operando que se está escribiendo del resto de la cuenta.
 *
 * @param {string} expresion
 * @returns {{ base: string, operador: string, actual: string }}
 */
function separar(expresion) {
  if (termina_en_operador(expresion)) {
    return {
      base: expresion.slice(0, -3),
      operador: expresion.slice(-3),
      actual: "",
    };
  }
  const indice_mas = expresion.lastIndexOf(SEPARADOR_MAS);
  const indice_por = expresion.lastIndexOf(SEPARADOR_POR);
  const indice = Math.max(indice_mas, indice_por);
  if (indice === -1) {
    return { base: "", operador: "", actual: expresion };
  }
  return {
    base: expresion.slice(0, indice),
    operador: expresion.slice(indice, indice + 3),
    actual: expresion.slice(indice + 3),
  };
}

/**
 * @param {string} expresion
 * @returns {number}
 */
function contar_operandos(expresion) {
  const cuerpo = termina_en_operador(expresion) ? expresion.slice(0, -3) : expresion;
  if (cuerpo === "") {
    return 0;
  }
  let cantidad = 1;
  for (let indice = 0; indice < cuerpo.length; indice += 1) {
    const es_mas = cuerpo.startsWith(SEPARADOR_MAS, indice);
    const es_por = cuerpo.startsWith(SEPARADOR_POR, indice);
    if (es_mas || es_por) {
      cantidad += 1;
      indice += 2;
    }
  }
  return cantidad;
}

/**
 * Reglas de un solo operando (spec 002, RF-003, RF-004, RF-066, RF-067, RF-068).
 *
 * @param {string} texto
 * @param {string} tecla
 * @returns {string}
 */
function aplicar_a_operando(texto, tecla) {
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
 * @param {string} expresion
 * @param {string} tecla
 * @returns {string}
 */
function aplicar_operador(expresion, tecla) {
  const separador = tecla === "mas" ? SEPARADOR_MAS : SEPARADOR_POR;
  if (expresion === "") {
    return "";
  }
  if (termina_en_operador(expresion)) {
    return expresion.slice(0, -3) + separador;
  }
  // 20 operandos ya cerrados: otro + o × no entra (spec 004, RF-046).
  if (contar_operandos(expresion) >= TOPE_OPERANDOS) {
    return expresion;
  }
  const sin_punto = expresion.endsWith(".") ? expresion.slice(0, -1) : expresion;
  return sin_punto + separador;
}

/**
 * @param {string} expresion
 * @returns {string}
 */
function borrar(expresion) {
  if (termina_en_operador(expresion)) {
    return expresion.slice(0, -3);
  }
  return expresion.slice(0, -1);
}

/**
 * Aplica una tecla a la expresión del cobro (spec 004, RF-028, RF-030, RF-033 a RF-036).
 *
 * Teclas: "0" a "9", "punto", "borrar", "mas", "por" y "limpiar".
 *
 * @param {string} expresion
 * @param {string} tecla
 * @returns {string}
 */
export function aplicar_tecla(expresion, tecla) {
  if (tecla === "limpiar") {
    return "";
  }
  if (tecla === "mas" || tecla === "por") {
    return aplicar_operador(expresion, tecla);
  }
  if (tecla === "borrar") {
    return borrar(expresion);
  }
  const partes = separar(expresion);
  const actual = aplicar_a_operando(partes.actual, tecla);
  if (!partes.operador) {
    return actual;
  }
  return partes.base + partes.operador + actual;
}

/**
 * @param {string} texto
 * @returns {{ entero: bigint, escala: number }}
 */
function parsear_operando(texto) {
  let limpio = texto;
  if (limpio.endsWith(".")) {
    limpio = limpio.slice(0, -1);
  }
  if (!/^\d+(\.\d+)?$/.test(limpio)) {
    return { entero: 0n, escala: 0 };
  }
  const punto = limpio.indexOf(".");
  if (punto === -1) {
    return { entero: BigInt(limpio), escala: 0 };
  }
  const fraccion = limpio.slice(punto + 1);
  const digitos = limpio.slice(0, punto) + fraccion;
  return { entero: BigInt(digitos), escala: fraccion.length };
}

/**
 * @param {bigint} entero
 * @param {number} escala
 * @param {number} destino
 * @returns {bigint}
 */
function llevar_a_escala(entero, escala, destino) {
  if (escala === destino) {
    return entero;
  }
  if (escala < destino) {
    return entero * 10n ** BigInt(destino - escala);
  }
  return entero / 10n ** BigInt(escala - destino);
}

/**
 * Mitad hacia arriba al bajar a centavos. Los montos del teclado no son negativos.
 *
 * @param {bigint} entero
 * @param {number} escala
 * @returns {bigint}
 */
function redondear_a_centavos(entero, escala) {
  if (escala <= 2) {
    return llevar_a_escala(entero, escala, 2);
  }
  const divisor = 10n ** BigInt(escala - 2);
  const cociente = entero / divisor;
  const residuo = entero % divisor;
  const umbral = 5n * 10n ** BigInt(escala - 3);
  if (residuo >= umbral) {
    return cociente + 1n;
  }
  return cociente;
}

/**
 * @param {string[]} operandos
 * @param {string[]} operadores
 * @returns {bigint}
 */
function centavos_de(operandos, operadores) {
  const terminos = [];
  let actual = parsear_operando(operandos[0] ?? "");
  for (let indice = 0; indice < operadores.length; indice += 1) {
    const siguiente = parsear_operando(operandos[indice + 1] ?? "");
    if (operadores[indice] === "×") {
      actual = {
        entero: actual.entero * siguiente.entero,
        escala: actual.escala + siguiente.escala,
      };
    } else {
      terminos.push(actual);
      actual = siguiente;
    }
  }
  terminos.push(actual);
  let escala = 0;
  for (const termino of terminos) {
    if (termino.escala > escala) {
      escala = termino.escala;
    }
  }
  let suma = 0n;
  for (const termino of terminos) {
    suma += llevar_a_escala(termino.entero, termino.escala, escala);
  }
  return redondear_a_centavos(suma, escala);
}

/**
 * @param {string} expresion
 * @returns {{ operandos: string[], operadores: string[] }}
 */
function tokenizar(expresion) {
  const operandos = [];
  const operadores = [];
  let actual = "";
  for (let indice = 0; indice < expresion.length; indice += 1) {
    if (expresion.startsWith(SEPARADOR_MAS, indice)) {
      operandos.push(actual);
      operadores.push("+");
      actual = "";
      indice += 2;
      continue;
    }
    if (expresion.startsWith(SEPARADOR_POR, indice)) {
      operandos.push(actual);
      operadores.push("×");
      actual = "";
      indice += 2;
      continue;
    }
    actual += expresion[indice];
  }
  operandos.push(actual);
  return { operandos, operadores };
}

/**
 * @param {bigint} centavos
 * @returns {string}
 */
function texto_dinero(centavos) {
  const enteros = centavos / 100n;
  const decimales = (centavos % 100n).toString().padStart(2, "0");
  return `$${enteros.toString()}.${decimales}`;
}

/**
 * El cuerpo del cobro pide un número. Los centavos ya vienen redondeados.
 *
 * @param {bigint} centavos
 * @returns {number}
 */
function a_numero(centavos) {
  return Number(texto_dinero(centavos).slice(1));
}

/**
 * Evalúa la expresión canónica (spec 004, RF-029, RF-031, RF-032, RF-047).
 *
 * @param {string} expresion
 * @returns {{
 *   tiene_operadores: boolean,
 *   incompleta: boolean,
 *   desbordado: boolean,
 *   total_centavos: bigint | null,
 *   texto_total: string,
 *   monto_envio: number | null,
 * }}
 */
export function evaluar_expresion(expresion) {
  const tiene_operadores =
    expresion.includes(SEPARADOR_MAS) || expresion.includes(SEPARADOR_POR);
  const incompleta = termina_en_operador(expresion);
  if (expresion === "") {
    return {
      tiene_operadores: false,
      incompleta: false,
      desbordado: false,
      total_centavos: null,
      texto_total: "",
      monto_envio: null,
    };
  }
  const cuerpo = incompleta ? expresion.slice(0, -3) : expresion;
  const { operandos, operadores } = tokenizar(cuerpo);
  const centavos = centavos_de(operandos, operadores);
  if (centavos > TOPE_CENTAVOS) {
    return {
      tiene_operadores,
      incompleta,
      desbordado: true,
      total_centavos: null,
      texto_total: "El total es demasiado grande",
      monto_envio: null,
    };
  }
  return {
    tiene_operadores,
    incompleta,
    desbordado: false,
    total_centavos: centavos,
    texto_total: texto_dinero(centavos),
    monto_envio: incompleta ? null : a_numero(centavos),
  };
}

/**
 * Cobrar solo con un total mayor a 0 ya cerrado (spec 002, RF-006; spec 004, RF-037).
 *
 * @param {string} expresion
 * @returns {boolean}
 */
export function cobrar_activo(expresion) {
  if (expresion === "") {
    return false;
  }
  const resultado = evaluar_expresion(expresion);
  return (
    !resultado.incompleta &&
    !resultado.desbordado &&
    resultado.total_centavos !== null &&
    resultado.total_centavos > 0n
  );
}

/**
 * Monto libre solo sin operadores y con valor 0 (spec 002, RF-065; spec 004, RF-038).
 *
 * @param {string} expresion
 * @returns {boolean}
 */
export function monto_libre_activo(expresion) {
  if (expresion.includes(SEPARADOR_MAS) || expresion.includes(SEPARADOR_POR)) {
    return false;
  }
  if (expresion === "") {
    return true;
  }
  return evaluar_expresion(expresion).monto_envio === 0;
}
