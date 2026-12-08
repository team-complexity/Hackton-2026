# Sistema visual

Idea central: **un cielo azul con grano sobre el que flotan hojas blancas.** El color vive en las zonas de contexto (portada, resumen, tarjeta del QR, pago recibido). Los datos y los controles van sobre blanco, en negro.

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

Los colores literales solo se escriben en `tokens.css`.

Degradados con nombre, y no se inventan otros:

| Token | Dónde |
|---|---|
| `--cielo` | Portada en celular y «Pago recibido» |
| `--abismo` | Resumen de Inicio: noche arriba, claro al llegar a la hoja |
| `--plastico` | Tarjeta del QR |
| `--mesa` | Fondo de escritorio en Acceso, Cobrar y QR: franjas diagonales y retícula |
| `--penumbra` | Sobre `--mesa`, para que el titular se lea |

## Letra

- Una sola familia: **Host Grotesk** (variable, licencia OFL, aprobada), servida desde `web/fuentes/` con su `OFL.txt` porque la CSP no permite fuentes externas.
- Montos: cifras tabulares, de `--t-monto` (52 px) en adelante.
- Escala: 12, 14, 16, 20, 28 y 52 px; los montos de escritorio llegan a 120 px.
- Mayúscula solo inicial. Única excepción, tomada de la referencia: el titular de portada y «Pago recibido» van en mayúsculas.

## Forma

El radio indica jerarquía: tecla 12, mosaico 14, tarjeta 22, hoja 28, pastilla (acciones y filtros).

Sombra solo en lo que flota: la tarjeta del QR y el muelle. Las listas se separan con espacio o una línea, no con cajas.

## Textura y movimiento

- Grano (`--grano`) en todos los degradados; rejilla fina (`--rejilla`) solo en la parte oscura de la portada.
- En «Pago recibido»: la vista crece hasta su tamaño, la palomita se dibuja, el monto sube y la hoja entra desde abajo.
- Los montos se animan sin partir su texto en dígitos: lectores de pantalla y pruebas leen la cifra tal cual.
- El cursor del importe parpadea mientras se teclea.
- Con `prefers-reduced-motion`, nada se mueve.

## Piezas

| Pieza | Regla |
|---|---|
| Hoja | Blanca, radio superior de 28 px, sobre negro o degradado |
| Mosaico de acción | Icono en cuadro negro arriba, nombre abajo. Máximo 4 |
| Fila de movimiento | Icono, concepto y hora a la izquierda; monto y estado a la derecha |
| Botón principal | Pastilla negra, 52 px. Uno por pantalla |
| Muelle | Navegación flotante inferior, solo en celular. Se desplaza de lado y se oculta mientras hay un cobro en curso |
| Riel | Navegación lateral negra, desde 1024 px |
| Tarjeta de cobro | Vertical, «Pago Fácil» y la marca arriba, «CoDi» abajo. Solo con un cobro real lleva su QR, negro sobre blanco; si no, la composición de cobro. Vencida: en grises y sin QR |

El piloto dibujaba además buscador, periodos (Hoy, Semana, Mes) y tarjetas de cobros en Inicio. No están en la web porque todavía no hay datos que los alimenten (FE-21).

## Composición de cobro

Ocupa el lugar del QR siempre que no hay uno real (NN-01): marcos de enfoque concéntricos que se desvanecen y, al centro, el rombo de la marca. No tiene módulos, cuadrícula ni esquinas de posición, para que nadie la confunda con un código.

## Marca

Marca propia provisional: las esquinas de un lector de QR con un rombo al centro. No se copia el logotipo ni las ilustraciones de las referencias. La marca final se decide aparte (#21).
