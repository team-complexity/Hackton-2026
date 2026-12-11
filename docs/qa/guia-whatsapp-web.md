# Guía QA: aviso por WhatsApp en la web

La evidencia completa está en [specs/007-cobro-a-distancia-whatsapp/verification-guide.md](../../specs/007-cobro-a-distancia-whatsapp/verification-guide.md#f6-whatsapp-en-la-web), en la sección F6. Los textos de los dos idiomas están en la [ficha aprobada](../../specs/007-cobro-a-distancia-whatsapp/ficha-f6.md).

## 1. Datos generales

- **Funcionalidad / issue**: casilla y estado del aviso por WhatsApp en el cobro al celular (#48, spec 007, F6).
- **Área**: frontend.
- **Responsable**: Hugo. Codex implementó T053 a T055 y Claude los revisó.
- **Revisor QA**:
- **Fecha**: 2026-12-10.
- **Versión / commit**: `e69ec64` en `feature/48-whatsapp-web` (PR #198).
- **Entorno**: local con el servidor simulado. Sin Meta ni pey.
- **Dispositivos y navegadores**: Chromium (Pixel 7) y WebKit (iPhone 13) en las pruebas automáticas; Safari en macOS para el lector de pantalla.

## 2. Alcance

- **Qué incluye**:
  - la casilla «Avisar también por WhatsApp», marcada por omisión, entre «Celular» y «Enviar cobro»;
  - la línea del aviso en «Cobro en espera»: pendiente, enviado o no llegó;
  - la línea de la confirmación en el recibo: pendiente, enviada o «Pagado, sin confirmar al cliente»;
  - los dos «no llegó» en el aviso amarillo, como «Monto distinto al pedido»;
  - los dos mensajes del filtro de direcciones de internet (422), en español e inglés.
- **Qué no incluye**: el envío real por WhatsApp. Lo hace el backend (F5) y se prueba con Meta en F7.
- **Dependencias**: `web/tests/servidor_simulado.py`, que simula el evento `whatsapp` sin Meta.

## 3. Precondiciones

- **Prueba local:** arranca el servidor simulado desde la raíz y deja abierta su consola de Python:

  ```bash
  PYTHONPATH=../web/tests UV_NO_ENV_FILE=1 uv run --directory backend python -i -c \
    'from servidor_simulado import ServidorSimulado; servidor = ServidorSimulado(); servidor.arrancar(); print(servidor.origen)'
  ```

  Abre la dirección que imprime, en la vista móvil del navegador.
- **Comandos de la consola** (`cobro` es el último creado):

  ```python
  cobro = next(reversed(servidor.cobros))
  servidor.actualizar_whatsapp(cobro, aviso="no_llego")
  servidor.agregar_pago(cobro, 1.50)
  servidor.actualizar_whatsapp(cobro, confirmacion="enviado")
  ```

  Para que la espera empiece en «pendiente», antes de enviar: `servidor.responder_celular(201, {"whatsapp": {"aviso": "pendiente", "confirmacion": None}})`.
- **Datos de prueba:** el celular ficticio `0000004321`, el monto `$1.50` y el concepto `Pastel`. Nunca uses números de otras personas.
- **Estado inicial:** sesión iniciada y la pantalla de cobro con el teclado vacío.

## 4. Casos de prueba

| ID | Caso | Pasos | Resultado esperado | Resultado real | Estado | Evidencia |
|---|---|---|---|---|---|---|
| QA-WA-001 | Casilla marcada | Teclear `$1.50` y abrir «Enviar al celular» | La casilla aparece marcada. Tab va de «Celular» a la casilla y luego a «Enviar cobro» | Como se esperaba | Aprobado | `test_la_casilla_viene_marcada_junto_a_enviar_al_celular` |
| QA-WA-002 | Casilla desmarcada | Desmarcar con Espacio y enviar | Se envía solo por CoDi (`avisar_whatsapp: false`) y la espera no muestra la línea de WhatsApp | Como se esperaba | Aprobado | `test_desmarcada_manda_avisar_whatsapp_falso` |
| QA-WA-003 | Estados de la espera | Enviar y cambiar el aviso a pendiente, enviado y no llegó | «Aviso por WhatsApp pendiente», «Aviso enviado por WhatsApp» y «El aviso de WhatsApp no llegó. Avisa al cliente por otro medio.», con el cobro aún vigente | Como se esperaba | Aprobado | `test_la_espera_dice_si_el_aviso_se_envio_o_no_llego` |
| QA-WA-004 | «No llegó» destacado | `actualizar_whatsapp(cobro, aviso="no_llego")`, y en el recibo `confirmacion="no_llego"` | Las dos líneas van en el aviso amarillo; pendiente y enviado, en gris | Como se esperaba | Aprobado | `test_los_whatsapp_que_no_llegaron_usan_el_aviso_amarillo` (TK-25) |
| QA-WA-005 | Confirmación después del pago | `agregar_pago` y después `actualizar_whatsapp(cobro, confirmacion=...)` con `enviado` y con `no_llego` | Primero «Confirmación por WhatsApp pendiente»; después «Confirmación enviada por WhatsApp» o «Pagado, sin confirmar al cliente». Un solo sonido y el foco no se mueve | Como se esperaba | Aprobado | `test_la_confirmacion_por_whatsapp_se_actualiza_despues_del_pago` |
| QA-WA-006 | Recargar el recibo | Con un pago sin confirmación, recargar la página | «Pagado, sin confirmar al cliente» | Como se esperaba | Aprobado | `test_un_pagado_sin_confirmacion_dice_pagado_sin_confirmar_al_cliente` |
| QA-WA-007 | Filtro de direcciones | `servidor.responder_celular(422, {"detail": "Para avisar por WhatsApp, el concepto no puede llevar direcciones de internet"})` y enviar | El mensaje bajo el formulario, sin crear el cobro y con el foco en «Celular». Al desmarcar la casilla se puede enviar solo por CoDi | Como se esperaba, también con el mensaje del nombre del negocio | Aprobado | `test_el_mensaje_del_filtro_de_direcciones_se_muestra` |
| QA-WA-008 | Inglés | Repetir 003, 005 y 007 con «English» | Los textos de la ficha en inglés | Como se esperaba | Aprobado | Las mismas pruebas, con `idioma=en` |
| QA-WA-009 | Contraste del recibo móvil | Recibo con la línea de WhatsApp a 320 y 390 px | Título y monto con al menos 4.5:1 sobre el fondo más claro que tocan | 9.0:1 en el título y 12.1:1 en el monto a 320 px | Aprobado | `test_el_titulo_del_recibo_con_whatsapp_queda_en_la_zona_oscura` (TK-24) |
| QA-WA-010 | Lector de pantalla | Con VoiceOver en Safari: enviar, cambiar el aviso, pagar y cambiar la confirmación | Se escucha la primera línea de la espera y del recibo, y cada cambio posterior | VoiceOver leyó «pendiente» al abrir la espera, después «enviado» y la línea completa de «no llegó»; en el recibo, «Confirmación por WhatsApp pendiente» y después «Pagado, sin confirmar al cliente» | Aprobado | Hugo, 2026-12-10, Safari en macOS con el simulado |
| QA-WA-011 | WhatsApp real | Enviar a un celular del equipo en la demo | El cliente recibe la plantilla y la línea cambia a «enviado» |  | Bloqueado | Depende de F7 (webhook de Meta en la demo y la plantilla aprobada) |

## 5. Accesibilidad y UX

- [x] Navegable por teclado: Tab, Espacio y Enter en Chromium y WebKit.
- [x] Foco visible: el anillo de la casilla y del botón mide 3 px.
- [x] Labels y nombres accesibles: la casilla se llama «Avisar también por WhatsApp».
- [x] Mensajes de estado comprensibles: las dos líneas usan `role="status"` y no mueven el foco.
- [x] Anuncio con lector de pantalla: VoiceOver lee la primera línea de la espera y del recibo, y cada cambio (QA-WA-010).
- [x] Funciona en 320 px sin scroll horizontal.
- [x] No hay animaciones nuevas.
- [x] Contraste revisado: medido en píxeles en el recibo móvil (QA-WA-009), y el aviso amarillo usa los mismos colores que «Monto distinto al pedido».

## 6. Regresión

- [x] No rompe el cobro con QR ni el cobro al celular: la prueba de T030 ahora espera `avisar_whatsapp: true` por omisión (TK-23).
- [x] No rompe pruebas existentes: 753 aprobadas y 119 omitidas en la web, local y en el CI de #198.
- [x] No expone secretos ni datos sensibles: la espera solo muestra los últimos 4 dígitos del celular.

## 7. Evidencia

- **Capturas:** espera y recibo con «no llegó» a 320, 390 y 1440 px, en español e inglés, revisadas en T055 y TK-25.
- **Registros:** no aplica; todo corre en el servidor simulado.
- **Casos automatizados ejecutados:** `web/tests/test_whatsapp_web.py` en Chromium y WebKit, y la suite completa de la web en el CI de #198.

## 8. Resultado

- **Estado final**: Aprobado con observaciones.
- **Observaciones**:
  - todo lo de la web está probado, incluido el lector de pantalla;
  - el envío real por WhatsApp se prueba en F7, con Meta.
- **Bugs abiertos**: ninguno.
