const MENSAJE_SIN_CONEXION =
  "No hay conexión con el servidor. Revisa tu internet e intenta de nuevo.";
const MENSAJE_SIN_QR = "No se pudo mostrar el QR. Intenta de nuevo.";
const ESPERA_CREAR_MS = 15_000;
const consultas_en_curso = new Map();

function avisar_sesion_vencida() {
  window.dispatchEvent(new Event("sesion-vencida"));
}

/**
 * Junta la única dirección configurada con la ruta (spec 002, RF-064).
 *
 * @param {string} ruta
 * @returns {string}
 */
export function direccion(ruta) {
  return window.PAGO_FACIL.servidor + ruta;
}

/**
 * Pide un cobro al servidor. Devuelve `{ cobro }` o `{ mensaje }`
 * (spec 002, RF-009, RF-012, RF-013, RF-062, RF-063, RF-064, RF-078).
 *
 * La espera de 15 s usa setTimeout y AbortController: el reloj de las pruebas
 * no controla AbortSignal.timeout (QP-4).
 *
 * @param {number | null} monto
 * @param {string} concepto
 * @param {number} [duracion_segundos] solo entra al JSON si el llamador la pasa (spec 004, QP-2)
 * @param {string | null} [dispositivo] identificador del navegador (spec 005, RF-051)
 * @param {string | null} [cuenta_bancaria_id] cuenta activa que recibirá el pago (spec 010)
 * @returns {Promise<{ cobro?: object, mensaje?: string }>}
 */
export async function crear_cobro(
  monto,
  concepto,
  duracion_segundos,
  dispositivo,
  cuenta_bancaria_id,
) {
  const controlador = new AbortController();
  const espera = setTimeout(() => {
    controlador.abort();
  }, ESPERA_CREAR_MS);
  const cuerpo = { monto, concepto };
  if (duracion_segundos !== undefined) {
    cuerpo.duracion_segundos = duracion_segundos;
  }
  if (dispositivo) {
    cuerpo.dispositivo = dispositivo;
  }
  if (cuenta_bancaria_id) {
    cuerpo.cuenta_bancaria_id = cuenta_bancaria_id;
  }
  try {
    const respuesta = await fetch(direccion("/api/cobros"), {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo),
      signal: controlador.signal,
    });
    if (respuesta.status === 401) {
      avisar_sesion_vencida();
      return { mensaje: "Tu sesión venció. Inicia sesión de nuevo." };
    }
    if (respuesta.status === 201) {
      const cobro = await respuesta.json();
      if (cobro && cobro.qr_imagen) {
        return { cobro };
      }
      return { mensaje: MENSAJE_SIN_QR };
    }
    if (
      respuesta.status === 422 ||
      respuesta.status === 404 ||
      respuesta.status === 409 ||
      respuesta.status === 429 ||
      respuesta.status === 502 ||
      respuesta.status === 503
    ) {
      const cuerpo = await respuesta.json();
      return { mensaje: cuerpo.detail };
    }
    return { mensaje: MENSAJE_SIN_CONEXION };
  } catch {
    return { mensaje: MENSAJE_SIN_CONEXION };
  } finally {
    clearTimeout(espera);
  }
}

/** Obtiene las cuentas del negocio actual sin permitir que el navegador las persista. */
export async function listar_cuentas_bancarias() {
  try {
    const respuesta = await fetch(direccion("/api/cuentas"), {
      cache: "no-store",
      credentials: "include",
    });
    if (respuesta.status === 401) {
      avisar_sesion_vencida();
      return { mensaje: "Tu sesión venció. Inicia sesión de nuevo." };
    }
    if (respuesta.status === 200) {
      const datos = await respuesta.json();
      return { cuentas: Array.isArray(datos?.cuentas) ? datos.cuentas : [] };
    }
    const datos = await respuesta.json();
    return { mensaje: typeof datos?.detail === "string" ? datos.detail : MENSAJE_SIN_CONEXION };
  } catch {
    return { mensaje: MENSAJE_SIN_CONEXION };
  }
}

/** Registra una cuenta desde el backend; no almacena la solicitud en el cliente. */
export async function registrar_cuenta_bancaria(datos) {
  try {
    const respuesta = await fetch(direccion("/api/cuentas"), {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(datos),
    });
    if (respuesta.status === 401) {
      avisar_sesion_vencida();
      return { mensaje: "Tu sesión venció. Inicia sesión de nuevo." };
    }
    if (respuesta.status === 201) {
      return { cuenta: await respuesta.json() };
    }
    const respuesta_datos = await respuesta.json();
    return {
      mensaje:
        typeof respuesta_datos?.detail === "string"
          ? respuesta_datos.detail
          : MENSAJE_SIN_CONEXION,
    };
  } catch {
    return { mensaje: MENSAJE_SIN_CONEXION };
  }
}

/**
 * Comparte la consulta del mismo cobro mientras esté en curso, también al tocar
 * una notificación (spec 002, RF-079; spec 005, RF-033).
 *
 * @param {string} id
 * @returns {Promise<{ cobro?: object, no_existe?: boolean, sin_conexion?: boolean }>}
 */
export function ver_cobro(id) {
  let consulta = consultas_en_curso.get(id);
  if (!consulta) {
    consulta = consultar_cobro(id).finally(() => consultas_en_curso.delete(id));
    consultas_en_curso.set(id, consulta);
  }
  return consulta;
}

/**
 * Devuelve el estado público y distingue un cobro inexistente de un error de conexión
 * (spec 002, RF-030, RF-033, RF-056, RF-057, RF-063, RF-064).
 *
 * @param {string} id
 * @returns {Promise<{ cobro?: object, no_existe?: boolean, sin_conexion?: boolean }>}
 */
async function consultar_cobro(id) {
  try {
    const respuesta = await fetch(direccion(`/api/cobros/${id}`), {
      cache: "no-store",
      credentials: "include",
    });
    if (respuesta.status === 200) {
      return { cobro: await respuesta.json() };
    }
    if (respuesta.status === 404) {
      return { no_existe: true };
    }
    if (respuesta.status === 401) {
      avisar_sesion_vencida();
      return { sin_conexion: true };
    }
    return { sin_conexion: true };
  } catch {
    return { sin_conexion: true };
  }
}

/**
 * Pide cancelar un cobro. La vista lo usa desde el corte 2
 * (spec 002, RF-047, RF-050, RF-063, RF-064).
 *
 * @param {string} id
 * @returns {Promise<{ cobro?: object, mensaje?: string }>}
 */
export async function cancelar_cobro(id) {
  try {
    const respuesta = await fetch(direccion(`/api/cobros/${id}/cancelar`), {
      method: "POST",
      credentials: "include",
    });
    if (respuesta.status === 200) {
      return { cobro: await respuesta.json() };
    }
    if (respuesta.status === 401) {
      avisar_sesion_vencida();
      return { mensaje: "Tu sesión venció. Inicia sesión de nuevo." };
    }
    if (respuesta.status === 404 || respuesta.status === 409) {
      const cuerpo = await respuesta.json();
      return { mensaje: cuerpo.detail };
    }
    return { mensaje: MENSAJE_SIN_CONEXION };
  } catch {
    return { mensaje: MENSAJE_SIN_CONEXION };
  }
}

/**
 * Pide la llave pública que necesita PushManager (spec 005, RF-008).
 *
 * @returns {Promise<{ llave_publica?: string, mensaje?: string }>}
 */
export function pedir_llave() {
  return pedir_aviso("llave", 200);
}

/**
 * Da de alta o confirma la suscripción del navegador (spec 005, RF-008, RF-012).
 *
 * @param {string} dispositivo
 * @param {PushSubscription} suscripcion
 * @returns {Promise<{ activo?: boolean, mensaje?: string }>}
 */
export function mandar_suscripcion(dispositivo, suscripcion) {
  return pedir_aviso("suscripcion", 200, { dispositivo, suscripcion });
}

/**
 * Pide una notificación de prueba para este navegador (spec 005, RF-014, RF-016).
 *
 * @param {string} dispositivo
 * @returns {Promise<{ enviado?: boolean, mensaje?: string }>}
 */
export function pedir_prueba(dispositivo) {
  return pedir_aviso("prueba", 202, { dispositivo });
}

/**
 * Las rutas de avisos comparten el formato de error del API (spec 005, contrato de avisos).
 *
 * @param {string} ruta
 * @param {number} estado_de_exito
 * @param {object} [cuerpo]
 * @returns {Promise<object>}
 */
async function pedir_aviso(ruta, estado_de_exito, cuerpo) {
  const controlador = new AbortController();
  const espera = setTimeout(() => controlador.abort(), ESPERA_CREAR_MS);
  try {
    const opciones = cuerpo === undefined
      ? { cache: "no-store" }
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(cuerpo),
        };
    const respuesta = await fetch(direccion(`/api/avisos/${ruta}`), {
      ...opciones,
      signal: controlador.signal,
      credentials: "include",
    });
    const datos = await respuesta.json();
    if (respuesta.status === estado_de_exito) {
      return datos;
    }
    if (respuesta.status === 401 && cuerpo !== undefined) {
      avisar_sesion_vencida();
    }
    return { mensaje: typeof datos?.detail === "string" ? datos.detail : MENSAJE_SIN_CONEXION };
  } catch {
    return { mensaje: MENSAJE_SIN_CONEXION };
  } finally {
    clearTimeout(espera);
  }
}
