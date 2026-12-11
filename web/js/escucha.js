import { Avisados } from "./avisados.js";
import { desfase } from "./cuenta.js";
import { guardar, guardar_avisados, leer_avisados } from "./memoria.js";
import { mantener_encendida } from "./pantalla.js";
import { ver_cobro } from "./servidor.js";
import { vibrar } from "./sonido.js";

const CONSULTA_MS = 3_000;
const CONSULTA_CON_CANAL_MS = 8_000;
const REINTENTO_MS = 15_000;
const TOPE_ANTERIOR_LARGO_SEGUNDOS = 1200;
const UMBRAL_COBRO_LARGO_SEGUNDOS = 3600;

/**
 * Un cobro de más de una hora, o sin vencimiento, no se escucha 24 h como anterior.
 *
 * @param {object | null | undefined} cobro
 * @returns {boolean}
 */
function es_cobro_largo(cobro) {
  if (!cobro) {
    return false;
  }
  return (
    cobro.duracion_segundos === 0 ||
    cobro.duracion_segundos > UMBRAL_COBRO_LARGO_SEGUNDOS ||
    cobro.expira_en == null ||
    cobro.expira_en - cobro.creado_en > UMBRAL_COBRO_LARGO_SEGUNDOS
  );
}

/**
 * Un cobro en escucha: consulta cada 8 s con canal abierto o cada 3 s sin él
 * (spec 002, RF-020, RF-030, RF-031, RF-033, RF-034, RF-079, QP-1).
 */
export class Escucha {
  /**
   * @param {string} id
   * @param {object | null} cobro
   * @param {(aviso: { tipo: string, escucha: Escucha, cobro?: object }) => void} al_recibir
   */
  constructor(id, cobro, al_recibir) {
    this.id = id;
    this.cobro = cobro;
    this.desfase = cobro ? desfase(cobro, Date.now() / 1000) : 0;
    /** @type {"sin_canal" | "abriendo" | "abierto" | "cortado" | "cerrado"} */
    this.canal = "sin_canal";
    this.es_anterior = false;
    this._al_recibir = al_recibir;
    /** @type {EventSource | null} */
    this._fuente = null;
    /** @type {number} */
    this._consulta = 0;
    this._consulta_en_curso = false;
    /** @type {number} */
    this._reintento = 0;
    this._terminada = false;
    /** @type {number | null} */
    this.tope_local = null;
    /** @type {number | null} */
    this._fecha_tope = null;
    /** @type {number} */
    this._tope = 0;
  }

  /**
   * @param {object} cobro
   * @returns {void}
   */
  _fijar_tope(cobro) {
    const ahora_local = Date.now() / 1000;
    const ahora = ahora_local + this.desfase;
    const fin = typeof cobro.fin_ventana === "number" ? cobro.fin_ventana : ahora + 86_400;
    this.tope_local = Math.min(fin, ahora + TOPE_ANTERIOR_LARGO_SEGUNDOS);
    this._fecha_tope = ahora_local + (this.tope_local - ahora);
  }

  /**
   * @returns {boolean}
   */
  _ya_paso_el_tope() {
    if (this._fecha_tope == null) {
      return false;
    }
    return Date.now() / 1000 >= this._fecha_tope;
  }

  /**
   * @returns {void}
   */
  _parar_tope() {
    window.clearTimeout(this._tope);
    this._tope = 0;
  }

  /**
   * Cierra la escucha cuando se cumple el tope de 20 min de un anterior largo.
   *
   * @returns {void}
   */
  _programar_tope() {
    this._parar_tope();
    if (this.tope_local == null || this._terminada || !this.es_anterior) {
      return;
    }
    if (this._fecha_tope == null) {
      if (!this.cobro) {
        return;
      }
      this._fecha_tope = this.tope_local - this.desfase;
    }
    const falta_ms = (this._fecha_tope - Date.now() / 1000) * 1000;
    if (falta_ms <= 0) {
      this._al_recibir({ tipo: "fin", escucha: this });
      this.terminar();
      return;
    }
    this._tope = window.setTimeout(() => {
      this._tope = 0;
      if (this._terminada) {
        return;
      }
      this._al_recibir({ tipo: "fin", escucha: this });
      this.terminar();
    }, falta_ms);
  }

  /**
   * Abre el canal si esta escucha todavía no tiene uno (spec 002, QP-1).
   *
   * @returns {void}
   */
  tomar_canal() {
    if (this._terminada || this._fuente) {
      return;
    }
    this._abrir_canal();
  }

  /**
   * Inicia la consulta de un cobro recordado antes de abrir su canal (spec 002, RF-051).
   *
   * @param {ReturnType<typeof ver_cobro>} [consulta]
   */
  recuperar(consulta) {
    void this._consultar(consulta);
  }

  /**
   * Pasa a la consulta cada 3 s para dejar libre una conexión (spec 002, QP-1).
   *
   * @returns {void}
   */
  soltar_canal() {
    if (this._terminada) {
      return;
    }
    if (this._fuente || this.canal !== "sin_canal") {
      this._parar_reintento();
      if (this._fuente) {
        const fuente = this._fuente;
        // El error del cierre no es un corte de red: esta fuente ya no es la viva.
        this._fuente = null;
        fuente.close();
      }
      this.canal = "sin_canal";
      this._consultar_luego();
      return;
    }
    if (this._consulta === 0) {
      this._consultar_luego();
    }
  }

  /**
   * @returns {void}
   */
  _abrir_canal() {
    if (this._fuente) {
      const anterior = this._fuente;
      this._fuente = null;
      anterior.close();
    }
    this.canal = "abriendo";
    const url = `${window.PAGO_FACIL.servidor}/api/cobros/${this.id}/eventos`;
    const fuente = new EventSource(url, { withCredentials: true });
    this._fuente = fuente;
    fuente.addEventListener("open", () => {
      if (this._fuente !== fuente || this._terminada) {
        return;
      }
      this.canal = "abierto";
      this._consultar_luego();
      this._parar_reintento();
      console.info(`escucha ${this.id}: abierto`);
      this._al_recibir({ tipo: "abierto", escucha: this });
    });
    fuente.addEventListener("estado", (evento) => {
      this._aplicar_evento(fuente, evento);
    });
    fuente.addEventListener("whatsapp", (evento) => {
      this._aplicar_evento(fuente, evento);
    });
    fuente.addEventListener("pago", (evento) => {
      if (this._fuente !== fuente || this._terminada) {
        return;
      }
      const datos = leer_json(evento);
      if (datos && typeof datos === "object" && datos.cobro) {
        this._aplicar(datos.cobro);
      }
    });
    fuente.addEventListener("vencido", (evento) => {
      this._aplicar_evento(fuente, evento, "vencido");
    });
    fuente.addEventListener("cancelado", (evento) => {
      this._aplicar_evento(fuente, evento, "cancelado");
    });
    fuente.addEventListener("fin", () => {
      if (this._fuente !== fuente || this._terminada) {
        return;
      }
      console.info(`escucha ${this.id}: fin`);
      this._al_recibir({ tipo: "fin", escucha: this });
      this.terminar();
    });
    fuente.addEventListener("error", () => {
      if (this._fuente !== fuente || this._terminada) {
        return;
      }
      this.canal = "cortado";
      console.info(`escucha ${this.id}: cortado`);
      this._al_recibir({ tipo: "cortado", escucha: this });
      this._consultar_luego();
      // Solo el cierre definitivo (HTTP distinto de 200) se reabre a los 15 s.
      // Un corte de red lo reintenta el propio navegador (R-5, RF-034).
      if (fuente.readyState === EventSource.CLOSED) {
        this._programar_reintento();
      }
    });
  }

  /**
   * @param {EventSource} fuente
   * @param {Event} evento
   * @param {string} [tipo]
   * @returns {void}
   */
  _aplicar_evento(fuente, evento, tipo) {
    if (this._fuente !== fuente || this._terminada) {
      return;
    }
    const datos = leer_json(evento);
    if (datos) {
      this._aplicar(datos, tipo);
    }
  }

  /**
   * @param {object} cobro
   * @param {string} [tipo]
   * @returns {void}
   */
  _aplicar(cobro, tipo = this.cobro ? "cobro" : "recuperado") {
    if (this._terminada) {
      return;
    }
    // Un evento retenido o una respuesta retrasada pueden traer un estado anterior.
    if (
      this.cobro &&
      (cobro.numero_de_pagos < this.cobro.numero_de_pagos ||
        (cobro.numero_de_pagos === this.cobro.numero_de_pagos &&
          cobro.hora_servidor < this.cobro.hora_servidor))
    ) {
      return;
    }
    this.cobro = cobro;
    this.desfase = desfase(cobro, Date.now() / 1000);
    if (this.es_anterior && this.tope_local == null && es_cobro_largo(cobro)) {
      this._fijar_tope(cobro);
    }
    if (this.tope_local != null) {
      this._programar_tope();
    }
    if (this._terminada) {
      return;
    }
    this._al_recibir({ tipo, escucha: this, cobro });
  }

  /**
   * @returns {void}
   */
  _consultar_luego() {
    if (this._terminada || this._consulta_en_curso) {
      return;
    }
    this._parar_consulta();
    const espera = this.canal === "abierto" ? CONSULTA_CON_CANAL_MS : CONSULTA_MS;
    this._consulta = window.setTimeout(() => {
      void this._consultar();
    }, espera);
  }

  /**
   * @param {ReturnType<typeof ver_cobro>} [consulta]
   * @returns {Promise<void>}
   */
  async _consultar(consulta) {
    if (this._terminada || this._consulta_en_curso) {
      return;
    }
    if (this._ya_paso_el_tope()) {
      this._al_recibir({ tipo: "fin", escucha: this });
      this.terminar();
      return;
    }
    this._parar_consulta();
    this._consulta_en_curso = true;
    const whatsapp_antes = this.cobro?.whatsapp;
    console.info(`escucha ${this.id}: consulta`);
    const resultado = await (consulta ?? ver_cobro(this.id));
    this._consulta_en_curso = false;
    if (this._terminada) {
      return;
    }
    if (resultado.cobro) {
      let cobro = resultado.cobro;
      if (
        this.cobro?.whatsapp && this.cobro.whatsapp !== whatsapp_antes &&
        cobro.hora_servidor === this.cobro.hora_servidor
      ) {
        // El servidor da la hora en segundos. La consulta pudo salir antes del evento.
        cobro = { ...cobro, whatsapp: this.cobro.whatsapp };
      }
      if (
        cobro.hora_servidor != null &&
        cobro.fin_ventana != null &&
        cobro.hora_servidor >= cobro.fin_ventana
      ) {
        if (this.cobro) {
          this._aplicar(cobro);
        }
        console.info(`escucha ${this.id}: fin`);
        this._al_recibir({ tipo: "fin", escucha: this, cobro });
        this.terminar();
        return;
      }
      if (!this.cobro) {
        this._aplicar(cobro);
        return;
      }
      this._aplicar(cobro);
      if (this._fuente && this._fuente.readyState === EventSource.CLOSED) {
        this._programar_reintento();
      }
      this._consultar_luego();
      return;
    }
    if (resultado.no_existe) {
      this._al_recibir({ tipo: "no_existe", escucha: this });
      this.terminar();
      return;
    }
    if (resultado.sin_conexion) {
      this._consultar_luego();
    }
  }

  /**
   * @returns {void}
   */
  _programar_reintento() {
    if (this._reintento !== 0 || this._terminada || this.canal === "abierto") {
      return;
    }
    this._reintento = window.setTimeout(() => {
      this._reintento = 0;
      if (this._terminada || this.canal === "abierto") {
        return;
      }
      this._abrir_canal();
    }, REINTENTO_MS);
  }

  /**
   * @returns {void}
   */
  _parar_consulta() {
    window.clearTimeout(this._consulta);
    this._consulta = 0;
  }

  /**
   * @returns {void}
   */
  _parar_reintento() {
    window.clearTimeout(this._reintento);
    this._reintento = 0;
  }

  /**
   * Cierra el canal y detiene la consulta (spec 002, RF-040).
   *
   * @returns {void}
   */
  terminar() {
    if (this._terminada) {
      return;
    }
    this._terminada = true;
    this.canal = "cerrado";
    this._parar_consulta();
    this._parar_reintento();
    this._parar_tope();
    if (this._fuente) {
      const fuente = this._fuente;
      this._fuente = null;
      fuente.close();
    }
  }
}

/**
 * Las escuchas de esta pantalla. Como máximo 3 canales: el cobro en pantalla
 * y los dos anteriores más recientes (spec 002, RF-021, RF-043, RF-058, QP-1).
 */
export class Escuchas {
  /**
   * @param {{
   *   recuperado: (cobro: object, en_pantalla: boolean) => void,
   *   pagado: (pago: object, cobro: object) => void,
   *   whatsapp: (cobro: object) => void,
   *   anterior: (pago: object, cobro: object) => void,
   *   cancelado: (cobro: object) => void,
   *   reconectando: (visible: boolean) => void,
   *   vencido: (cobro: object) => void,
   *   error: (id: string) => void,
   *   fin: () => void,
   *   sonido: (pago: object, cobro: object) => void,
   *   silenciado?: (pago: object, cobro: object) => boolean,
   * }} vistas
   */
  constructor(vistas) {
    this._vistas = vistas;
    this._avisados = new Avisados({ leer: leer_avisados, guardar: guardar_avisados });
    /** @type {Map<string, Escucha>} */
    this._por_id = new Map();
    /** @type {string[]} */
    this._anteriores = [];
    /** @type {string | null} */
    this._en_pantalla = null;
    this._pantalla_pedida = false;
    this._sin_sonido = false;
  }

  /**
   * Tras recargar, los pagos se muestran sin sonar hasta el primer toque
   * (spec 002, RF-054, RF-055).
   *
   * @param {boolean} sin_sonido
   * @returns {void}
   */
  fijar_sin_sonido(sin_sonido) {
    this._sin_sonido = sin_sonido;
  }

  /**
   * @param {{ id: string }} cobro
   * @returns {void}
   */
  poner_en_pantalla(cobro) {
    this._pedir_pantalla_encendida();
    this._agregar(cobro.id, cobro);
    this._en_pantalla = cobro.id;
    this._repartir();
    this._recordar();
  }

  /**
   * Reintenta el cobro visible sin descartar los cobros anteriores.
   *
   * @param {string} id
   * @returns {void}
   */
  reintentar_en_pantalla(id) {
    if (this._por_id.has(id)) {
      return;
    }
    this._pedir_pantalla_encendida();
    const escucha = this._agregar(id, null);
    this._en_pantalla = id;
    this._recordar();
    escucha.recuperar();
  }

  /**
   * Registra todos los ids antes de consultarlos para conservar su orden y poder
   * guardar cambios aunque otras recuperaciones sigan pendientes (spec 002, RF-051).
   * Al abrir desde una notificación, los demás cobros se consultan cuando termina
   * la consulta del pago tocado (spec 005, CE-003, TK-13).
   *
   * @param {{ en_pantalla: string | null, anteriores: string[] }} recordado
   * @param {{ cobro_id: string, consulta: ReturnType<typeof ver_cobro> }} [apertura]
   * @returns {void}
   */
  recuperar(recordado, apertura) {
    const ahora = Date.now() / 1000;
    const topes = recordado.topes_anteriores || {};
    this._en_pantalla = recordado.en_pantalla;
    const anteriores = [...new Set(recordado.anteriores)].filter((id) => id !== this._en_pantalla);
    this._anteriores = anteriores.filter((id) => {
      const tope = topes[id];
      return !(typeof tope === "number" && tope <= ahora);
    });
    if (this._en_pantalla) {
      this._agregar(this._en_pantalla, null);
    }
    for (const id of this._anteriores) {
      const escucha = this._agregar(id, null);
      escucha.es_anterior = true;
      if (typeof topes[id] === "number") {
        escucha.tope_local = topes[id];
        escucha._programar_tope();
      }
    }
    this._recordar();
    const elegida = apertura ? this._por_id.get(apertura.cobro_id) : undefined;
    const demas = [...this._por_id.values()].filter((escucha) => escucha !== elegida);
    const recuperar_las_demas = () => {
      for (const escucha of demas) {
        escucha.recuperar();
      }
    };
    if (!apertura) {
      recuperar_las_demas();
      return;
    }
    elegida?.recuperar(apertura.consulta);
    // El servidor tiene 3 conexiones a la base: el pago tocado no hace fila (CE-003, TK-13).
    void apertura.consulta.then(recuperar_las_demas);
  }

  /**
   * Comprueba si el cobro sigue en escucha como el de pantalla (spec 005, RF-033, RF-034).
   *
   * @param {string} id
   * @returns {boolean}
   */
  es_el_cobro_en_pantalla(id) {
    return id === this._en_pantalla;
  }

  /**
   * Cierra el canal, la consulta y el Wake Lock del cobro que está en pantalla
   * (spec 004, QT-2).
   *
   * @returns {void}
   */
  cerrar_en_pantalla() {
    if (!this._en_pantalla) {
      return;
    }
    this._cerrar(this._en_pantalla, "fin");
  }

  /**
   * @param {string} id
   * @param {object | null} cobro
   * @returns {Escucha}
   */
  _agregar(id, cobro) {
    const escucha = new Escucha(id, cobro, (aviso) => {
      this._recibir(aviso);
    });
    this._por_id.set(id, escucha);
    return escucha;
  }

  /**
   * Nuevo cobro y la cancelación confirmada dejan la escucha como anterior
   * (spec 002, RF-043, RF-049).
   *
   * @returns {void}
   */
  pasar_a_anterior() {
    const id = this._en_pantalla;
    if (!id) {
      return;
    }
    const escucha = this._por_id.get(id);
    this._en_pantalla = null;
    if (escucha) {
      escucha.es_anterior = true;
      this._anteriores.push(id);
      if (escucha.cobro && es_cobro_largo(escucha.cobro)) {
        escucha._fijar_tope(escucha.cobro);
        escucha._programar_tope();
      }
    }
    this._vistas.reconectando(false);
    this._repartir();
    this._recordar();
  }

  /**
   * El cobro en pantalla y los dos anteriores más recientes usan canal
   * (spec 002, QP-1).
   *
   * @returns {void}
   */
  _repartir() {
    /** @type {Set<string>} */
    const deben = new Set();
    if (this._en_pantalla && this._por_id.get(this._en_pantalla)?.cobro) {
      deben.add(this._en_pantalla);
    }
    this._anteriores = this._anteriores.filter((id) => this._por_id.has(id));
    const recuperados = this._anteriores.filter((id) => this._por_id.get(id).cobro);
    for (const id of recuperados.slice(-2)) {
      deben.add(id);
    }
    for (const [id, escucha] of this._por_id) {
      if (escucha.cobro && !deben.has(id)) {
        escucha.soltar_canal();
      }
    }
    for (const id of deben) {
      this._por_id.get(id).tomar_canal();
    }
  }

  /**
   * @param {string} id
   * @param {string} tipo
   * @returns {void}
   */
  _cerrar(id, tipo) {
    const era_pantalla = id === this._en_pantalla;
    const escucha = this._por_id.get(id);
    this._por_id.delete(id);
    this._anteriores = this._anteriores.filter((otro) => otro !== id);
    if (era_pantalla) {
      this._en_pantalla = null;
    }
    if (escucha) {
      escucha.terminar();
    }
    if (era_pantalla) {
      this._vistas.reconectando(false);
      if (tipo === "no_existe") {
        this._vistas.error(id);
      } else {
        this._vistas.fin();
      }
    }
    this._repartir();
    this._recordar();
    this._soltar_si_vacia();
  }

  /**
   * @returns {void}
   */
  _recordar() {
    /** @type {Record<string, number>} */
    const topes = {};
    for (const id of this._anteriores) {
      const escucha = this._por_id.get(id);
      if (escucha && typeof escucha.tope_local === "number") {
        topes[id] = Math.round(escucha.tope_local);
      }
    }
    guardar(this._en_pantalla, this._anteriores.slice(), topes);
  }

  /** @returns {void} */
  _pedir_pantalla_encendida() {
    if (!this._pantalla_pedida) {
      this._pantalla_pedida = true;
      void mantener_encendida(true);
    }
  }

  /**
   * @returns {void}
   */
  _soltar_si_vacia() {
    if (this._por_id.size === 0) {
      this._pantalla_pedida = false;
      void mantener_encendida(false);
    }
  }

  /**
   * @param {{ tipo: string, escucha: Escucha, cobro?: object }} aviso
   * @returns {void}
   */
  _recibir(aviso) {
    const en_pantalla = aviso.escucha.id === this._en_pantalla;
    if (aviso.tipo === "cortado" && en_pantalla) {
      this._vistas.reconectando(true);
      return;
    }
    if (aviso.tipo === "abierto" && en_pantalla) {
      this._vistas.reconectando(false);
      return;
    }
    if (aviso.tipo === "vencido" && en_pantalla) {
      const cobro = aviso.cobro || aviso.escucha.cobro;
      const pagos = cobro && Array.isArray(cobro.pagos) ? cobro.pagos : [];
      if (pagos.length === 0 && cobro) {
        this._vistas.vencido(cobro);
      }
      return;
    }
    if (aviso.tipo === "cancelado" && en_pantalla) {
      this._vistas.cancelado(aviso.cobro || aviso.escucha.cobro);
      return;
    }
    if (aviso.tipo === "fin" || aviso.tipo === "no_existe") {
      this._cerrar(aviso.escucha.id, aviso.tipo);
      return;
    }
    if (aviso.tipo === "recuperado" && aviso.cobro) {
      this._pedir_pantalla_encendida();
      // Solo los pagos que esta web no mostró antes de cerrarse (spec 002, RF-075; TK-15).
      const sin_avisar = this._avisados.sin_avisar(aviso.cobro);
      this._avisados.marcar_todos(aviso.cobro);
      this._vistas.recuperado(aviso.cobro, en_pantalla);
      if (!en_pantalla) {
        for (const pago of sin_avisar) {
          this._vistas.anterior(pago, aviso.cobro);
        }
      }
      this._repartir();
      this._recordar();
      return;
    }
    if (aviso.tipo !== "cobro" || !aviso.cobro) {
      return;
    }
    if (en_pantalla && aviso.cobro.estado === "cancelado") {
      this._vistas.cancelado(aviso.cobro);
      return;
    }
    const nuevos = this._avisados.nuevos(aviso.cobro);
    if (en_pantalla && aviso.cobro.whatsapp && nuevos.length === 0) {
      this._vistas.whatsapp(aviso.cobro);
    }
    for (const pago of nuevos) {
      if (!this._sin_sonido && !this._vistas.silenciado?.(pago, aviso.cobro)) {
        this._vistas.sonido(pago, aviso.cobro);
        vibrar();
      }
      if (en_pantalla) {
        this._vistas.pagado(pago, aviso.cobro);
      } else {
        this._vistas.anterior(pago, aviso.cobro);
      }
    }
  }
}

/**
 * @param {Event} evento
 * @returns {object | null}
 */
function leer_json(evento) {
  if (!("data" in evento) || typeof evento.data !== "string") {
    return null;
  }
  try {
    const datos = JSON.parse(evento.data);
    if (!datos || typeof datos !== "object") {
      return null;
    }
    return datos;
  } catch {
    return null;
  }
}
