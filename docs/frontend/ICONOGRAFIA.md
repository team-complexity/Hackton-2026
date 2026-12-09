---
tipo: iconografia
estado: aprobado
actualizado: 2026-12-08
etiquetas: [frontend, iconos]
---

# ICONOGRAFIA: iconos propios

Todos los iconos de la web son **dibujos propios** de PAGO FÁCIL, en un solo catálogo: `web/js/iconos.js`. No se usan paquetes de iconos de terceros, emojis como iconos ni imágenes sueltas. Si falta un icono, se dibuja en el catálogo.

## 1. Estilo

- Retícula de **24 × 24**. Ningún punto sale de ella.
- Formas **rellenas y redondeadas**: cada relleno lleva un trazo fino del mismo color con uniones redondas, para que ninguna esquina quede filosa.
- Un objeto se arma con dos o tres masas de color: una principal, una clara y un detalle en tinta o un corte blanco.
- Los glifos de utilidad (salir, atrás, cerrar) son líneas de 2 px en el color del texto.

## 2. Tonos

Cada trazo del catálogo lleva un tono. El color de cada tono lo pone `web/estilos.css`; el catálogo no tiene colores.

| Tono | Uso | Color |
|---|---|---|
| `m` | Masa principal | `--azul`, o `--acento` de la sección en fichas y tarjetas destacadas |
| `d` | Sombra o fondo del objeto | `--cobalto` |
| `l` | Parte clara | `--celeste` |
| `k` | Detalle en tinta | `--tinta`; blanco (`--hoja`) en la barra superior y en el riel |
| `w` | Corte blanco dentro de una forma | `--hoja` |
| `g` | Glifo de un color | Color del texto (`currentColor`) |
| `sm`, `sk`, `sw` | Línea de 2.2 en el color de `m`, `k` o `w` | — |

### Versión de un color

`icono(nombre, { uno: true })` hace que todos los tonos tomen el color del texto, y la parte clara baja al 35 %. Se usa dentro de botones («Descargar QR») para que el icono siga al texto en todos sus estados.

## 3. Tamaños

| Tamaño | Dónde |
|---|---|
| 18 a 20 px | Dentro de botones y del grupo de ajustes |
| 24 px | Navegación (barra de pestañas y riel) |
| 28 px | Mosaicos de Inicio |
| 32 a 40 px | Ficha de la cabecera de sección |
| 36 px | Filas de movimiento y tarjetas |
| 44 a 64 px | Sellos de estado y tarjetas destacadas |

## 4. Accesibilidad

- Todos los iconos son **decorativos**: llevan `aria-hidden="true"` y `focusable="false"`. El nombre lo da el texto que va al lado.
- Nunca un icono solo como botón sin texto visible o sin `aria-label`.
- Nunca un `<title>` dentro del SVG.
- El icono no es el único portador de un estado: «Pagado» y «Pendiente» van escritos junto a su icono.

## 5. Cómo se usan

- **En HTML:** `<svg data-icono="nombre"></svg>`. `pintar_iconos()` los llena al arrancar la app.
- **En JavaScript:** `icono("nombre")` devuelve el `<svg>` listo; `icono("nombre", { clase, uno })` acepta clase extra y versión de un color.
- Los trazos se crean como `<path>` dentro del SVG. No se usa `<use>` porque la CSP (`default-src 'self'`) no deja llegar los estilos al clon del símbolo.

## 6. Catálogo

| Nombre | Familia | Qué muestra | Se usa en |
|---|---|---|---|
| `inicio` | navegación | Casa | Pestaña Inicio |
| `cobrar` | navegación | Cuadro con el rombo de la marca | Pestaña Cobrar, mosaico, plan actual |
| `historial` | navegación | Reloj | Pestaña Historial, mosaico, corte del día |
| `mas` | navegación | Cuatro cuadros | Pestaña Más |
| `cuentas` | navegación | Edificio de banco | Cuentas |
| `cupones` | navegación | Boleto con corte | Cupones |
| `premium` | navegación | Corona | Premium |
| `asistente` | navegación | Globo de diálogo | Asistente |
| `celular` | cobro | Teléfono con el rombo en pantalla | Reservado para el cobro al celular |
| `descargar` | cobro | Flecha hacia una bandeja | «Descargar QR» |
| `recibido` | cobro | Flecha que entra | Movimientos pagados |
| `espera` | estado | Reloj de arena | Movimientos pendientes, QR vencido |
| `alerta` | estado | Triángulo con exclamación | Error del cobro |
| `campana` | estado | Campana | Grupo «Avisos» |
| `salir` | glifo | Puerta con flecha | «Cerrar sesión» |
| `atras` | glifo | Flecha a la izquierda | Reservado |
| `cerrar` | glifo | Equis | Reservado |

## 7. Cómo se agrega un icono

1. Confirma que ninguno del catálogo sirve con otro nombre.
2. Dibújalo en la retícula de 24 con los tonos de la tabla. Una idea por icono; dos iconos que pueden salir juntos no se parecen.
3. Agrégalo a `CATALOGO` en `web/js/iconos.js` con su `familia`.
4. Agrégalo a la tabla del catálogo de este documento.
5. Corre las pruebas: `web/tests/test_iconos.py` falla si un nombre usado no existe, si un tono es desconocido, si un punto sale de la retícula o si aparece un paquete de iconos de terceros.
