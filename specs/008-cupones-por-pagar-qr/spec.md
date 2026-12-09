# Spec 008: Cupones por pagar con QR

- **ID**: `008-cupones-por-pagar-qr`
- **Fecha**: `2026-12-09`
- **Estado**: `Aprobada`. Redactada y aprobada el 2026-12-09 tras resolver las 2 decisiones de canje (`E-1`, `E-2`), alineada con #128 (PR #188), #129, #40 y #37. Sin marcas `[NECESITA ACLARACIÓN]` abiertas.
- **Rama**: `feature/136-spec-008-cupones-por-pagar-qr`
- **Issues**: #136 (escribir la spec 008), #128 (N-13: emitir el cupón al pagar), #129 (N-14: enseñar el cupón y su página pública), #37 (aplicar cupones al monto antes de generar el QR), #40 (pantalla Premium). Función F-09 del [flujo de construcción](../../docs/flujo-de-construccion.md).
- **Entrada**: "Escribir la spec 008: Cupones por pagar con QR (#136). Cubre #37, #40, N-13 (#128) y N-14 (#129). Cuando un cliente paga con QR, recibe un cupón anónimo, de un solo uso y con vigencia, emitido una sola vez al confirmarse el pago (principio II). El negocio configura su promoción, la pantalla muestra el QR del cupón para escanear con la cámara normal y abrir su página pública, y en la siguiente compra el negocio aplica el código del cupón antes de generar el QR CoDi para reducir el monto."

> **Notas para los comandos de spec-kit.**
> - `RF-###` equivale a *Functional Requirement* (FR-###).
> - `CE-###` equivale a *Success Criterion* (SC-###).
> - `[NECESITA ACLARACIÓN: …]` equivale a *NEEDS CLARIFICATION*.
>
> La spec describe **QUÉ** y **POR QUÉ**. Están prohibidos el stack, la arquitectura, los nombres de archivos, los esquemas de datos, los algoritmos y las firmas de funciones: eso va en `plan.md` y `tasks.md`. Toda la spec se escribe en español.

---

## 1. Contexto y propósito (por qué)

Para que los clientes de una tiendita, fonda o ferretería prefieran pagar con **CoDi** en lugar de efectivo o tarjeta, necesitan un beneficio inmediato. Al mismo tiempo, el negocio quiere que el cliente regrese sin regalar comisiones a bancos ni instalar sistemas complejos de puntos.

Esta spec introduce un ciclo sencillo de **recompensa por pagar con QR**:

1. El negocio configura su **promoción** (por ejemplo, «10 % de descuento en tu siguiente compra», válida por 7 días).
2. Cuando un cobro QR se confirma como **pagado** (una sola vez, principio II), el sistema emite automáticamente un **cupón anónimo**, de un solo uso y con vigencia.
3. La pantalla del negocio enseña el cupón y su enlace/QR para que el cliente lo escanee **con la cámara normal** de su celular y vea su código en una página pública.
4. En la siguiente visita, el dueño teclea el código del cupón antes de generar el QR CoDi; el sistema valida el cupón, calcula el monto con descuento y genera el cobro CoDi por el importe final. El uso del cupón se consume únicamente cuando ese cobro se confirma como pagado (principio II).

Además, esta función demuestra en vivo una de las líneas clave del modelo de monetización (cupones patrocinados por marcas y lealtad en `docs/monetizacion.md`).

### 1.1 Glosario

Los términos *negocio*, *dueño*, *cliente*, *cobro*, *pago*, *cuenta del negocio* y los estados del cobro significan lo mismo que en las specs [001](../001-backend-mvp/spec.md#11-glosario) y [002](../002-web-mvp/spec.md#11-glosario).

| Término | Significado en esta spec |
|---|---|
| Promoción del negocio | Regla configurable de cada negocio que decide si se emite un cupón tras un cobro QR pagado, de qué tipo (porcentaje o monto fijo), por cuánto valor, con qué monto mínimo de compra y por cuántos días de vigencia. |
| Cupón emitido | Premio anónimo de un solo uso, con código único, beneficio y fecha de vencimiento, generado automáticamente al confirmarse un cobro QR. |
| Cupón manual | Cupón creado directamente por el dueño (por ejemplo, para una campaña o convenio) con código propio, vigencia y límite de usos. |
| Página pública del cupón | Página accesible sin iniciar sesión que el cliente abre con la cámara normal de su celular para ver su código, beneficio, vigencia y estado (*vigente*, *usado* o *vencido*). |
| Canje | Aplicación de un cupón vigente sobre el monto de una nueva compra antes de crear el cobro CoDi. El uso del cupón solo se descuenta al confirmarse el pago real. |

---

## 2. Escenarios de usuario y pruebas *(obligatorio)*

### Historia 1 — Configurar la promoción de cupones del negocio (Prioridad: P1)

**Como** dueño del negocio, **quiero** activar y configurar mi promoción de cupones (porcentaje o monto fijo, vigencia en días, monto mínimo y mensaje opcional), **para** premiar automáticamente a los clientes que me pagan con QR sin hacerlo a mano.

**Por qué esta prioridad:** sin una promoción activa, el negocio no puede emitir cupones al cobrar.

**Prueba independiente:** con sesión iniciada, activar una promoción de «10 % de descuento, vigencia 7 días, monto mínimo $0», recargar y comprobar que la configuración se conserva y que solo pertenece a esa cuenta.

**Escenarios de aceptación:**

1. **Dado** un dueño con sesión iniciada, **cuando** activa su promoción indicando tipo (*porcentaje* o *monto*), valor válido, vigencia entre 1 y 365 días, monto mínimo opcional y mensaje opcional, **entonces** el sistema guarda la promoción para ese negocio y confirma el cambio.
2. **Dado** un dueño configurando su promoción, **cuando** ingresa un porcentaje mayor a 100, un valor menor o igual a 0, una vigencia fuera de 1 a 365 días o un monto mínimo negativo, **entonces** el sistema rechaza la configuración con un mensaje claro en español.
3. **Dado** un dueño con la promoción activa, **cuando** decide desactivarla, **entonces** los cobros futuros dejan de emitir cupones nuevos, sin invalidar los cupones ya emitidos que sigan vigentes.

---

### Historia 2 — Emitir un cupón único al pagar con QR y mostrar su página pública (Prioridad: P1)

**Como** cliente que paga con CoDi, **quiero** recibir un cupón anónimo al confirmarse mi pago y poder verlo en mi celular con la cámara normal, **para** guardarlo y usarlo en mi siguiente compra sin dar datos personales ni instalar nada.

**Por qué esta prioridad:** entrega el valor visible en el mostrador tras el «Pago recibido» y materializa los principios I y II en la emisión.

**Prueba independiente:** con promoción activa, crear un cobro QR real de $0.01, pagarlo desde la app del banco, comprobar que se emite exactamente un cupón, abrir su página pública en otro celular sin sesión y verificar que muestra negocio, beneficio, código y fecha de vigencia.

**Escenarios de aceptación:**

1. **Dado** un negocio con promoción activa y un cobro QR *pendiente* cuyo pago cumple el monto mínimo, **cuando** el servidor confirma el primer pago real, **entonces** el sistema emite exactamente un cupón anónimo de un solo uso con vigencia calculada desde ese momento y devuelve su código y enlace público.
2. **Dado** un cobro QR que ya emitió su cupón al confirmarse el pago, **cuando** el proveedor de cobros reenvía el aviso o entra un segundo pago en el mismo cobro, **entonces** el sistema no emite un segundo cupón.
3. **Dado** un cobro cuyo monto pagado es menor al monto mínimo configurado o cuya promoción está inactiva, **cuando** se confirma el pago, **entonces** el pago se registra normalmente y no se emite ningún cupón.
4. **Dado** un cliente que abre el enlace público del cupón en su celular sin iniciar sesión, **cuando** carga la página, **entonces** ve el nombre del negocio, el beneficio, el código en grande, la vigencia y el estado actual (*vigente*, *usado* o *vencido*), sin exponer datos internos del negocio ni datos personales.

---

### Historia 3 — Aplicar un cupón válido al monto antes de generar el QR (Prioridad: P1 · #37)

**Como** dueño del negocio, **quiero** teclear el código de un cupón antes de cobrar, **para** aplicar el descuento automáticamente sobre el monto del QR CoDi y registrar que ese cupón se usó cuando llegue el pago.

**Por qué esta prioridad:** cierra el ciclo completo de recompra y cumple el issue #37.

**Prueba independiente:** con un cupón vigente de 10 % emitido previamente, iniciar un cobro de $10.00 aplicando el código, verificar que el QR se crea por $9.00 (guardando monto original $10.00 y el cupón usado), pagar $9.00 (o en demo, probar con valores de $0.01 tras descuento) y comprobar que el cupón pasa a estado *usado* y ya no puede canjearse otra vez.

**Escenarios de aceptación:**

1. **Dado** un dueño creando un cobro con monto fijo y un código de cupón *vigente* de su propio negocio, **cuando** solicita crear el cobro, **entonces** el sistema calcula el descuento en el servidor, guarda el monto original y el monto con descuento, y genera el QR CoDi por el monto final.
2. **Dado** un cobro creado con cupón aplicado que aún sigue *pendiente* o se *cancela* sin pagarse, **cuando** el dueño consulta el cupón, **entonces** el uso del cupón no se ha consumido y el cliente todavía puede usarlo en otro intento.
3. **Dado** un cobro creado con cupón aplicado, **cuando** el servidor confirma el pago real, **entonces** el sistema incrementa el contador de usos del cupón una sola vez; si era de un solo uso, el cupón pasa a estado *usado* y su página pública lo refleja de inmediato.
4. **Dado** un código inexistente, de otro negocio, vencido, inactivo o con usos agotados, **cuando** el dueño intenta aplicarlo al crear un cobro, **entonces** el sistema rechaza el cupón con un mensaje claro y no crea el cobro con descuento.

---

### Historia 4 — Consultar y gestionar cupones del negocio (Prioridad: P2)

**Como** dueño del negocio, **quiero** ver los cupones emitidos y crear cupones manuales para campañas locales, **para** llevar control de qué promociones están activas y cuántas se han canjeado.

**Por qué esta prioridad:** complementa la operación diaria del negocio y respalda el modelo de campañas con marcas.

**Prueba independiente:** desde la cuenta del negocio, crear un cupón manual con código propio y límite de usos, listar los cupones del negocio y comprobar que otra cuenta no puede verlos ni canjearlos.

**Escenarios de aceptación:**

1. **Dado** un dueño con sesión iniciada, **cuando** consulta la lista de cupones de su negocio, **entonces** ve cada cupón con su código, beneficio, estado (*vigente*, *usado* o *vencido*), usos realizados frente a usos máximos y fecha de vigencia.
2. **Dado** un dueño creando un cupón manual, **cuando** ingresa un código válido (3 a 20 caracteres alfanuméricos, guion o guion bajo), tipo, valor, vigencia opcional y usos máximos opcionales, **entonces** el sistema crea el cupón solo para su negocio e impide duplicar un código ya existente en ese mismo negocio.

---

## 3. Requisitos *(obligatorio)*

### 3.1 Requisitos funcionales (notación EARS)

**Promoción del negocio**

- **RF-001** (Dirigido por evento): CUANDO un dueño con sesión iniciada configura la promoción de cupones de su negocio con datos válidos, EL SISTEMA guardará si está activa, el tipo (*porcentaje* o *monto*), el valor, los días de vigencia (1 a 365), el monto mínimo (>= 0) y el mensaje opcional (máximo 120 caracteres).
- **RF-002** (No deseado): SI al configurar una promoción el tipo es inválido, el valor es <= 0, el porcentaje supera 100, la vigencia queda fuera de 1 a 365 días, el monto mínimo es negativo o el mensaje excede 120 caracteres, ENTONCES EL SISTEMA rechazará la solicitud con un mensaje claro en español.
- **RF-003** (Ubicuo): EL SISTEMA aislará las promociones y cupones por cuenta de negocio de modo que una cuenta nunca pueda ver, editar ni canjear promociones o cupones de otra cuenta.

**Emisión automática al pagar con QR (N-13 / #128)**

- **RF-004** (Dirigido por evento): CUANDO un cobro QR de un negocio con promoción activa pasa por única vez de *pendiente* a *pagado* con un monto recibido mayor o igual al monto mínimo de la promoción, EL SISTEMA emitirá automáticamente un cupón anónimo con código único, un solo uso máximo y vigencia calculada desde el instante del pago.
- **RF-005** (Ubicuo): EL SISTEMA garantizará que un mismo cobro QR nunca emita más de un cupón, aunque el proveedor de cobros reenvíe el aviso de pago o entren pagos adicionales sobre ese mismo cobro.
- **RF-006** (No deseado): SI la promoción del negocio está inactiva o el monto recibido es menor al monto mínimo configurado, ENTONCES EL SISTEMA registrará el pago normalmente sin emitir ningún cupón.
- **RF-007** (Ubicuo): EL SISTEMA emitirá cupones de forma completamente anónima, sin solicitar ni almacenar nombre, teléfono, correo ni datos bancarios del cliente que pagó.
- **RF-008** (No deseado): SI un cobro QR fue creado aplicando previamente un cupón de descuento, ENTONCES EL SISTEMA no emitirá un nuevo cupón al confirmarse ese pago para evitar descuentos en cadena.

**Página pública del cupón (N-14 / #129)**

- **RF-009** (Ubicuo): EL SISTEMA generará para cada cupón emitido un enlace público difícil de adivinar para impedir la enumeración de cupones ajenos.
- **RF-010** (Dirigido por evento): CUANDO un cliente abre el enlace público de un cupón válido sin iniciar sesión, EL SISTEMA mostrará una página legible desde 320 px de ancho con el nombre del negocio, el beneficio, el código en grande, el mensaje opcional, la fecha de vigencia y el estado (*vigente*, *usado* o *vencido*).
- **RF-011** (No deseado): SI alguien abre un enlace público de cupón inválido o inexistente, ENTONCES EL SISTEMA responderá que el cupón no está disponible sin revelar información de ningún negocio.
- **RF-012** (Ubicuo): EL SISTEMA aplicará límites de peticiones por dirección IP en las consultas públicas de cupones y protegerá el contenido mostrado contra inyección de código.

**Canje de cupones antes de generar el QR (#37)**

- **RF-013** (Dirigido por evento): CUANDO un dueño solicita crear un cobro con monto fijo e incluye un código de cupón válido, activo, dentro de vigencia y con usos disponibles perteneciente a su negocio, EL SISTEMA calculará el descuento en el servidor, conservará el monto original y generará el cobro CoDi por el monto descontado.
- **RF-014** (No deseado): SI el código de cupón no existe, pertenece a otro negocio, está inactivo, vencido o con usos agotados, ENTONCES EL SISTEMA rechazará la creación del cobro con un mensaje claro para el dueño indicando el motivo.
- **RF-015** (No deseado): SI el cupón se intenta aplicar sobre un cobro de monto libre (sin monto fijo), ENTONCES EL SISTEMA rechazará la solicitud explicando que los cupones requieren un monto fijo.
- **RF-016** (No deseado): SI el descuento del cupón es mayor o igual al monto original de la compra (dejando el importe final en $0.00 o menor), ENTONCES EL SISTEMA rechazará la aplicación del cupón con un mensaje claro indicando que el monto de la compra debe ser mayor al descuento.
- **RF-017** (Dirigido por evento): CUANDO un cobro que tiene un cupón aplicado pasa por única vez de *pendiente* a *pagado*, EL SISTEMA incrementará en 1 los usos del cupón; si el cobro vence o se cancela sin pagarse, el uso del cupón no se consume.
- **RF-018** (Ubicuo): EL SISTEMA garantizará que un cupón de un solo uso no pueda superar su límite de usos aunque se creen dos cobros simultáneos con el mismo código (si el cupón ya alcanzó su límite al confirmarse el segundo pago, el pago real nunca se pierde y se registra normalmente).

**Gestión y listado**

- **RF-019** (Dirigido por evento): CUANDO un dueño consulta los cupones de su negocio, EL SISTEMA mostrará los cupones emitidos y manuales con código, beneficio, estado, usos realizados, usos máximos y vigencia.
- **RF-020** (Dirigido por evento): CUANDO un dueño crea un cupón manual con código único en su negocio (3 a 20 caracteres alfanuméricos, guion o guion bajo), tipo, valor, vigencia opcional y usos máximos opcionales, EL SISTEMA lo guardará listo para canjearse.

### 3.2 Entidades clave

- **Promoción del negocio**: configuración única por negocio (activa, tipo, valor, vigencia en días, monto mínimo, mensaje opcional y fecha de actualización).
- **Cupón**: código único por negocio, tipo (*porcentaje* o *monto*), valor, vigencia (*desde* y *hasta*), usos máximos, usos consumidos, estado activo, referencia opcional al cobro que lo originó y token público opcional para su página de cliente.
- **Cobro con cupón**: cobro existente enriquecido con el monto original antes del descuento y la referencia al cupón aplicado.

---

## 4. Casos límite y manejo de errores

Por la constitución (principio VIII), toda spec con cobros define explícitamente estos casos:

| Caso | Comportamiento esperado | Requisitos |
|---|---|---|
| **Pago tardío** (llega después de vencer el QR) | El sistema nunca pierde el pago: registra el pago real. Si el cobro cumplía la promoción y era su primer pago, emite el cupón una sola vez (o consume el uso del cupón aplicado en ese cobro). | RF-004, RF-005, RF-017 |
| **Monto distinto** al pedido | El pago real se registra sin perderse. Para emisión automática se evalúa el monto realmente recibido contra el monto mínimo de la promoción; si no lo alcanza, no se emite cupón. | RF-004, RF-006 |
| **Fallas de pey o del aviso (webhook)** | Si falla la emisión del cupón tras confirmarse un pago, el pago nunca se revierte ni se pierde (el fallo queda registrado en logs). Si el webhook se retrasa y el pago llega por consulta de respaldo del servidor, el cupón se emite igual una sola vez. | RF-004, RF-005 |
| **Devoluciones** | PAGO FÁCIL no procesa devoluciones automáticas. Si un negocio devuelve dinero por fuera de la app, puede desactivar el cupón emitido si aún no se ha usado. | RF-003, RF-014 |
| **Dos cobros simultáneos con el mismo cupón de un uso** | Al pagarse el primero, el cupón queda *usado*. Si el segundo cobro también se paga, el pago real se registra sin perderse y no se incrementa el contador más allá de `usos_maximos`. | RF-017, RF-018 |
| **Cobro con cupón cancelado o vencido sin pago** | El cupón conserva su uso disponible porque solo se consume al confirmarse el pago real (principio II). | RF-017 |

---

## 5. Fuera de alcance *(obligatorio)*

| Fuera de alcance | Dónde se resuelve |
|---|---|
| Cashback con dispersión automática de dinero al cliente | Post-hackathon (`docs/monetizacion.md` §3.3) |
| Portal de autogestión para marcas patrocinadoras | Post-hackathon (`docs/monetizacion.md` §3.2) |
| Envío del cupón por SMS o correo electrónico | Fuera de alcance: los cupones son anónimos (sin datos del cliente) |
| Acumulación de varios cupones en un mismo cobro | Post-hackathon (máximo un cupón por cobro en esta versión) |
| Emisión automática de cupones en cobros a distancia (WhatsApp/push) | Post-hackathon (en esta versión aplica a cobros QR en mostrador) |

---

## 6. Criterios de éxito *(obligatorio)*

- **CE-001**: Un negocio activa una promoción, realiza un cobro QR real de $0.01, y al confirmarse el pago se emite exactamente un cupón visible en su página pública sin iniciar sesión.
- **CE-002**: 0 % de cupones duplicados ante reenvíos de webhooks o pagos adicionales sobre el mismo cobro.
- **CE-003**: Un cupón vigente reduce correctamente el monto del nuevo QR CoDi calculado en el servidor, y pasa a estado *usado* únicamente cuando ese cobro se confirma como pagado.
- **CE-004**: 100 % de los cupones vencidos, agotados, inactivos o de otro negocio son rechazados al intentar canjearse con un mensaje comprensible para el dueño.
- **CE-005**: La página pública del cupón se lee sin recortes desde 320 px de ancho y no expone ningún dato personal ni identificador interno del negocio.

---

## 7. Supuestos

- El cliente escanea el QR del cupón con la cámara normal de su celular (a diferencia del QR de pago CoDi que requiere la app del banco).
- El descuento se aplica siempre antes de crear el cobro CoDi en pey, de modo que pey recibe únicamente el monto final a cobrar (`docs/plan-hackathon.md`).
- Los códigos de cupón no distinguen mayúsculas de minúsculas al escribirlos en el mostrador (el sistema los normaliza a mayúsculas antes de validar).

---

## 8. Dudas y decisiones

### 8.1 Decisiones de requisitos (2026-12-09)

| # | Duda | Decisión | Requisitos |
|---|---|---|---|
| E-1 | ¿Un cobro con cupón aplicado puede emitir otro cupón al pagarse? | **Opción A:** no emite otro cupón en cadena. | RF-008 |
| E-2 | ¿Qué pasa si un cupón de monto fijo es igual o mayor al monto de la compra? | **Opción A:** se rechaza indicando que el monto de la compra debe ser mayor al descuento. | RF-016 |

### 8.2 Cambios a otras specs

| # | Spec | Cambio propuesto | Origen | Estado |
|---|---|---|---|---|
| — | — | Ninguno por ahora | — | — |

### 8.3 Propuestas

| # | Propuesta | Por qué | Decisión |
|---|---|---|---|
| — | — | — | — |

### 8.4 Revisión QA *(pendiente)*

| # | Tipo | Hallazgo | Requisitos | Recomendación | Decisión |
|---|---|---|---|---|---|
| — | — | *(Pendiente de `/qa-spec 008`)* | — | — | — |

**Bloques de la pasada:** *(pendiente)*

**Erratas:** *(ninguna)*

### 8.5 Pendientes

Ninguna marca `[NECESITA ACLARACIÓN]` abierta.

---

## 9. Criterios de finalización

- [ ] Cada RF tiene al menos una prueba automática o un paso de verificación manual.
- [ ] Todos los criterios de éxito (CE) están comprobados.
- [ ] No quedan marcas `[NECESITA ACLARACIÓN]` abiertas.
- [ ] Hay una revisión de seguridad hecha: secretos, firma de webhooks, aislamiento entre negocios, límites por IP y protección XSS en página pública.
