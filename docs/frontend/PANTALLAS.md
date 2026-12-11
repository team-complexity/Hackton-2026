---
tipo: pantallas
estado: aprobado
actualizado: 2026-12-09
etiquetas: [frontend, pantallas, flujos]
---

# PANTALLAS: vistas y flujos

Qué hace cada vista de `web/`, qué es lo más importante en ella y cómo se compone en celular y en escritorio. Los estados de error y carga de cada flujo están detallados en [web/ESTADOS.md](../../web/ESTADOS.md). Toda pantalla nueva empieza con la [ficha de pantalla](plantillas/pantalla.md).

## 1. Mapa de flujos

```mermaid
flowchart LR
  A[Acceso] -->|sesión válida| I[Inicio]
  I -->|Ir a cobrar| C[Cobrar]
  C -->|Cobrar o Monto libre| G[Generando QR]
  G --> Q[QR en pantalla]
  G -->|falla| C
  Q -->|llega el pago| P[Pago recibido]
  Q -->|vence| V[QR vencido]
  Q -->|Cancelar cobro| C
  Q -->|el cobro ya no existe| E[Error del cobro]
  V -->|pago tardío| P
  P -->|Mostrar QR otra vez| Q
  P -->|Nuevo cobro| C
  V -->|Nuevo cobro| C
  E -->|Reintentar| Q
  C -->|Enviar al celular| EC[Enviar al celular]
  EC --> ES[Cobro en espera]
  ES -->|llega el pago| P
```

La navegación (barra de pestañas o riel) lleva a Inicio, Cobrar y a las secciones de demostración: Historial, Cuentas, Cupones, Premium y Asistente.

## 2. Vistas del cobro

Cada vista es una `<section>` dentro de `#vistas`, con su `data-prueba` y un título accesible. Al cambiar de vista, el foco pasa a la nueva sección.

### Acceso · `vista-acceso`

| | |
|---|---|
| Quién | El dueño del negocio, sin sesión |
| Acción principal | «Iniciar sesión» (o «Crear cuenta» al cambiar de modo) |
| Dato clave | La promesa: «Cobra con QR. Sin comisión.» |
| Celular | Portada sobre `--cielo` con el titular en mayúsculas; la hoja del formulario sube desde abajo |
| Escritorio | Fondo `--aurora`: titular a la izquierda, formulario en panel de 440 px a la derecha |
| Estados | Error de credenciales o de registro en `mensaje-acceso`; contraseña de al menos 12 caracteres |
| Idioma | El selector «ES» / «EN» queda arriba a la derecha ([IDIOMAS](IDIOMAS.md)) |

### Inicio · `vista-demo` con `data-demo="inicio"`

| | |
|---|---|
| Quién | El negocio al abrir la app |
| Acción principal | «Ir a cobrar» |
| Dato clave | Lo cobrado hoy (ejemplo) |
| Celular | Resumen sobre `--abismo` con el total y dos mosaicos; abajo la hoja con los movimientos |
| Escritorio | Resumen a la izquierda (total de hasta 96 px y mosaicos abajo), actividad en hoja a la derecha |
| Nota | Datos de ejemplo, marcados como demo. No se dibujan buscador ni periodos porque no hay datos que los alimenten (FE-21) |

### Cobrar · `vista-teclado`

| | |
|---|---|
| Quién | El negocio con un cliente enfrente |
| Acción principal | «Cobrar» |
| Dato clave | El monto que se teclea |
| Orden | Título · «Vence en» · selector de duración · concepto · importe · teclado · Cobrar (a lo ancho) · Enviar al celular y Monto libre · Avisos |
| Celular | Hoja blanca sobre negro. En 390 × 844 cabe completa sin desplazar (FE-07) |
| Escritorio | Hoja de dos columnas sobre `--aurora`: izquierda duración, concepto, importe y Avisos; derecha teclado y acciones |
| Estados | Cobrar desactivado con monto vacío o cero; error de creación en `mensaje`; «Elige una duración» al enviar al celular sin vencimiento |

«Cobrar» y «Enviar al celular» van juntos en el DOM y en ese orden (RF-057 de la spec 007).

### Generando QR · `vista-generando`

| | |
|---|---|
| Acción principal | Ninguna: esperar |
| Celular | Fondo `--cobro-activo` y hoja con indicador de carga y «Generando QR…» |
| Escritorio | Solo la hoja de detalle, centrada sobre `--aurora` |

### QR en pantalla · `vista-qr`

| | |
|---|---|
| Quién | El cliente que escanea; el negocio que espera |
| Acción principal | Que el cliente pague. En pantalla: «Nuevo cobro» |
| Dato clave | El QR real y el monto |
| Contenido | Tarjeta del QR · monto · concepto · tiempo restante · «Escanéalo desde la app de tu banco, en la opción CoDi» · Descargar QR y Cancelar cobro · Nuevo cobro |
| Celular | Fondo `--cobro-activo`; tarjeta del QR arriba y hoja de detalle abajo |
| Escritorio | Tarjeta del QR (hasta 400 px) junto a la hoja de detalle de 440 px con luces |
| Regla | El QR es siempre el que entrega el servidor (NN-01) |

### QR vencido · `vista-vencido`

| | |
|---|---|
| Acción principal | «Nuevo cobro» |
| Dato clave | El monto que no se cobró |
| Celular | Fondo `--cobro-detenido`; sello con icono `espera`; hoja con «QR vencido» (o «Cobro vencido» si era al celular), monto, concepto y espera de pago tardío |
| Escritorio | Sello junto a la hoja de detalle |
| Regla | Sin QR: ni el vencido ni uno atenuado (NN-01) |

### Error del cobro · `vista-error`

| | |
|---|---|
| Acción principal | «Reintentar» (consulta el mismo cobro; no crea uno nuevo) |
| Celular | Fondo `--cobro-detenido`; sello con icono `alerta`; hoja con el mensaje, Reintentar y Nuevo cobro |
| Escritorio | Sello junto a la hoja de detalle |

### Pago recibido · `vista-pagado`

| | |
|---|---|
| Acción principal | «Nuevo cobro» |
| Dato clave | El monto recibido |
| Celular | Sello de pago, «PAGO RECIBIDO» y monto sobre `--cielo`. El recibo va en una hoja abajo. Si contiene el estado de WhatsApp, `--cielo` cubre el bloque de celebración para que el título y el monto queden en la parte oscura al crecer la hoja. |
| Escritorio | Celebración a la izquierda sobre `--cielo` (texto en la parte oscura); recibo como tarjeta de 440 px con luces `--cian` a la derecha |
| Recibo | Concepto, detalles del celular y estado de la confirmación si se pidió WhatsApp («Pagado, sin confirmar al cliente» va en el aviso amarillo). Luego van los datos de monto distinto o de varios pagos, «Mostrar QR otra vez» si corresponde y «Nuevo cobro». El cambio de confirmación se anuncia en la misma línea del recibo. |
| Movimiento | Ver [DESIGN §3.9](DESIGN.md#39-movimiento). La barra de pestañas se oculta |

### Enviar al celular · `vista-celular`

| | |
|---|---|
| Acción principal | «Enviar cobro» |
| Dato clave | El número de celular |
| Celular | Hoja blanca con el campo de celular, la casilla «Avisar también por WhatsApp» marcada, «Enviar cobro» y «Volver al cobro». La etiqueta queda a la izquierda y la casilla a la derecha en una fila táctil de 44 px. |
| Escritorio | Panel de 480 px centrado sobre `--aurora`. La casilla queda justo encima de «Enviar cobro», como en celular. |

### Cobro en espera · `vista-espera-celular`

| | |
|---|---|
| Acción principal | Esperar el pago |
| Dato clave | El monto y los últimos cuatro dígitos del celular |
| Composición | Igual que Enviar al celular |
| Aviso por WhatsApp | Debajo de la cuenta regresiva y antes de las acciones. Dice si el aviso está pendiente, se envió o no llegó; «no llegó» va en el aviso amarillo. Se actualiza también cuando el servidor manda el enlace por WhatsApp. |

## 3. Secciones de demostración

`vista-demo` con `data-demo` igual a `cuentas`, `cupones`, `premium` o `chatbot`. Muestran funciones que aún no tienen datos reales; todo está marcado como ejemplo (FE-14).

**Composición común:** cabecera de sección con su acento → hoja con el cuerpo → «Volver al cobro». En escritorio, cabecera y hoja de hasta 1040 px con las tarjetas en dos columnas.

El historial dejó de ser demostración (spec 006, #39): es la vista real `vista-historial` de `web/js/historial.js`, con el mismo acento `--azul` y la misma composición de sección. Su corte del día va en la tarjeta destacada; abajo van el selector de fecha, el filtro por estado y los movimientos reales del negocio, con estados de carga, error, sin conexión y vacío ([ESTADOS](../../web/ESTADOS.md)).

| Sección | Acento | Tarjeta destacada | Contenido |
| Cuentas | `--cian` | Cuenta principal | Dos cuentas, botones para elegir una, aviso de que no cambia el cobro real |
| Cupones | `--violeta` | Descuento ilustrativo | «Mostrar enlace ficticio» y su estado |
| Premium | `--ambar` | Premium (ejemplo) | Plan actual y Premium lado a lado, «Simular interés» |
| Asistente | `--lavanda` | — | Conversación de ejemplo, campo de mensaje y «Enviar» |

## 4. Páginas aparte

Páginas HTML sueltas, fuera de la app, sobre `--cielo` con la marca arriba y el mensaje abajo, en la parte oscura. `sin_conexion.html` lleva el selector de idioma arriba a la derecha. Las dos páginas a las que regresa pey no llevan scripts (spec 007), así que no tienen selector: muestran el mensaje en español y debajo, en `--sobre-oscuro-2`, su inglés ([IDIOMAS](IDIOMAS.md), DF-28).

`privacidad.html` es de texto largo (`.pagina-texto`): la marca y el título van en una cabecera con `--cielo`, con el título abajo, en la parte oscura, y la política sigue sobre `--negro`, completa en español y después en inglés en `--sobre-oscuro-2`. Tampoco lleva scripts (DF-29).

| Archivo | Cuándo se ve | Mensaje |
|---|---|---|
| `pago-listo.html` | El cliente vuelve del banco tras pagar un cobro enviado al celular | «Listo. El negocio recibirá la confirmación.» |
| `pago-sin-completar.html` | El cliente vuelve del banco sin pagar | «El pago no se completó. Puedes volver a abrir el enlace que te mandaron.» |
| `sin_conexion.html` | La app se abre sin internet (la sirve el service worker) | «Sin conexión: no se puede cobrar. Revisa tu internet.» y «Reintentar» |
| `privacidad.html` | Meta la enlaza como política de privacidad y de borrado de datos de la app (spec 007, RF-085) | «Política de privacidad de PAGO FÁCIL», con qué datos se guardan, para qué, con quién se comparten, cuánto tiempo y el correo para borrarlos |

## 5. Cómo se agrega una vista

Lo que se toca para conectar una vista nueva en la app, después de aprobada su ficha ([FLUJO_DE_TRABAJO §3](FLUJO_DE_TRABAJO.md#3-pantalla-nueva-paso-a-paso)). Las secciones de demostración ya tienen todo armado: basta con agregar su nombre en cada lista.

| Qué | Dónde | Cómo |
|---|---|---|
| Su botón en la navegación | `web/index.html`, dentro de `#navegacion-panel` | Icono, nombre con `data-i18n` y `data-prueba`. En celular caben 4 destinos; los demás van dentro de `.mas-secciones` (FE-29). Si es demostración, lleva `<span class="etiqueta-demo" data-i18n>demo</span>` |
| Qué muestra al pulsarlo | `web/js/app.js`, el `mapa` de `data-prueba` a nombre | Una demostración llama a `mostrar_demo`. Una vista con datos reales tiene su propia función `mostrar_<nombre>` en `web/js/vistas.js`, que la arma con `caja()` y piezas del catálogo y termina con `mostrar_solo("vista-<nombre>")` |
| Contenido de una demostración | `web/js/vistas.js`, `contenido_demo` (lista `defs`) e `ICONO_DE_SECCION` | Título, cuerpo y su icono |
| Botón activo y migas | `web/js/vistas.js`, `actualizar_panel` (lista `destinos`) | Su `data-prueba` y su nombre |
| Acento de la sección | `web/estilos.css`, junto a `[data-demo="historial"]` | `--acento` con un color de `tokens.css` (FE-26) |
| Icono | `web/js/iconos.js` | Solo si no existe: [ICONOGRAFIA §7](ICONOGRAFIA.md#7-cómo-se-agrega-un-icono) |
| Textos | `web/js/textos_en.js` | El inglés de cada texto nuevo (NN-02) |
| Archivos nuevos | `web/sw.js`, lista `ARCHIVOS` | Solo si se crea un archivo nuevo (`test_instalable.py` lo exige) |
| Pruebas | `web/tests/` | Un archivo `test_<vista>.py` con el comportamiento, y la vista agregada a las listas de `test_idiomas.py` (recorrido en inglés) y de `.claude/skills/frontend-verificar/capturar.py` (`_VISTAS`) |
| Documentos | Este archivo, `web/ESTADOS.md` y [GLOSARIO](GLOSARIO.md) | Su ficha resumida, sus estados y su nombre en el código |

Una vista que necesita datos que el servidor aún no da se construye como demostración (datos de ejemplo marcados, FE-14) hasta que exista su API.

