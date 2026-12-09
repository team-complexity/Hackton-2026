// Fija el idioma antes de pintar, para que en inglés no se vea un instante el español.
// Es un script clásico: corre antes que los módulos. Misma regla que js/i18n.js.
(() => {
  let idioma = null;
  try {
    const guardado = localStorage.getItem("pago_facil_idioma");
    if (guardado === "es" || guardado === "en") {
      idioma = guardado;
    }
  } catch {
    // Sin almacenamiento decide el dispositivo.
  }
  if (!idioma) {
    const primero = navigator.languages?.[0] || navigator.language || "es";
    idioma = /^es([-_]|$)/i.test(primero) ? "es" : "en";
  }
  const raiz = document.documentElement;
  raiz.lang = idioma;
  if (idioma === "en") {
    // js/i18n.js la muestra al traducir. Si el módulo no llega, se muestra igual.
    raiz.classList.add("traduciendo");
    setTimeout(() => raiz.classList.remove("traduciendo"), 3000);
  }
})();
