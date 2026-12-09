# Sistema visual

Idea central: **un cielo azul con grano sobre el que flotan hojas blancas.** El color y la textura del fondo dicen en qué momento está el cobro; no se agregan figuras decorativas. Los datos y los controles van sobre blanco, en negro.

## Color

| Token | Valor | Uso |
|---|---|---|
| `--negro` | `#000103` | Barras, riel de escritorio, fondo detrás de hojas |
| `--noche` / `--cobalto` | `#05063A` / `#0F1470` | Cuerpo de los degradados |
| `--azul` / `--cian` | `#007FC9` / `#1A9DD7` | Luz de los degradados; `--cian` es el foco de teclado |
| `--hielo` | `#CDFDFD` | Parte alta del cielo |
| `--hoja` | `#FFFFFF` | Superficie de trabajo |
| `--niebla` / `--tecla` | `#EDEEF5` / `#F6F7FA` | Bandas agrupadoras y teclas |
| `--tinta` / `--gris` | `#0A0B12` / `#5F606D` | Texto principal y secundario |
| `--recibido` | `#1D7A10` | Solo para dinero que llegó |
| `--alerta` | `#B4232F` | Cancelar y errores |

| `--violeta` / `--lavanda` / `--ambar` | `#6C3FD1` / `#8F7CF0` / `#F2A93B` | Acentos de sección y luces de la tarjeta destacada |

Los colores literales solo se escriben en `tokens.css`.

Todos los fondos son degradados con grano. No se usan franjas, retículas ni figuras de fondo.

Degradados con nombre, y no se inventan otros:

| Token | Dónde |
|---|---|
| `--cielo` | Portada en celular y «Pago recibido» |
| `--abismo` | Resumen de Inicio: noche arriba, claro al llegar a la hoja |
| `--aurora` | Fondo de escritorio: noche y cobalto con luces cian y violeta |

Fondos por estado del cobro: Generando y QR, de índigo a cian; vencido y error, de noche a índigo; pago recibido, `--cielo`.

## Letra

- Una sola familia: **Host Grotesk** (variable, licencia OFL, aprobada), servida desde `web/fuentes/` con su `OFL.txt` porque la CSP no permite fuentes externas.
- Montos: cifras tabulares, de `--t-monto` (52 px) en adelante.
- Escala: 12, 14, 16, 20, 28 y 52 px; los montos de escritorio llegan a 120 px.
- Mayúscula solo inicial. Única excepción, tomada de la referencia: el titular de portada y «Pago recibido» van en mayúsculas.

## Forma

Todos los controles comparten forma: radio `--r-control` (14 px), alto `--alto-control` (52 px) o `--alto-compacto` (44 px), sin borde y con relleno.

| Control | Relleno | Texto |
|---|---|---|
| Principal (uno por pantalla) | `--tinta` | blanco |
| Secundario | `--niebla` | `--tinta` |
| Peligro (Cancelar) | `--niebla` | `--alerta` |
| Campo | `--tecla`; al enfocar, blanco con borde `--tinta` | `--tinta` |
| Tecla | `--tecla`; operaciones en `--niebla` | `--tinta` / `--cobalto` |
| Selector segmentado | contenedor `--niebla`, opción elegida blanca con `--sombra-segmento` | `--gris` / `--tinta` |

Otros radios: segmento 10, tarjeta 22, hoja 28. Sombra solo en lo que flota: la tarjeta del QR, los paneles de escritorio y el menú Más.

## Textura y movimiento

- Grano (`--grano`) en todos los degradados.
- En «Pago recibido»: la vista crece hasta su tamaño, la palomita se dibuja, el monto sube y la hoja entra desde abajo.
- Los montos se animan sin partir su texto en dígitos: lectores de pantalla y pruebas leen la cifra tal cual.
- El cursor del importe parpadea mientras se teclea.
- Con `prefers-reduced-motion`, nada se mueve.

## Piezas

| Pieza | Regla |
|---|---|
| Hoja | Blanca, radio superior de 28 px, sobre negro o degradado |
| Tarjeta destacada (`.destacada`) | La cifra o el dato clave de la vista: blanca con luces difusas de `--acento`, cian y ámbar, línea fina y sombra. Importe de Cobrar, mosaicos de Inicio y la primera tarjeta de cada sección. Una o dos por vista |
| Cabecera de sección | Degradado noche a cobalto con la luz del acento de la sección, ficha blanca con su icono, título y aviso de demo. La hoja de la sección sube sobre ella |
| Cobrar | Selector segmentado de duración, concepto, importe, teclado; abajo Cobrar a lo ancho y debajo Enviar al celular y Monto libre |
| Tarjeta del QR | Cuadro blanco que solo contiene el QR real del servidor (NN-01). Sin QR no hay tarjeta |
| Sello de estado | Icono del estado en un círculo blanco sobre el fondo: espera (vencido), alerta (error), palomita (pago recibido) |
| Mosaico de acción | Icono arriba, nombre abajo. Máximo 4 |
| Fila de movimiento | Icono, concepto y hora a la izquierda; monto y estado a la derecha |
| Barra de pestañas | Celular: Inicio, Cobrar, Historial y Más. Más abre un menú con Cuentas, Cupones, Premium y Asistente; Escape o tocar fuera lo cierra. Se oculta mientras hay un cobro en curso |
| Riel | Navegación lateral negra con todas las secciones, desde 1024 px |

## Acento por sección

`--acento` tiñe la cabecera, la ficha y las tarjetas destacadas de cada sección: Cobrar e Historial `--azul`, Cuentas `--cian`, Cupones `--violeta`, Premium `--ambar`, Asistente `--lavanda`.

## Escritorio

Desde 1024 px el contenido se reorganiza sobre `--aurora`; no se estira la columna del celular.

- Cobrar: una hoja de dos columnas. A la izquierda duración, concepto e importe destacado; a la derecha el teclado y las acciones.
- QR, vencido y error: la tarjeta del QR o el sello de estado junto a la hoja de detalle.
- Pago recibido: la celebración sobre `--cielo` y el recibo como tarjeta a la derecha.
- Secciones: cabecera de color y hoja de hasta 1040 px con las tarjetas en dos columnas.

El piloto dibujaba además buscador, periodos (Hoy, Semana, Mes) y tarjetas de cobros en Inicio. No están en la web porque todavía no hay datos que los alimenten (FE-21).

## Iconos

Dibujos propios en `web/js/iconos.js`; reglas y catálogo en [iconos.md](iconos.md).

## Marca

Marca propia provisional: las esquinas de un lector de QR con un rombo al centro. No se copia el logotipo ni las ilustraciones de las referencias. La marca final se decide aparte (#21).
