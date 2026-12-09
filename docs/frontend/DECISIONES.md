---
tipo: decisiones
estado: vivo
actualizado: 2026-12-09
etiquetas: [frontend, decisiones]
---

# DECISIONES: registro de decisiones de diseño

Cada decisión del frontend que fija una regla, un token, una pieza o un patrón queda aquí con su motivo. Una decisión no se borra: si cambia, se agrega una nueva que la **reemplaza** y la anterior se marca así.

## Cómo se registra

1. Se toma el siguiente número `DF-nn`.
2. Se escribe: qué se decide, por qué, qué documentos cambian y qué la comprueba.
3. La aprueba quien decide la web de cobro. Hasta entonces su estado es «propuesta».
4. Se actualizan los documentos dueños en el mismo pull request.

## Registro

| ID | Decisión | Motivo | Documento dueño | Estado |
|---|---|---|---|---|
| DF-01 | Solo se muestra un QR si es el de un cobro real; sin QR no hay tarjeta ni sustituto | Quien ve un QR intenta pagarlo | [REGLAS](REGLAS.md) (NN-01) | Vigente |
| DF-02 | Una sola familia tipográfica, Host Grotesk, servida desde `web/fuentes/` | Personalidad propia, cifras tabulares, licencia OFL; la CSP no permite fuentes externas | [DESIGN §3.5](DESIGN.md#35-letra) | Vigente |
| DF-03 | `web/tokens.css` es el único archivo con colores literales | Un cambio de color se hace en un solo lugar y el revisor lo vigila | [DESIGN §3](DESIGN.md#3-tokens) | Vigente |
| DF-04 | Idea visual: cielo azul con grano y hojas blancas encima | El color da contexto; el blanco deja leer datos y montos sin esfuerzo | [DESIGN §1](DESIGN.md#1-idea-central) | Vigente |
| DF-05 | Los fondos son solo degradados con nombre y grano; se retiran franjas y retículas | Las figuras de fondo no informaban y competían con el contenido | [DESIGN §4](DESIGN.md#4-fondos), FE-22 | Vigente |
| DF-06 | Se retiran la tarjeta de cobro decorativa y la composición que ocupaba el lugar del QR | Eran figuras que no aportaban; el fondo y un sello de estado dicen lo mismo | [COMPONENTES](COMPONENTES.md#sello-de-estado) | Vigente |
| DF-07 | Controles con una sola forma: radio 14 px, alto 52 o 44 px, sin borde, con relleno | Lo mismo se ve igual; familiar como cualquier app bancaria | [COMPONENTES § Controles](COMPONENTES.md#controles), FE-23 | Vigente |
| DF-08 | Duración del QR como selector segmentado | Opciones pocas y siempre visibles; patrón conocido | [COMPONENTES](COMPONENTES.md#selector-segmentado) | Vigente |
| DF-09 | En Cobrar, «Cobrar» a lo ancho y debajo «Enviar al celular» y «Monto libre» | Una acción principal clara; el orden visual sigue al DOM y al teclado | [PANTALLAS](PANTALLAS.md#cobrar--vista-teclado) | Vigente |
| DF-10 | Iconos propios en un catálogo de JavaScript, con tonos que pinta el CSS, sin paquetes de terceros | Identidad propia; la CSP impide que los estilos lleguen a `<use>` | [ICONOGRAFIA](ICONOGRAFIA.md), FE-25 | Vigente |
| DF-11 | Navegación de celular con 4 pestañas y menú Más; riel completo en escritorio | Al pulgar le caben 4 destinos; el escritorio tiene espacio para todos | [COMPONENTES](COMPONENTES.md#barra-de-pestañas-celular), FE-29 | Vigente |
| DF-12 | Tarjeta destacada con luces de color para el dato clave de cada vista | Dar jerarquía y color sin figuras decorativas | [COMPONENTES](COMPONENTES.md#tarjeta-destacada) | Vigente |
| DF-13 | La tarjeta destacada nunca se usa en campos de formulario ni en el importe | Un campo debe verse como campo; el color lo confundía con un dato ya dado | FE-24 | Vigente |
| DF-14 | Cada sección tiene un acento y una cabecera de color | Saber dónde estás de un vistazo | [DESIGN §3.2](DESIGN.md#32-acentos), FE-26 | Vigente |
| DF-15 | En escritorio la pantalla se recompone: Cobrar en dos columnas, secciones en rejilla, recibo en tarjeta | Estirar la columna del celular desperdiciaba el ancho | [PANTALLAS](PANTALLAS.md), FE-20 | Vigente |
| DF-16 | Fondo de escritorio `--aurora` | Un degradado propio del escritorio, coherente con el resto | [DESIGN §4](DESIGN.md#4-fondos) | Vigente |
| DF-17 | Mayúsculas solo en el nombre, el titular de portada y «PAGO RECIBIDO» | Los momentos de marca resaltan porque son pocos | [BRANDING_MANUAL §5](BRANDING_MANUAL.md#5-tipografía-de-marca), FE-27 | Vigente |
| DF-18 | Marca provisional: esquinas de lector con un rombo | Dice «se cobra con QR» sin dibujar un QR | [BRANDING_MANUAL §3](BRANDING_MANUAL.md#3-marca-gráfica) | Provisional hasta #21 |
| DF-19 | Inicio no dibuja buscador, periodos ni tarjetas de cobros sin datos que los alimenten | Todo control visible hace algo | FE-21 | Vigente |
| DF-20 | La documentación de frontend vive en `docs/frontend/` como bóveda de Obsidian con documentos dueños | Una sola fuente, navegable, que nadie tenga que adivinar | [README](README.md) | Vigente |
| DF-21 | «Cerrar sesión» sale de la barra superior: va al final de Más en celular y al pie del riel en escritorio | Estaba junto al nombre, donde se toca de paso, y un toque sin querer cerraba la sesión | [COMPONENTES](COMPONENTES.md#barra-superior), FE-30 | Vigente |
| DF-22 | La web se ofrece en español e inglés; el dispositivo decide y un selector «ES» / «EN» cambia el idioma | Quien paga o cobra no siempre lee español; el idioma del dispositivo evita pedir algo antes de usar la web | [IDIOMAS](IDIOMAS.md), FE-31, FE-32 | Vigente; la constitución pide español en los mensajes, la excepción la aprueba quien lleva la web |
| DF-23 | El texto en español es la clave de la traducción y el cambio de idioma se aplica en vivo, sin recargar | Un cobro en curso no se interrumpe y el español sigue siendo el texto que ya conocen las pruebas | [IDIOMAS](IDIOMAS.md), FE-33 | Vigente |
| DF-24 | La voz del pago y las notificaciones siguen el idioma de la pantalla | Una pantalla en inglés que anuncia en español confunde; sin voz del idioma, solo suena el sonido como antes (spec 005, RF-043) | [IDIOMAS](IDIOMAS.md), FE-34 | Vigente; cambia lo que dice la spec 005 sobre la voz, hay que registrarlo como `C-n` |
| DF-25 | En celulares de 700 px de alto o menos, la duración vuelve a dos filas; el alto se gana en el importe y los espacios | En una fila que se deslizaba, «Sin vencimiento» y parte de «24 h» quedaban fuera de la vista sin señal de que hubiera más | [COMPONENTES](COMPONENTES.md#selector-segmentado), FE-06 | Vigente |
| DF-26 | Escribir un texto sin traducción en `web/` es no negociable (NN-02) y lo vigila una prueba estática, con una lista cerrada de excepciones | Las pruebas de pantalla solo ven las vistas que recorren; un texto en un estado raro se quedaba en español sin que nada fallara. Al estrenar la prueba aparecieron las etiquetas «demo» y «Premium» del menú y la frase de la bocina escritas a mano | [REGLAS](REGLAS.md#nn-02-ningún-texto-escrito-a-mano-todo-tiene-su-traducción), [IDIOMAS](IDIOMAS.md) | Vigente |
| DF-27 | El flujo de una pantalla nueva es una sola tabla de 12 pasos con su skill, la web se abre en local desde el backend y las capturas salen de un script | Una revisión hecha como si fuera alguien nuevo encontró: el orden de las skills no coincidía entre documentos, nadie decía cómo invocarlas ni qué contestar a `antislop`, la aprobación antes de unir contradecía a la constitución, la web en otro puerto choca con `connect-src 'self'` y no había forma escrita de sacar capturas | [FLUJO_DE_TRABAJO](FLUJO_DE_TRABAJO.md), [SKILLS](SKILLS.md), [PANTALLAS §5](PANTALLAS.md#5-cómo-se-agrega-una-vista) | Vigente |
| DF-28 | `pago-listo.html` y `pago-sin-completar.html` van sin scripts y sin selector, con el mensaje en español y debajo en inglés | La spec 007 (RF-077, RF-084) pide que las páginas a las que regresa pey no tengan scripts, y su prueba del backend lo comprueba; el selector de idioma las había roto. Mostrar los dos idiomas cumple la spec y NN-02 sin cambiar la spec | [IDIOMAS](IDIOMAS.md), [PANTALLAS §4](PANTALLAS.md#4-páginas-aparte), FE-32 | Vigente |
| DF-29 | `privacidad.html` es una página aparte de texto largo (`.pagina-texto`): el título va abajo en una cabecera con `--cielo` y la política completa va en español y debajo en inglés sobre `--negro`. La prueba de traducciones salta los correos, como los demás datos | Meta pide la política para publicar la app (spec 007, C-20, RF-085) y la página no lleva scripts, como las de pey. Sobre `--cielo` el texto solo cabe en su parte oscura (FE-09), así que un texto largo no puede ir encima; `--negro` es donde termina el degradado. Un correo es un dato y no se traduce ([IDIOMAS](IDIOMAS.md)) | [PANTALLAS §4](PANTALLAS.md#4-páginas-aparte), DF-28, FE-09, NN-02 | Vigente |
