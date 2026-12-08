# Guía QA: cobro al celular

La evidencia completa de cada fase está en [specs/007-cobro-a-distancia-whatsapp/verification-guide.md](../../specs/007-cobro-a-distancia-whatsapp/verification-guide.md), en las secciones F3 (la web) y F4 (la demo).

## 1. Datos generales

- **Funcionalidad / issue**: cobro a distancia con push CoDi y enlace de respaldo (#36, spec 007, corte 1).
- **Área**: frontend, backend e integraciones.
- **Responsable**: Hugo. Codex implementó F1 a F3 y Claude las revisó.
- **Revisor QA**:
- **Fecha**: 2026-12-08.
- **Versión / commit**: `a15e0d3` en `feature/36-cobro-a-distancia` (PR #176).
- **Entorno**: local con el servidor simulado, y la demo con pey real.
- **Dispositivos y navegadores**: Chromium (Pixel 7) y WebKit (iPhone 13) en las pruebas automáticas; el iPhone de Hugo en la demo.

## 2. Alcance

- **Qué incluye**:
  - "Enviar al celular" junto a "Cobrar", con el mismo monto, concepto y duración;
  - el campo del celular y la vista de espera en lugar del QR;
  - el enlace de respaldo, con copiar y compartir;
  - cancelar, vencer y nuevo cobro;
  - la vista pagada con "al celular", el método de pago y "Pagado dos veces".
- **Qué no incluye**: el aviso por WhatsApp. Es el corte 2 (#46 y #48).
- **Dependencias**:
  - para la prueba local, `web/tests/servidor_simulado.py`, sin pey;
  - para la demo, pey real y un celular con CoDi activo.

## 3. Precondiciones

- **Prueba local:** arranca el servidor simulado desde la raíz y deja abierta su consola de Python:

  ```bash
  PYTHONPATH=../web/tests UV_NO_ENV_FILE=1 uv run --directory backend python -i -c \
    'from servidor_simulado import ServidorSimulado; servidor = ServidorSimulado(); servidor.arrancar(); print(servidor.origen)'
  ```

  Abre la dirección que imprime, en la vista móvil del navegador.
- **Datos de prueba:** el celular ficticio `0000004321`, el monto `$1.50` y el concepto `Pastel`. Nunca uses números de otras personas.
- **Estado inicial:** sesión iniciada y la pantalla de cobro con el teclado vacío.

## 4. Casos de prueba

| ID | Caso | Pasos | Resultado esperado | Resultado real | Estado | Evidencia |
|---|---|---|---|---|---|---|
| QA-CEL-001 | Botón junto a "Cobrar" | Teclear `$1.50` | "Enviar al celular" aparece junto a "Cobrar" | Como se esperaba | Aprobado | `test_enviar_al_celular_esta_junto_a_cobrar` |
| QA-CEL-002 | Monto vacío o 0 | Borrar el monto o escribir 0 | "Enviar al celular" desactivado | Como se esperaba, también en la demo | Aprobado | Prueba automática y demo (T039) |
| QA-CEL-003 | Sin vencimiento | Con monto, elegir "Sin vencimiento" | Botón desactivado y el texto «Elige una duración» | Como se esperaba, también en la demo | Aprobado | Prueba automática y demo (T039) |
| QA-CEL-004 | Celular mal escrito | Enviar `+52 55 1234 5678` o solo 4 dígitos | «Escribe los 10 dígitos del celular, sin +52», sin crear el cobro | En la demo: 422 y sin llamar a pey | Aprobado | Registro del servidor (T039) |
| QA-CEL-005 | Espera | Enviar al `0000004321` en el simulado | La espera muestra el monto, el concepto y solo «Celular terminado en 4321» | Como se esperaba | Aprobado | `test_la_vista_de_espera_muestra_monto_y_ultimos_4` |
| QA-CEL-006 | Enlace de respaldo | En la espera, tocar «Crear enlace de pago» y después «Copiar enlace» y «Compartir enlace» | Aparece la dirección. Copiar dice «Enlace copiado.». Compartir abre el menú del teléfono, o copia si no hay menú | Como se esperaba. En la demo pey creó el enlace y se abrió | Aprobado | Prueba automática y demo (T038) |
| QA-CEL-007 | Push rechazado | En el simulado: `servidor.responder_celular(502, {"detail": "No se pudo enviar el cobro a ese celular.", "puede_usar_enlace": True})` y enviar | Se ofrece «Crear enlace de pago», que abre una espera con la dirección lista | Como se esperaba. En la demo, pey rechazó el ficticio y se ofreció el enlace | Aprobado | `test_si_pey_rechaza_el_push_se_ofrece_crear_el_enlace` |
| QA-CEL-008 | Respuesta dudosa | En el simulado: `servidor.responder_celular(502)` y enviar | Solo el mensaje del servidor, sin ofrecer el enlace | Como se esperaba | Aprobado | `test_si_la_respuesta_es_dudosa_solo_dice_intenta_de_nuevo` |
| QA-CEL-009 | Tope por celular | Un cuarto cobro del día al mismo celular | «Ese celular ya recibió 3 cobros hoy…» sin llamar a pey | Como se esperaba en la demo | Aprobado | Registro del servidor (T039) |
| QA-CEL-010 | Pago recibido | En el simulado: `servidor.agregar_pago(next(reversed(servidor.cobros)), 1.50)` | Vista verde y sonido, igual que con el QR, con la marca «al celular» | Como se esperaba en el simulado | Aprobado con observaciones | `test_el_pago_de_un_cobro_al_celular_reacciona_como_el_qr`. Con pey real no se pudo comprobar (TK-12) |
| QA-CEL-011 | Tarjeta y doble pago | Un segundo pago simulado con `metodo="CARD"` | La vista dice «Tarjeta» y «Pagado dos veces» | Como se esperaba | Aprobado | `test_un_pago_con_tarjeta_muestra_el_metodo` y `test_pagado_dos_veces_se_marca` |
| QA-CEL-012 | Cancelar y vencer | Cancelar un cobro en espera; dejar vencer otro | Vuelve al teclado; «Cobro vencido» con «Nuevo cobro» | Como se esperaba en el simulado | Aprobado con observaciones | Pruebas automáticas. En la demo no se pudo crear un cobro en espera (TK-13) |
| QA-CEL-013 | Sin conexión | Poner el teléfono en modo avión y enviar | «Sin conexión. Revisa tu internet.», conservando lo escrito |  | Pendiente | No tiene prueba automática; se revisa a mano |
| QA-CEL-014 | Pago real por push | En la demo, $0.01 por push a un celular propio y aceptarlo en el banco | «Pago recibido» en menos de 3 s | pey aceptó 5 push y los dejó en `PENDING`; no llegaron a BBVA | Bloqueado | TK-12, TK-14. Se reintenta con otro banco en F7 |

## 5. Accesibilidad y UX

- [ ] Navegable por teclado, revisado a mano.
- [x] Foco visible. Al abrir el formulario el foco pasa a «Celular», y al crear el enlace pasa a su dirección.
- [x] Labels y nombres accesibles: «Celular» y «Enlace de pago».
- [x] Mensajes de estado y error comprensibles: los del servidor, con `aria-live`.
- [x] Funciona en 320 px sin scroll horizontal, también con zoom al 200 %.
- [x] No hay animaciones nuevas.
- [ ] Contraste revisado a mano.

## 6. Regresión

- [x] No rompe el flujo de cobro con QR: las 569 pruebas de la web que ya existían siguen en verde.
- [x] No rompe pruebas existentes: 460 del backend y 629 de la web en verde.
- [x] No expone secretos ni datos sensibles: el celular completo no aparece en respuestas, registros, la página ni el almacenamiento del navegador.

## 7. Evidencia

- **Capturas o video:** pendiente.
- **Registros:** los del servidor de la demo, citados en la sección F4 de la guía de verificación, solo con los últimos 4 dígitos.
- **Casos automatizados ejecutados:** `web/tests/test_cobro_al_celular.py` (30 por motor) y `backend/tests/test_cobro_al_celular.py`, `test_topes.py` y `test_enlace_de_respaldo.py`.

## 8. Resultado

- **Estado final**: Aprobado con observaciones.
- **Observaciones**:
  - todo lo de nuestro lado está probado;
  - el pago real por push y por enlace no se pudo comprobar, porque las solicitudes de CoDi que manda pey no llegan a BBVA (TK-12);
  - cancelar y vencer al celular solo están probados con el servidor simulado (TK-13).
- **Bugs abiertos**: ninguno en el código. El bloqueo de pey con BBVA se reintenta con otro banco en F7.
