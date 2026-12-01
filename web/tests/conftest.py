"""Páginas de Pixel 7 e iPhone 13, y el servidor simulado (spec 002, plan §7)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import pytest
from playwright.sync_api import Page, Playwright
from servidor_simulado import ServidorSimulado

# Se inyecta antes de la página. Cuenta sonido, vibración, bloqueo y canales (plan §7, QT-3).
# Dobla el trabajador, Notification y PushManager (spec 005, R-10, QP-5).
_ARRANQUE = """
(() => {
  window.__sonidos = [];
  window.__vibraciones = [];
  window.__bloqueos_pedidos = 0;
  window.__bloqueos_soltados = 0;
  window.__canales = [];

  HTMLMediaElement.prototype.play = function () {
    window.__sonidos.push({
      volume: this.volume,
      muted: this.muted,
      src: this.src,
    });
    if (this.volume > 0 && !this.muted && window.__rechazar_sonido) {
      return Promise.reject(new DOMException("Reproducción bloqueada", "NotAllowedError"));
    }
    return Promise.resolve();
  };

  if (typeof navigator.vibrate === "function") {
    navigator.vibrate = (patron) => {
      window.__vibraciones.push(patron);
      return true;
    };
  }

  const sentinela = {
    release() {
      window.__bloqueos_soltados += 1;
      return Promise.resolve();
    },
  };
  try {
    Object.defineProperty(navigator, "wakeLock", {
      configurable: true,
      value: {
        request() {
          window.__bloqueos_pedidos += 1;
          return Promise.resolve(sentinela);
        },
      },
    });
  } catch (_error) {
    // Algunos motores no dejan reemplazar wakeLock.
  }

  const Original = window.EventSource;
  function EventSourceEnvuelto(url, opciones) {
    const canal = new Original(url, opciones);
    window.__canales.push(canal);
    return canal;
  }
  EventSourceEnvuelto.prototype = Original.prototype;
  EventSourceEnvuelto.CONNECTING = Original.CONNECTING;
  EventSourceEnvuelto.OPEN = Original.OPEN;
  EventSourceEnvuelto.CLOSED = Original.CLOSED;
  window.EventSource = EventSourceEnvuelto;

  window.__trabajadores = [];
  window.__permiso_notificacion ??= "default";
  window.__permisos_pedidos = 0;
  window.__suscripcion ??= null;
  window.__suscripciones_pedidas = 0;

  if (window.__usar_trabajador_real !== true) {
    const mensajes = new EventTarget();
    window.__mensaje_del_trabajador = (datos) =>
      mensajes.dispatchEvent(new MessageEvent("message", { data: datos }));
    const registroFalso = {
      scope: "/",
      pushManager: {
        subscribe(opciones) {
          window.__suscripciones_pedidas += 1;
          const pedidas = opciones || {};
          const llave = pedidas.applicationServerKey;
          window.__ultima_suscripcion = {
            userVisibleOnly: pedidas.userVisibleOnly === true,
            applicationServerKey: llave instanceof ArrayBuffer
              ? Array.from(new Uint8Array(llave))
              : ArrayBuffer.isView(llave) ? Array.from(llave) : llave,
          };
          if (window.__error_suscripcion) {
            return Promise.reject(new Error("No se pudo suscribir"));
          }
          if (Object.prototype.hasOwnProperty.call(window, "__suscripcion_nueva")) {
            window.__suscripcion = window.__suscripcion_nueva;
            return Promise.resolve(window.__suscripcion);
          }
          const creada = {
            endpoint: "https://fcm.googleapis.com/fcm/send/prueba",
            expirationTime: null,
            toJSON() {
              return {
                endpoint: this.endpoint,
                expirationTime: null,
                keys: { p256dh: "B" + "a".repeat(86), auth: "b".repeat(22) },
              };
            },
          };
          window.__suscripcion = creada;
          return Promise.resolve(creada);
        },
        getSubscription() {
          return Promise.resolve(window.__suscripcion);
        },
      },
      unregister() {
        return Promise.resolve(true);
      },
    };
    const serviceWorkerFalso = {
      register(ruta, opciones) {
        const pedidas = opciones || {};
        window.__trabajadores.push({
          ruta: String(ruta),
          opciones: {
            scope: pedidas.scope,
            updateViaCache: pedidas.updateViaCache,
          },
        });
        if (window.__error_registro) {
          return Promise.reject(new Error("No se pudo registrar el trabajador"));
        }
        return Promise.resolve(registroFalso);
      },
      getRegistration() {
        if (window.__trabajadores.length === 0) {
          return Promise.resolve(null);
        }
        return Promise.resolve(registroFalso);
      },
      get ready() {
        return Promise.resolve(registroFalso);
      },
      get controller() {
        return null;
      },
      addEventListener: mensajes.addEventListener.bind(mensajes),
      removeEventListener: mensajes.removeEventListener.bind(mensajes),
    };
    try {
      Object.defineProperty(navigator, "standalone", {
        configurable: true,
        get: () => "__standalone" in window ? window.__standalone : true,
      });
      Object.defineProperty(navigator, "serviceWorker", {
        configurable: true,
        enumerable: true,
        get: () => window.__sin_trabajador ? undefined : serviceWorkerFalso,
      });
      Object.defineProperty(window, "PushManager", {
        configurable: true,
        get: () => window.__sin_push ? undefined : function PushManager() {},
      });
    } catch (_error) {
      // Algunos motores no dejan reemplazar serviceWorker.
    }
  }

  function NotificacionFalsa() {}
  Object.defineProperty(NotificacionFalsa, "permission", {
    configurable: true,
    get() {
      return window.__permiso_notificacion;
    },
  });
  NotificacionFalsa.requestPermission = () => {
    window.__permisos_pedidos += 1;
    if (typeof window.__permiso_al_pedir === "string") {
      window.__permiso_notificacion = window.__permiso_al_pedir;
    }
    return Promise.resolve(window.__permiso_notificacion);
  };
  try {
    Object.defineProperty(window, "Notification", {
      configurable: true,
      get: () => window.__sin_notificaciones ? undefined : NotificacionFalsa,
    });
  } catch (_error) {
    // Algunos motores no dejan reemplazar Notification.
  }
})();
"""


@pytest.fixture(scope="session")
def browser_context_args(
    browser_context_args: dict[str, Any],
    browser_name: str,
    playwright: Playwright,
) -> dict[str, Any]:
    """Pixel 7 en Chromium e iPhone 13 en WebKit (spec 002, plan §7).

    `default_browser_type` no se pasa: el navegador ya lo eligió pytest-playwright.
    El alcance es de sesión porque así está fijada la fixture del plugin (QT-3).
    """
    dispositivos = {"chromium": "Pixel 7", "webkit": "iPhone 13"}
    argumentos = {**browser_context_args, **playwright.devices[dispositivos[browser_name]]}
    argumentos.pop("default_browser_type", None)
    return argumentos


@pytest.fixture(scope="session")
def _servidor_arrancado() -> Iterator[ServidorSimulado]:
    """Arranca el hilo del simulado una vez por sesión (spec 002, R-2)."""
    servidor = ServidorSimulado()
    servidor.arrancar()
    yield servidor
    servidor.detener()


@pytest.fixture
def servidor(_servidor_arrancado: ServidorSimulado) -> ServidorSimulado:
    """Deja el simulado como al principio antes de cada prueba (spec 002, R-2)."""
    _servidor_arrancado.reiniciar()
    return _servidor_arrancado


@pytest.fixture
def pagina(page: Page) -> Page:
    """La página del celular con los contadores ya instalados (spec 002, plan §7)."""
    page.add_init_script(_ARRANQUE)
    return page


@pytest.fixture
def trabajador_real(page: Page) -> Page:
    """Quita el doble de serviceWorker solo en esta página (spec 005, QP-5).

    El resto de los dobles de `_ARRANQUE` sigue activo. Las pruebas de las specs 002 y 004
    usan `pagina` y no ven al trabajador de verdad.
    """
    page.add_init_script("window.__usar_trabajador_real = true;\n" + _ARRANQUE)
    return page


def abrir(pagina: Page, servidor: ServidorSimulado) -> None:
    """Abre la web servida por el simulado, en su mismo origen (spec 002, R-2)."""
    pagina.goto(f"{servidor.origen}/")


def tocar(pagina: Page, *nombres: str) -> None:
    """Pulsa cada control por su `data-prueba`, en el orden recibido (spec 002, plan §7)."""
    for nombre in nombres:
        pagina.locator(f'[data-prueba="{nombre}"]').click()


def sin_dispositivo(cuerpo: object) -> dict[str, object]:
    """Campos del cobro que comprueban las specs 002 y 004, aparte del RF-051 de la 005."""
    assert isinstance(cuerpo, dict)
    return {clave: valor for clave, valor in cuerpo.items() if clave != "dispositivo"}


def sonidos(pagina: Page) -> int:
    """Cuenta play con volumen mayor a 0 y sin muted (spec 002, plan §7)."""
    return int(
        pagina.evaluate(
            """() => window.__sonidos.filter((sonido) => {
              return sonido.volume > 0 && !sonido.muted;
            }).length"""
        )
    )


def vibraciones(pagina: Page) -> list[object]:
    """Devuelve cada patrón pasado a navigator.vibrate (spec 002, plan §7)."""
    return list(pagina.evaluate("() => window.__vibraciones"))


def bloqueos(pagina: Page) -> dict[str, int]:
    """Cuenta pedidos y sueltas del bloqueo de pantalla (spec 002, plan §7)."""
    return dict(
        pagina.evaluate(
            """() => ({
              pedidos: window.__bloqueos_pedidos,
              soltados: window.__bloqueos_soltados,
            })"""
        )
    )


def canales(pagina: Page) -> list[dict[str, str]]:
    """Lista los EventSource con su URL y CONNECTING, OPEN o CLOSED (spec 002, QT-3)."""
    return list(
        pagina.evaluate(
            """() => {
              const nombres = {0: "CONNECTING", 1: "OPEN", 2: "CLOSED"};
              return window.__canales.map((canal) => ({
                url: canal.url,
                estado: nombres[canal.readyState],
              }));
            }"""
        )
    )


def reloj(pagina: Page, hora: float | str | int) -> None:
    """Congela el reloj de la página con margen para que install no quede en el pasado.

    Un número es en segundos Unix (Playwright de Python lo multiplica por 1000), igual que
    `creado_en` y `hora_servidor`; no son milisegundos como en JavaScript.
    """
    inicio = (
        hora - 1
        if isinstance(hora, (int, float))
        else (datetime.fromisoformat(hora.replace("Z", "+00:00")) - timedelta(seconds=1))
    )
    pagina.clock.install(time=inicio)
    pagina.clock.pause_at(hora)
