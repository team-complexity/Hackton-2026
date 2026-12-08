import { direccion } from "./servidor.js";

/** Muestra el acceso público y las acciones de cuenta del negocio. */
export function mostrar_acceso(mensaje_inicial = "") {
  const raiz = document.getElementById("vistas");
  raiz.innerHTML = `
    <section class="vista-acceso" data-prueba="vista-acceso" aria-labelledby="acceso-titulo">
      <div class="portada">
        <svg class="marca portada-marca" aria-hidden="true" focusable="false"><use href="#marca"/></svg>
        <div>
          <p class="portada-titular">Cobra con QR.<br>Sin comisión.</p>
          <p class="portada-texto">Tu cliente paga desde la app de su banco y tú oyes cuando el dinero llega.</p>
        </div>
      </div>
      <figure class="plastico muestra" aria-hidden="true">
        <figcaption><span>Pago Fácil</span><svg class="marca" focusable="false"><use href="#marca"/></svg></figcaption>
        <div class="composicion"><svg class="composicion-dibujo" focusable="false"><use href="#composicion"/></svg></div>
        <p class="plastico-pie"><span>Págalo en la app de tu banco</span><b>CoDi</b></p>
      </figure>
      <div class="hoja panel-acceso">
      <h2 id="acceso-titulo" data-prueba="acceso-titulo">Inicia sesión</h2>
      <form class="formulario-acceso" data-prueba="formulario-acceso">
        <label class="campo-acceso" data-prueba="grupo-nombre" hidden>
          Nombre del negocio
          <input data-prueba="acceso-nombre" name="nombre" type="text" minlength="2" maxlength="80" autocomplete="organization">
        </label>
        <label class="campo-acceso">
          Correo electrónico
          <input data-prueba="acceso-correo" name="correo" type="email" maxlength="254" autocomplete="email" required>
        </label>
        <label class="campo-acceso">
          Contraseña
          <input data-prueba="acceso-contrasena" name="contrasena" type="password" minlength="12" maxlength="128" autocomplete="current-password" required>
          <span class="ayuda-acceso">Usa al menos 12 caracteres.</span>
        </label>
        <p class="mensaje-acceso" data-prueba="mensaje-acceso" role="alert" aria-live="polite"></p>
        <button class="boton-acceso" data-prueba="acceso-enviar" type="submit">Iniciar sesión</button>
      </form>
      <p class="alternar-acceso">
        <span data-prueba="acceso-alternativa">¿Aún no tienes cuenta?</span>
        <button data-prueba="alternar-acceso" type="button">Crear una cuenta</button>
      </p>
      </div>
    </section>`;

  const formulario = raiz.querySelector('[data-prueba="formulario-acceso"]');
  const grupo_nombre = raiz.querySelector('[data-prueba="grupo-nombre"]');
  const entrada_nombre = raiz.querySelector('[data-prueba="acceso-nombre"]');
  const entrada_contrasena = raiz.querySelector('[data-prueba="acceso-contrasena"]');
  const titulo = raiz.querySelector('[data-prueba="acceso-titulo"]');
  const boton_enviar = raiz.querySelector('[data-prueba="acceso-enviar"]');
  const boton_alternar = raiz.querySelector('[data-prueba="alternar-acceso"]');
  const alternativa = raiz.querySelector('[data-prueba="acceso-alternativa"]');
  const mensaje = raiz.querySelector('[data-prueba="mensaje-acceso"]');
  let modo = "inicio";
  mensaje.textContent = mensaje_inicial;

  boton_alternar.addEventListener("click", () => {
    modo = modo === "inicio" ? "registro" : "inicio";
    const es_registro = modo === "registro";
    titulo.textContent = es_registro ? "Crea tu cuenta" : "Inicia sesión";
    boton_enviar.textContent = es_registro ? "Crear cuenta" : "Iniciar sesión";
    alternativa.textContent = es_registro ? "¿Ya tienes una cuenta?" : "¿Aún no tienes cuenta?";
    boton_alternar.textContent = es_registro ? "Inicia sesión" : "Crear una cuenta";
    grupo_nombre.hidden = !es_registro;
    entrada_nombre.required = es_registro;
    entrada_contrasena.autocomplete = es_registro ? "new-password" : "current-password";
    mensaje.textContent = "";
  });

  formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    boton_enviar.disabled = true;
    mensaje.textContent = "";
    const datos = new FormData(formulario);
    const cuerpo = {
      correo: datos.get("correo"),
      contrasena: datos.get("contrasena"),
    };
    if (modo === "registro") {
      cuerpo.nombre = datos.get("nombre");
    }
    try {
      const respuesta = await fetch(
        direccion(modo === "registro" ? "/api/auth/registro" : "/api/auth/iniciar-sesion"),
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(cuerpo),
        },
      );
      const resultado = await respuesta.json().catch(() => ({}));
      if (!respuesta.ok) {
        mensaje.textContent = resultado.detail || "No se pudo completar el acceso. Inténtalo otra vez.";
        return;
      }
      window.location.reload();
    } catch (_error) {
      mensaje.textContent = "No hay conexión. Revisa tu internet e inténtalo otra vez.";
    } finally {
      boton_enviar.disabled = false;
    }
  });
}

/** Presenta el negocio activo y permite cerrar la sesión en el servidor. */
export function mostrar_cuenta(cuenta) {
  const contenedor = document.getElementById("cuenta-activa");
  const nombre = document.getElementById("nombre-cuenta");
  const salir = document.getElementById("cerrar-sesion");
  const mensaje = document.getElementById("estado-cuenta");
  nombre.textContent = cuenta.nombre;
  contenedor.hidden = false;
  salir.addEventListener("click", async () => {
    salir.disabled = true;
    mensaje.textContent = "";
    try {
      const respuesta = await fetch(direccion("/api/auth/cerrar-sesion"), {
        method: "POST",
        credentials: "include",
      });
      if (!respuesta.ok) {
        mensaje.textContent = "No se pudo cerrar la sesión. Inténtalo otra vez.";
        salir.disabled = false;
        return;
      }
      window.location.reload();
    } catch (_error) {
      mensaje.textContent = "No hay conexión. Inténtalo otra vez.";
      salir.disabled = false;
    }
  });
}