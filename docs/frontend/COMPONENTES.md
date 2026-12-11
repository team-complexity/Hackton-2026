---
tipo: componentes
estado: aprobado
actualizado: 2026-12-09
etiquetas: [frontend, componentes, controles]
---

# COMPONENTES: catálogo de piezas

Cada pieza de la interfaz, para qué sirve y cómo se usa. Los valores salen de los tokens de [DESIGN](DESIGN.md). Una pantalla se arma **solo** con estas piezas; si falta una, se sigue [cómo se agrega una pieza](#cómo-se-agrega-una-pieza).

Convención de cada ficha: **Para qué**, **Anatomía**, **Variantes**, **Sí**, **No** y **En el código**.

## Controles

Todos los controles comparten forma: radio `--r-control`, sin borde, con relleno, alto `--alto-control` (52 px) o `--alto-compacto` (44 px). No hay controles con contorno ni con sombra propia.

### Botón

**Para qué:** ejecutar una acción.

| Variante | Relleno | Texto | Hover | Cuándo |
|---|---|---|---|---|
| Principal | `--tinta` | `--sobre-oscuro` | `--carbon` | La acción principal de la pantalla. **Una por pantalla** |
| Secundario | `--niebla` | `--tinta` | `--linea` | Acciones de apoyo |
| Peligro | `--niebla` | `--alerta` | `--linea` | Acciones que deshacen: «Cancelar cobro» |
| Sobre negro | `--carbon` | `--sobre-oscuro` | — | Botones dentro de la barra superior: el selector de idioma |
| De texto | ninguno | `--tinta`, peso 600 | — | Cambiar de modo dentro de un formulario: «Crear una cuenta» |
| Desactivado | `--tecla` | `--gris` | — | Cualquier variante que todavía no aplica |

**Anatomía:** icono opcional de 18 a 20 px a la izquierda (versión de un color, `icono(nombre, { uno: true })`), 8 px de separación y la etiqueta. Texto de 16 px y peso 600; los secundarios en fila bajan a 14 px.

**Sí:** la etiqueta dice exactamente qué pasa ([BRANDING_MANUAL §7](BRANDING_MANUAL.md#7-reglas-de-escritura)). Dos secundarios van lado a lado en una rejilla de dos columnas.

**No:** dos principales en la misma pantalla; botones con borde, degradado o sombra; flechas en la etiqueta; un botón que no hace nada (FE-21).

**En el código:** el estilo se asigna por `data-prueba` o por clase en `web/estilos.css` (sección «Controles»): `.boton`, `.boton.oscuro`, `.boton-acceso`, `.boton-demo`.

### Campo de texto

**Para qué:** escribir un dato: correo, contraseña, concepto, celular, búsqueda, mensaje.

**Anatomía:** etiqueta encima (14 px, peso 600), campo de 52 px con relleno `--tecla`, y ayuda opcional debajo (12 px, `--gris`).

**Estados:** reposo `--tecla` sin borde visible · hover borde `--linea` · foco fondo `--hoja` y borde `--tinta` más el anillo de foco · solo lectura texto `--gris`.

**Sí:** toda etiqueta es visible o, si el diseño no la muestra, existe como `aria-label`. El marcador (`placeholder`) es un ejemplo, nunca la única etiqueta.

**No:** campos con contorno permanente, con icono decorativo dentro, ni con tarjeta destacada alrededor (FE-24).

### Importe

**Para qué:** mostrar lo que se está tecleando en Cobrar.

**Anatomía:** la expresión en curso (14 px, `--gris`) sobre el monto (52 px en celular, 72 px en escritorio, peso 600) con un cursor `--cian` que parpadea.

**Regla:** es un **campo**: va sin relleno de color y sin tarjeta destacada. En escritorio lo delimitan dos líneas `--linea` arriba y abajo. Una prueba lo comprueba (`web/tests/test_tarjeta_destacada.py`).

### Tecla

**Para qué:** teclear el monto.

**Anatomía:** rejilla de 4 columnas: dígitos, punto, «+», «×», borrar y «C» (ocupa dos columnas). Texto de 24 px.

**Variantes:** dígitos en `--tecla`; operaciones, borrar y limpiar en `--niebla` con texto `--cobalto`. Al presionar, `--linea`.

**Medidas:** de 46 a 56 px de alto en celular (44 px en celular bajo); en escritorio las filas se reparten el alto de la columna, con un mínimo de 56 px.

### Selector segmentado

**Para qué:** elegir una opción entre pocas, siempre visibles: la duración del QR, los filtros del historial.

**Anatomía:** contenedor `--niebla` con 4 px de relleno; cada opción mide 40 px con radio `--r-segmento`. La elegida es blanca, con texto `--tinta` peso 600 y `--sombra-segmento`; las demás, texto `--gris`.

**Distribución:** duración en celular, 5 opciones en una fila y «Sin vencimiento» a lo ancho; igual en celular bajo, donde se gana el alto en el importe y los espacios (en una fila que se deslizaba, «Sin vencimiento» quedaba fuera de la vista); en escritorio, 3 × 2.

**Accesibilidad:** la duración es `role="radiogroup"` con opciones `role="radio"` y `aria-checked`. Los filtros usan `aria-pressed`.

**No:** más de 6 opciones; opciones que llevan a otra pantalla (eso es navegación).

### Casilla

**Para qué:** encender o apagar un ajuste: la voz que anuncia el pago.

**Anatomía:** etiqueta a la izquierda y casilla de 22 px a la derecha, con `accent-color: --tinta`, en una fila de 44 px.

### Grupo de ajustes

**Para qué:** juntar ajustes que no son parte del cobro (Avisos) sin quitarle espacio al teclado.

**Anatomía:** `<details>` con fondo `--tecla` y radio `--r-control`. El resumen mide 52 px con icono de 20 px a la izquierda. Los botones internos son compactos y blancos.

## Estructura

### Barra superior

Negra, de 56 px en celular y 64 px en escritorio. Contiene la marca y el nombre, la ubicación actual (solo escritorio), el nombre del negocio (se corta con «…») y el selector de idioma. Sobre la portada de acceso es transparente. «Cerrar sesión» no está aquí (FE-30): vive en Más y al pie del riel.

### Selector de idioma

Dos botones, «ES» y «EN», dentro de una pastilla `--carbon` de 44 px de alto. El activo va en `--hoja` con texto `--tinta` y `aria-pressed="true"`; el otro, en `--sobre-oscuro-2`. Cada botón se nombra en su idioma («Español», «English»). Está en la barra superior, también en la portada de acceso, y en `sin_conexion.html`. Las páginas a las que regresa pey no lo llevan porque no admiten scripts (DF-28). Ver [IDIOMAS](IDIOMAS.md).

**No:** un solo botón que cambia de texto (no queda claro si muestra el idioma actual o el destino); banderas.

### Barra de pestañas (celular)

**Para qué:** moverse entre las secciones principales con el pulgar.

**Anatomía:** barra blanca fija abajo, de 64 px más el área segura del sistema, con línea superior `--linea`. Cuatro pestañas: Inicio, Cobrar, Historial y **Más**. Cada pestaña lleva icono de 24 px y etiqueta de 12 px.

**Estados:** la pestaña actual va a color y en `--tinta`; las demás, icono en gris al 55 % y texto `--gris`.

**Más:** abre un menú flotante sobre la barra (blanco, radio `--r-hoja`, `--sombra-flotante`) con Cuentas, Cupones, Premium y Asistente en filas de 56 px con su etiqueta «demo» a la derecha, y al final, tras una línea, «Cerrar sesión» (FE-30). Se cierra al elegir, al tocar fuera o con Escape (que devuelve el foco a «Más»). «Más» se marca como actual cuando la sección abierta vive dentro del menú.

**Regla:** máximo 4 pestañas; lo demás va en «Más». La barra se oculta mientras hay un cobro en curso (generando, QR, vencido, error, pago recibido y cobro al celular).

**En el código:** `#navegacion-panel` en `web/index.html`; lógica en `abrir_mas` y `conectar_mas` de `web/js/app.js`.

### Riel (escritorio)

«Cerrar sesión» va al final del riel, separado del resto por todo el espacio libre.

Columna negra de 96 px a la izquierda, fija, con la marca arriba y **todas** las secciones en botones de 76 × 64 px (icono, nombre y «demo»). La actual lleva fondo `--carbon`. «Más» no existe en escritorio.

### Hoja

**Para qué:** la superficie blanca donde van datos y controles.

**Celular:** ocupa el ancho y sube desde abajo con radio superior `--r-hoja`. Cuando hay una cabecera o un resumen encima, se monta sobre ellos 28 px.

**Escritorio:** panel centrado con radio completo y `--sombra-objeto`. Anchos: Cobrar hasta 980 px, cobro al celular 480 px, detalle del QR 440 px, secciones hasta 1040 px.

### Cabecera de sección

**Para qué:** decir en qué sección estás, con su color.

**Anatomía:** degradado de noche a cobalto con la luz de `--acento` arriba a la derecha y grano; ficha blanca con el icono de la sección; título (28 px, 40 px en escritorio) y la pastilla de aviso de demo. En celular la ficha va encima del título; en escritorio, a su izquierda.

**Regla:** una por sección; el acento sale de [DESIGN §3.2](DESIGN.md#32-acentos). La hoja de la sección se monta sobre ella.

**En el código:** `.cabecera-seccion`, `.ficha-seccion` y `.cabecera-texto`; se arma en `contenido_demo` de `web/js/vistas.js`.

### Tarjeta destacada

**Para qué:** señalar **el dato clave** de una vista: el corte del día, la cuenta activa, el cupón, el plan Premium, los accesos de Inicio.

**Anatomía:** fondo `--hoja` con luces difusas (`--luces`): `--acento` arriba a la derecha, `--cian` abajo a la izquierda y `--ambar` abajo; línea `--linea-destacada`, radio `--r-tarjeta` y `--sombra-destacada`. Si lleva icono, mide 48 px y toma el acento.

**Sí:** una, máximo dos por vista. Sobre la hoja blanca o sobre un degradado oscuro.

**No (FE-24):**

- en campos de formulario, en el importe ni alrededor del teclado;
- en botones de acción (los mosaicos de Inicio son accesos, no acciones de formulario);
- en listas largas: cada fila sería destacada y ninguna lo estaría;
- dentro de otra tarjeta destacada.

**En el código:** clase `.destacada`. Se suma a la pieza (`.demo-card.destacada`, `.mosaico.destacada`) y gana sobre su fondo y su radio. Las luces se declaran en el elemento para tomar el `--acento` de su sección. En escritorio, el detalle del QR y el recibo de pago usan las mismas luces.

### Tarjeta

**Para qué:** un dato secundario dentro de una hoja.

**Anatomía:** fondo `--tecla`, radio `--r-control`, 16 px de relleno; título de 16 px peso 600 y detalle de 14 px `--gris`. Con icono, el icono va a la izquierda (36 px) y el texto a su lado.

**En escritorio:** las tarjetas hermanas se acomodan en dos columnas; una tarjeta sola ocupa el ancho.

**En el código:** `tarjeta_demo(titulo, detalle, { simbolo, destacada })` en `web/js/vistas.js`.

### Fila de movimiento

**Para qué:** un cobro en una lista.

**Anatomía:** icono de 36 px (`recibido` o `espera`), concepto y hora a la izquierda, monto y estado a la derecha. Las filas se separan con una línea `--niebla`; la última no lleva línea. «Pagado» va en `--recibido`.

### Mosaico

**Para qué:** un acceso directo desde Inicio.

**Anatomía:** tarjeta destacada con icono de 28 px arriba y nombre abajo; 96 px de alto en celular, 128 px en escritorio. Máximo 4.

### Tarjeta del QR

**Para qué:** mostrar el QR **real** del cobro.

**Anatomía:** cuadro blanco con radio `--r-tarjeta`, 12 px de margen (16 px en escritorio) y `--sombra-objeto`. Dentro, solo la imagen que entrega el servidor (`qr_imagen`), cuadrada y nítida (`image-rendering: pixelated`). Ancho de hasta 280 px en celular y 400 px en escritorio.

**Regla (NN-01):** si no hay QR real, **no hay tarjeta**. No se dibuja un sustituto.

### Sello de estado

**Para qué:** decir el estado de un cobro que no tiene QR a la vista.

**Anatomía:** círculo blanco de 88 px (128 px en escritorio) con `--sombra-objeto` y un icono de 44 px (64 px): `espera` para QR vencido, `alerta` para error.

### Sello de pago

Círculo blanco de 104 px (136 px en escritorio) con la palomita dibujada en `--tinta`. La palomita es un trazo con `stroke-dasharray: 24` que se dibuja al llegar el pago. Solo existe en «Pago recibido».

### Indicador de carga

Anillo de 28 px con borde `--linea` y la parte superior en `--tinta`, que gira en 0.8 s. Siempre acompañado de un texto («Generando QR…»). Con movimiento reducido no gira.

### Avisos sobre la vista

| Aviso | Fondo | Dónde | Comportamiento |
|---|---|---|---|
| Sin conexión | `--aviso-fondo` | Arriba de la vista | `role="status"`; se va al volver la conexión |
| Reconectando | `--carbon` | Arriba, centrado | `role="status"` |
| Toca para activar el sonido | `--cobalto` | Arriba, centrado | Desaparece al tocarlo |
| Pagos anteriores | `--tinta` con `--sombra-flotante` | Fijos arriba, apilados | No desplazan la vista |
| Monto distinto al pedido | `--aviso-fondo` | Dentro del recibo | «Pediste…, recibiste…» |
| WhatsApp que no llegó | `--aviso-fondo` | Dentro de la espera o del recibo del cobro al celular | Solo con `no_llego`; pendiente y enviado van en `--gris`. `role="status"` |

### Pastilla de aviso y etiqueta demo

- **Pastilla de aviso:** fondo `--niebla` (o `--velo` sobre degradado), radio `--r-segmento`, 12 px. Dice que la vista es de demostración.
- **Etiqueta «demo»:** texto de 10 px `--gris` bajo o junto al nombre de cada sección de demostración en la navegación.

### Mensajes de estado

Texto de 14 px centrado bajo lo que lo provoca: `--alerta` para errores (`role="alert"` cuando es de una acción), `--gris` para información (`role="status"`). Si está vacío, no ocupa espacio.

## Cómo se agrega una pieza

1. Revisa que ninguna pieza de este catálogo resuelva el caso, aunque sea con otra variante.
2. Escribe la ficha (para qué, anatomía, variantes, sí, no) y la decisión en [DECISIONES](DECISIONES.md) con su motivo.
3. Espera la aprobación de quien decide la web de cobro.
4. Constrúyela solo con tokens existentes. Si necesita un token nuevo, va primero a `web/tokens.css` y a [DESIGN](DESIGN.md).
5. Agrega su ficha a este documento en el mismo pull request.
