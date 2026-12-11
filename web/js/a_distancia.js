import { poner, traducir_pagina } from "./i18n.js";
import { cobrar_activo } from "./teclado.js";

const buscar = (raiz, nombre) => raiz.querySelector(`[data-prueba="${nombre}"]`);
const AVISOS_WHATSAPP = {
  pendiente: "Aviso por WhatsApp pendiente",
  enviado: "Aviso enviado por WhatsApp",
  no_llego: "El aviso de WhatsApp no llegó. Avisa al cliente por otro medio.",
};

/** Desactiva el envío con monto libre o sin vencimiento (spec 007, RF-067, RF-081). */
export function actualizar_boton_celular(boton, aviso, expresion, duracion) {
  boton.disabled = duracion === 0 || !cobrar_activo(expresion);
  aviso.hidden = duracion !== 0;
  if (aviso.hidden) {
    boton.removeAttribute("aria-describedby");
  } else {
    boton.setAttribute("aria-describedby", aviso.id);
  }
}

/** Crea el formulario de cobro al celular (spec 007, RF-004, RF-057, RF-065). */
export function crear_vista_celular() {
  const vista = document.createElement("section");
  vista.dataset.prueba = "vista-celular";
  vista.className = "vista-a-distancia";
  vista.tabIndex = -1;
  vista.setAttribute("aria-labelledby", "celular-titulo");
  vista.hidden = true;
  vista.innerHTML = `
    <div class="hoja">
    <h2 id="celular-titulo" data-i18n>Enviar al celular</h2>
    <form autocomplete="off">
      <label for="celular" data-i18n>Celular</label>
      <input id="celular" data-prueba="celular" type="tel" inputmode="numeric"
        aria-describedby="mensaje-celular">
      <p id="mensaje-celular" role="status" aria-live="polite"></p>
      <label class="casilla-whatsapp">
        <span data-i18n>Avisar también por WhatsApp</span>
        <input type="checkbox" data-prueba="avisar-whatsapp" checked>
      </label>
      <button type="submit" data-prueba="confirmar-celular" data-i18n>Enviar cobro</button>
      <button type="button" data-prueba="respaldo-celular" data-i18n hidden>Crear enlace de pago</button>
      <button type="button" data-prueba="volver-celular" data-i18n>Volver al cobro</button>
    </form>
    </div>`;
  traducir_pagina(vista);
  return vista;
}

/** Conserva el número solo mientras se captura o se corrige (spec 007, RF-010, RF-062). */
export function conectar_formulario_celular(vista, { solicitar, creado, volver }) {
  const formulario = vista.querySelector("form");
  const campo = buscar(vista, "celular");
  const casilla = buscar(vista, "avisar-whatsapp");
  const confirmar = buscar(vista, "confirmar-celular");
  const respaldo = buscar(vista, "respaldo-celular");
  const regresar = buscar(vista, "volver-celular");
  const mensaje = vista.querySelector("#mensaje-celular");

  function limpiar() {
    formulario.reset();
    poner(mensaje, "");
    respaldo.hidden = true;
  }

  async function enviar(con_respaldo) {
    if (confirmar.disabled || (con_respaldo && respaldo.hidden)) {
      return;
    }
    campo.readOnly = true;
    casilla.disabled = true;
    confirmar.disabled = true;
    regresar.disabled = true;
    respaldo.hidden = true;
    poner(mensaje, con_respaldo ? "Creando enlace…" : "Enviando…");
    const resultado = await solicitar(campo.value, con_respaldo ? "enlace" : undefined, casilla.checked);
    campo.readOnly = false;
    casilla.disabled = false;
    confirmar.disabled = false;
    regresar.disabled = false;
    if (resultado.cobro) {
      limpiar();
      creado(resultado.cobro);
      return;
    }
    poner(mensaje, resultado.mensaje ?? "");
    respaldo.hidden = con_respaldo || resultado.puede_usar_enlace !== true;
    (respaldo.hidden ? campo : respaldo).focus();
  }

  formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    void enviar(false);
  });
  respaldo.addEventListener("click", () => void enviar(true));
  campo.addEventListener("input", () => {
    respaldo.hidden = true;
    poner(mensaje, "");
  });
  regresar.addEventListener("click", () => {
    limpiar();
    volver();
  });
  return limpiar;
}

/** Crea la espera que ocupa el lugar del QR (spec 007, RF-009, RF-002, RF-079). */
export function crear_vista_espera_celular() {
  const vista = document.createElement("section");
  vista.dataset.prueba = "vista-espera-celular";
  vista.className = "vista-a-distancia";
  vista.tabIndex = -1;
  vista.setAttribute("aria-labelledby", "espera-celular-titulo");
  vista.hidden = true;
  vista.innerHTML = `
    <div class="hoja">
    <h2 id="espera-celular-titulo" data-i18n>Cobro en espera</h2>
    <p class="monto-celular" data-prueba="espera-celular-monto"></p>
    <p data-prueba="espera-celular-concepto"></p>
    <p data-prueba="espera-celular-destino" hidden><span data-i18n>Celular terminado en</span> <span data-ultimos4></span></p>
    <p class="cuenta-celular" data-prueba="espera-celular-cuenta"></p>
    <p data-prueba="aviso-whatsapp" role="status" hidden></p>
    <button type="button" data-prueba="pedir-enlace" data-i18n>Crear enlace de pago</button>
    <p data-prueba="mensaje-enlace" role="status" aria-live="polite"></p>
    <div data-prueba="enlace-creado" hidden>
      <label for="enlace-de-pago" data-i18n>Enlace de pago</label>
      <input id="enlace-de-pago" data-prueba="enlace-url" type="text" readonly>
      <div class="acciones-celular">
        <button type="button" data-prueba="copiar-enlace" data-i18n>Copiar enlace</button>
        <button type="button" data-prueba="compartir-enlace" data-i18n>Compartir enlace</button>
      </div>
      <p data-prueba="mensaje-copiar-enlace" role="status" aria-live="polite"></p>
    </div>
    <button type="button" data-prueba="cancelar-celular" data-i18n>Cancelar cobro</button>
    <p data-prueba="mensaje-cancelar-celular" role="alert"></p>
    <button type="button" data-prueba="nuevo-cobro-celular" data-i18n>Nuevo cobro</button>
    </div>`;
  traducir_pagina(vista);
  return vista;
}

/** Para lo que escribe el negocio o llega como dato: no se traduce. */
function fijar_texto(nodo, texto) {
  if (nodo.textContent !== texto) {
    nodo.textContent = texto;
  }
}

/** Actualiza la espera y sus acciones sin volver a anunciar los mensajes en cada tick. */
export function pintar_espera_celular(vista, datos) {
  poner(buscar(vista, "espera-celular-monto"), datos.monto_formateado);
  fijar_texto(buscar(vista, "espera-celular-concepto"), datos.concepto);
  poner(buscar(vista, "espera-celular-cuenta"), datos.cuenta ?? "");
  const destino = buscar(vista, "espera-celular-destino");
  const ultimos4 = typeof datos.celular_ultimos4 === "string" &&
    /^[0-9]{4}$/.test(datos.celular_ultimos4) ? datos.celular_ultimos4 : "";
  fijar_texto(destino.querySelector("[data-ultimos4]"), ultimos4);
  destino.hidden = ultimos4 === "";

  const aviso = buscar(vista, "aviso-whatsapp");
  const texto_aviso = AVISOS_WHATSAPP[datos.whatsapp?.aviso] ?? "";
  aviso.hidden = texto_aviso === "";
  aviso.dataset.estado = texto_aviso === "" ? "" : datos.whatsapp.aviso;
  poner(aviso, texto_aviso);

  const url = datos.enlace_url ?? "";
  const campo = buscar(vista, "enlace-url");
  if (campo.value !== url) {
    campo.value = url;
    poner(buscar(vista, "mensaje-copiar-enlace"), "");
  }
  buscar(vista, "enlace-creado").hidden = !url;
  const pedir = buscar(vista, "pedir-enlace");
  pedir.hidden = !datos.pendiente || Boolean(url);
  pedir.disabled = datos.pidiendo_enlace || datos.cancelando;
  poner(
    buscar(vista, "mensaje-enlace"),
    datos.pidiendo_enlace ? "Creando enlace…" : (datos.mensaje_enlace ?? ""),
  );

  const cancelar = buscar(vista, "cancelar-celular");
  cancelar.hidden = !datos.pendiente;
  cancelar.disabled = datos.pidiendo_enlace || datos.cancelando;
  poner(cancelar, datos.cancelando ? "Cancelando…" : "Cancelar cobro");
  poner(buscar(vista, "mensaje-cancelar-celular"), datos.mensaje_cancelar ?? "");
}

/** Enlaza las acciones de un cobro en espera (spec 007, RF-002, RF-079). */
export function conectar_espera_celular(vista, { pedir_enlace, cancelar, nuevo }) {
  const pedir = buscar(vista, "pedir-enlace");
  const campo = buscar(vista, "enlace-url");
  pedir.addEventListener("click", async () => {
    const actualizado = await pedir_enlace();
    if (actualizado && !vista.hidden) {
      (pedir.hidden ? campo : pedir).focus();
    }
  });
  buscar(vista, "cancelar-celular").addEventListener("click", cancelar);
  buscar(vista, "nuevo-cobro-celular").addEventListener("click", nuevo);
  const mensaje = buscar(vista, "mensaje-copiar-enlace");
  async function copiar() {
    const url = campo.value;
    try {
      await navigator.clipboard.writeText(url);
      if (!vista.hidden && campo.value === url) {
        poner(mensaje, "Enlace copiado.");
      }
    } catch {
      if (!vista.hidden && campo.value === url) {
        campo.focus();
        campo.select();
        poner(mensaje, "Copia el enlace seleccionado.");
      }
    }
  }
  buscar(vista, "copiar-enlace").addEventListener("click", copiar);
  buscar(vista, "compartir-enlace").addEventListener("click", async () => {
    if (typeof navigator.share === "function") {
      try {
        await navigator.share({ url: campo.value });
        return;
      } catch (error) {
        if (error.name === "AbortError") {
          return;
        }
      }
    }
    await copiar();
  });
}
