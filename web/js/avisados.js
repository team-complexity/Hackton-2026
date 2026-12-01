/** Cuántos cobros guarda la marca; los más viejos se olvidan primero. */
const MAXIMO_DE_COBROS = 100;

/**
 * Lleva, por cobro, el número de pago más alto ya mostrado (spec 002, RF-029, RF-053, RF-075).
 * Con un almacén, la marca sobrevive a cerrar la página (spec 005, TK-15).
 */
export class Avisados {
  /**
   * @param {{ leer: () => Map<string, number>, guardar: (marcas: Map<string, number>) => void }}
   *   [almacen]
   */
  constructor(almacen) {
    this._almacen = almacen ?? null;
    /** @type {Map<string, number>} */
    this._ultimo = almacen ? almacen.leer() : new Map();
  }

  /**
   * Pagos con numero mayor al último avisado, sin mover la marca (spec 002, RF-075).
   *
   * @param {{ id: string, pagos?: { numero: number }[] }} cobro
   * @returns {{ numero: number }[]}
   */
  sin_avisar(cobro) {
    const ultimo = this._ultimo.get(cobro.id) ?? 0;
    const pagos = Array.isArray(cobro.pagos) ? cobro.pagos : [];
    return pagos.filter((pago) => pago.numero > ultimo);
  }

  /**
   * Pagos con numero mayor al último avisado, en el orden del cobro, y sube esa marca
   * (spec 002, RF-029).
   *
   * @param {{ id: string, pagos?: { numero: number }[] }} cobro
   * @returns {{ numero: number }[]}
   */
  nuevos(cobro) {
    const ultimo = this._ultimo.get(cobro.id) ?? 0;
    const frescos = this.sin_avisar(cobro);
    let maximo = ultimo;
    for (const pago of frescos) {
      if (pago.numero > maximo) {
        maximo = pago.numero;
      }
    }
    if (maximo > ultimo) {
      this._fijar(cobro.id, maximo);
    }
    return frescos;
  }

  /**
   * Fija el último avisado en numero_de_pagos, sin devolver los pagos
   * (spec 002, RF-053, RF-075).
   *
   * @param {{ id: string, numero_de_pagos: number }} cobro
   * @returns {void}
   */
  marcar_todos(cobro) {
    this._fijar(cobro.id, cobro.numero_de_pagos);
  }

  /**
   * @param {string} id
   * @param {number} numero
   * @returns {void}
   */
  _fijar(id, numero) {
    this._ultimo.delete(id);
    this._ultimo.set(id, numero);
    for (const viejo of this._ultimo.keys()) {
      if (this._ultimo.size <= MAXIMO_DE_COBROS) {
        break;
      }
      this._ultimo.delete(viejo);
    }
    this._almacen?.guardar(this._ultimo);
  }
}
