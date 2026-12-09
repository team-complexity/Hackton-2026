# Spec 010: Varias cuentas del titular

- **ID**: `010-varias-cuentas-del-titular`
- **Fecha**: `2026-12-09`
- **Estado**: `Aprobada`. Redactada para el issue #138 (función F-11) y alineada 100 % con los contratos y pruebas ya construidos en el PR #174 (`feature/010-varias-cuentas-del-titular`). Sin marcas `[NECESITA ACLARACIÓN]` abiertas.
- **Rama**: `feature/138-spec-010-varias-cuentas-del-titular`
- **Issues**: #138 (escribir la spec 010), N-10 (alta de CLABEs del titular en pey), N-11 (guardar y elegir cuenta en cobro), N-12 (pantalla para ver y elegir cuenta). Función F-11 del [flujo de construcción](../../docs/flujo-de-construccion.md).
- **Entrada**: "Escribir la spec 010: Varias cuentas del titular (#138). Cubre N-11 y N-12. El negocio puede registrar dos o más cuentas bancarias del titular de la API key (regla 7.3 c), verlas enmascaradas (alias, banco, últimos 4 dígitos y estado) y elegir en cada cobro CoDi en qué cuenta activa recibe el pago. La CLABE completa nunca se guarda en base de datos ni se devuelve a la web ni aparece en logs."

> **Notas para los comandos de spec-kit.**
> - `RF-###` equivale a *Functional Requirement* (FR-###).
> - `CE-###` equivale a *Success Criterion* (SC-###).
> - `[NECESITA ACLARACIÓN: …]` equivale a *NEEDS CLARIFICATION*.
>
> La spec describe **QUÉ** y **POR QUÉ**. Están prohibidos el stack, la arquitectura, los nombres de archivos, los esquemas de datos, los algoritmos y las firmas de funciones: eso va en `plan.md` y `tasks.md`. Toda la spec se escribe en español.

---

## 1. Contexto y propósito (por qué)

Muchos comerciantes manejan más de una cuenta bancaria del mismo titular (por ejemplo, una cuenta por caja, por sucursal o para separar gastos e ingresos). Con una sola cuenta fija, todo el dinero cae en el mismo lugar y el dueño tiene que separar montos a mano al final del día.

Esta spec permite que un negocio con sesión iniciada:

1. Registre **dos o más cuentas bancarias propias del titular de la llave** (cumpliendo la regla 7.3 c del hackathon), sin almacenar jamás la CLABE completa ni el nombre legal en la base de datos ni devolverlos al navegador.
2. Consulte sus cuentas con **alias, banco, últimos 4 dígitos y estado real** (`PENDING`, `PROCESSING`, `ACTIVE`, `ERROR` o `SIN_VERIFICAR`).
3. Seleccione en la pantalla de cobro qué cuenta **activa** recibirá cada cobro CoDi, manteniendo compatibilidad con negocios que aún no registran cuentas.

### 1.1 Glosario

| Término | Significado en esta spec |
|---|---|
| Cuenta de recepción | Cuenta bancaria del titular registrada para recibir pagos CoDi, representada públicamente solo por su identificador, alias, banco, últimos 4 dígitos y estado. |
| Titular | Persona física (`PERSON`) o moral (`BUSINESS`) dueña de la llave de cobro y de las CLABEs registradas (regla 7.3 c). |
| Estado de cuenta | Situación de validación de la cuenta: *pendiente* (`PENDING`), *en proceso* (`PROCESSING`), *activa* (`ACTIVE`), *con error* (`ERROR`) o *sin verificar* (`SIN_VERIFICAR` cuando no se pudo consultar al proveedor). Solo una cuenta *activa* puede recibir cobros. |

---

## 2. Escenarios de usuario y pruebas *(obligatorio)*

### Historia 1 — Registrar y consultar cuentas del titular (Prioridad: P1)

**Como** dueño del negocio, **quiero** registrar mis cuentas bancarias propias y consultar su estado sin exponer mi CLABE completa, **para** saber qué cuentas están listas para recibir pagos CoDi.

**Por qué esta prioridad:** sin cuentas registradas y verificadas como activas, no se puede elegir cuenta destino en el cobro.

**Prueba independiente:** con sesión iniciada, registrar una cuenta de prueba con alias, banco, nombre del titular, tipo de titular y CLABE válida de 18 dígitos; verificar que el listado devuelve solo alias, banco, últimos 4 dígitos y estado (nunca la CLABE ni el nombre legal) y que una CLABE inválida se rechaza sin llamar al proveedor.

**Escenarios de aceptación:**

1. **Dado** un dueño con sesión iniciada, **cuando** envía alias, banco, nombre del titular, tipo de titular (`PERSON` o `BUSINESS`) y una CLABE válida de 18 dígitos con dígito verificador correcto, **entonces** el servidor registra la cuenta ante el proveedor y guarda únicamente su identificador externo y metadatos no sensibles (alias, banco, últimos 4 dígitos y estado).
2. **Dado** un dueño enviando una CLABE con formato o dígito verificador inválido, **cuando** intenta registrar la cuenta, **entonces** el sistema rechaza la solicitud con un mensaje claro sin llamar al proveedor ni repetir la CLABE en el error.
3. **Dado** un dueño consultando sus cuentas, **cuando** abre la vista de cuentas, **entonces** ve únicamente las cuentas de su negocio con su estado actualizado y nunca ve CLABEs completas ni nombres legales.

---

### Historia 2 — Elegir la cuenta destino al cobrar con QR (Prioridad: P1)

**Como** dueño del negocio, **quiero** elegir en la pantalla de cobro cuál de mis cuentas activas recibirá el pago, **para** dirigir el dinero al destino correcto desde el mostrador.

**Por qué esta prioridad:** entrega el beneficio operativo en el mostrador y demuestra el uso de múltiples cuentas reales en CoDi.

**Prueba independiente:** con al menos una cuenta en estado *activa*, seleccionarla en la pantalla de cobro, generar un QR real de $0.01, pagarlo desde la app del banco y confirmar que el cobro se generó sobre esa cuenta y disparó «Pago recibido».

**Escenarios de aceptación:**

1. **Dado** un negocio con cuentas registradas, **cuando** el dueño abre la pantalla de cobro, **entonces** ve un selector accesible con sus cuentas y solo puede elegir cuentas en estado *activa*.
2. **Dado** un dueño que elige una cuenta *activa* propia, **cuando** pulsa «Cobrar», **entonces** el servidor valida pertenencia y estado *activo* y genera el QR CoDi dirigido a esa cuenta.
3. **Dado** un intento de cobrar indicando una cuenta inexistente, de otro negocio o en estado distinto a *activa*, **cuando** el servidor procesa la solicitud, **entonces** rechaza el cobro sin crear QR.
4. **Dado** un negocio que todavía no ha registrado ninguna cuenta, **cuando** crea un cobro sin seleccionar cuenta, **entonces** el sistema mantiene el flujo previo con la cuenta predeterminada del proveedor por compatibilidad.

---

## 3. Requisitos *(obligatorio)*

### 3.1 Requisitos funcionales (notación EARS)

**Alta y privacidad de cuentas**

- **RF-001** (Ubicuo): EL SISTEMA exigirá sesión autenticada para registrar o consultar cuentas y asociará cada cuenta exclusivamente al negocio autenticado.
- **RF-002** (Dirigido por evento): CUANDO un dueño solicita registrar una cuenta con alias, banco, nombre del titular, tipo de titular (`PERSON` o `BUSINESS`) y CLABE de 18 dígitos válida (incluyendo dígito verificador), EL SISTEMA la registrará desde el servidor y guardará solo el identificador del proveedor, alias, banco, últimos 4 dígitos y estado.
- **RF-003** (Ubicuo): EL SISTEMA nunca persistirá la CLABE completa ni el nombre legal en base de datos, nunca los devolverá en respuestas de la API ni en la web, y nunca los escribirá en logs ni mensajes de error.
- **RF-004** (No deseado): SI al registrar una cuenta falta algún campo obligatorio o la CLABE no tiene 18 dígitos válidos o falla su dígito verificador, ENTONCES EL SISTEMA rechazará la solicitud con un mensaje claro en español sin llamar al proveedor.

**Consulta y estados**

- **RF-005** (Dirigido por evento): CUANDO un dueño consulta sus cuentas, EL SISTEMA devolverá únicamente las cuentas de su negocio con identificador, alias, banco, últimos 4 dígitos y estado actualizado (`PENDING`, `PROCESSING`, `ACTIVE`, `ERROR` o `SIN_VERIFICAR`).
- **RF-006** (No deseado): SI al refrescar el estado de una cuenta el proveedor no responde o devuelve error, ENTONCES EL SISTEMA mostrará el estado `SIN_VERIFICAR` y nunca marcará esa cuenta como `ACTIVE`.
- **RF-007** (Ubicuo): EL SISTEMA impedirá que una cuenta registrada en un negocio sea consultada o utilizada por otro negocio.

**Selección de cuenta al cobrar**

- **RF-008** (Estado): MIENTRAS un negocio tenga cuentas registradas, EL SISTEMA mostrará en la pantalla de cobro un selector accesible (desde 320 px de ancho) que permita elegir únicamente cuentas en estado `ACTIVE`.
- **RF-009** (Dirigido por evento): CUANDO un negocio con cuentas registradas crea un cobro indicando una cuenta propia en estado `ACTIVE`, EL SISTEMA validará pertenencia y estado en el servidor y generará el cobro CoDi dirigido a esa cuenta.
- **RF-010** (No deseado): SI un negocio con cuentas registradas intenta crear un cobro sin indicar cuenta, o indicando una cuenta ajena, inexistente o no `ACTIVE`, ENTONCES EL SISTEMA rechazará la solicitud con un mensaje claro sin generar QR.
- **RF-011** (Estado): MIENTRAS un negocio no tenga ninguna cuenta registrada en el sistema, EL SISTEMA permitirá crear cobros sin especificar cuenta, manteniendo el flujo previo por compatibilidad.
- **RF-012** (Ubicuo): EL SISTEMA aplicará protección de origen y límites de peticiones por IP en el alta de cuentas y responderá sin caché en las rutas de cuentas.

### 3.2 Entidades clave

- **Cuenta de recepción**: registro no sensible asociado a un negocio (`id` local, identificador de cuenta en el proveedor, `negocio_id`, `alias`, `banco`, `ultimos4`, `estado`, fecha de creación).

---

## 4. Casos límite y manejo de errores

Por la constitución (principio VIII), toda spec con cobros define explícitamente estos casos:

| Caso | Comportamiento esperado | Requisitos |
|---|---|---|
| **Pago tardío** | El pago tardío recibido en la cuenta seleccionada se registra normalmente en el cobro sin perderse y se avisa al negocio igual que en la spec 001. | RF-009 |
| **Monto distinto** | El pago con monto distinto se registra en el cobro sin perderse y se muestra la diferencia al negocio. | RF-009 |
| **Fallas de pey o del aviso (webhook)** | Si falla el alta ante el proveedor, no se guarda una cuenta rota y se muestra un mensaje claro sin repetir la CLABE. Si falla la consulta de estado, la cuenta aparece como `SIN_VERIFICAR` y no puede elegirse para cobrar. Si falla el webhook tras crear un cobro, la consulta de respaldo del servidor confirma el pago. | RF-003, RF-006 |
| **Devoluciones** | PAGO FÁCIL no procesa devoluciones automáticas; cualquier devolución se acuerda fuera de la aplicación. | RF-009 |
| **Cuenta que deja de estar activa** | Si la cuenta ya no figura `ACTIVE` al momento de crear el cobro, el servidor rechaza el cobro antes de generar el QR. | RF-009, RF-010 |

---

## 5. Fuera de alcance *(obligatorio)*

| Fuera de alcance | Dónde se resuelve |
|---|---|
| Alta de CLABEs de terceros distintos al titular de la llave (regla 7.3 c) | Pendiente de habilitación comercial con pey (`flujo-de-trabajo.md` §7) |
| Edición o eliminación de cuentas ya registradas | Post-hackathon |
| Captura de RFC (`taxId`) en el alta de cuenta | Post-hackathon (opcional en pey, no requerido en esta demo) |
| Reporte financiero separado por cuenta bancaria | Post-hackathon / extensión futura de historial |

---

## 6. Criterios de éxito *(obligatorio)*

- **CE-001**: Un negocio registra una CLABE válida y ve únicamente alias, banco, últimos 4 dígitos y estado; 0 apariciones de la CLABE completa en BD, respuestas HTTP, navegador o logs.
- **CE-002**: 100 % de las CLABEs inválidas (longitud o dígito verificador) son rechazadas antes de llamar al proveedor.
- **CE-003**: Un cobro real de $0.01 creado eligiendo una cuenta activa se paga desde la app del banco y dispara «Pago recibido» en la web.
- **CE-004**: 100 % de los intentos de cobrar con cuentas ajenas, inexistentes o no activas son rechazados sin generar QR.

---

## 7. Supuestos

- Las CLABEs registradas en la demo pertenecen exclusivamente al titular de la API key (regla 7.3 c del hackathon) y nunca se muestran en capturas, video ni repositorio.
- El alta de una cuenta en el proveedor puede tardar hasta 5 días hábiles en pasar a `ACTIVE`; durante pruebas automáticas se usa un proveedor simulado.

---

## 8. Dudas y decisiones

### 8.1 Decisiones (2026-12-09)

| # | Duda | Decisión | Requisitos |
|---|---|---|---|
| E-1 | Compatibilidad para negocios sin cuentas registradas | Mantener el flujo previo sin `bankAccountId` si el negocio no tiene cuentas registradas; exigir una cuenta activa si ya registró al menos una (alineado con PR #174). | RF-010, RF-011 |
| E-2 | Manejo de fallas al consultar estado en el proveedor | Mostrar `SIN_VERIFICAR` y no permitir cobrar con esa cuenta hasta confirmar `ACTIVE` (alineado con PR #174). | RF-006, RF-010 |

### 8.2 Cambios a otras specs

| # | Spec | Cambio propuesto | Origen | Estado |
|---|---|---|---|---|
| — | 001 / 002 | Campo opcional `cuenta_bancaria_id` en `POST /api/cobros` (retrocompatible) | E-1 | Propuesto (implementado en PR #174) |

### 8.3 Propuestas

| # | Propuesta | Por qué | Decisión |
|---|---|---|---|
| — | — | — | — |

### 8.4 Revisión QA

*(Alineada con la implementación y guía QA `docs/qa/guia-cuentas.md` del PR #174.)*

### 8.5 Pendientes

Ninguna marca `[NECESITA ACLARACIÓN]` abierta.

---

## 9. Criterios de finalización

- [ ] Cada RF tiene al menos una prueba automática o un paso de verificación manual.
- [ ] Todos los criterios de éxito (CE) están comprobados (incluyendo cobro real de $0.01 con cuenta propia y autorización de Hugo).
- [ ] No quedan marcas `[NECESITA ACLARACIÓN]` abiertas.
- [ ] Revisión de seguridad hecha: ninguna CLABE completa ni secreto en código, logs, BD, respuestas ni capturas.
