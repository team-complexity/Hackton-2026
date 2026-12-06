# Comprobación rápida: Spec 007 — Cobro a distancia y WhatsApp (C1 y C2)

- **Plan**: [plan.md](plan.md) · **Contratos**: [contracts/](contracts/) · **Modelo**: [data-model.md](data-model.md)
- Guía para comprobar de punta a punta que C1 y C2 funcionan. No sustituye la `verification-guide.md` de cada fase.

> **Reglas.** Las pruebas automáticas nunca llaman a pey ni a Meta reales. Los cobros reales son solo de $0.01, a celulares del equipo y con autorización de Hugo en ese momento. Los secretos no se imprimen: para saber si están configurados se usa `GET /salud`.

---

## 1. Requisitos previos

| Qué | Dueño | Cómo se comprueba |
|---|---|---|
| Migraciones `0001` a `0007` aplicadas | Hugo | `uv run --directory backend python -m app.migraciones estado` sin pendientes |
| Llave y secreto del webhook de pey en `backend/.env` | Hugo | `GET /salud` → `llave_pey: true`, `secreto_aviso_pey: true` |
| Webhook de pey apuntando a `https://<túnel>/webhooks/pey` | Hugo | Portal de pey |
| `WEB_ORIGIN` con la dirección HTTPS del túnel primero | Hugo | El enlace de respaldo se crea sin 503 |
| Celular del equipo con cobros por notificación de CoDi activados en su banco | Hugo (F0) | Recibe el push de la prueba 3.1 |
| **[C2]** App de Meta, número de prueba y teléfonos del equipo registrados (máximo 5) | Hugo (F0) | Panel de Meta |
| **[C2]** Las 4 variables `WHATSAPP_*` en `backend/.env`, con el token **permanente** de un usuario del sistema (QP-7) | Hugo | `GET /salud` → `whatsapp_configurado: true`; el panel de Meta muestra que el token no vence |
| **[C2]** Webhook de Meta apuntando a `https://<túnel>/webhooks/whatsapp`, verificado | Hugo | Panel de Meta: verificación correcta |
| **[C2]** Plantillas `aviso_de_cobro`, `enlace_de_pago` y `pago_confirmado` aprobadas | Hugo | Panel de Meta. Si no están, se usa el plan B: el cliente escribe "hola" antes |

## 2. Pruebas automáticas

Desde la raíz del repositorio:

```bash
uv run --directory backend pytest -q
```

```bash
uv run --directory backend ruff check .
```

```bash
uv run --directory backend ruff format --check .
```

```bash
uv run --directory backend pytest ../web -q
```

**Resultado esperado:** todo en verde, incluidas las pruebas nuevas de la estrategia del plan (§7). El punto de partida es 330 pruebas del backend que pasan (H-15).

## 3. Escenarios manuales del corte 1

Con el servidor corriendo detrás del túnel y una sesión iniciada en la web.

### 3.1 Push CoDi pagado (CE-001)

1. En la pantalla de cobro: monto `0.01`, concepto `Prueba push`, duración 10 min.
2. "Enviar al celular" con el celular del equipo.
3. **Esperado:** la pantalla muestra el cobro en espera con `$0.01` y los últimos 4 dígitos, sin QR.
4. Aceptar el push en la app del banco.
5. **Esperado:** en menos de 3 s la web pasa a pagado, con la notificación y la bocina de la spec 005. En cobros anteriores aparece con la marca "al celular".

### 3.2 Enlace de respaldo (CE-002)

1. Crear otro cobro al celular de `0.01` y **no** aceptar el push.
2. "Crear enlace de pago" → copiar el enlace y abrirlo en otro teléfono.
3. Pagar con CoDi en la página de pey.
4. **Esperado:** pey regresa a "Listo. El negocio recibirá la confirmación."; la web pasa a pagado por el aviso de pey, no por la página.

### 3.3 Casos sin dinero

| Caso | Cómo | Esperado |
|---|---|---|
| Monto vacío o *sin vencimiento* | Dejar el monto vacío; luego elegir *sin vencimiento* | "Enviar al celular" desactivado; con *sin vencimiento* dice "Elige una duración" |
| Celular mal escrito | `+52 55 1234 5678` | "Escribe los 10 dígitos del celular, sin +52"; no se llama a pey |
| Cancelar | Crear un cobro al celular y cancelarlo | Vista de cancelado; si luego se acepta el push, el pago se registra como tardío |
| Vencer | Duración de 6 min y esperar | Vista de vencido; el enlace ya no se puede crear |
| Tope por celular | 4 cobros al mismo celular el mismo día | El cuarto: "Ese celular ya recibió 3 cobros hoy…" |
| Tope por cuenta | 6 cobros al celular desde una cuenta gratuita | El sexto: "Llegaste a 5 cobros al celular hoy…" |
| Tope de registros | 4 cuentas nuevas desde la misma conexión | La cuarta: "Ya se crearon 3 cuentas hoy desde esta conexión…" |
| Celular oculto | Revisar las respuestas en las herramientas del navegador | Ninguna trae los 10 dígitos, solo `celular_ultimos4` |
| Notificación del dueño | Con la notificación de la spec 005 activada, pagar un cobro al celular con la web cerrada | Llegan la notificación y la bocina, como con un QR (QP-3) |

Los casos de tope gastan cobros reales de pey: hacerlos con pey simulado en local o, en la demo, solo con autorización de Hugo.

## 4. Escenarios manuales del corte 2

### 4.1 Respuesta fija (CE-003)

1. Desde un teléfono registrado, escribir "hola" al número de prueba, 10 veces.
2. **Esperado:** cada vez llega el mensaje fijo en menos de 5 s.

### 4.2 Cobro con aviso y confirmación por WhatsApp (CE-004)

1. Cobro al celular de `0.01` a un teléfono registrado, con "Avisar también por WhatsApp" marcada (viene marcada).
2. **Esperado:** llegan el push y el mensaje de WhatsApp con el negocio, el monto y el concepto. La web dice que el aviso se envió.
3. Aceptar el push.
4. **Esperado:** la web pasa a pagado y en menos de 10 s llega por WhatsApp "Recibimos tu pago de $0.01 en {negocio}. ¡Gracias!".

### 4.3 Casos de WhatsApp

| Caso | Cómo | Esperado |
|---|---|---|
| Casilla desmarcada | Desmarcarla y enviar | Solo sale el push |
| Teléfono sin WhatsApp o no registrado en el número de prueba | Enviar con la casilla marcada | El push sale igual; la web dice que el mensaje no llegó |
| Fuera de la ventana de 24 h | Teléfono que no ha escrito en 24 h | El aviso llega con la plantilla |
| Enlace por WhatsApp | Crear el enlace de un cobro con aviso | El cliente recibe el enlace por WhatsApp; fuera de la ventana, con la plantilla `enlace_de_pago` |
| Concepto con dirección | Concepto `paga en bit.ly/x` con la casilla marcada | "Para avisar por WhatsApp, el concepto no puede llevar direcciones de internet"; sin la casilla se acepta |
| Firma falsa | `curl` a `/webhooks/whatsapp` sin firma | 401 |

## 5. Al terminar

- Cada cierre de fase (F4, F7) escribe su sección en `verification-guide.md` con lo comprobado aquí.
- Si algo no pasa, se anota como TK-n en el registro de implementación del plan.
