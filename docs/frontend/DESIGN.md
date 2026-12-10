---
tipo: diseño
estado: aprobado
actualizado: 2026-12-09
etiquetas: [frontend, diseño, tokens]
---

# DESIGN: sistema de diseño

Cómo se ve la web de cobro y por qué. Las piezas concretas están en [COMPONENTES](COMPONENTES.md); la marca y la voz en [BRANDING_MANUAL](BRANDING_MANUAL.md); lo obligatorio en [REGLAS](REGLAS.md).

## 1. Idea central

**Un cielo azul con grano sobre el que flotan hojas blancas.**

- El **fondo** dice en qué momento está el cobro: color y textura, nunca figuras.
- La **hoja** blanca lleva los datos y los controles, en tinta negra.
- El **color fuerte** se reserva para el contexto: fondos, cabeceras de sección y tarjetas destacadas.

## 2. Principios

Ordenados por prioridad. Cuando dos chocan, gana el de arriba.

1. **Un vistazo basta.** El negocio cobra con prisa y con un cliente enfrente. El monto es lo más grande de la pantalla y cada pantalla tiene una sola acción principal.
2. **Nada decorativo que no informe.** Si una forma, línea o figura no dice algo, se quita. La personalidad la dan el color de fondo, el grano y la letra.
3. **Familiar desde la primera vez.** Teclado de calculadora, selector segmentado, barra de pestañas y botones como los de cualquier app bancaria. No se inventa una forma de interacción cuando ya existe una conocida.
4. **Lo mismo se ve igual.** Un control tiene una sola forma en toda la web. Un color significa lo mismo en todas las pantallas.
5. **Celular primero, escritorio recompuesto.** Se diseña en 390 px. En escritorio la pantalla se reorganiza para aprovechar el ancho; la columna del celular no se estira.

## 3. Tokens

Todos viven en `web/tokens.css`, el **único** archivo con colores literales. El revisor de diseño falla si aparece un color suelto en otro archivo.

### 3.1 Color base

| Token | Valor | Uso |
|---|---|---|
| `--negro` | `#000103` | Fondo de la app, barra superior, riel de escritorio |
| `--noche` | `#05063A` | Parte oscura de los degradados |
| `--cobalto` | `#0F1470` | Cuerpo de los degradados; color de las teclas de operación |
| `--indigo` | `#282E60` | Degradados de cobro en curso |
| `--azul` | `#007FC9` | Tono principal de los iconos; acento de Cobrar e Historial |
| `--cian` | `#1A9DD7` | Anillo de foco, cursor del importe, luces de los degradados |
| `--hielo` | `#CDFDFD` | Parte alta de `--cielo` |
| `--celeste` | `#A6DCF3` | Tono claro de los iconos |
| `--hoja` | `#FFFFFF` | Superficie de trabajo |
| `--niebla` | `#EDEEF5` | Botón secundario, contenedor del selector segmentado |
| `--tecla` | `#F6F7FA` | Campos, teclas y tarjetas de demo |
| `--linea` | `#E4E5EC` | Bordes finos, divisores, hover de controles claros |
| `--tinta` | `#0A0B12` | Texto principal y botón principal |
| `--gris` | `#5F606D` | Texto secundario y opciones no elegidas |
| `--carbon` | `#14151F` | Hover del botón principal; botones sobre negro |
| `--sobre-oscuro` / `--sobre-oscuro-2` | `#FFFFFF` / `#C9D3F0` | Texto principal y secundario sobre fondos oscuros |
| `--velo` | blanco al 12 % | Pastillas de aviso sobre degradado |

### 3.2 Acentos

Solo para teñir cabeceras de sección, tarjetas destacadas y el tono principal de los iconos. **Nunca** para texto ni para fondos de botón.

| Token | Valor | Sección |
|---|---|---|
| `--azul` | `#007FC9` | Cobrar, Historial e Inicio |
| `--cian` | `#1A9DD7` | Cuentas; recibo de pago |
| `--violeta` | `#6C3FD1` | Cupones |
| `--ambar` | `#F2A93B` | Premium |
| `--lavanda` | `#8F7CF0` | Asistente |

La sección elige su acento con `--acento` en `estilos.css` (`[data-demo="…"] { --acento: … }`). Sin sección, `--acento` es `--azul`.

### 3.3 Color con significado

| Token | Valor | Significa | Regla |
|---|---|---|---|
| `--recibido` | `#1D7A10` | Dinero que llegó | Solo para «Pagado» y montos recibidos |
| `--alerta` | `#B4232F` | Error o acción que deshace | Texto de error y de «Cancelar cobro» |
| `--aviso-fondo` / `--aviso-texto` | `#FFF3D6` / `#4A3500` | Advertencia que no es error | Sin conexión, monto distinto al pedido, WhatsApp que no llegó |

El estado **nunca** se comunica solo con color: siempre lleva texto (FE-05).

### 3.4 Alias que leen las pruebas

`--color-texto`, `--color-fondo`, `--color-superficie` y `--color-muted` apuntan a tokens base. Los lee la prueba de contraste; no se usan en estilos nuevos.

### 3.5 Letra

- Una sola familia: **Host Grotesk** (variable, 300 a 800), servida desde `web/fuentes/HostGrotesk.ttf` con su licencia OFL. La CSP no permite fuentes externas.
- Cifras tabulares en toda la web (`font-variant-numeric: tabular-nums`) para que los montos no salten.

| Token | Tamaño | Uso |
|---|---|---|
| `--t-xs` | 12 px | Etiquetas de pestañas, horas, ayudas |
| `--t-s` | 14 px | Texto secundario, botones secundarios, avisos |
| `--t-m` | 16 px | Texto base, campos, botón principal |
| `--t-l` | 20 px | Títulos de hoja y de estado |
| `--t-xl` | 28 px | Títulos de sección y de acceso |
| `--t-monto` | 52 px | Montos en celular |

En escritorio los montos crecen: 72 px en Cobrar y en el QR, hasta 112 px en «Pago recibido», hasta 96 px en el resumen de Inicio.

Pesos: 400 texto, 500 montos grandes, 600 títulos y botones, 700 marca y titulares en mayúsculas.

### 3.6 Espacio y medidas

| Token | Valor | | Token | Valor |
|---|---|---|---|---|
| `--e-1` | 4 px | | `--alto-control` | 52 px (botón y campo) |
| `--e-2` | 8 px | | `--alto-compacto` | 44 px (mínimo táctil) |
| `--e-3` | 12 px | | `--barra-alto` | 64 px (barra de pestañas) |
| `--e-4` | 16 px | | `--riel-ancho` | 96 px (riel de escritorio) |
| `--e-5` | 24 px | | | |
| `--e-6` | 32 px | | | |
| `--e-7` | 48 px | | | |

Fuera de esta escala no se usan medidas de espacio.

### 3.7 Radios

El radio dice qué tan grande es la pieza:

| Token | Valor | Pieza |
|---|---|---|
| `--r-segmento` | 10 px | Opción del selector segmentado, pastillas de aviso |
| `--r-control` | 14 px | Botones, campos, teclas, contenedores de control, mosaicos |
| `--r-tarjeta` | 22 px | Tarjeta destacada y tarjeta del QR |
| `--r-hoja` | 28 px | Hojas, paneles de escritorio, cabeceras de sección |

Los círculos (sellos de estado) son el único radio fuera de la tabla.

### 3.8 Sombras

La sombra solo marca lo que flota sobre otra superficie.

| Token | Uso |
|---|---|
| `--sombra-objeto` | Tarjeta del QR, sellos de estado y paneles de escritorio |
| `--sombra-flotante` | Menú Más, avisos de pagos anteriores, ficha de sección |
| `--sombra-segmento` | Opción elegida del selector segmentado |
| `--sombra-destacada` | Tarjeta destacada, junto con `--linea-destacada` |

Las listas se separan con espacio o con una línea, nunca con sombras.

### 3.9 Movimiento

- `--suave` (`cubic-bezier(0.2, 0.8, 0.2, 1)`) es la única curva para entradas.
- Solo se anima lo que responde a algo que pasó: el pago recibido (la vista crece de 0.9 a 1, la palomita se dibuja, el monto sube y la hoja entra desde abajo, todo en 600 a 700 ms), el cursor del importe y el indicador de carga.
- Los montos se animan sin partir su texto en dígitos: lectores de pantalla y pruebas leen la cifra completa.
- Con `prefers-reduced-motion: reduce`, nada se mueve.

## 4. Fondos

**Todos los fondos son degradados con grano.** No se usan franjas, retículas, cuadrículas, formas geométricas ni ilustraciones de fondo.

El grano (`--grano`) es un ruido fino que va encima de cada degradado.

| Token | Dónde | Cómo es |
|---|---|---|
| `--cielo` | Portada de acceso en celular, «Pago recibido», páginas aparte | Hielo arriba, azul, violeta difuso y negro abajo |
| `--abismo` | Resumen de Inicio | Noche arriba que se aclara hacia la hoja |
| `--aurora` | Fondo de escritorio | Noche y cobalto con luces cian y violeta |
| `--cobro-activo` | Generando QR y QR en pantalla (celular) | Índigo a cian |
| `--cobro-detenido` | QR vencido y error (celular) | Noche a índigo |

El texto blanco va siempre sobre la parte oscura de un degradado; el contraste se mide en el punto más claro que toca el texto (FE-09).

Hay dos degradados que dependen del acento de la sección y por eso se escriben en `estilos.css`: el de la **cabecera de sección** y las **luces** (`--luces`) de la tarjeta destacada. No se agregan otros.

## 5. Superficies

| Superficie | Fondo | Cuándo |
|---|---|---|
| Fondo de vista | Un degradado de la sección 4 | Siempre detrás de todo |
| Hoja | `--hoja` | Datos y controles. En celular sube desde abajo con radio superior; en escritorio es un panel con radio completo |
| Tarjeta destacada | `--hoja` con `--luces` | El dato clave de la vista. Ver [COMPONENTES](COMPONENTES.md#tarjeta-destacada) |
| Tarjeta normal | `--tecla` | Información secundaria dentro de una hoja |
| Control | `--tecla` o `--niebla` | Campos, teclas y botones secundarios |

Nunca se pone una caja dentro de otra caja del mismo color.

## 6. Composición

### Puntos de corte

| Ancho | Nombre | Qué cambia |
|---|---|---|
| 320 a 1023 px | Celular | Una columna, barra de pestañas abajo, hojas que suben desde abajo |
| 320 a 1023 px y alto ≤ 700 px | Celular bajo | Se ocultan el título y el rótulo de Cobrar; la duración sigue en dos filas y se achican el importe y los espacios; teclas de 44 px. Las seis duraciones y «Monto libre» se ven sin desplazar (prueba `test_pantallas_bajas.py`) |
| Desde 1024 px | Escritorio | Riel a la izquierda, fondo `--aurora`, paneles centrados y pantallas recompuestas |

### Celular

- La barra superior negra con la marca, el negocio y el selector de idioma.
- El contenido ocupa el ancho. La hoja empieza con radio superior de 28 px.
- La barra de pestañas se oculta mientras hay un cobro en curso: la pantalla es del cobro.

### Escritorio

La pantalla se recompone; no se estira la columna del celular (FE-20). La composición de cada vista está en [PANTALLAS](PANTALLAS.md). En resumen:

- **Cobrar:** una hoja de hasta 980 px en dos columnas: datos e importe a la izquierda, teclado y acciones a la derecha.
- **QR, vencido y error:** la tarjeta del QR o el sello de estado junto a la hoja de detalle.
- **Pago recibido:** la celebración sobre `--cielo` y el recibo como tarjeta a la derecha.
- **Secciones:** cabecera de color y hoja de hasta 1040 px con tarjetas en dos columnas.
- **Inicio:** resumen sobre `--abismo` a la izquierda y actividad en hoja a la derecha.

## 7. Accesibilidad visual

- Contraste mínimo de 4.5:1 en texto y 3:1 en texto grande e iconos que informan. El revisor de diseño comprueba los pares de tokens principales.
- El foco de teclado es un anillo de 3 px `--cian` con separación de 2 px, en todo lo que se enfoca.
- Toda zona táctil mide 44 px o más.
- Detalle completo y pendientes en [web/ACCESIBILIDAD.md](../../web/ACCESIBILIDAD.md).
