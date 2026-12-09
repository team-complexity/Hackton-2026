# Spec 006: Cuenta del negocio e historial

- **ID**: `006-cuenta-negocio-historial`
- **Fecha**: `2026-12-09`
- **Estado**: `Aprobada`. Redactada para el issue #134; consolida lo ya construido en `main` para cuentas de negocio (#24, #30, PR #167) y especifica el historial de cobros y corte del día (#38, #39, apoyado en `historial_transacciones` de #169). Sin marcas `[NECESITA ACLARACIÓN]` abiertas.
- **Rama**: `feature/134-spec-006-cuenta-negocio-historial`
- **Issues**: #134 (escribir la spec 006), #24 (registro e inicio de sesión, cerrado en PR #167), #30 (pantallas de registro e inicio de sesión, cerrado en PR #167), #38 (historial de cobros y corte del día — backend), #39 (pantalla de historial y corte del día — web). Relacionada con #169 (vista `historial_transacciones`).
- **Entrada**: "Escribir la spec 006: Cuenta del negocio e historial (#134). Cubre #24, #30, #38 y #39. Cada negocio crea su cuenta e inicia sesión para aislar sus datos; desde su cuenta consulta el historial de cobros filtrado por fecha y estado, y ve el corte del día (total cobrado, número de pagos, pendientes, vencidos y ahorro estimado frente a una terminal de tarjeta ~3.5 %)."

> **Notas para los comandos de spec-kit.**
> - `RF-###` equivale a *Functional Requirement* (FR-###).
> - `CE-###` equivale a *Success Criterion* (SC-###).
> - `[NECESITA ACLARACIÓN: …]` equivale a *NEEDS CLARIFICATION*.
>
> La spec describe **QUÉ** y **POR QUÉ**. Están prohibidos el stack, la arquitectura, los nombres de archivos, los esquemas de datos, los algoritmos y las firmas de funciones: eso va en `plan.md` y `tasks.md`. Toda la spec se escribe en español.

---

## 1. Contexto y propósito (por qué)

Para que varios negocios puedan usar la misma demo pública —y para habilitar funciones por comercio como cupones, varias cuentas, entregas y asistente de WhatsApp—, cada negocio necesita su propia **cuenta** con sesión privada.

Además, al terminar la jornada, el dueño del mostrador necesita responder dos preguntas en segundos sin sacar la libreta: **¿cuánto cobré hoy?** y **¿qué cobros siguen pendientes o vencieron?** Mostrar junto al corte cuánto se ahorró frente a una terminal de tarjeta (~3.5 %) refuerza de inmediato el valor económico de cobrar con CoDi.

### 1.1 Glosario

Los términos *negocio*, *dueño*, *cobro*, *pago* y los estados del cobro (*pendiente*, *pagado*, *vencido*, *cancelado*) significan lo mismo que en las specs [001](../001-backend-mvp/spec.md#11-glosario) y [002](../002-web-mvp/spec.md#11-glosario).

| Término | Significado en esta spec |
|---|---|
| Cuenta del negocio | Registro privado de un comercio identificado por su nombre y correo electrónico, protegido por contraseña. Aísla sus cobros, pagos, historial y configuraciones de los demás negocios. |
| Sesión | Acceso activo del dueño en su navegador tras registrarse o iniciar sesión; se mantiene hasta que el dueño sale o la sesión vence. |
| Historial de cobros | Lista cronológica de los cobros del negocio (más recientes primero) con fecha, monto, concepto, estado, canal de cobro y si usó cupón. |
| Corte del día | Resumen numérico del día consultado (en zona horaria de México, `America/Mexico_City`): total cobrado real, número de pagos confirmados, cantidad de cobros pendientes, vencidos y cancelados, más ahorro estimado frente a una terminal de tarjeta (~3.5 %). |

---

## 2. Escenarios de usuario y pruebas *(obligatorio)*

### Historia 1 — Registro, inicio de sesión y cierre de sesión del negocio (Prioridad: P1 · #24, #30 — *ya construida en `main`*)

**Como** dueño del negocio, **quiero** crear mi cuenta, iniciar sesión y cerrar sesión de forma segura, **para** que mis cobros y mi historial sean privados y no se mezclen con los de otros negocios.

**Por qué esta prioridad:** es la base de aislamiento para todo el historial y para el resto de funciones por negocio.

**Prueba independiente:** abrir la web sin sesión, crear una cuenta con nombre, correo y contraseña de al menos 12 caracteres, entrar al teclado de cobro viendo el nombre del negocio activo, cerrar sesión y volver a entrar con el mismo correo y contraseña.

**Escenarios de aceptación:**

1. **Dado** un usuario sin sesión, **cuando** se registra con nombre válido, correo válido no repetido y contraseña de al menos 12 caracteres, **entonces** el sistema crea su cuenta, inicia sesión automáticamente y lo lleva a la pantalla de cobro.
2. **Dado** una cuenta existente, **cuando** el dueño inicia sesión con correo y contraseña correctos (sin importar mayúsculas en el correo), **entonces** accede a su negocio; si el correo o la contraseña son incorrectos, recibe un mensaje genérico sin revelar si el correo existe.
3. **Dado** un dueño con sesión activa, **cuando** pulsa «Salir», **entonces** la sesión se revoca en el servidor y la web vuelve a la pantalla de acceso.

---

### Historia 2 — Consultar el historial de cobros del negocio (Prioridad: P1 · #38, #39)

**Como** dueño del negocio, **quiero** ver la lista de mis cobros con filtros por fecha y estado, **para** saber rápidamente qué se pagó, qué está pendiente y qué venció.

**Por qué esta prioridad:** permite auditar la actividad diaria del mostrador sin depender de la app del banco.

**Prueba independiente:** con sesión iniciada, realizar 3 cobros (por ejemplo, uno pagado, uno pendiente y uno vencido/cancelado), abrir la sección Historial y comprobar que los 3 aparecen solo en esa cuenta, ordenados del más reciente al más antiguo, y que filtrar por estado o fecha devuelve el subconjunto exacto.

**Escenarios de aceptación:**

1. **Dado** un dueño con sesión iniciada, **cuando** abre el historial de cobros, **entonces** ve únicamente los cobros de su negocio (más recientes primero) con fecha/hora, monto, concepto, estado (*pagado*, *pendiente*, *vencido* o *cancelado*), canal (QR en caja, cobro al celular o WhatsApp) y si aplicó cupón.
2. **Dado** un dueño en el historial, **cuando** filtra por una fecha específica (por defecto hoy en hora de México) y/o por estado, **entonces** la lista muestra únicamente los cobros que coinciden con los filtros seleccionados.
3. **Dado** un negocio que aún no tiene cobros en la fecha consultada, **cuando** abre el historial, **entonces** ve un estado vacío claro sin mensajes de error.

---

### Historia 3 — Ver el corte del día y ahorro frente a tarjeta (Prioridad: P1 · #38, #39)

**Como** dueño del negocio, **quiero** ver el resumen del corte del día en la parte superior del historial, **para** conocer mi total cobrado, cuántos pagos recibí y cuánto me ahorré en comisiones frente a una terminal de tarjeta.

**Por qué esta prioridad:** entrega el cierre diario típico de un punto de venta y demuestra el valor de 0 % comisión en la demo.

**Prueba independiente:** registrar 2 pagos confirmados (ej. $100.00 y $50.00) y 1 cobro pendiente en la misma fecha; verificar que el corte muestra total cobrado `$150.00`, `2` pagos, `1` pendiente, `0` vencidos y ahorro estimado de `$5.25` (3.5 % de `$150.00`).

**Escenarios de aceptación:**

1. **Dado** un negocio con cobros en la fecha seleccionada, **cuando** consulta el corte del día, **entonces** el sistema muestra el total cobrado real (suma de pagos confirmados en esa fecha), el número de pagos recibidos, el conteo de cobros pendientes, vencidos y cancelados, y el ahorro estimado frente a una terminal de tarjeta (3.5 % sobre el total cobrado).
2. **Dado** un negocio con la pantalla de historial abierta, **cuando** llega un pago real confirmado en el servidor, **entonces** el historial y los totales del corte del día se actualizan para reflejar el nuevo pago.

---

### Historia 4 — Exportar el corte del día en CSV (Prioridad: P2 · opcional #38)

**Como** dueño del negocio, **quiero** descargar mi historial filtrado en formato CSV, **para** guardarlo en una hoja de cálculo o compartirlo con mi contador.

**Por qué esta prioridad:** es opcional en #38; aporta valor Premium sin bloquear la entrega del historial y el corte.

**Prueba independiente:** desde el historial con al menos 1 cobro, pulsar «Descargar CSV» y comprobar que se descarga un archivo válido con las columnas del historial del negocio autenticado.

**Escenarios de aceptación:**

1. **Dado** un dueño autenticado con cobros en el rango filtrado, **cuando** solicita exportar a CSV, **entonces** recibe un archivo CSV con fecha, monto, concepto, estado, canal y uso de cupón únicamente de sus cobros.

---

## 3. Requisitos *(obligatorio)*

### 3.1 Requisitos funcionales (notación EARS)

**Cuenta del negocio y sesión (#24, #30 — ya en `main`)**

- **RF-001** (Dirigido por evento): CUANDO una persona se registra con nombre de negocio (1 a 80 caracteres), correo electrónico válido único (sin distinguir mayúsculas) y contraseña de al menos 12 caracteres, EL SISTEMA creará la cuenta del negocio y abrirá su sesión.
- **RF-002** (Dirigido por evento): CUANDO un dueño envía correo y contraseña válidos, EL SISTEMA verificará sus credenciales de forma segura y abrirá una sesión autenticada.
- **RF-003** (No deseado): SI las credenciales de inicio de sesión son incorrectas o el correo no existe, ENTONCES EL SISTEMA responderá con un mensaje genérico sin revelar si el correo está registrado.
- **RF-004** (Dirigido por evento): CUANDO un dueño solicita cerrar sesión, EL SISTEMA revocará la sesión activa e impedirá seguir accediendo a rutas privadas con esa sesión.
- **RF-005** (Ubicuo): EL SISTEMA aislará todos los cobros, pagos, historial y cortes por `negocio_id`, impidiendo que una cuenta consulte o modifique datos de otra.
- **RF-006** (Ubicuo): EL SISTEMA nunca devolverá contraseñas, hashes ni secretos en respuestas HTTP ni en logs.

**Historial de cobros (#38, #39)**

- **RF-007** (Dirigido por evento): CUANDO un dueño autenticado consulta el historial de cobros, EL SISTEMA devolverá los cobros de su negocio ordenados del más reciente al más antiguo, incluyendo fecha/hora, monto, concepto, estado (*pagado*, *pendiente*, *vencido*, *cancelado*), canal (*qr*, *celular* o *whatsapp*) y si aplicó cupón.
- **RF-008** (Dirigido por evento): CUANDO el dueño especifica un filtro de fecha (por defecto el día actual en hora de México, `America/Mexico_City`) y/o un filtro de estado, EL SISTEMA devolverá únicamente los cobros que coincidan con esos filtros.
- **RF-009** (No deseado): SI el dueño envía una fecha con formato inválido o un estado desconocido en el filtro, ENTONCES EL SISTEMA rechazará la consulta con un mensaje claro en español.
- **RF-010** (Ubicuo): EL SISTEMA acotará el número máximo de cobros por consulta (paginación o límite máximo) para evitar respuestas sin techo.

**Corte del día (#38, #39)**

- **RF-011** (Dirigido por evento): CUANDO un dueño autenticado consulta el corte de una fecha (por defecto hoy en `America/Mexico_City`), EL SISTEMA calculará desde los pagos reales confirmados en el servidor: total cobrado (en pesos con 2 decimales), número de pagos recibidos, cantidad de cobros pendientes, vencidos y cancelados, y ahorro estimado frente a terminal de tarjeta (3.5 % del total cobrado).
- **RF-012** (Ubicuo): EL SISTEMA incluirá en el total cobrado del corte únicamente dinero confirmado por el servidor (nunca montos de cobros pendientes, vencidos sin pago ni cancelados).
- **RF-013** (Dirigido por evento): CUANDO un cobro tiene monto distinto al pedido o más de un pago real, EL SISTEMA sumará en el corte del día los montos realmente recibidos en cada pago confirmado.

**Pantalla de historial y corte (#39)**

- **RF-014** (Ubicuo): EL SISTEMA mostrará la pantalla de historial y corte del día usable desde 320 px de ancho, con el resumen del corte en la parte superior, selector de fecha y filtro por estado.
- **RF-015** (Dirigido por evento): CUANDO llegue un pago confirmado mientras el dueño está usando la web, EL SISTEMA actualizará el historial y el corte del día al consultarlo o refrescar la vista.
- **RF-016** (Ubicuo): EL SISTEMA mostrará estados claros de carga, error, sin conexión y lista vacía en la pantalla de historial.

**Exportación opcional (#38)**

- **RF-017** (Opcional): DONDE el dueño solicite exportar el historial filtrado a CSV, EL SISTEMA generará un archivo CSV descargable con los cobros filtrados de su negocio, protegiendo las celdas contra inyección de fórmulas en hojas de cálculo.
- **RF-018** (Ubicuo): EL SISTEMA aplicará límites por IP y validación de entradas en las rutas de autenticación e historial.

### 3.2 Entidades clave

- **Cuenta del negocio**: identificador, nombre, correo único, hash de contraseña, plan (`gratis` / `premium`), fecha de creación.
- **Sesión**: token revocable ligado a una cuenta con fecha de expiración.
- **Registro de historial**: proyección de lectura por cobro (fecha, monto/total recibido, estado calculado, concepto, canal, uso de cupón).
- **Corte del día**: resumen agregado para una fecha y negocio (total cobrado, número de pagos, pendientes, vencidos, cancelados y ahorro estimado 3.5 %).

---

## 4. Casos límite y manejo de errores

Por la constitución (principio VIII), toda spec con cobros define explícitamente estos casos:

| Caso | Comportamiento esperado | Requisitos |
|---|---|---|
| **Pago tardío** | El pago tardío confirmado siempre se contabiliza en el corte de la fecha en que se recibió el pago (o en el total recibido del cobro) y el cobro aparece como *pagado* en el historial; nunca se pierde. | RF-011, RF-012, RF-013 |
| **Monto distinto** al pedido | El total cobrado del corte suma el monto realmente recibido (no el monto pedido originalmente), para que el corte coincida centavo a centavo con la cuenta bancaria. | RF-012, RF-013 |
| **Fallas de pey o del aviso (webhook)** | Si un pago entra por consulta de respaldo o conciliación en vez de webhook, igualmente entra al historial y al corte del día. Si falla el almacenamiento al consultar el historial, la pantalla muestra un mensaje claro con opción de reintentar sin perder sesión. | RF-012, RF-016 |
| **Devoluciones** | PAGO FÁCIL no procesa devoluciones automáticas; el corte refleja los pagos recibidos por CoDi sin restar devoluciones hechas por fuera de la aplicación. | RF-012 |
| **Cambio de día (medianoche hora de México)** | El corte de «hoy» corta a las 00:00 en `America/Mexico_City`, no en UTC, para que las ventas nocturnas en México caigan en el día comercial correcto. | RF-008, RF-011 |

---

## 5. Fuera de alcance *(obligatorio)*

| Fuera de alcance | Dónde se resuelve |
|---|---|
| Recuperación de contraseña por correo y verificación de email | Post-hackathon (`web/README.md:18`) |
| Facturación electrónica (CFDI) o contabilidad fiscal | Post-hackathon |
| Roles múltiples dentro de una misma cuenta (dueño vs cajero) | Post-hackathon (`docs/monetizacion.md` §3.4 plan cadenas) |
| Reportes gráficos multi-mes o por sucursal | Post-hackathon |

---

## 6. Criterios de éxito *(obligatorio)*

- **CE-001**: Los totales del corte del día coinciden exactamente (al centavo) con la suma de los pagos reales confirmados en el servidor para esa fecha.
- **CE-002**: Un dueño puede consultar su historial y su corte del día en menos de 2 segundos en condiciones normales, desde pantallas de 320 px o mayores.
- **CE-003**: 100 % de aislamiento entre cuentas: ningún negocio puede ver cobros, cortes ni exportaciones CSV de otro negocio.
- **CE-004**: Tras realizar 3 cobros (con al menos uno pagado real de $0.01 en la demo), la pantalla de historial muestra los 3 con su estado correcto y el corte refleja el monto real pagado y el ahorro estimado de 3.5 %.

---

## 7. Supuestos

- El negocio opera en zona horaria de México (`America/Mexico_City`) para definir el límite diario del corte.
- Las cuentas y sesiones (#24, #30) ya están operativas en `main` (PR #167) y la vista `historial_transacciones` ya existe en `supabase/migraciones/0008_asistente_e_historial.sql`.
- En modo desarrollo sin `DATABASE_URL`, cuentas, cobros e historial funcionan en memoria y se reinician al apagar el servidor.

---

## 8. Dudas y decisiones

### 8.1 Decisiones (2026-12-09)

| # | Duda | Decisión | Requisitos |
|---|---|---|---|
| E-1 | Zona horaria del corte del día | Usar `America/Mexico_City` (hora de CDMX) como día comercial por defecto. | RF-008, RF-011 |
| E-2 | Qué monto suma el corte cuando hay monto distinto o varios pagos | Sumar siempre los montos realmente recibidos en pagos confirmados (nunca el monto pedido sin pagar). | RF-012, RF-013 |

### 8.2 Cambios a otras specs

Ninguno.

### 8.3 Propuestas

| # | Propuesta | Por qué | Decisión |
|---|---|---|---|
| P-1 | Incluir ahorro estimado frente a terminal de tarjeta (~3.5 %) en el corte del día (`flujo-de-construccion.md` §3.3) | Hace visible el beneficio económico de CoDi en cada cierre de caja | Aceptada (RF-011) |

### 8.4 Revisión QA

*(Alineada con #24, #30, #169 y los criterios de aceptación de #38 y #39.)*

### 8.5 Pendientes

Ninguna marca `[NECESITA ACLARACIÓN]` abierta.

---

## 9. Criterios de finalización

- [ ] Cada RF tiene al menos una prueba automática o paso de verificación manual.
- [ ] Todos los criterios de éxito (CE) están comprobados.
- [ ] No quedan marcas `[NECESITA ACLARACIÓN]` abiertas.
- [ ] Revisión de seguridad hecha: aislamiento entre cuentas, sin fuga de contraseñas/secretos y protección contra inyección CSV si se habilita exportación.
