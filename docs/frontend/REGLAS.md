---
tipo: reglas
estado: aprobado
actualizado: 2026-12-09
etiquetas: [frontend, reglas, calidad]
---

# REGLAS: lo que toda pantalla cumple

Las reglas son obligatorias. Una regla solo cambia con una decisión registrada en [DECISIONES](DECISIONES.md) y aprobada por quien decide la web de cobro. Cada regla dice cómo se comprueba: **prueba** (automática en `web/tests/`), **revisor** (`revisar_diseno.py`) o **revisión** (a mano, con la [lista de revisión](LISTA_DE_REVISION.md)).

## NO NEGOCIABLE

### NN-01 Solo se muestra un QR si es real

- Un QR en pantalla es **siempre** el de un cobro real, el que entrega el servidor (`qr_imagen`).
- **Está prohibido** cualquier QR ilustrativo, de ejemplo, de relleno, borroso, atenuado o dibujado a mano, y también poner un QR real como ilustración.
- Aplica a todo: pantallas, vistas previas, portadas, estados vencidos, prototipos, datos de prueba que se vean, capturas, documentación y material de presentación.
- Cuando no hay un QR real que mostrar, no se dibuja un sustituto: la vista muestra el fondo de su estado y, si hace falta, un sello con un icono propio ([COMPONENTES](COMPONENTES.md#sello-de-estado)).
- No admite excepciones por tarea, plazo ni demostración.

*Por qué:* quien ve un QR intenta pagarlo. Uno falso confunde al negocio y a su cliente.

*Se comprueba:* revisor (indicios de QR generados o de ejemplo) y revisión de cada captura.

### NN-02 Ningún texto escrito a mano: todo tiene su traducción

- **Está prohibido** escribir en `web/` un texto para la persona que no pase por i18n. Cuenta todo lo que se ve o lee un lector de pantalla: textos, botones, títulos, mensajes, avisos, `aria-label`, `placeholder`, `alt` y `title`, también en vistas de demostración, estados raros y plantillas de HTML dentro del código.
- En HTML, el texto lleva `data-i18n` y los atributos van en `data-i18n-atributos`. En JavaScript, el texto es la clave de `poner`, `atributo` o `t`. Nunca `textContent =`, `innerText =`, `setAttribute("aria-label", "…")` ni `alert`, `confirm` o `prompt` con texto fijo.
- Cada clave tiene su inglés en `web/js/textos_en.js`, con los mismos `{datos}` y sin español. Un texto que se deja de usar se borra de la tabla.
- Todo mensaje que mande el servidor también tiene su inglés (FE-34).
- Quedan fuera solo lo que escribe el negocio, los datos (montos, horas), los nombres propios «PAGO FÁCIL» y «CoDi», y los mensajes de consola o errores internos que no llegan a la pantalla.
- Las demás excepciones son una lista cerrada en `web/tests/test_textos_traducidos.py` (`_PERMITIDOS`), cada una con su razón. Agregar una pide una decisión registrada en [DECISIONES](DECISIONES.md).

*Por qué:* un texto escrito a mano se queda en español cuando la persona usa la web en inglés, y nadie lo nota hasta que lo ve un cliente.

*Se comprueba:* prueba. `test_textos_traducidos.py` lee todo el HTML y el JavaScript de `web/` sin abrir el navegador, así que alcanza también vistas que ninguna prueba de pantalla recorre. `test_idiomas.py` recorre las pantallas en inglés y falla si queda español a la vista.

## Diseño

| ID | Regla | Se comprueba |
|---|---|---|
| FE-01 | Todo color, radio, espacio, sombra y degradado sale de `web/tokens.css`. Ningún otro archivo tiene colores literales | Revisor |
| FE-02 | Una sola acción principal (botón principal) por pantalla | Prueba (`test_una_accion_principal.py`) y revisión |
| FE-03 | El monto es el texto más grande en Cobrar, QR y Pago recibido | Revisión |
| FE-04 | El QR real (NN-01) va negro sobre blanco, con margen, y la pantalla dice que se paga en la app del banco, opción CoDi (constitución, VII) | Prueba y revisión |
| FE-05 | El estado nunca se comunica solo con color: siempre hay texto | Revisión |
| FE-20 | En escritorio la pantalla se recompone según [PANTALLAS](PANTALLAS.md); no se estira la columna del celular | Revisión con captura de 1440 px |
| FE-21 | Todo control visible hace algo. Lo que no existe en el producto no se dibuja como si existiera | Revisión |
| FE-22 | Los fondos son solo los degradados con nombre de [DESIGN §4](DESIGN.md#4-fondos), con grano. Prohibido: franjas, retículas, cuadrículas, figuras o ilustraciones de fondo | Revisión |
| FE-23 | Los controles usan una sola forma: radio `--r-control`, alto `--alto-control` o `--alto-compacto`, sin borde y con relleno, en las variantes de [COMPONENTES](COMPONENTES.md#controles) | Revisión |
| FE-24 | La tarjeta destacada marca solo el dato clave (una o dos por vista) y **nunca** se usa en campos de formulario, en el importe ni alrededor del teclado | Prueba (`test_tarjeta_destacada.py`) |
| FE-25 | Solo se usan iconos del catálogo propio (`web/js/iconos.js`), siempre `aria-hidden`, nunca de paquetes de terceros | Prueba (`test_iconos.py`) |
| FE-26 | Cada sección tiene un solo acento, el de [DESIGN §3.2](DESIGN.md#32-acentos). Los acentos no se usan en texto ni en botones | Revisión |
| FE-27 | Las mayúsculas se usan solo en el nombre, el titular de portada y «PAGO RECIBIDO» ([BRANDING_MANUAL §5](BRANDING_MANUAL.md#5-tipografía-de-marca)) | Revisión |
| FE-28 | No se crea un token, degradado, pieza, icono ni patrón nuevo sin registrarlo antes en [DECISIONES](DECISIONES.md) y en su documento dueño | Revisión del pull request |

## Navegación

| ID | Regla | Se comprueba |
|---|---|---|
| FE-30 | «Cerrar sesión» no va en la barra superior ni junto a lo que se toca al cobrar: en celular está dentro de Más, al final y separado; en escritorio, al pie del riel. Dos toques en celular, lejos del resto en escritorio | Prueba (`test_cerrar_sesion.py`) |
| FE-29 | En celular, barra de pestañas con máximo 4 destinos (Inicio, Cobrar, Historial, Más); lo demás va en Más. En escritorio, riel con todas las secciones. La navegación se oculta mientras hay un cobro en curso en celular | Prueba (`test_iconos.py`, `test_panel_navegacion.py`) y revisión |

## Medidas y acceso

| ID | Regla | Se comprueba |
|---|---|---|
| FE-06 | Funciona desde 320 px sin desplazamiento horizontal. Se revisa en 320, 390 y 1440 px | Prueba y capturas |
| FE-07 | En 390 × 844, el teclado de cobro y su botón caben sin desplazar | Revisión |
| FE-08 | Toda zona táctil mide 44 px o más | Revisión |
| FE-09 | Contraste de 4.5:1 en texto y 3:1 en texto grande; sobre degradado se mide en el punto más claro que toca el texto | Revisor y prueba |
| FE-10 | Todo se usa con teclado, con foco visible (3 px `--cian`) y nombres accesibles | Prueba y revisión |

## Estados

| ID | Regla | Se comprueba |
|---|---|---|
| FE-11 | Cada pantalla define carga, vacío, error, sin conexión y sin sesión, en [web/ESTADOS.md](../../web/ESTADOS.md) | Revisión |

## Textos

| ID | Regla | Se comprueba |
|---|---|---|
| FE-12 | Español de México, de tú, para el dueño del negocio. Los errores dicen qué pasó y qué hacer ([BRANDING_MANUAL §6](BRANDING_MANUAL.md#6-voz)). El inglés sigue la misma voz ([IDIOMAS](IDIOMAS.md)) | Revisión |
| FE-13 | Nada interno a la vista: números de issue, nombres de spec o palabras como «mock» | Revisión |
| FE-14 | Los datos de ejemplo se marcan como ejemplo. No se presentan funciones que no existen como si funcionaran | Revisión |

## Idiomas

| ID | Regla | Se comprueba |
|---|---|---|
| FE-31 | Español o inglés según el dispositivo: si su idioma es español se ve español; con cualquier otro, inglés. Una elección con el selector manda y se recuerda | Prueba (`test_idiomas.py`) |
| FE-32 | El selector son dos botones, «ES» y «EN», en la barra superior y en `sin_conexion.html`. Cambiar de idioma no recarga ni pierde lo escrito. Las páginas a las que regresa pey (`pago-listo`, `pago-sin-completar`) no llevan scripts (spec 007): sin selector, con el mensaje en español y debajo en inglés, marcados con `lang` (DF-28) | Prueba |
| FE-33 | Todo texto visible o leído por un lector de pantalla pasa por `poner`, `atributo` o `t`, y tiene su inglés en `textos_en.js` (NN-02). En inglés no queda español en ninguna vista. Los avisos de validación del formulario también salen en el idioma de la web. Nunca se traduce lo que escribe el negocio | Prueba |
| FE-34 | Todo mensaje que mande el servidor tiene su inglés; la voz y las notificaciones siguen el idioma de la pantalla | Prueba |

## Código

| ID | Regla | Se comprueba |
|---|---|---|
| FE-15 | HTML, CSS y JavaScript sin framework, con nombres en español (constitución) | Revisión |
| FE-16 | La CSP se mantiene en `default-src 'self'`: fuentes, iconos e imágenes viven en `web/`. Sin estilos en línea ni recursos externos | Revisor y prueba |
| FE-17 | Los atributos `data-prueba` no se renombran sin actualizar sus pruebas | Pruebas |
| FE-18 | Todo archivo nuevo que la web necesite sin conexión se agrega a `ARCHIVOS` en `web/sw.js` y a `_ARCHIVOS_CACHE` en su prueba. El nombre del caché lo fija la spec 005. Todo módulo nuevo se precarga con `modulepreload` en `index.html` | Prueba (`test_instalable.py`) |
| FE-19 | La web no decide si un cobro está pagado (constitución, I) | Revisión |
