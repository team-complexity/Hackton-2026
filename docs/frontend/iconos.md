# Iconos propios

Todos los iconos de la web son dibujos propios en `web/js/iconos.js`. No se usan paquetes de iconos de terceros; `web/tests/test_iconos.py` lo revisa.

## Cómo se dibujan

- Retícula de 24 × 24. Formas rellenas y redondeadas, sin contornos finos.
- Cada trazo lleva un tono. El color de cada tono lo pone `estilos.css`, nunca el catálogo:

| Tono | Uso | Color |
|---|---|---|
| `m` | Forma principal | `--azul` |
| `d` | Sombra o fondo | `--cobalto` |
| `l` | Parte clara | `--celeste` |
| `k` | Tinta; blanca sobre el riel y la barra superior | `--tinta` |
| `w` | Corte blanco dentro de una forma | `--hoja` |
| `g` | Glifo de un color (salir, atrás, cerrar) | color del texto |
| `sm`, `sk`, `sw` | Línea de 2.2 en el tono `m`, `k` o `w` | — |

- Con `icono(nombre, { uno: true })` todos los tonos toman el color del texto; sirve dentro de botones.
- En la barra de pestañas, la sección activa va a color y las demás en gris.
- Los iconos son decorativos: llevan `aria-hidden="true"` y `focusable="false"`. El nombre lo da el texto de al lado.

## Cómo se usan

- En HTML: `<svg data-icono="nombre"></svg>`. `pintar_iconos()` los llena al arrancar.
- En JS: `icono("nombre")` devuelve el `<svg>`.
- Las pruebas fallan si se usa un nombre que no está en el catálogo o un trazo sale de la retícula.

## Catálogo

| Nombre | Familia | Qué muestra |
|---|---|---|
| `inicio` | navegación | Casa |
| `cobrar` | navegación | Cuadro con el rombo de la marca |
| `historial` | navegación | Reloj |
| `mas` | navegación | Cuatro cuadros |
| `cuentas` | navegación | Edificio de banco |
| `cupones` | navegación | Boleto con corte |
| `premium` | navegación | Corona |
| `asistente` | navegación | Globo de diálogo |
| `celular` | cobro | Teléfono con el rombo en pantalla |
| `descargar` | cobro | Flecha hacia una bandeja |
| `recibido` | cobro | Flecha que entra |
| `espera` | estado | Reloj de arena |
| `alerta` | estado | Triángulo con signo de exclamación |
| `campana` | estado | Campana de avisos |
| `salir` | glifo | Puerta con flecha |
| `atras` | glifo | Flecha a la izquierda |
| `cerrar` | glifo | Equis |

Para agregar uno: dibújalo en la retícula de 24, usa solo los tonos de la tabla, agrégalo al catálogo y a esta tabla.
