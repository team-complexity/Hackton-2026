# Spec 009: Cobro en entregas a domicilio

- **ID**: `009-cobro-entregas-domicilio`
- **Fecha**: `2026-12-09`
- **Estado**: `Aprobada`. Redactada y aprobada por su dueño, Leonel Mendiola, el 2026-12-09 tras resolver las 3 decisiones clave (`E-1` a `E-3`) y la revisión QA en una sola pasada (`QA-1` a `QA-5`), todas aplicadas junto con su errata. Se entrega en dos cortes (§1.2) y el corte 2 no condiciona al corte 1. Sin marcas `[NECESITA ACLARACIÓN]` abiertas; lista para `/speckit-plan`.
- **Rama**: `feature/137-spec-009-cobro-entregas-domicilio`
- **Issues**: #137 (escribir la spec 009), #130 (N-15: el pedido y su estado de entrega), #131 (N-16: vista del repartidor). Función F-10 del [flujo de construcción](../../docs/flujo-de-construccion.md). Se apoya en las cuentas de negocio (#24), los avisos de pago en la web (spec 005) y el cobro a distancia (#36, spec 007).
- **Entrada**: "Escribir la spec 009: Cobro en entregas a domicilio (#137). Cubre N-15 (#130) y N-16 (#131). Para pizzerías, fondas o cualquier negocio con reparto, sin integrarse a plataformas de entrega. El negocio crea un pedido a domicilio; el cliente paga a distancia (enlace o push CoDi) o al recibir en la puerta mediante el QR en el celular del repartidor. Cuando el pago se confirma, el celular del repartidor suena con «Pagado: entrega el pedido» y después el repartidor marca «Entregado». Pagado no es entregado (principio VIII). Versión mínima: un enlace del pedido para el repartidor, sin cuenta propia."

> **Notas para los comandos de spec-kit.**
> - `RF-###` equivale a *Functional Requirement* (FR-###).
> - `CE-###` equivale a *Success Criterion* (SC-###).
> - `[NECESITA ACLARACIÓN: …]` equivale a *NEEDS CLARIFICATION*.
>
> La spec describe **QUÉ** y **POR QUÉ**. Están prohibidos el stack, la arquitectura, los nombres de archivos, los esquemas de datos, los algoritmos y las firmas de funciones: eso va en `plan.md` y `tasks.md`. Toda la spec se escribe en español.

---

## 1. Contexto y propósito (por qué)

Muchos negocios pequeños —pizzerías, fondas, panaderías, tiendas de abarrotes— hacen entregas propias a domicilio sin depender de plataformas que cobran comisiones altas. Cuando mandan un pedido con un repartidor, hoy tienen dos problemas:

1. Si el cliente paga por transferencia antes o en la puerta, el repartidor no sabe con certeza si el dinero ya llegó a la cuenta del negocio y tiene que llamar o mandar capturas de pantalla por chat.
2. Aunque el pago ya haya llegado, el negocio no sabe en qué momento se entregó el pedido al cliente, porque **que un pedido esté pagado no significa que ya se haya entregado** (principio VIII).

Esta spec resuelve ambos problemas con una versión mínima y directa:

- El negocio crea un **pedido a domicilio** con los datos mínimos de entrega y su cobro CoDi (para pagar antes a distancia o en la puerta con QR).
- El negocio comparte al repartidor un **enlace único del pedido**; el repartidor lo abre en su celular sin crear cuenta ni instalar nada aparte.
- Cuando el pago se confirma en el servidor, el celular del repartidor suena y muestra **«Pagado: entrega el pedido»**.
- Cuando el repartidor entrega el pedido en mano, pulsa **«Entregado»**, y el negocio ve el cambio de estado de entrega por separado del estado de pago.

### 1.1 Glosario

Los términos *negocio*, *dueño*, *cliente*, *cobro*, *pago*, *cobro a distancia*, *cuenta del negocio* y los estados del cobro significan lo mismo que en las specs [001](../001-backend-mvp/spec.md#11-glosario), [002](../002-web-mvp/spec.md#11-glosario), [005](../005-aviso-de-pago/spec.md#11-glosario) y [007](../007-cobro-a-distancia-whatsapp/spec.md#11-glosario).

| Término | Significado en esta spec |
|---|---|
| Pedido a domicilio | Orden creada por un negocio para entregarse fuera del mostrador. Contiene el resumen de lo pedido, los datos mínimos del cliente para la entrega, su cobro asociado y su estado de entrega. |
| Repartidor | Persona que lleva el pedido al domicilio del cliente. Accede al pedido solo mediante el enlace único que le comparte el negocio, sin cuenta ni contraseña propia. |
| Enlace del repartidor | Dirección privada y única de un pedido específico que permite al repartidor ver qué entregar, mostrar el QR en la puerta, enterarse al instante de que llegó el pago y marcar la entrega. |
| Estado de pago | Situación del dinero del cobro asociado al pedido (*pendiente*, *pagado*, *vencido* o *cancelado*). Solo cambia por confirmación real del servidor. |
| Estado de entrega | Situación física del pedido (*pendiente de entrega*, *entregado* o *cancelado*). Es independiente del estado de pago. |

### 1.2 Cortes de entrega

La spec se construye y cierra en dos cortes (`QA-5`). El corte 1 se puede demostrar solo y no depende del corte 2.

| Corte | Qué entrega | Historias | Requisitos clave |
|---|---|---|---|
| **C1. MVP de entregas (cobro en puerta)** | Crear pedido con cobro QR en puerta, enlace único del repartidor, sonido y aviso «Pagado: entrega el pedido» (con toque inicial para desbloquear audio), botón «Entregado», cancelación y ocultamiento de datos al cerrar | 1, 2, 3, 4 (parcial) | RF-001–RF-003, RF-005–RF-007, RF-009–RF-021, RF-023–RF-028 |
| **C2. Extensiones (opcional si da tiempo)** | Modalidad de cobro a distancia en pedidos, renovación de QR vencido por el dueño y vinculación con solicitudes de WhatsApp | 4 (renovación), extensión de 1 y 2 | RF-004, RF-008, RF-012b, RF-022b |

Si el corte 2 no llega antes del cierre de desarrollo (10 de diciembre), la spec se cierra con el corte 1 demostrable con un cobro real de $0.01, y el corte 2 queda anotado como limitación aceptada (principio IX).

---

## 2. Escenarios de usuario y pruebas *(obligatorio)*

### Historia 1 — Crear un pedido a domicilio y compartir el enlace al repartidor (Prioridad: P1)

**Como** dueño del negocio, **quiero** crear un pedido a domicilio con su cobro CoDi y obtener un enlace único para mi repartidor, **para** mandar la entrega sin dar acceso a mi cuenta del negocio ni depender de capturas de pantalla.

**Por qué esta prioridad:** sin crear el pedido y generar su enlace de repartidor no existe el flujo de entregas; por sí sola ya permite organizar pedidos y ligar el cobro con la entrega.

**Prueba independiente:** con sesión iniciada en la web del negocio, crear un pedido a domicilio de $0.01 con nombre del cliente, dirección y concepto, elegir cobro en puerta (QR) o a distancia, copiar el enlace del repartidor y verificar que el pedido aparece en la lista de pedidos del negocio como *pendiente de pago* y *pendiente de entrega*.

**Escenarios de aceptación:**

1. **Dado** un dueño con sesión iniciada, **cuando** crea un pedido a domicilio indicando monto válido, concepto (qué se entrega), nombre del cliente y dirección de entrega, **entonces** el sistema registra el pedido con estado de entrega *pendiente de entrega*, genera su cobro CoDi asociado y muestra un enlace único listo para copiar o compartir al repartidor.
2. **Dado** un dueño creando un pedido a domicilio, **cuando** falta alguno de los datos obligatorios (monto, dirección o nombre del cliente) o el monto está fuera de los límites permitidos, **entonces** el sistema impide crear el pedido y explica con un mensaje claro qué dato corregir.
3. **Dado** un pedido a domicilio ya creado, **cuando** el dueño abre la lista de pedidos de su negocio, **entonces** ve el estado de pago y el estado de entrega por separado, y solo ve los pedidos pertenecientes a su propio negocio.

---

### Historia 2 — El repartidor cobra en la puerta o recibe aviso de pago (Prioridad: P1)

**Como** repartidor, **quiero** abrir el enlace del pedido en mi celular para mostrar el QR de cobro en la puerta (o ver si ya fue pagado a distancia) y escuchar «Pagado: entrega el pedido» en cuanto llegue el dinero, **para** entregar con total seguridad sin llamar al negocio.

**Por qué esta prioridad:** es el corazón del valor de la función (reacción visible y sonora al pago real en el celular del repartidor).

**Prueba independiente:** abrir el enlace de un pedido de $0.01 en un celular distinto al del dueño, pagar el QR desde la app del banco (opción CoDi) y comprobar que la pantalla del repartidor suena y muestra «Pagado: entrega el pedido» en menos de 3 segundos tras la confirmación del pago.

**Escenarios de aceptación:**

1. **Dado** un repartidor que abre un enlace válido de un pedido con pago *pendiente*, **cuando** carga la pantalla en su celular, **entonces** ve el nombre del negocio, el monto en grande, el resumen del pedido, el nombre y la dirección de entrega, el código QR de CoDi en grande y la indicación visible de que el cliente paga desde la app de su banco (opción CoDi, no con la cámara normal).
2. **Dado** un pedido que el cliente ya pagó a distancia antes de que el repartidor abriera el enlace, **cuando** el repartidor abre la vista del pedido, **entonces** ve de inmediato que el pedido ya está pagado («Pagado: entrega el pedido») y no se le muestra un QR para volver a cobrar.
3. **Dado** un repartidor con la vista del pedido abierta mientras el pago está *pendiente*, **cuando** el cliente paga y el servidor confirma el pago real, **entonces** el celular del repartidor reproduce el sonido de pago y muestra el aviso destacado «Pagado: entrega el pedido» una sola vez por ese pago.
4. **Dado** un enlace inválido, alterado o inexistente, **cuando** alguien intenta abrirlo, **entonces** el sistema muestra un mensaje claro indicando que el pedido no está disponible, sin exponer datos de ningún negocio ni de otros pedidos.

---

### Historia 3 — Marcar el pedido como entregado (Prioridad: P1)

**Como** repartidor, **quiero** pulsar «Entregado» después de entregar el pedido al cliente, **para** que el dueño del negocio sepa al instante que la entrega terminó.

**Por qué esta prioridad:** materializa el principio VIII («pagado no es entregado») y cierra el ciclo operativo del reparto.

**Prueba independiente:** con un pedido de $0.01 ya confirmado como pagado, pulsar «Entregado» en la vista del repartidor y verificar que tanto el repartidor como el dueño (en la web del negocio) ven el estado de entrega como *entregado* con la hora de entrega.

**Escenarios de aceptación:**

1. **Dado** un pedido pagado y *pendiente de entrega* en la vista del repartidor, **cuando** el repartidor pulsa «Entregado» (y confirma si se solicita), **entonces** el estado de entrega cambia a *entregado*, se registra la hora de entrega y el botón deja de estar activo.
2. **Dado** un pedido marcado como *entregado*, **cuando** el dueño consulta sus pedidos en la web del negocio, **entonces** ve claramente que el pedido está *pagado* y *entregado*, junto con la hora de entrega.
3. **Dado** un pedido que ya fue marcado como *entregado*, **cuando** el repartidor recarga la página o intenta pulsar «Entregado» de nuevo, **entonces** el estado permanece *entregado* sin duplicar registros ni mostrar errores inesperados.

---

### Historia 4 — Cancelar un pedido o manejar un cobro vencido en reparto (Prioridad: P2)

**Como** dueño del negocio, **quiero** cancelar un pedido que no salió a reparto o atender un cobro que venció antes de entregarse, **para** mantener mis pedidos al día sin confusiones para el repartidor.

**Por qué esta prioridad:** cubre la operación real diaria cuando un cliente cancela antes de pagar o el repartidor tarda más que la vigencia del QR.

**Prueba independiente:** crear un pedido, cancelarlo desde la cuenta del negocio y verificar que en la vista del repartidor aparece como *cancelado* sin QR activo ni botón de entrega.

**Escenarios de aceptación:**

1. **Dado** un pedido *pendiente de entrega* y *pendiente de pago*, **cuando** el dueño lo cancela desde su cuenta, **entonces** el pedido pasa a *cancelado* (tanto entrega como cobro) y la vista del repartidor refleja de inmediato que el pedido fue cancelado y no debe cobrarse ni entregarse.
2. **Dado** un pedido cuyo pago ya fue confirmado, **cuando** el dueño intenta cancelarlo como impago, **entonces** el sistema no borra ni oculta el pago confirmado y explica que el pedido ya tiene un pago registrado.
3. **Dado** un pedido cuyo cobro venció antes de recibir el pago, **cuando** el repartidor abre o mantiene abierta la vista del pedido, **entonces** ve claramente que el cobro venció y qué paso seguir para no cobrar sobre un QR vencido.

---

## 3. Requisitos *(obligatorio)*

### 3.1 Requisitos funcionales (notación EARS)

**Creación y gestión de pedidos (dueño del negocio)**

- **RF-001** (Dirigido por evento): CUANDO un dueño con sesión iniciada solicita crear un pedido a domicilio con monto válido, concepto, nombre del cliente y dirección de entrega, EL SISTEMA creará el pedido en estado de entrega *pendiente de entrega*, generará su cobro CoDi asociado y devolverá un enlace único para el repartidor.
- **RF-002** (Ubicuo): EL SISTEMA mantendrá el estado de entrega de cada pedido separado de su estado de pago en todo momento.
- **RF-003** (Ubicuo): EL SISTEMA asociará cada pedido exclusivamente a la cuenta del negocio que lo creó e impedirá que otra cuenta consulte, liste o cancele ese pedido.
- **RF-004** (Dirigido por evento · *Corte 2*): CUANDO un dueño elige la modalidad de cobro del pedido a domicilio, EL SISTEMA permitirá generarlo para cobro en puerta (QR) o para cobro previo a distancia (enlace de pago o push CoDi de la spec 007).
- **RF-005** (No deseado): SI al crear un pedido falta el monto, el nombre del cliente o la dirección, si el monto incumple los límites vigentes de cobro, o si algún campo excede su límite (nombre: 1 a 80 caracteres; dirección: 1 a 300 caracteres; referencia opcional: máximo 200 caracteres; teléfono opcional: exactamente 10 dígitos numéricos; concepto: mismo límite que cobros), ENTONCES EL SISTEMA rechazará la solicitud con un mensaje claro para el dueño sin crear el pedido ni el cobro.
- **RF-006** (Ubicuo): EL SISTEMA guardará únicamente los datos necesarios para la entrega (nombre del cliente, dirección, referencia opcional, teléfono opcional y resumen del pedido) y nunca pedirá ni almacenará datos bancarios del cliente ni notas médicas/síntomas.
- **RF-007** (Dirigido por evento): CUANDO un dueño solicita ver los pedidos a domicilio de su negocio, EL SISTEMA mostrará cada pedido con su monto, resumen, estado de pago, estado de entrega, hora de creación y hora de entrega (si ya fue entregado).
- **RF-008** (Opcional · *Corte 2*): DONDE exista una solicitud de pedido a domicilio originada por el asistente de WhatsApp (spec 007), EL SISTEMA permitirá vincularla a un pedido a domicilio sin duplicar el cobro.

**Enlace y vista del repartidor**

- **RF-009** (Ubicuo): EL SISTEMA generará cada enlace del repartidor con un identificador difícil de adivinar para que no sea posible enumerar otros pedidos.
- **RF-010** (Ubicuo): EL SISTEMA permitirá abrir la vista del repartidor mediante su enlace único sin requerir inicio de sesión ni cuenta propia del repartidor.
- **RF-011** (Dirigido por evento): CUANDO el repartidor abre un enlace válido, EL SISTEMA mostrará el nombre del negocio, el monto del pedido, el resumen de lo pedido, el nombre del cliente, la dirección de entrega, el estado de pago y el estado de entrega, funcionando correctamente desde 320 px de ancho.
- **RF-012** (Estado): MIENTRAS el pedido sea de cobro en puerta (QR) y esté *pendiente de pago* y *pendiente de entrega*, EL SISTEMA mostrará el código QR de CoDi en tamaño grande junto con la indicación de que el cliente debe pagar desde la app de su banco en la opción CoDi (y no con la cámara normal).
- **RF-013** (Estado · *Corte 2*): MIENTRAS el pedido sea de cobro a distancia y siga *pendiente de pago* y *pendiente de entrega*, EL SISTEMA mostrará en la vista del repartidor el estado «Esperando pago a distancia» junto con el monto y concepto (sin QR) y reaccionará igual al confirmarse el pago.
- **RF-014** (No deseado): SI alguien abre un enlace del repartidor inválido, inexistente o expirado, ENTONCES EL SISTEMA mostrará un mensaje comprensible indicando que el pedido no está disponible sin revelar información del negocio ni del cliente.
- **RF-015** (Estado): MIENTRAS el pedido siga disponible en el enlace del repartidor, EL SISTEMA impedirá que el repartidor modifique el monto, cree pedidos nuevos o acceda a otros cobros, cuentas o configuraciones del negocio.

**Confirmación de pago y aviso al repartidor**

- **RF-016** (Ubicuo): EL SISTEMA cambiará el estado de pago de un pedido a *pagado* únicamente cuando el servidor confirme el pago real (por aviso firmado o consulta directa al proveedor de cobros), nunca por una acción desde la pantalla del repartidor o del cliente.
- **RF-017** (Dirigido por evento): CUANDO el cobro asociado al pedido pase por única vez de *pendiente* a *pagado*, EL SISTEMA actualizará la vista del repartidor, reproducirá un sonido claro de confirmación (con la página abierta y audio activado tras el toque inicial del repartidor) y mostrará el mensaje destacado «Pagado: entrega el pedido».
- **RF-018** (Estado): MIENTRAS el repartidor tenga la vista del pedido abierta en espera de pago, EL SISTEMA ofrecerá un botón o toque inicial claro para activar el sonido en navegadores móviles que bloquean audio automático, y mantendrá la pantalla encendida si el navegador lo permite.
- **RF-019** (Ubicuo): EL SISTEMA garantizará que el aviso de «Pagado: entrega el pedido» se dispare una sola vez por cada pago confirmado, aunque el proveedor de cobros reenvíe el aviso o la vista del repartidor se reconecte.
- **RF-020** (Estado): MIENTRAS el pedido ya figure como *pagado*, EL SISTEMA ocultará el QR de cobro en la vista del repartidor para evitar cobros duplicados.

**Confirmación de entrega, cancelación y resiliencia**

- **RF-021** (Dirigido por evento): CUANDO el repartidor pulsa «Entregado» en un pedido cuyo estado de pago es *pagado* y cuyo estado de entrega es *pendiente de entrega*, EL SISTEMA cambiará el estado de entrega a *entregado*, registrará la hora de entrega y reflejará ese cambio en la vista del dueño.
- **RF-022** (Estado): MIENTRAS el estado de pago de un pedido no sea *pagado*, EL SISTEMA mantendrá deshabilitado el botón «Entregado» en la vista del repartidor e indicará que primero debe confirmarse el pago.
- **RF-023** (No deseado): SI el repartidor intenta marcar como «Entregado» un pedido que ya está *entregado* o *cancelado*, ENTONCES EL SISTEMA conservará el estado vigente sin duplicar la acción y mostrará el estado actual con claridad.
- **RF-024** (Dirigido por evento): CUANDO el dueño cancela un pedido que sigue *pendiente de entrega* y *pendiente de pago*, EL SISTEMA cancelará el pedido y su cobro asociado, y mostrará el estado *cancelado* en la vista del repartidor.
- **RF-025** (No deseado): SI el cobro de un pedido vence antes de que el cliente pague, ENTONCES EL SISTEMA ocultará el QR vencido en la vista del repartidor e indicará claramente que pida al negocio renovar el cobro.
- **RF-026** (Dirigido por evento · *Corte 2*): CUANDO el dueño renueva el cobro vencido de un pedido *pendiente de entrega* desde su cuenta, EL SISTEMA generará un nuevo cobro CoDi por el mismo monto y actualizará automáticamente el QR en el mismo enlace del repartidor.
- **RF-027** (Estado): MIENTRAS el pedido esté *entregado* o *cancelado*, EL SISTEMA ocultará de inmediato el nombre, la dirección y el teléfono del cliente en el enlace del repartidor, mostrando únicamente el comprobante del estado final, el monto y la hora.
- **RF-028** (Ubicuo): EL SISTEMA aplicará límites de peticiones por dirección IP en las consultas y acciones del enlace del repartidor, y mostrará estados claros de carga, error, lista vacía y reconexión en las vistas del dueño y del repartidor.

### 3.2 Entidades clave

- **Pedido a domicilio**: orden de entrega asociada a un negocio y a un cobro CoDi. Atributos clave: identificador del pedido, identificador del enlace del repartidor, negocio dueño, resumen del pedido, nombre del cliente, dirección de entrega, referencia o teléfono opcional, monto del cobro, estado de entrega (*pendiente de entrega*, *entregado*, *cancelado*), hora de creación y hora de entrega.
- **Cobro asociado**: el cobro CoDi ya existente en el sistema (QR, enlace o push), cuya confirmación de pago gobierna el aviso «Pagado: entrega el pedido».

---

## 4. Casos límite y manejo de errores

Por la constitución (principio VIII), toda spec con cobros define explícitamente estos casos:

| Caso | Comportamiento esperado | Requisitos |
|---|---|---|
| **Pago tardío** (el cliente paga después de vencer el QR del pedido) | El sistema nunca pierde el pago: registra el pago en el cobro del pedido, actualiza el estado a *pagado* y avisa tanto al negocio como a la vista del repartidor si sigue abierta, indicando que el pago llegó después del vencimiento. | RF-015, RF-016, RF-017 |
| **Monto distinto** al pedido | El sistema registra el pago real recibido sin perderlo y avisa claramente al negocio y al repartidor el monto recibido frente al monto esperado del pedido, para que el negocio decida cómo proceder antes de entregar. | RF-015, RF-016 |
| **Fallas de pey o del aviso (webhook)** | Si falla la creación del cobro al dar de alta el pedido, no se crea un pedido roto y se muestra un mensaje claro al dueño para reintentar. Si el aviso en tiempo real se retrasa o falla, el sistema confirma el pago mediante consulta de respaldo del servidor; si el celular del repartidor pierde conexión, muestra estado de reconexión y sincroniza el estado real al recuperar señal. | RF-005, RF-015, RF-017 |
| **Devoluciones** | PAGO FÁCIL no procesa devoluciones automáticas: si un pedido ya pagado no se entrega o se cancela después de pagado, el pago permanece registrado y cualquier devolución se acuerda directamente entre el negocio y el cliente fuera de la aplicación. | RF-002, RF-021 |
| **Pago duplicado o reenvío de aviso** | El segundo aviso del mismo pago no vuelve a sonar ni altera el estado de entrega. Si el cliente realiza un segundo pago distinto, se registra sin perder dinero y se avisa al negocio. | RF-017, RF-018 |
| **Reinicio del servidor** | Si el servidor se reinicia mientras hay pedidos en reparto, los pedidos, su enlace y sus estados de pago y entrega persisten en base de datos; al reconectarse, tanto el dueño como el repartidor ven el estado real sin perder el pedido. | RF-001, RF-002, RF-028 |
| **Enlace compartido por error o reabierto después de entregar** | El repartidor nunca ve otros pedidos ni la cuenta del negocio; al recargar un pedido ya entregado o cancelado se ocultan los datos personales del cliente y solo ve el comprobante de estado sin botón activo ni QR. | RF-009, RF-015, RF-023, RF-027 |

---

## 5. Fuera de alcance *(obligatorio)*

| Fuera de alcance | Dónde se resuelve |
|---|---|
| Cuentas, registro o inicio de sesión propios para repartidores | Post-hackathon (en esta versión el repartidor entra solo por enlace único) |
| Notificaciones push en segundo plano (con pantalla bloqueada o web cerrada) para el repartidor | Post-hackathon (`QA-1`: en la versión mínima el repartidor recibe el sonido y aviso con la pantalla abierta tras su toque inicial) |
| Rastreo GPS en vivo del repartidor o mapa de ruta | Post-hackathon |
| Integración con plataformas externas de reparto (Uber Eats, DiDi Food, Rappi) | Fuera del alcance del producto |
| Asignación automática de repartidores o gestión de flotillas | Post-hackathon |
| Devoluciones automáticas de dinero | Limitación del flujo CoDi / fuera del hackathon |
| Creación automática de pedidos desde IA conversacional | Spec 007 corte 3 (#47, #48, #169); aquí solo se deja prevista la vinculación |

---

## 6. Criterios de éxito *(obligatorio)*

- **CE-001**: Un pedido a domicilio real de $0.01 se crea desde la cuenta del negocio, se abre en un segundo celular mediante el enlace del repartidor, se paga desde la app de un banco con CoDi y la vista del repartidor suena y muestra «Pagado: entrega el pedido» de punta a punta.
- **CE-002**: El aviso «Pagado: entrega el pedido» aparece en el celular del repartidor en menos de 3 segundos después de que el servidor confirma el pago (con conexión normal).
- **CE-003**: Al pulsar «Entregado» en el celular del repartidor, el negocio ve el pedido actualizado como *pagado* y *entregado* en menos de 3 segundos (al consultar o refrescar su lista).
- **CE-004**: El dueño del negocio puede crear un pedido a domicilio y copiar el enlace para su repartidor en menos de 30 segundos, sin capacitación previa.
- **CE-005**: La vista del repartidor es completamente legible y operable en pantallas desde 320 px de ancho, sin requerir inicio de sesión y sin exponer información de otros pedidos ni opciones del negocio.
- **CE-006**: 100 % de los pedidos pagados se confirman exclusivamente desde el servidor; ninguna acción del repartidor puede marcar un pedido como pagado.

---

## 7. Supuestos

- El repartidor cuenta con un teléfono con navegador moderno y conexión a internet móvil durante la entrega (confirmado por el equipo en `docs/flujo-de-construccion.md` §3.2 F-10).
- El negocio comparte el enlace del repartidor por un medio existente (por ejemplo, WhatsApp o mensaje directo); PAGO FÁCIL genera el enlace listo para copiar/compartir sin enviar SMS propios.
- Los cobros de entregas reutilizan los mismos límites de monto y duración de QR vigentes en las specs 001 y 004, así como los canales de cobro a distancia de la spec 007 (#36).
- En la demo pública se prueban entregas únicamente con montos de $0.01, cuentas propias y direcciones/teléfonos ficticios o propios del equipo (principio V y reglas de privacidad).

---

## 8. Dudas y decisiones

### 8.1 Decisiones con el dueño de la spec (2026-12-09)

| # | Duda | Decisión | Requisitos |
|---|---|---|---|
| E-1 | ¿Cuándo se habilita el botón «Entregado» en la vista del repartidor? | **Opción A:** solo cuando el pedido ya está confirmado como *pagado* por CoDi. | RF-021, RF-022 |
| E-2 | ¿Quién puede renovar un QR vencido antes de entregarse el pedido? | **Opción A:** solo el dueño desde la cuenta del negocio; el mismo enlace del repartidor se actualiza con el nuevo QR. | RF-025, RF-026 |
| E-3 | ¿Qué muestra el enlace del repartidor al marcarse como *entregado* o *cancelado*? | **Opción A:** oculta de inmediato nombre, dirección y teléfono del cliente, dejando solo el comprobante de estado final, monto y hora. | RF-027 |

### 8.2 Cambios a otras specs

| # | Spec | Cambio propuesto | Origen | Estado |
|---|---|---|---|---|
| — | — | Ninguno detectado en este borrador inicial | — | — |

### 8.3 Propuestas

| # | Propuesta | Por qué | Decisión |
|---|---|---|---|
| — | — | — | — |

### 8.4 Revisión QA (2026-12-09)

| # | Tipo | Hallazgo | Requisitos | Recomendación | Decisión |
|---|---|---|---|---|---|
| QA-1 | Hueco | `RF-016` y `CE-001` exigen sonido al pagar en el celular del repartidor, pero iOS/Android bloquean audio sin interacción previa del usuario y no está definido si el enlace del repartidor soporta notificaciones push en segundo plano (el issue #131 cita dependencia de N-08). | RF-017, RF-018, §5 | En la versión mínima, activar el sonido con un toque inicial del repartidor manteniendo la página abierta (y pantalla encendida si el navegador lo permite), dejando notificaciones push en segundo plano para repartidores fuera de alcance de la versión mínima. | Aceptada y aplicada (Leonel, 2026-12-09) |
| QA-2 | Ambigüedad | `RF-004` permite crear pedidos con cobro a distancia (canal celular de spec 007), pero `RF-012` dice que mientras esté pendiente de pago se muestra el QR; en `backend/app/cobros.py` los cobros a distancia no tienen imagen QR. | RF-004, RF-012, RF-013 | Precisar en `RF-012` que el QR solo se muestra en pedidos con cobro en puerta; si el pedido es a distancia y sigue pendiente, la vista del repartidor muestra «Esperando pago a distancia» (sin QR) y reacciona igual al confirmarse el pago. | Aceptada y aplicada (Leonel, 2026-12-09) |
| QA-3 | Hueco | `RF-005` y `RF-006` no acotan longitudes/formatos de entrada (en `supabase/migraciones/0008_asistente_e_historial.sql:40-44` `cliente_nombre` es 1–80, `direccion_entrega` 1–300 y `cliente_telefono` 10 dígitos) ni hay límite por IP para el enlace público sin sesión (`RF-010`). | RF-005, RF-028 | Fijar límites alineados con `0008` (nombre 1–80, dirección 1–300, referencia máx. 200, teléfono 10 dígitos opcional) y añadir un RF de límite de peticiones por IP en el enlace del repartidor. | Aceptada y aplicada (Leonel, 2026-12-09) |
| QA-4 | Caso límite | §4 cubre los 4 casos del Principio VIII pero omite persistencia ante reinicio del servidor y estados explícitos de carga, error, vacío y reconexión (Principio VII). | RF-028, §4 | Agregar el caso de reinicio del servidor a §4 y añadir un RF de estados visibles (carga, error, vacío y sin conexión/reconexión) en las vistas del dueño y del repartidor. | Aceptada y aplicada (Leonel, 2026-12-09) |
| QA-5 | Construibilidad | El cierre de desarrollo es el 10 dic y entrega el 12 dic (`docs/plan-hackathon.md:25-26`); la spec mezcla MVP de entregas con renovación de QR (`RF-026`), modalidad a distancia (`RF-004`) y vínculo con WhatsApp (`RF-008`). | §1.2, RF-004, RF-008, RF-026 | Dividir la spec en **Corte 1 (MVP):** pedido con QR en puerta + enlace repartidor + aviso «Pagado: entrega el pedido» + «Entregado» + privacidad; y **Corte 2 (opcional):** cobro a distancia, renovación de QR vencido y vínculo con WhatsApp. | Aceptada y aplicada (Leonel, 2026-12-09) |

**Bloques de la pasada:**
1. **Coherencia interna:** revisados glosario, historias, RF-001–RF-023, §4, §5 y CE-001–CE-006; último `C-n` en `specs/` es `C-20` (siguiente libre: `C-21`; esta spec no requiere `C-n` por ahora). Detectada contradicción potencial entre `RF-004` y `RF-012` (`QA-2`).
2. **Otras specs, plan y reglas:** contrastado con specs 001/002/004/005/007, issues `#130`, `#131`, `#137`, `#169`, `docs/plan-hackathon.md` y reglas del hackathon (cobro real $0.01, sin secretos en cliente). Detectada dependencia implícita con `N-08` (`QA-1`) y tensión con fechas del 10–12 dic (`QA-5`).
3. **Código (solo lectura):** verificados `supabase/migraciones/0008_asistente_e_historial.sql` (tabla `solicitudes` y longitudes) y `backend/app/cobros.py` (canal `"celular"` sin `qr_imagen`). Nota: `backend/.venv` no está instalado aún en esta máquina para correr `pytest` localmente; el CI en `main` está en verde.
4. **API de pey:** verificada compatibilidad con `POST /codi/qr`, `POST /codi/push`, enlaces de pago, webhooks firmados y ausencia de endpoint de devoluciones (cubierto en §4). No se crearon cobros reales.
5. **Fuentes y dependencias externas:** CoDi real en banco propio, pey en producción y Tailscale Funnel con HTTPS (requerido para sonido/wake lock/notificaciones en móviles).
6. **Ambigüedades y casos límite:** revisados los 4 casos del Principio VIII + reinicio de servidor, 320 px, estados de pantalla y audio bloqueado por navegador (`QA-1`, `QA-4`).
7. **Seguridad y rendimiento:** verificados aislamiento por cuenta (`RF-003`), enlace no enumerable (`RF-009`), ocultamiento de PII al cerrar (`RF-023`) y tiempos < 3 s (`CE-002`, `CE-003`). Faltaban longitudes de entrada y límite por IP en enlace público (`QA-3`).
8. **Construibilidad y reparto:** revisado reparto Hugo/Juan (`#130`) y Leonel (`#131`) frente al cierre de desarrollo del 10 dic (`QA-5`).

**Erratas:**
- Renumerar `RF-019b` y `RF-022b` de forma secuencial cuando se apliquen las decisiones de esta QA.

### 8.5 Pendientes

Ninguna marca `[NECESITA ACLARACIÓN]` abierta.

---

## 9. Criterios de finalización

- [ ] Cada RF tiene al menos una prueba automática o un paso de verificación manual.
- [ ] Todos los criterios de éxito (CE) están comprobados.
- [ ] No quedan marcas `[NECESITA ACLARACIÓN]` abiertas.
- [ ] Hay una revisión de seguridad hecha: secretos, firma de webhooks, privacidad de datos de entrega y validación de entradas.
