# Reporte: el producto que entregamos y las issues que sobran

**Fecha:** 6 de diciembre de 2026, día en que se congelan las funciones (puerta S3).
**Preparó:** Juan, con base en el repositorio (`main` después del PR #167), las 76 issues abiertas y el enfoque decidido el 4 dic.
**Estado:** **propuesta para que el equipo la confirme.** Todavía no se cerró ni se cambió ninguna issue.

**Fechas que mandan:**
- **10 dic:** cierra la postulación.
- **12 dic, 23:59:** cierra la entrega, sin prórroga.

---

## 1. El producto que entregamos

**PAGO FÁCIL: la web de cobro con CoDi**, más **una sola función extra: el asistente de WhatsApp para los clientes del negocio.**

### 1.1 Ya funciona y está en `main`

| Pieza | Qué hace | Conectada al servidor |
|---|---|---|
| Cuenta del negocio | Registro, inicio y cierre de sesión. Cada negocio ve solo sus cobros (PR #167) | ✅ `/api/auth/*` |
| Cobro con QR CoDi | Monto → QR real de pey, con calculadora, duración del QR, "Sin vencimiento" y "Descargar QR" | ✅ `/api/cobros` |
| Pago recibido | El webhook firmado de pey confirma el pago. La pantalla suena, anima y la bocina dice el monto | ✅ `/webhooks/pey` y `/api/cobros/{id}/eventos` |
| Notificación | El aviso llega con la web en segundo plano o cerrada (web instalada) | ✅ `/api/avisos/*` |
| Web instalable (PWA) | Android, iPhone y computadora | ✅ |
| Estados, errores y accesibilidad | Carga, error, sin conexión, foco y anuncios (`web/ESTADOS.md`, `web/ACCESIBILIDAD.md`) | ✅ |

### 1.2 Falta para completar el producto (piezas base)

| Pieza | Issue | Dueño | Estado |
|---|---|---|---|
| Historial y corte del día: servidor | #38 | Hugo | ❌ No existe la ruta. Hoy la pantalla es una **vista demo con datos ficticios** |
| Historial y corte del día: pantalla real | #39 | Miguel | 🟡 Maqueta hecha; falta conectarla a #38 |
| Vista `historial_transacciones` en la base de datos | #169 (sección 3) | Jesús | ❌ Va después de la migración 0006, que ya está en `main` |
| Enlaces de pago y push CoDi | #36 | Hugo | ❌ Es la base del asistente de WhatsApp y suma al criterio del 30 % |
| Cierre del rediseño (inicio / dashboard) | #118 | Miguel | 🟡 Casi todo entró en #167; el inicio sigue en demo |
| Proteger datos y validar entradas | #44 | Hugo | ❌ |

### 1.3 La función extra: asistente de WhatsApp

| Issue | Qué es | Dueño |
|---|---|---|
| #46 | Configurar WhatsApp Cloud API y el webhook | Jesús |
| #47 | IA local (Ollama) que atiende y se adapta al giro | Hugo y Juan |
| #48 | Cobro CoDi por enlace o push y confirmación al pagar | Jesús |
| #169 | Tablas `catalogo`, `horarios_disponibles` y `solicitudes` | Jesús |
| #135 | Spec 007 | Hugo |

Ajuste de la spec 007: ahora solo cubre los enlaces y el push CoDi más el asistente de WhatsApp. Ya no incluye el chatbot de la web.

**Riesgo:** depende de #36 y de los trámites con Meta. Para el video basta el número de prueba (5 teléfonos registrados).

### 1.4 Entregables del hackathon (no se negocian)

| Issue | Entregable | Dueño |
|---|---|---|
| #53 | Descripción (máximo 500 palabras) | Hugo |
| #54 | Video de demo (máximo 3 minutos, cobro real completo) | Hugo |
| #171 | Video pitch del producto | Jesús |
| #55 | Instrucciones de prueba y declaración de componentes | Juan |
| #56 | Postulación (10 dic) y entrega (12 dic) | Hugo |
| #52 y #95 | Revisión de seguridad (interna y externa) | Hugo y Leonel |
| #57 | Demo encendida del 12 al 14 dic y accesible hasta el 31 ene 2027 | Hugo |

---

## 2. Issues que se quedan (además de las de la sección 1)

| Issue | Por qué se queda | Dueño |
|---|---|---|
| #88 | QA por ronda: falta la ronda 2 con el login y el rediseño | Juan |
| #161, #162, #163 | **El arreglo ya está en `main`.** Falta verificarlo en la demo y cerrarlas | Juan (QA) |
| #45 | Logs y monitoreo de la demo | Juan |
| #105 | Probar la demo desde otra red y otros celulares, como los jueces | Leonel |
| #33 | Sonido de pago recibido (la spec 005 lo dejó pendiente, CE-013) | Miguel |
| #49 | Modelo de monetización para el pitch (sale del trabajo de Jesús) | Hugo y Jesús |
| #50 y #43 | Al menos un negocio piloto y una prueba con usuarios: suma en impacto (25 %) | Hugo |
| #12 | Registro del equipo y del proyecto en pey.build (confirmar si ya se hizo) | Hugo |
| #140 | Revisar la Circular 9/2026 de CoDi antes de la entrega | Hugo |
| #51 | Revisar premios y bounties | Hugo |
| #58 | Pitch deck (opcional): conviene hacerlo junto con #171 | Hugo y Jesús |
| Épicas #1–#8 y #75 | Agrupan el trabajo que sigue | — |

---

## 3. Issues que sobran (propuesta: cerrar como "fuera de alcance para la entrega")

Son **25 issues** de funciones que no entran en el producto final. Al cerrarlas conviene etiquetarlas o comentarlas como **"congelada, fuera de alcance del hackathon (decisión del 6 dic)"**, para que puedan retomarse después.

| Grupo | Issues | Motivo |
|---|---|---|
| Asistente dentro de la web (F-01) | #92, #93 | Solo se queda el asistente de WhatsApp |
| Cupones por pagar con QR (F-09) | #37, #128, #136 | Fuera del alcance |
| Varias cuentas (F-11) | #125, #126, #127, #138 | Fuera del alcance |
| Entregas a domicilio (F-10) | #130, #131, #137 | Fuera del alcance |
| Pantalla del plan Premium | #40 | El Premium se explica en el pitch, no hace falta pantalla |
| Pago con NFC | #91 | Ya estaba propuesto congelarlo |
| Despliegue en AWS | #34 | La demo sale por el túnel (spec 003) |
| Apps Android e iOS | #73, #74, #76, #78, #79, #80, #82, #83, #84, #116 | **No hay código de ninguna app en el repositorio.** Por la regla de corte del 29 nov (constitución, principio IX), dejan de crecer. Los jueces evalúan la web |

**Ojo con #129 (cupones, de Miguel):** está **cerrada**, pero lo que existe es solo una vista demo con datos ficticios. Conviene anotarlo en la issue para que no parezca terminada.

---

## 4. Issues que probablemente ya se cumplieron (confirmar con su dueño y cerrar)

| Issue | Qué hay en el repositorio | A quién confirmar |
|---|---|---|
| #41 Estados de carga, error y sin conexión | `web/ESTADOS.md`, implementado en la web | Miguel |
| #42 Accesibilidad | `web/ACCESIBILIDAD.md`, cambios aplicados | Miguel |
| #87 Plantilla de guía QA | `docs/qa/plantilla-guia-qa.md` y `docs/qa/guia-cobro-qr.md` | Miguel |
| #20 Mockups y #21 identidad visual | El rediseño ya entró con #167 | Miguel |
| #114 y #115 Revisión y arquitectura del front | Decisiones del inicio del proyecto | Leonel |
| #117 Proveedor de IA | Decidido el 4 dic: IA local de código abierto (Ollama) | Hugo |
| #134 Spec 006 | El login se construyó sin spec; el historial sigue en #38 y #39 | Hugo |
| #89 MongoDB | No se usa en el producto (el PR #98 se cerró) | Juan |
| #118 Rediseño | Casi todo entró con #167; cerrarla cuando el inicio deje de ser demo | Miguel |

---

## 5. Recomendaciones para terminar rápido

1. **Ocultar las vistas demo fuera de alcance** (cupones, varias cuentas, Premium y chatbot de la web) antes de la entrega. Hoy muestran *"Vista demo · Datos ficticios"*: un juez puede pensar que son funciones a medias. Se quedan solo las del producto final.
2. **Aplicar la migración 0006 en la base de la demo** (`uv run python -m app.migraciones aplicar --entorno demo`, Hugo) antes de encenderla. Si no, el login falla.
3. **Orden sugerido:**
   1. #38 con #39 y la vista de #169 (historial).
   2. #36 (enlaces y push).
   3. Asistente de WhatsApp (#46 → #47 → #48).
   4. QA ronda 2 (#88, #161–#163).
   5. Videos (#54, #171) y textos (#53, #55).
   6. Postulación (#56) antes del 10.
4. **Actualizar las guías con `curl`** de las specs 001, 003 y 005: desde #167 piden la cookie de sesión.
5. **Quitar la referencia a #130** (entregas) de la #169, porque ya no entra.

## 6. Números

| | Issues |
|---|---|
| Abiertas hoy | 76 |
| Se quedan (secciones 1 y 2, incluidas 9 épicas) | ≈ 41 |
| Sobran (sección 3) | 25 |
| Probablemente cumplidas (sección 4) | 10 |
