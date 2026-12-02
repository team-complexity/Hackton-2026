# Spec 005: Aviso de pago en todas partes: web instalable, notificación y bocina

- **ID**: `005-aviso-de-pago`
- **Fecha**: `2026-11-29`
- **Estado**: `Aprobada`. Hugo la aprobó el 2026-11-29 después de la entrevista (`E-1` a `E-7`) y de la revisión QA en una sola pasada (`QA-1` a `QA-9`: 8 aceptadas como se recomendaron y 1 cambiada, QA-8), todas aplicadas junto con sus 2 erratas. Se entrega en dos cortes (§1.2). Sin marcas `[NECESITA ACLARACIÓN]` abiertas. **Cerrada** el 2026-12-03: Hugo aceptó cerrarla con CE-003 como límite y CE-013 pendiente del sonido de #33 (guía de verificación, FN). Los cambios a specs aprobadas `C-15` (spec 001), `C-16` (spec 002) y `C-17` (spec 003) quedaron aprobados y aplicados el 2026-11-29 en las specs afectadas, solo en `spec.md`: sus contratos y modelos de datos los define el plan de esta spec (§8.2).
- **Rama**: `feature/133-spec-005-aviso-de-pago`
- **Issues**: #133 (escribir la spec 005), #22 (web instalable), #33 (sonido y animación de pago recibido), #122 (aviso push desde el servidor, N-07), #123 (aviso en la web instalada, N-08), #124 (bocina de cobro, N-09). Funciones F-05, F-06 y F-12 del [flujo de construcción](../../docs/flujo-de-construccion.md). Toca #118 (rediseño de la web) y #115 (arquitectura del front), que siguen abiertos.
- **Entrada**: "Reúne mis issues y las features que faltan por implementar para construir la spec 005." Descripción: que el negocio se entere de cada pago aunque la web de cobro esté en segundo plano, con la pantalla bloqueada o cerrada. Cubre la web instalable, la notificación del sistema enviada solo por el servidor en la transición de pendiente a pagado, el sonido y la animación de pago recibido y la bocina de cobro.

> **Notas para los comandos de spec-kit.**
> - `RF-###` equivale a *Functional Requirement* (FR-###).
> - `CE-###` equivale a *Success Criterion* (SC-###).
> - `[NECESITA ACLARACIÓN: …]` equivale a *NEEDS CLARIFICATION*.
>
> La spec describe **QUÉ** y **POR QUÉ**. Están prohibidos el stack, la arquitectura, los nombres de archivos, los esquemas de datos, los algoritmos y las firmas de funciones: eso va en `plan.md` y `tasks.md`. Toda la spec se escribe en español.

---

## 1. Contexto y propósito (por qué)

Las specs 001 a 004 dejaron el recorrido completo: el dueño teclea el monto (o arma la cuenta), elige la duración, enseña el QR y, cuando el cliente paga desde la app de su banco, la pantalla suena y se pone verde con "Pago recibido". La spec 002 incluso sigue escuchando los cobros anteriores, así que un pago tardío suena aunque su QR ya no esté en pantalla.

Todo eso funciona **solo mientras la página está abierta y a la vista**. En un mostrador real el celular se usa para otras cosas: el dueño contesta WhatsApp, la pantalla se bloquea o cierra el navegador. La spec 004 lo hace más evidente: un QR de 24 horas o sin vencimiento pegado junto a la caja recibe pagos cuando nadie mira la pantalla, y la escucha en vivo de la página termina a las 24 horas. En esos casos el dinero llega a la cuenta y el servidor lo registra, pero el negocio no se entera hasta que vuelve a abrir la página.

Esta spec cierra ese hueco con tres piezas que cuelgan de la misma transición de pendiente a pagado (principios I y II):

1. **Web instalable.** La web de cobro se instala como app en Android, iPhone y computadora, con ícono y nombre PAGO FÁCIL (#22). Es requisito del iPhone para recibir notificaciones.
2. **Notificación de pago.** El servidor manda una notificación del sistema, como la de la app del banco, «PAGO FÁCIL · Recibiste $150.00 · Tacos · 29 nov · 12:41», que llega con la web en segundo plano, la pantalla bloqueada o la página cerrada, y también días después para un QR de mostrador (#122, #123).
3. **Momento del pago.** El sonido y la animación de pago recibido se vuelven inconfundibles (#33), y el celular dice en voz alta «Recibiste ciento cincuenta pesos», como las bocinas de pagos QR de las tienditas de India y China (F-12, #124).

Suma en la evaluación por la experiencia del "momento del pago" (15 %) y por la reacción visible y sonora al resultado del cobro CoDi (30 %).

### 1.1 Glosario

Los términos *negocio*, *dueño*, *cliente*, *cobro*, *pago*, *pago avisado*, *ventana de escucha*, *canal de avisos*, *consulta de respaldo*, *cobro en pantalla*, *cobro anterior*, *cobro en escucha*, *vista* y los estados del cobro significan lo mismo que en las specs [001](../001-backend-mvp/spec.md#11-glosario), [002](../002-web-mvp/spec.md#11-glosario) y [004](../004-cobro-rapido/spec.md#11-glosario), con estas definiciones nuevas:

| Término | Significado en esta spec |
|---|---|
| Web instalada | La web de cobro agregada a la pantalla de inicio (celular) o instalada como app (computadora). Abre con su propio ícono y sin la barra del navegador. |
| Aviso en la página | Lo que ya existe desde la spec 002: sonido, vibración donde se puede y vista verde o aviso de cobro anterior, con la página abierta. |
| Notificación de pago | El mensaje del sistema operativo (en la barra o en la pantalla bloqueada) que avisa un pago aunque la página no esté a la vista o esté cerrada. |
| Aviso de prueba | Una notificación que el dueño pide para comprobar que los avisos funcionan. No trae monto ni parece un pago. |
| Permiso de notificaciones | La autorización que el dueño da en su dispositivo para que PAGO FÁCIL le muestre notificaciones. |
| Dispositivo suscrito | Un navegador o web instalada que aceptó el permiso de notificaciones y que el servidor tiene registrado para mandarle notificaciones. |
| Dispositivo del cobro | El navegador o web instalada donde se creó un cobro. Es el único que recibe las notificaciones de los pagos de ese cobro (E-1). |
| Bocina de cobro | El anuncio en voz alta del monto recibido, con la voz del propio dispositivo (F-12). |
| Monto hablado | El monto recibido dicho en palabras en español, por ejemplo «ciento cincuenta pesos con cincuenta centavos». |

### 1.2 Cortes de entrega (E-5, E-6)

La spec se aprueba completa y se construye en dos cortes. Cada historia, RF y CE lleva el suyo: **`[C1]`** o **`[C2]`**.

| Corte | Qué entrega | Dependencia |
|---|---|---|
| **Corte 1 `[C1]`** | Web instalable, permiso de notificaciones, aviso de prueba, notificación de pago desde el servidor, abrir el pago al tocar la notificación, y la animación de pago recibido. El sonido y la animación finales de #33 entran cuando Miguel los entregue, sin bloquear el corte (E-5) | Ninguna nueva: la demo pública y la base de datos de la spec 003 ya funcionan |
| **Corte 2 `[C2]`** | Bocina de cobro (F-12), encendida por defecto (E-6). Es lo primero del orden de corte | Corte 1 unido |

---

## 2. Escenarios de usuario y pruebas *(obligatorio)*

### Historia 1 — Enterarme del pago con la pantalla bloqueada o la web cerrada (Prioridad: P1) · Corte 1

**Como** dueño, **quiero** que me llegue una notificación de pago aunque esté usando otra app, tenga la pantalla bloqueada o haya cerrado la web, **para** entregar el producto sin tener que vigilar la pantalla.

**Por qué esta prioridad:** es el hueco principal de F-05 y F-06. Sin ella, un QR largo o sin vencimiento (spec 004) recibe pagos que nadie ve.

**Prueba independiente:** con la web instalada en un Android y el permiso aceptado, crear un cobro real de $0.01, bloquear la pantalla y pagarlo desde la app de un banco. Llega «PAGO FÁCIL · Recibiste $0.01» con el concepto, el día y la hora.

**Escenarios de aceptación:**

1. **Dado** un dispositivo suscrito que creó un cobro pendiente y tiene la web en segundo plano, **cuando** el servidor registra un pago de ese cobro, **entonces** el dispositivo muestra una notificación de pago con el monto recibido, el concepto y el día y la hora del pago.
2. **Dado** un dispositivo suscrito con la pantalla bloqueada, **cuando** el servidor registra un pago de un cobro creado en él, **entonces** la notificación aparece en la pantalla bloqueada con el sonido de notificación del dispositivo.
3. **Dado** un dispositivo suscrito con la web cerrada, **cuando** el servidor registra un pago de un cobro creado en él, **entonces** la notificación llega igual.
4. **Dado** un QR sin vencimiento creado en un dispositivo suscrito hace 3 días, **cuando** el servidor registra un pago por un aviso firmado de pey, **entonces** el dispositivo recibe la notificación (E-2).
5. **Dado** un cobro creado en el dispositivo A y otro dispositivo B suscrito, **cuando** el servidor registra un pago del cobro de A, **entonces** solo A recibe la notificación y B no recibe nada (E-1).
6. **Dado** un cobro que recibe dos pagos, **cuando** el servidor registra cada uno, **entonces** llega una notificación por cada pago, cada una con su monto.
7. **Dado** un pago que pey avisa dos veces y que la consulta de respaldo vuelve a encontrar, **cuando** el servidor lo procesa, **entonces** llega una sola notificación.
8. **Dado** un aviso de pago sin firma válida, **cuando** llega al servidor, **entonces** no sale ninguna notificación.
9. **Dado** un cobro de monto fijo de $25.50, **cuando** se registra un pago de $20.00, **entonces** la notificación dice el monto recibido y que el monto pedido era otro.
10. **Dado** la web abierta y a la vista en el dispositivo del cobro, **cuando** se registra un pago, **entonces** suena el aviso en la página y la notificación del sistema aparece en silencio, donde el navegador lo permite (E-3, QA-1).

---

### Historia 2 — Activar y probar las notificaciones (Prioridad: P1) · Corte 1

**Como** dueño, **quiero** que la web me pida permiso para avisarme con una explicación clara y que me deje probar el aviso, **para** activarlo a la primera y saber que funciona sin tener que pagar.

**Por qué esta prioridad:** sin permiso no hay notificación. Si el navegador lo pide de golpe al abrir la página, el dueño lo rechaza y ya no se puede volver a pedir. El aviso de prueba deja a los jueces comprobarlo sin hacer un pago (E-7).

**Prueba independiente:** abrir la web instalada por primera vez, tocar el botón para activar los avisos, aceptar el permiso del sistema, tocar «Probar aviso» y recibir el aviso de prueba.

**Escenarios de aceptación:**

1. **Dado** un dispositivo que puede recibir notificaciones y aún no ha decidido el permiso, **cuando** el dueño abre la web, **entonces** ve un botón para activar los avisos de pago con una frase que explica para qué sirven, y el permiso del sistema no aparece hasta que lo toca.
2. **Dado** ese botón, **cuando** el dueño lo toca y acepta el permiso, **entonces** el dispositivo queda suscrito y la web indica «Avisos de pago activados».
3. **Dado** un dispositivo suscrito, **cuando** el dueño toca «Probar aviso», **entonces** ese dispositivo recibe «PAGO FÁCIL · Aviso de prueba: así te avisaremos cuando te paguen», sin monto.
4. **Dado** ese botón de activar, **cuando** el dueño rechaza el permiso, **entonces** la web explica cómo activarlo desde los ajustes del dispositivo y sigue cobrando con el aviso en la página.
5. **Dado** un iPhone con la web abierta en Safari sin instalar, **cuando** el dueño abre la web, **entonces** ve cómo agregarla a la pantalla de inicio para recibir avisos, en lugar del botón de activar.
6. **Dado** un navegador que no puede recibir notificaciones, **cuando** el dueño abre la web, **entonces** ve que en ese navegador solo hay aviso con la página abierta, y puede cobrar normal.

---

### Historia 3 — Instalar la web como app (Prioridad: P1) · Corte 1

**Como** dueño, **quiero** tener PAGO FÁCIL en la pantalla de inicio con su ícono, **para** abrirla como cualquier app y recibir sus avisos.

**Por qué esta prioridad:** en iPhone es condición para las notificaciones, y en todos los dispositivos hace que la demo se sienta como una app de punto de venta.

**Prueba independiente:** en Android (Chrome), en iPhone (Safari, iOS 16.4 o posterior) y en una computadora (Chrome o Edge), instalar la web y abrirla desde su ícono.

**Escenarios de aceptación:**

1. **Dado** la web abierta en un navegador que permite instalarla, **cuando** el dueño la instala, **entonces** aparece en la pantalla de inicio o en las apps con el nombre PAGO FÁCIL y su ícono.
2. **Dado** la web instalada, **cuando** el dueño la abre desde su ícono, **entonces** abre en la vista Teclado (o en el cobro recuperado, como dice la spec 002) a pantalla completa, sin la barra del navegador.
3. **Dado** una versión nueva de la web publicada, **cuando** el dueño vuelve a abrir la web instalada, **entonces** usa la versión nueva a más tardar en la segunda apertura.
4. **Dado** la web instalada sin conexión a internet, **cuando** el dueño la abre, **entonces** ve un mensaje de que no hay conexión y no puede cobrar, en lugar de una página de error del navegador.

---

### Historia 4 — Ir al pago desde la notificación (Prioridad: P2) · Corte 1

**Como** dueño, **quiero** tocar la notificación y ver el pago en PAGO FÁCIL, **para** confirmar el monto y seguir cobrando.

**Por qué esta prioridad:** completa la historia 1, pero la notificación ya informa el monto sin abrir nada.

**Prueba independiente:** con la web cerrada, recibir una notificación de pago, tocarla y comprobar que abre la web con el aviso de ese pago.

**Escenarios de aceptación:**

1. **Dado** una notificación de un pago del cobro que estaba en pantalla, **cuando** el dueño la toca, **entonces** se abre la web (o pasa al frente si ya estaba abierta) en la vista Pago recibido de ese cobro.
2. **Dado** una notificación de un pago de un cobro anterior, **cuando** el dueño la toca, **entonces** se abre la web y muestra el aviso de ese pago sin borrar lo que se estaba tecleando.
3. **Dado** una notificación de un pago de un cobro que ya no está en escucha (por ejemplo, un QR sin vencimiento pagado 3 días después), **cuando** el dueño la toca, **entonces** se abre la web y muestra el aviso de ese pago con su monto y concepto, sin cambiar la vista en curso.
4. **Dado** una notificación de un pago que la web ya mostró, **cuando** el dueño la toca, **entonces** la web no lo vuelve a sonar como pago nuevo.

---

### Historia 5 — Un momento de pago inconfundible (Prioridad: P2) · Corte 1

**Como** dueño, **quiero** un sonido y una animación de pago recibido que se distingan de cualquier otra notificación, **para** saber que me pagaron aunque haya ruido en el negocio.

**Por qué esta prioridad:** el aviso actual funciona; esta historia lo mejora (#33) y es lo que más se ve en el video y en la demo. No bloquea el corte 1: mientras Miguel no entregue #33, se usa el sonido actual (E-5).

**Prueba independiente:** con la página abierta, simular un pago con el servidor simulado y comprobar el sonido y la animación; repetir con "reducir movimiento" activado en el dispositivo.

**Escenarios de aceptación:**

1. **Dado** la página abierta, **cuando** llega el aviso de un pago no avisado, **entonces** suena el sonido de pago recibido y la vista Pago recibido aparece con su animación de confirmación.
2. **Dado** que el sonido de #33 todavía no se entrega, **cuando** llega el aviso de un pago, **entonces** suena el sonido de dos tonos de la spec 002.
3. **Dado** un dispositivo con "reducir movimiento" activado, **cuando** llega el aviso de un pago, **entonces** la vista Pago recibido aparece sin animación de movimiento.
4. **Dado** un sonido o una animación de terceros, **cuando** se entrega, **entonces** su licencia permite usarlo y está en la declaración de componentes de terceros.

---

### Historia 6 — Oír cuánto me pagaron sin mirar (Prioridad: P3) · Corte 2

**Como** dueño, **quiero** que el celular diga en voz alta «Recibiste ciento cincuenta pesos», **para** enterarme del monto sin mirar la pantalla mientras atiendo.

**Por qué esta prioridad:** es la propuesta F-12, que Hugo aprobó para el corte 2, encendida por defecto (E-6). Es lo primero del orden de corte.

**Prueba independiente:** con la página abierta y la bocina encendida, simular pagos de $150.00, $0.01 y $1,250.50 y comprobar el texto que se manda a la voz del dispositivo; en un celular real, oírlo.

**Escenarios de aceptación:**

1. **Dado** la web recién instalada, **cuando** el dueño no ha tocado el control de la bocina, **entonces** la bocina está encendida.
2. **Dado** la página abierta, la bocina encendida y una voz en español en el dispositivo, **cuando** llega el aviso de un pago de $150.00, **entonces** después del sonido de pago se oye «Recibiste ciento cincuenta pesos».
3. **Dado** un pago de $150.50, **cuando** se anuncia, **entonces** se oye «Recibiste ciento cincuenta pesos con cincuenta centavos».
4. **Dado** un dispositivo sin voz en español, **cuando** llega un pago, **entonces** solo suena el sonido de pago recibido, sin voz en otro idioma.
5. **Dado** la bocina apagada por el dueño, **cuando** llega un pago, **entonces** no se oye ninguna voz.
6. **Dado** dos pagos que llegan casi juntos, **cuando** se anuncian, **entonces** se oyen uno después del otro, completos y sin cortarse.
7. **Dado** un pago que se mostró sin sonido porque el navegador lo bloqueó, **cuando** el dueño toca «Toca para activar el sonido», **entonces** ese pago no se anuncia en voz (QA-6).

---

## 3. Requisitos *(obligatorio)*

### 3.1 Requisitos funcionales (notación EARS)

| Patrón | Forma | Cuándo se usa |
|---|---|---|
| Ubicuo | EL SISTEMA \<hará\> | siempre es cierto |
| Dirigido por evento | CUANDO \<disparador\>, EL SISTEMA \<hará\> | responde a algo |
| Estado | MIENTRAS \<estado\>, EL SISTEMA \<hará\> | durante una condición |
| Opcional | DONDE \<característica\>, EL SISTEMA \<hará\> | solo si está presente |
| No deseado | SI \<condición\>, ENTONCES EL SISTEMA \<hará\> | errores y casos límite |

**Web instalable** (historia 3)

- **RF-001** (Ubicuo) `[C1]`: EL SISTEMA permitirá instalar la web de cobro en Android (Chrome), iPhone (Safari, iOS 16.4 o posterior) y computadora (Chrome o Edge), con el nombre PAGO FÁCIL y su ícono.
- **RF-002** (Dirigido por evento) `[C1]`: CUANDO el dueño abre la web instalada, EL SISTEMA la mostrará a pantalla completa, sin la barra del navegador, en la vista que corresponda según la spec 002.
- **RF-003** (Ubicuo) `[C1]`: EL SISTEMA obtendrá siempre del servidor el estado de los cobros y sus pagos; nunca mostrará como actual un estado guardado de una apertura anterior.
- **RF-004** (Dirigido por evento) `[C1]`: CUANDO se publica una versión nueva de la web, EL SISTEMA la usará en la web instalada a más tardar en la segunda apertura después de publicarla.
- **RF-005** (No deseado) `[C1]`: SI la web instalada se abre sin conexión a internet, ENTONCES EL SISTEMA mostrará «Sin conexión: no se puede cobrar. Revisa tu internet.» en lugar de la página de error del navegador.

**Permiso de notificaciones** (historia 2)

- **RF-006** (Estado) `[C1]`: MIENTRAS el dispositivo puede recibir notificaciones y el dueño no ha decidido el permiso, EL SISTEMA mostrará el botón «Activar avisos de pago» con una frase que explique que sirve para enterarse de los pagos con la pantalla bloqueada.
- **RF-007** (Ubicuo) `[C1]`: EL SISTEMA solo pedirá el permiso de notificaciones del sistema después de que el dueño toque «Activar avisos de pago».
- **RF-008** (Dirigido por evento) `[C1]`: CUANDO el dueño acepta el permiso, EL SISTEMA registrará el dispositivo en el servidor como dispositivo suscrito y mostrará «Avisos de pago activados».
- **RF-009** (No deseado) `[C1]`: SI el dueño rechaza el permiso, ENTONCES EL SISTEMA explicará cómo activarlo desde los ajustes del dispositivo y mantendrá el aviso en la página.
- **RF-010** (Opcional) `[C1]`: DONDE el dispositivo es un iPhone con la web abierta en Safari sin instalar, EL SISTEMA mostrará los pasos para agregarla a la pantalla de inicio en lugar del botón «Activar avisos de pago».
- **RF-011** (No deseado) `[C1]`: SI el navegador no puede recibir notificaciones, ENTONCES EL SISTEMA indicará que en ese navegador el pago solo se avisa con la página abierta.
- **RF-012** (Dirigido por evento) `[C1]`: CUANDO un dispositivo ya suscrito vuelve a abrir la web, EL SISTEMA confirmará su registro en el servidor, para que un cambio de la suscripción hecho por el navegador no deje al dispositivo sin avisos.
- **RF-055** (Ubicuo) `[C1]`: EL SISTEMA mostrará los controles de esta spec («Activar avisos de pago», «Avisos de pago activados», «Probar aviso», los pasos para iPhone y el control de la bocina) usables a 320 px sin desplazamiento horizontal, con nombres accesibles en español y sin tapar nunca el QR ni el aviso de pago. Dónde van lo decide el diseño de #118 (QA-8).

**Aviso de prueba** (historia 2, E-7)

- **RF-013** (Estado) `[C1]`: MIENTRAS el dispositivo está suscrito, EL SISTEMA mostrará el botón «Probar aviso».
- **RF-014** (Dirigido por evento) `[C1]`: CUANDO el dueño toca «Probar aviso», EL SISTEMA mandará solo a ese dispositivo la notificación «PAGO FÁCIL · Aviso de prueba: así te avisaremos cuando te paguen».
- **RF-015** (Ubicuo) `[C1]`: EL SISTEMA no incluirá en el aviso de prueba ningún monto ni la palabra «Recibiste» (principio I).
- **RF-016** (No deseado) `[C1]`: SI un dispositivo pide más de 3 avisos de prueba en un minuto, ENTONCES EL SISTEMA rechazará los sobrantes con el mensaje «Espera un minuto para volver a probar».

**Notificación de pago desde el servidor** (historia 1)

- **RF-017** (Dirigido por evento) `[C1]`: CUANDO el servidor registra un pago nuevo por cualquier vía (aviso firmado de pey, reintento de un aviso guardado, consulta de respaldo o conciliación de fin de ventana), EL SISTEMA mandará una notificación de pago al dispositivo del cobro, si está suscrito (E-1, QA-2).
- **RF-018** (Ubicuo) `[C1]`: EL SISTEMA no mandará la notificación de un pago a ningún dispositivo distinto del dispositivo del cobro (E-1).
- **RF-019** (Ubicuo) `[C1]`: EL SISTEMA notificará todo pago que registre de un cobro, sin límite de tiempo desde su creación, incluidos los pagos tardíos, los de monto distinto, los de un cobro cancelado y los que llegan después de la ventana de escucha (E-2).
- **RF-020** (Ubicuo) `[C1]`: EL SISTEMA mandará como máximo una notificación por pago, aunque el mismo pago llegue varias veces por el aviso de pey, la reconexión o la consulta de respaldo.
- **RF-021** (Ubicuo) `[C1]`: EL SISTEMA solo mandará notificaciones de pago desde el servidor; nada que venga de la web, de una app o del cliente PUEDE disparar una notificación de pago.
- **RF-022** (No deseado) `[C1]`: SI un aviso de pago no trae firma válida, ENTONCES EL SISTEMA no mandará ninguna notificación.
- **RF-023** (No deseado) `[C1]`: SI el servicio de notificaciones falla o no responde, ENTONCES EL SISTEMA registrará el pago igual, lo avisará por el canal de la página y reintentará la notificación como máximo 3 veces en los siguientes 60 segundos.
- **RF-024** (No deseado) `[C1]`: SI el servicio de notificaciones indica que una suscripción ya no existe, ENTONCES EL SISTEMA dejará de mandarle notificaciones a ese dispositivo.
- **RF-025** (Ubicuo) `[C1]`: EL SISTEMA dejará un registro de cada notificación mandada o fallida con el identificador del cobro, sin el destino completo de la suscripción ni datos de quien paga (principio X).

**Contenido de la notificación** (historias 1 y 4)

- **RF-026** (Ubicuo) `[C1]`: EL SISTEMA mostrará en cada notificación de pago el título «PAGO FÁCIL» y el texto «Recibiste $\<monto recibido\>», con dos decimales y separador de miles, seguido del concepto (si lo hay) y del día y la hora del pago en hora del centro de México, por ejemplo «29 nov · 12:41» (QA-7).
- **RF-027** *(Retirado por QA-7: el día del pago ya va siempre en RF-026.)*
- **RF-028** (No deseado) `[C1]`: SI el pago de un cobro de monto fijo trae un monto distinto al pedido, ENTONCES EL SISTEMA agregará a la notificación el monto pedido, por ejemplo «Pediste $25.50».
- **RF-029** (Ubicuo) `[C1]`: EL SISTEMA no incluirá en la notificación datos de quien paga (nombre, CLABE o cuenta, banco, teléfono ni clave de rastreo) (spec 003, RF-009).
- **RF-030** (Ubicuo) `[C1]`: EL SISTEMA mostrará el concepto en la notificación como texto, sin interpretar etiquetas ni código.

**Notificación y página** (historias 1 y 4)

- **RF-031** (Estado) `[C1]`: MIENTRAS la web está abierta y a la vista en el dispositivo del cobro, EL SISTEMA mostrará la notificación del sistema sin sonido ni vibración, donde el navegador lo permite, y dejará que suene el aviso en la página (E-3, QA-1).
- **RF-032** (Dirigido por evento) `[C1]`: CUANDO el dueño toca una notificación de pago, EL SISTEMA abrirá la web, o la pasará al frente si ya estaba abierta.
- **RF-033** (Dirigido por evento) `[C1]`: CUANDO la web se abre desde la notificación de un pago del cobro en pantalla o de un cobro anterior, EL SISTEMA mostrará el aviso de ese pago como dice la spec 002 (vista Pago recibido o aviso de cobro anterior).
- **RF-034** (Dirigido por evento) `[C1]`: CUANDO la web se abre desde la notificación de un pago de un cobro que ya no está en escucha, EL SISTEMA mostrará un aviso con el monto y el concepto de ese pago, sin cambiar la vista en curso ni volver a escuchar ese cobro.
- **RF-035** (Ubicuo) `[C1]`: EL SISTEMA tratará un pago avisado por notificación como pago avisado en la página: al abrirla no lo volverá a sonar como pago nuevo (spec 002, RF-029 y RF-075).

**Sonido y animación de pago recibido** (historia 5)

- **RF-036** (Dirigido por evento) `[C1]`: CUANDO llega a la página el aviso de un pago no avisado, EL SISTEMA reproducirá el sonido de pago recibido, con las condiciones de la spec 002 (RF-054 y RF-055).
- **RF-037** (Opcional) `[C1]`: DONDE el sonido de #33 ya está entregado, EL SISTEMA lo usará como sonido de pago recibido; mientras no lo esté, usará el sonido de dos tonos de la spec 002 (E-5).
- **RF-038** (Dirigido por evento) `[C1]`: CUANDO aparece la vista Pago recibido, EL SISTEMA mostrará una animación de confirmación de no más de 1.5 segundos.
- **RF-039** (Opcional) `[C1]`: DONDE el dispositivo tiene activado "reducir movimiento", EL SISTEMA mostrará la vista Pago recibido sin animación de movimiento.
- **RF-040** (Ubicuo) `[C1]`: EL SISTEMA usará un sonido y una animación propios o con licencia que permita usarlos, declarados como componentes de terceros si no son propios.

**Bocina de cobro** (historia 6)

- **RF-041** (Opcional) `[C2]`: DONDE la bocina está encendida y el dispositivo tiene una voz en español, EL SISTEMA dirá «Recibiste \<monto hablado\>» después del sonido de pago recibido, con la página abierta.
- **RF-042** (Ubicuo) `[C2]`: EL SISTEMA formará el monto hablado en pesos y centavos en español de México, sin decir los centavos cuando son cero (por ejemplo, $150.00 es «ciento cincuenta pesos», $0.01 es «un centavo» y $1,250.50 es «mil doscientos cincuenta pesos con cincuenta centavos»).
- **RF-043** (No deseado) `[C2]`: SI el dispositivo no tiene voz en español, ENTONCES EL SISTEMA no anunciará nada en voz y dejará solo el sonido de pago recibido.
- **RF-044** (Ubicuo) `[C2]`: EL SISTEMA mostrará en la web un control para encender o apagar la bocina y recordará la elección en ese dispositivo.
- **RF-045** (Ubicuo) `[C2]`: EL SISTEMA tendrá la bocina encendida en un dispositivo donde el dueño no ha tocado ese control (E-6).
- **RF-046** (Dirigido por evento) `[C2]`: CUANDO llegan varios pagos seguidos, EL SISTEMA los anunciará uno por uno, en orden de llegada, sin cortar un anuncio con el siguiente.
- **RF-050** (No deseado) `[C2]`: SI un pago se muestra sin sonido (porque el navegador lo bloqueó o porque se recuperó al volver a abrir la página, spec 002, RF-054, RF-055 y RF-075), ENTONCES EL SISTEMA tampoco lo anunciará en voz, ni siquiera cuando el toque del dueño vuelva a activar el sonido (QA-6).

**Seguridad**

- **RF-047** (Ubicuo) `[C1]`: EL SISTEMA guardará las llaves para firmar las notificaciones solo en el servidor; la web solo recibirá la parte pública que necesita para suscribirse.
- **RF-048** (No deseado) `[C1]`: SI llega al servidor una suscripción con formato inválido, ENTONCES EL SISTEMA la rechazará con un mensaje en español sin guardarla.
- **RF-049** (No deseado) `[C1]`: SI un mismo origen intenta registrar más de 10 suscripciones por minuto, ENTONCES EL SISTEMA rechazará las sobrantes con un mensaje en español.
- **RF-051** (Ubicuo) `[C1]`: EL SISTEMA identificará cada dispositivo con un identificador aleatorio imposible de adivinar (QA-5).
- **RF-052** (Ubicuo) `[C1]`: EL SISTEMA no mostrará el identificador del dispositivo en ninguna respuesta del servidor, en los registros ni en la consulta pública de un cobro (QA-5).
- **RF-053** (Ubicuo) `[C1]`: EL SISTEMA fijará el dispositivo de un cobro solo al crearlo y no permitirá cambiarlo después (QA-5).
- **RF-054** (No deseado) `[C1]`: SI un mismo origen pide más de 10 avisos de prueba en un minuto, ENTONCES EL SISTEMA rechazará los sobrantes con el mensaje «Espera un minuto para volver a probar» (QA-5).

### 3.2 Entidades clave

- **Dispositivo suscrito**: un navegador o web instalada que aceptó el permiso. Guarda el destino que entrega el navegador para mandarle notificaciones, cuándo se suscribió y cuándo se confirmó por última vez. No guarda datos personales del dueño ni del dispositivo.
- **Dispositivo del cobro**: el dispositivo donde se creó cada cobro (E-1). El cobro queda ligado a él desde su creación, aunque el dispositivo active los avisos después. El dispositivo se reconoce por un identificador aleatorio que solo conoce el propio dispositivo y el servidor (QA-5).
- **Notificación mandada**: constancia de que la notificación de un pago ya salió, para no repetirla (RF-020). Guarda el pago, el dispositivo, cuándo se mandó y si falló.
- **Preferencia de bocina**: encendida o apagada, guardada solo en el dispositivo (RF-044, RF-045).

---

## 4. Casos límite y manejo de errores

| Caso | Comportamiento esperado | Requisitos |
|---|---|---|
| **Pago tardío** (después de vencer el QR) | Llega la notificación igual que un pago a tiempo. pey solo admite pagos hasta que el QR vence, así que en un QR con vencimiento el caso normal es el pago que llega dentro de la gracia (spec 001, RF-022) | RF-019 |
| **Pago después de la ventana de escucha** (por ejemplo, QR sin vencimiento pagado 3 días después) | Llega la notificación, con el día del pago, siempre que pey mande su aviso: pasada la ventana ya no hay consulta de respaldo | RF-017, RF-019, RF-026 |
| **Monto distinto** al pedido en un cobro de monto fijo | La notificación dice el monto recibido y el pedido | RF-028 |
| **Falla del aviso de pey** (no llega el webhook) | Dentro de la ventana, la consulta de respaldo o la conciliación de fin de ventana registran el pago y en ese momento sale la notificación, una sola vez. Pasada la ventana, sin aviso de pey no hay registro ni notificación | RF-017, RF-020, §7 |
| **Aviso de pey repetido** o pago encontrado también por la consulta de respaldo | Una sola notificación por pago | RF-020 |
| **Aviso sin firma válida** | Se rechaza sin cambiar datos y sin notificación | RF-022 |
| **Devoluciones** | pey no tiene devoluciones; se hacen desde el banco. No hay notificación de devolución | §5 |
| Pago de un cobro cancelado (su QR sigue pagable) | Llega la notificación, como en la spec 002 | RF-019 |
| Pago de un cobro creado en otro dispositivo | Este dispositivo no recibe nada | RF-018 |
| Cobro creado antes de activar los avisos en ese dispositivo | Sus pagos posteriores a la activación sí se notifican | §3.2 |
| El servicio de notificaciones falla | El pago se registra y se avisa en la página; la notificación se reintenta hasta 3 veces en 60 s | RF-023 |
| Suscripción vencida o borrada por el navegador | El servidor deja de mandarle; al abrir la web se confirma de nuevo | RF-012, RF-024 |
| El dueño borra los datos del navegador o reinstala la web | Los cobros creados antes ya no se ligan al dispositivo nuevo y sus pagos no se notifican | §7 |
| El dueño rechaza el permiso | Se explica cómo activarlo y se sigue cobrando con el aviso en la página | RF-009 |
| iPhone sin instalar la web | Se muestran los pasos para instalarla | RF-010 |
| Navegador sin notificaciones | Se indica que solo hay aviso con la página abierta | RF-011 |
| La página está abierta y a la vista | Suena el aviso en la página; la notificación aparece en silencio donde el navegador lo permite. En algún dispositivo puede sonar también | RF-031 |
| Se toca la notificación de un cobro que ya no está en escucha | La web muestra el aviso de ese pago sin cambiar la vista | RF-034 |
| Muchos avisos de prueba seguidos | Se rechazan los que pasan de 3 por minuto por dispositivo | RF-016 |
| El dispositivo estaba sin internet cuando se pagó | La notificación llega cuando vuelve la conexión, si el servicio de notificaciones la conserva; el día y la hora del pago evitan confundirla con un pago nuevo | RF-026 |
| Celular en silencio o "No molestar" | La notificación se muestra según los ajustes del dispositivo; PAGO FÁCIL no puede saltarse el silencio | §7 |
| Concepto con `<script>` | Se muestra como texto en la notificación y en la página | RF-030 |
| Sonido de #33 sin entregar | Suena el sonido de dos tonos de la spec 002 | RF-037 |
| Varios pagos casi juntos con la bocina encendida | Se anuncian uno tras otro, completos | RF-046 |
| Dispositivo sin voz en español | Solo el sonido de pago, sin voz | RF-043 |
| Sonido bloqueado o pagos recuperados al volver a abrir la página, con la bocina encendida | Esos pagos no se anuncian en voz, tampoco después del toque que reactiva el sonido | RF-050 |
| La web pasa a segundo plano con la bocina encendida | La voz no se oye en segundo plano; queda la notificación con el sonido del dispositivo | §7 |
| Alguien registra muchas suscripciones | Se rechazan las que pasan de 10 por minuto por origen | RF-049 |
| Alguien intenta recibir las notificaciones de otro dispositivo | No puede: el identificador no se puede adivinar, no aparece en ninguna respuesta y el vínculo de un cobro no cambia después de crearlo | RF-051 a RF-053 |
| Alguien pide muchos avisos de prueba cambiando de identificador | Se rechazan los que pasan de 10 por minuto por origen | RF-054 |
| Versión nueva de la web publicada | La web instalada la usa a más tardar en la segunda apertura | RF-004 |
| Web instalada sin conexión | Mensaje de sin conexión; no se puede cobrar | RF-005 |

---

## 5. Fuera de alcance *(obligatorio)*

| Fuera de alcance | Dónde se resuelve |
|---|---|
| Notificaciones nativas de las apps Android e iOS | Apps (#73–#84), después de la decisión de stack (#116) |
| Recibir las notificaciones de un cobro en otros dispositivos del mismo negocio (por ejemplo, el celular del dueño y el de la caja) | Spec 006 (#24, #30): cuando haya cuentas, se amplía a los dispositivos de la cuenta (E-1) |
| Cobrar sin conexión o guardar cobros para mandarlos después | No se hará: todo cobro nace en el servidor y va a pey (F-08) |
| Notificación de devoluciones | pey no ofrece devoluciones |
| Personalizar el sonido de la notificación con la página cerrada | Los sistemas operativos usan su propio sonido de notificación para las webs (§7) |
| Bocina con la página cerrada o en segundo plano | Los navegadores no permiten hablar sin la página a la vista (§7) |
| Voz de un servicio externo o voces grabadas | F-12 usa solo la voz del dispositivo |
| Avisos por WhatsApp ("Te pagaron $150") | Spec 007 (#46–#48) |
| Rediseño visual completo de la web | #118 |
| Decisión de framework del front | #115 |
| Auditoría completa de accesibilidad | #42 |

---

## 6. Criterios de éxito *(obligatorio)*

- **CE-001** `[C1]`: desde la demo pública, con la web instalada en un Android y la pantalla bloqueada, un cobro real de $0.01 pagado desde la app de un banco muestra la notificación «PAGO FÁCIL · Recibiste $0.01» con concepto, día y hora en menos de 5 segundos después de que el servidor registra el pago, en 9 de cada 10 intentos (E-4).
- **CE-002** `[C1]`: lo mismo que CE-001 en un iPhone con iOS 16.4 o posterior y la web instalada en la pantalla de inicio.
- **CE-003** `[C1]`: con la web cerrada en el dispositivo, un pago real de $0.01 genera la notificación y, al tocarla, la web abre en el aviso de ese pago en menos de 3 segundos.
- **CE-004** `[C1]`: un mismo pago entregado dos veces por pey y encontrado también por la consulta de respaldo genera exactamente una notificación, comprobado con pruebas automáticas.
- **CE-005** `[C1]`: un aviso de pago sin firma válida genera cero notificaciones, comprobado con pruebas automáticas.
- **CE-006** `[C1]`: con dos dispositivos suscritos, un pago de un cobro creado en el primero genera una notificación en el primero y cero en el segundo, comprobado con pruebas automáticas (E-1).
- **CE-007** `[C1]`: con reloj controlado, un pago registrado por aviso firmado de pey 72 horas después de crear un QR sin vencimiento genera la notificación con el día del pago, comprobado con pruebas automáticas (E-2).
- **CE-008** `[C1]`: ninguna notificación contiene datos de quien paga, y ningún archivo de la web contiene la llave privada de las notificaciones ni las llaves de pey, comprobado con pruebas automáticas y revisando los archivos de la web.
- **CE-009** `[C1]`: con el permiso rechazado o en un navegador sin notificaciones, un cobro completo (monto, QR, pago y "Pago recibido" en la página) funciona igual que en la spec 002, comprobado con pruebas automáticas.
- **CE-010** `[C1]`: la web se instala y abre desde su ícono como PAGO FÁCIL, sin barra del navegador, en Android (Chrome), iPhone (Safari) y computadora (Chrome o Edge), comprobado en la guía de verificación.
- **CE-011** `[C1]`: con el servicio de notificaciones simulado caído, el pago se registra y se avisa en la página, y la notificación se reintenta como máximo 3 veces, comprobado con pruebas automáticas.
- **CE-012** `[C1]`: «Probar aviso» hace llegar el aviso de prueba al dispositivo en un Android y un iPhone reales; el aviso no contiene monto ni la palabra «Recibiste», y el cuarto intento dentro del mismo minuto se rechaza, comprobado con pruebas automáticas y en la guía de verificación (E-7).
- **CE-013** `[C1]`: en un lugar con ruido de negocio, 4 de 4 integrantes del equipo distinguen el sonido de pago recibido de una notificación común del celular, anotado en la guía QA (#33).
- **CE-014** `[C2]`: el monto hablado es correcto para $0.01, $1.00, $21.00, $150.00, $150.50, $1,000.00, $1,250.50 y $999,999.99, comprobado con pruebas automáticas; y en un Android y un iPhone reales, con la bocina sin tocar, se oye «Recibiste ciento cincuenta pesos» al recibir un pago de $150.00 simulado.
- **CE-015** `[C1]`: el identificador del dispositivo no aparece en la consulta pública de un cobro, en ninguna otra respuesta del servidor ni en los registros, y un intento de cambiar el dispositivo de un cobro ya creado se rechaza, comprobado con pruebas automáticas (QA-5).

---

## 7. Supuestos

- **Límite de los navegadores (iPhone).** En iPhone, una web solo recibe notificaciones si está instalada en la pantalla de inicio con iOS 16.4 o posterior. Las instrucciones de prueba para los jueces (#55) lo dirán. Hay que confirmarlo en un iPhone real.
- **Sonido con la página cerrada.** Con la web en segundo plano o cerrada, el sonido lo pone el sistema operativo: el de las notificaciones del dispositivo, que respeta el modo silencio y "No molestar". El sonido propio de esta spec y la bocina solo suenan con la página a la vista. Es una limitación aceptada de la web; las apps nativas (#73–#84) podrán tener sonido propio.
- **Tiempo de entrega (E-4, QA-9).** El principio VII (aviso en menos de 3 segundos después de que pey confirma) lo cumple el aviso en la página, con la meta de la spec 002 (CE-002). La notificación del sistema es un canal adicional: pasa por el servicio de notificaciones de Google, Apple o Microsoft, que no controlamos, y por eso CE-001 pide menos de 5 segundos en 9 de cada 10 intentos, como relajó la spec 003 el tiempo del QR (C-10). El plan registra esta meta como desviación justificada en la verificación de la constitución.
- **Notificación obligatoria (QA-1).** Safari y Chrome obligan a mostrar cada notificación que reciben; si no se muestra, Safari retira la suscripción. Por eso, con la página a la vista, la notificación aparece en silencio donde el navegador lo permite, y en algún dispositivo puede sonar también.
- **Después de la ventana (QA-2).** Pasada la ventana de escucha ya no hay consulta de respaldo ni conciliación: un pago solo se registra, y se notifica, si pey manda su aviso firmado. pey no documenta si reintenta sus avisos ni cuántas veces.
- **Dispositivo del cobro (E-1).** No hay cuentas (spec 006): cualquiera que abra la demo cobra con el negocio de demo. Por eso cada cobro solo avisa al dispositivo donde se creó, igual que el aviso en la página. El dispositivo se reconoce por el navegador: si el dueño borra los datos del navegador o reinstala la web, los cobros creados antes ya no se ligan al dispositivo nuevo.
- **Sin límite de tiempo (E-2).** Pasada la ventana de escucha, el servidor sigue registrando los pagos que pey le avisa con firma (spec 004, E-3), y cada uno se notifica. Una suscripción vieja deja de recibir cuando el servicio de notificaciones la da por terminada (RF-024).
- **Pruebas sin servicios reales.** Las pruebas automáticas no llaman a pey ni al servicio de notificaciones real: usan un pey simulado, un servicio de notificaciones simulado y reloj controlado (principio V).
- **Sonido actual (E-5).** Hoy la web genera su sonido de dos tonos en memoria (spec 002, R-7), sin licencia que declarar. Se queda hasta que Miguel entregue el de #33, que debe tener licencia válida (RF-040).
- **Pieza nueva.** Mandar notificaciones requiere una librería en el servidor y un par de llaves propias. El plan presenta la comparativa (principio IX). Las llaves viven en `backend/.env` y en el hosting, con su variable vacía en `.env.example` (principio III).
- **Agnóstica del rediseño.** El comportamiento vale con la web actual y con el rediseño de #118; la animación se ajusta a la identidad visual de #21.

**Dependencias**

| Dependencia | Qué bloquea | Dueño | Estado (2026-11-29) |
|---|---|---|---|
| Demo pública con HTTPS y base de datos (spec 003) | Instalar la web y recibir notificaciones (exigen HTTPS) | Hugo | Corte 1 listo; corte 2 en #141 |
| Sonido y animación de pago recibido (#33) | Solo RF-037 y CE-013; no bloquea el corte 1 (E-5) | Miguel | Pendiente |
| Ícono de la app (identidad visual, #21) | RF-001 | Miguel | Por confirmar |
| Lugar de los controles de avisos y bocina en el diseño (#118, QA-8) | La parte visible de RF-006 a RF-016, RF-044 y RF-055 | Miguel | Pendiente |
| Un Android con Chrome, un iPhone con iOS 16.4+ y una computadora | CE-001, CE-002, CE-010, CE-012, CE-014 | Equipo | Por confirmar |

---

## 8. Dudas y decisiones

### 8.1 Entrevista con Hugo (2026-11-29)

| # | Duda | Decisión | Requisitos |
|---|---|---|---|
| E-1 | ¿Qué dispositivos reciben la notificación de un pago, si no hay cuentas y la demo es pública? | **Solo el dispositivo donde se creó el cobro**, igual que el aviso en la página. Cuando llegue la spec 006 (cuentas), se amplía a los dispositivos de la cuenta. | RF-017, RF-018, CE-006, §3.2, §5 |
| E-2 | ¿Hasta cuándo se notifican los pagos de un cobro? | **Siempre que el servidor registre el pago**, sin límite de tiempo: también después de la ventana de escucha (por ejemplo, un QR sin vencimiento pagado al día 3). | RF-019, RF-026 (antes RF-027, QA-7), RF-034, CE-007 |
| E-3 | Con la web abierta y a la vista, ¿qué avisa? | **Solo el aviso en la página**, sin notificación del sistema, para no duplicar el sonido. *Ajustada por QA-1: los navegadores obligan a mostrar la notificación, así que aparece en silencio donde el navegador lo permite.* | RF-031 |
| E-4 | ¿Qué meta de tiempo tiene la notificación? | **Menos de 5 segundos en 9 de cada 10 intentos** después de que el servidor registra el pago. Es una excepción justificada al principio VII, solo para la notificación del sistema. | CE-001, CE-002, §7 |
| E-5 | ¿Bloquean el corte 1 el sonido y la animación de #33? | **No.** El corte 1 sale con el sonido de dos tonos de la spec 002 y una animación sencilla que respeta "reducir movimiento". Los de Miguel entran cuando estén. | RF-037, RF-038, RF-039, §1.2 |
| E-6 | ¿Entra la bocina de cobro (F-12)? | **Sí, en el corte 2 y encendida por defecto**, con un control para apagarla en cada dispositivo. Es lo primero del orden de corte. | RF-041 a RF-046, CE-014, §1.2 |
| E-7 | ¿Se agrega un botón «Probar aviso» (P-1)? | **Sí, sin monto**: manda «Aviso de prueba» solo al dispositivo que lo pide, con límite por minuto y sin parecer un pago. | RF-013 a RF-016, CE-012 |

### 8.2 Cambios a otras specs

*(El último cambio aplicado es `C-14`, de la spec 004.)*

| # | Spec | Cambio propuesto | Origen | Estado |
|---|---|---|---|---|
| C-15 | 001 | Sumar al servidor el registro de dispositivos suscritos, el vínculo de cada cobro con el dispositivo que lo creó, el aviso de prueba y el envío de la notificación de pago colgado de la transición de pendiente a pagado por cualquier vía de registro, sin límite de tiempo (RF-012 a RF-025, RF-047 a RF-049, RF-051 a RF-054), con sus contratos y su variable de entorno. El contrato de crear un cobro recibe el identificador del dispositivo, que nunca vuelve en la consulta pública. Aclarar RF-022: un aviso de pago con firma válida se registra y se avisa aunque llegue después de la ventana, también en cobros que vencen, como ya hace el código (principio VIII). | Borrador, E-1, E-2, E-7, QA-2, QA-3, QA-4, QA-5 | Aprobado y aplicado por Hugo el 2026-11-29 |
| C-16 | 002 | Quitar de §5 "Instalar la web como app" (#22) y "Sonido y animación finales" (#33), resueltos por esta spec; ampliar RF-022 y RF-044 con el sonido de esta spec y RF-023 con la animación; dejar en RF-029 y RF-075 que un pago ya avisado por notificación no vuelve a sonar; y sumar el aviso de un pago de un cobro que ya no está en escucha al abrir desde la notificación (RF-034). | Borrador, E-2, E-5 | Aprobado y aplicado por Hugo el 2026-11-29 |
| C-17 | 003 | Guardar y migrar las entidades nuevas (dispositivo suscrito, vínculo cobro–dispositivo y notificación mandada), con acceso solo desde el servidor (RF-022 de la 003), sin datos personales y con su limpieza en la base de la demo. | QA-4 | Aprobado y aplicado por Hugo el 2026-11-29 |

### 8.3 Propuestas

| # | Propuesta | Por qué | Decisión |
|---|---|---|---|
| P-1 | Botón «Probar aviso» que manda una notificación de prueba, claramente marcada como prueba y sin monto | Que el dueño y los jueces comprueben que los avisos funcionan sin pagar | Aceptada por Hugo el 2026-11-29 (E-7) |

### 8.4 Revisión QA (2026-11-29, una sola pasada)

| # | Tipo | Hallazgo | Requisitos | Recomendación | Decisión |
|---|---|---|---|---|---|
| QA-1 | Promesa imposible | RF-031 (E-3) pide no mostrar la notificación con la página a la vista. Pero Safari exige que cada notificación recibida se muestre y retira la suscripción después de 3 envíos sin mostrar ([WebKit, Meet Web Push](https://webkit.org/?p=12945); [commit "Enforce silent push quota"](https://webkit.googlesource.com/WebKit/+/108ccb442e40e9705d212e74c1f213e3b5a0ea05)). Chrome también obliga a mostrarla y, si no, pone un aviso genérico. Además, el servidor no sabe si la página está a la vista. | RF-031, historia 1 esc. 10, §4 | Reescribir RF-031: con la página a la vista, la notificación del sistema se muestra igual, pero sin sonido ni vibración donde el navegador lo permite, y la página es la que suena. Anotar en §7 que en algún dispositivo puede sonar también la notificación. | **Aceptada** (Hugo, 2026-11-29), como se recomienda: se muestra en silencio donde el navegador lo permite. Aplicada el 2026-11-29. |
| QA-2 | Hueco | RF-017 dice "aviso firmado o consulta del servidor", pero el servidor registra pagos por 4 vías: aviso de pey (`backend/app/main.py:497`), reintento de un aviso guardado (`backend/app/tareas.py:73`), consulta de respaldo (`backend/app/respaldo.py:86`) y conciliación de fin de ventana (`backend/app/tareas.py:175`). La conciliación registra el pago sin avisar a nadie, porque llama a `registrar_pago` sin publicar. Además, después de la ventana de escucha solo queda el aviso de pey, y pey no documenta si reintenta sus avisos ni cuántas veces ([Webhooks](https://docs.pey.mx/en/docs/webhooks/introduction/)). | RF-017, RF-019, CE-007, §4, §7 | Reescribir RF-017: "CUANDO el servidor registra un pago nuevo por cualquier vía (aviso firmado de pey, reintento de un aviso guardado, consulta de respaldo o conciliación de fin de ventana)…". Agregar a §7 y §4 que, pasada la ventana, la notificación depende solo del aviso de pey, sin reintentos documentados. | **Aceptada** (Hugo, 2026-11-29), como se recomienda: todas las vías, con el supuesto en §4 y §7. Aplicada el 2026-11-29. |
| QA-3 | Contradicción | E-2 avisa todo pago registrado, también el de un cobro con duración finita que llega después de los 10 min de gracia. La spec 001 RF-022 dice que el servidor sigue registrando "MIENTRAS" dure la gracia, y se lee como un límite. La spec 004 RF-012 solo cubre los cobros sin vencimiento. El código ya registra un aviso firmado en cualquier momento: busca el cobro en el almacén sin mirar la ventana (`backend/app/cobros.py:256`, `main.py:493`). pey dice que el QR se puede pagar "hasta que vence" ([QR webhook](https://docs.pey.mx/en/docs/webhooks/codi/qr/)), así que el caso es raro pero posible. | RF-019, spec 001 RF-022, C-15 | Sumar a `C-15` aclarar la spec 001 RF-022: un aviso de pago con firma válida se registra y se avisa aunque llegue después de la ventana, también en cobros que vencen (principio VIII y comportamiento actual del código). | **Aceptada** (Hugo, 2026-11-29), como se recomienda: se suma a `C-15`. Aplicada el 2026-11-29. |
| QA-4 | Hueco | Las entidades nuevas (dispositivo suscrito, dispositivo del cobro y notificación mandada) se guardan en la base de datos de la spec 003, y ninguna `C-n` la toca: hacen falta una migración nueva, permisos de solo servidor (spec 003, RF-022) y su limpieza en la demo. Tampoco se nombra el cambio en el contrato de crear un cobro (spec 001), que debe recibir el dispositivo. El siguiente `C-n` libre es **C-17** (`grep` de `C-[0-9]+` en `specs/`). | §3.2, §8.2 | Proponer `C-17` a la spec 003 (guardado y migración de las 3 entidades, acceso solo desde el servidor) y ampliar `C-15` con el cambio al contrato de crear un cobro. | **Aceptada** (Hugo, 2026-11-29), como se recomienda: `C-17` a la spec 003 (Propuesto, §8.2) y `C-15` ampliado. Aplicada el 2026-11-29. |
| QA-5 | Seguridad | Con E-1, quien conozca el identificador de un dispositivo podría recibir sus notificaciones o pedir avisos de prueba a su nombre. La consulta de un cobro es pública (`GET /api/cobros/{id}`, `backend/app/main.py:399`), así que el dispositivo no puede viajar en ella. RF-016 limita los avisos de prueba por dispositivo, pero basta cambiar de identificador para saltarse el límite. | RF-016, RF-017, RF-018, §3.2 | Agregar RF: el identificador del dispositivo es aleatorio e imposible de adivinar; nunca aparece en respuestas, registros ni en la consulta pública del cobro; el vínculo cobro–dispositivo solo se fija al crear el cobro y no se puede cambiar después. Limitar además los avisos de prueba a 10 por minuto por origen. | **Aceptada** (Hugo, 2026-11-29), como se recomienda: identificador secreto y límite de 10 avisos de prueba por minuto por origen. Aplicada el 2026-11-29. |
| QA-6 | Caso límite | La bocina no dice qué pasa cuando el navegador bloquea el sonido (spec 002, RF-054) ni con los pagos que se muestran sin sonido al recuperar la página (spec 002, RF-055 y RF-075). Safari en iPhone también exige un toque antes de la primera voz. Si no se aclara, al tocar «Toca para activar el sonido» podrían anunciarse pagos viejos. | RF-041 a RF-046 | Agregar RF: la bocina sigue las mismas condiciones que el sonido. Un pago que se muestra sin sonido tampoco se anuncia, y el toque que reactiva el sonido no anuncia pagos ya mostrados. | **Aceptada** (Hugo, 2026-11-29), como se recomienda: la bocina sigue las condiciones del sonido. Aplicada el 2026-11-29. |
| QA-7 | Ambigüedad | RF-027 solo agrega la fecha si el pago ocurre en un día distinto al de la creación del cobro. No cubre una notificación que llega tarde el mismo día de la creación o al día siguiente (§4, fila "sin internet"), que es justo el caso que la fecha debía aclarar. `datePaid` de pey viene en segundos Unix, sin zona ([QR webhook](https://docs.pey.mx/en/docs/webhooks/codi/qr/)). | RF-026, RF-027, §4 | Mostrar siempre día y hora del pago en hora del centro de México, por ejemplo «29 nov · 12:41», y retirar la condición de RF-027. | **Aceptada** (Hugo, 2026-11-29), como se recomienda: siempre día y hora. Aplicada el 2026-11-29. |
| QA-8 | Hueco | La spec suma controles nuevos («Activar avisos de pago», «Probar aviso», bocina, pasos para iPhone y «Avisos activados») sin decir dónde viven ni cómo se usan a 320 px o con lector de pantalla (principio VII; la spec 004 QA-7 pidió lo mismo). Pueden tapar el teclado o el QR. | RF-006 a RF-016, RF-044 | Agregar RF: esos controles viven en un apartado «Avisos» que se abre desde la vista Teclado, se usan a 320 px sin desplazamiento horizontal, tienen nombres accesibles en español y nunca tapan el QR ni el aviso de pago. | **Cambiada** (Hugo, 2026-11-29): la spec solo exige que los controles se usen a 320 px sin desplazamiento horizontal, con nombres accesibles en español y sin tapar el QR ni el aviso de pago; dónde van lo decide Miguel en el rediseño (#118). Aplicada el 2026-11-29. |
| QA-9 | Contradicción | E-4 fija 5 s para la notificación (CE-001), y el principio VII de la constitución pide el aviso en menos de 3 s después de que pey confirma. Si chocan, manda la constitución (AGENTS.md). La spec 003 relajó el QR con C-10 sin tocar la constitución. | CE-001, CE-002, §7 | Precisar en §7 que el principio VII lo cumple el aviso en la página (spec 002, CE-002) y que la notificación es un canal adicional con su propia meta. El plan lo registra como desviación justificada en la verificación de la constitución. | **Aceptada** (Hugo, 2026-11-29), como se recomienda: el aviso en la página cumple el principio VII y el plan registra la desviación. Aplicada el 2026-11-29. |

**Bloques de la pasada:**
1. **Coherencia interna**: glosario, RF-001 a RF-049, CE-001 a CE-014, E-1 a E-7, P-1 y C-15 a C-16; casos límite de §4 contra sus RF. El siguiente `C-n` libre es C-17. Salen QA-1, QA-7 y las erratas.
2. **Otras specs, plan del hackathon, reglas e issues**: revisados los RF citados de las specs 001 (RF-015 a RF-033), 002 (RF-022, RF-023, RF-029, RF-044, RF-045, RF-054, RF-055, RF-075), 003 (RF-009, RF-022) y 004 (RF-005, RF-010 a RF-012); `docs/plan-hackathon.md` (web como PWA, 30 % por reacción visible y sonora); reglas (cobro real con reacción, llaves fuera del cliente); criterios de los issues #22, #33, #122, #123, #124 y #133, todos cubiertos. Salen QA-3, QA-4 y QA-9.
3. **Código (solo lectura)**: `backend/app/main.py`, `cobros.py`, `respaldo.py`, `tareas.py`, `config.py`; `web/index.html` (la CSP `default-src 'self'` admite trabajador y manifiesto del mismo origen), `web/js/sonido.js`, `escucha.js`, `memoria.js`, `app.js`. La web la sirve el propio servidor (`main.py:530`), con HTTPS por el túnel. No hay manifiesto, trabajador ni código de notificaciones. `pytest`: 227 pasan y 35 se saltan. Salen QA-2, QA-3 y QA-5.
4. **API de pey**: `codi.qr.payment_received` trae `amount`, `concept`, `datePaid` (segundos Unix), `transactionId` y `metadata`, este último con datos de quien paga. El QR se paga "hasta que vence"; `expiration` 0 no vence. Los reintentos del aviso no están documentados. Una API key admite un solo webhook. Salen QA-2, QA-3 y QA-7. La spec no usa ningún endpoint nuevo de pey.
5. **Fuentes y dependencias externas**: servicios de notificaciones de Google, Apple y Microsoft (reglas de WebKit sobre envíos sin mostrar), iOS 16.4+ instalada, demo con HTTPS (spec 003), #33 y #21 de Miguel, dispositivos de prueba. Sale QA-1.
6. **Ambigüedades y casos límite**: los 4 del principio VIII, pago repetido, aviso sin firma, cobro cancelado, reinicio, sin conexión, permiso rechazado, sonido bloqueado, 320 px y lector de pantalla. Salen QA-6, QA-7 y QA-8.
7. **Seguridad y rendimiento**: llaves solo en el servidor (RF-047), ningún dato de quien paga (RF-029), límites de suscripción (RF-049), suplantación del dispositivo, metas de tiempo. Salen QA-5 y QA-9.
8. **Construibilidad y reparto**: puerta S2 (29 nov) vencida y la siguiente, S3, el 6 dic; Leonel (web), Miguel (diseño), Hugo (servidor), Juan (migración); la implementación la hace Grok y la revisa Claude, aunque cualquier agente puede implementar. El corte 1 no depende de #33 (E-5). Sale QA-4.

**Erratas** *(corregidas el 2026-11-29)*:
1. *(Corregida)* RF-035 y `C-16` citaban la spec 002 RF-055 para "un pago avisado no vuelve a sonar"; los que lo dicen son RF-029 (cada pago se avisa una sola vez) y RF-075 (pagos recuperados sin sonido).
2. *(Corregida)* §4, fila "Pago tardío": se cita que pey solo admite pagos hasta que el QR vence, así que el pago tardío de un QR con vencimiento es el que llega dentro de la gracia (spec 001, RF-022).

### 8.5 Pendientes

*Sin marcas `[NECESITA ACLARACIÓN]` abiertas.*

---

## 9. Criterios de finalización

- [x] Cada RF tiene al menos una prueba automática o un paso de verificación manual (trazabilidad de `tasks.md`).
- [x] Todos los criterios de éxito (CE) están comprobados. *Cada CE tiene su resultado en la guía de verificación, FN, T060. Hay dos excepciones: CE-003 no se cumple y Hugo lo aceptó como límite el 2026-12-01, y CE-013 espera el sonido de #33, que no bloquea el corte 1 (E-5). Hugo decidió el 2026-12-03 cerrar la spec con ellas.*
- [x] No quedan marcas `[NECESITA ACLARACIÓN]` abiertas.
- [x] Hay una revisión de seguridad hecha (guía de verificación, FN, T059): secretos (llaves de notificaciones solo en el servidor), firma de webhooks (ninguna notificación sin aviso firmado), validación de entradas (suscripciones y avisos de prueba) y ausencia de datos de quien paga en notificaciones y registros.
- [x] Un cobro real de $0.01 se avisó por notificación en Android y en iPhone (principio VI; guía de verificación, F6).
