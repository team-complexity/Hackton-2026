---
tipo: marca
estado: aprobado
actualizado: 2026-12-08
etiquetas: [frontend, marca, voz, textos]
---

# BRANDING_MANUAL: manual de marca

Cómo se presenta PAGO FÁCIL: su nombre, su marca gráfica, sus colores y cómo habla. Los tokens exactos viven en [DESIGN](DESIGN.md).

## 1. Qué es la marca

PAGO FÁCIL es la herramienta con la que un negocio pequeño cobra con QR CoDi **sin comisión**, desde su celular, y oye cuando el dinero llega.

- **Para quién:** el dueño o la persona que atiende un mostrador, con prisa, con un cliente enfrente y sin capacitación.
- **Qué promete:** cobrar en segundos y saber al instante que el pago llegó.
- **Cómo se siente:** confiable como una app bancaria, simple como una calculadora.

## 2. Nombre

| Caso | Se escribe | Ejemplo |
|---|---|---|
| Marca, títulos y la barra superior | **PAGO FÁCIL**, en mayúsculas y con acento | `<h1>PAGO FÁCIL</h1>` |
| Dentro de una oración | PAGO FÁCIL | «Instala PAGO FÁCIL en tu celular» |
| Archivos, rutas y código | `pago-facil`, `pago_facil` | `pago-listo.html` |

No se abrevia («PF»), no se traduce y no se le agregan palabras («PAGO FÁCIL App»).

## 3. Marca gráfica

> [!note] Provisional
> Es la marca vigente para la demo. La definitiva se decide en el issue #21; hasta entonces esta es la única que se usa.

### Construcción

Retícula de 64 × 64:

- **Cuatro esquinas** de un lector de QR: trazos de 4 unidades de grosor, brazos de 18, separados 4 del borde.
- **Un rombo** al centro: cuadrado de 30 unidades de diagonal, girado 45°, relleno.

La marca dice «se cobra con QR» sin dibujar un QR (ver `NN-01` en [REGLAS](REGLAS.md)).

El SVG oficial está en `web/index.html` (barra superior y riel) y en las páginas aparte. Se copia tal cual; no se redibuja.

### Color

| Fondo | Marca |
|---|---|
| Negro, noche o cualquier degradado oscuro | Blanco (`--sobre-oscuro`) |
| Blanco o la parte clara de `--cielo` | Negro (`--negro`) |

La marca toma el color del texto (`currentColor`). Va siempre en un solo color.

### Tamaño y espacio

- Tamaño mínimo: 24 px. En el riel de escritorio y en las páginas aparte, 32 px.
- Espacio libre alrededor: un cuarto de su ancho.
- Junto al nombre: marca a la izquierda, 8 px de separación, nombre en Host Grotesk 700.

### Prohibido

- Rotarla, deformarla, recortarla o cambiar sus proporciones.
- Rellenarla con degradado, sombra, contorno o brillo.
- Ponerla dentro de un QR o hacer que parezca uno.
- Usarla como botón o como icono de navegación.
- Combinarla con otro logotipo.

### Iconos de instalación

En `web/iconos/`: 180, 192 y 512 px (marca blanca sobre el degradado de marca: hielo, cobalto y negro), 512 px enmascarable con margen de seguridad, e insignia de 96 px (blanca sobre transparente) para las notificaciones. Si cambia la marca, se regeneran todos.

## 4. Color de marca

| Papel | Tokens | Uso |
|---|---|---|
| Base | `--negro`, `--noche`, `--cobalto` | Barras, riel y la parte oscura de los degradados |
| Luz | `--azul`, `--cian`, `--hielo` | Brillos de los degradados, foco e iconos |
| Superficie | `--hoja`, `--tinta` | Hojas blancas con texto negro |
| Acentos de sección | `--violeta`, `--ambar`, `--lavanda` | Solo cabeceras, tarjetas destacadas e iconos ([DESIGN §3.2](DESIGN.md#32-acentos)) |

El verde (`--recibido`) y el rojo (`--alerta`) no son colores de marca: significan «dinero que llegó» y «error». No se usan para decorar.

## 5. Tipografía de marca

**Host Grotesk** es la única familia. Las mayúsculas se reservan para tres lugares:

1. El nombre: PAGO FÁCIL.
2. El titular de la portada de acceso: «COBRA CON QR. SIN COMISIÓN.».
3. El título de «PAGO RECIBIDO».

En todo lo demás va mayúscula solo al inicio de la frase y en nombres propios.

## 6. Voz

PAGO FÁCIL habla como alguien de confianza que sabe de cobros y no presume.

| Es | No es |
|---|---|
| Claro: una idea por frase | Técnico: «transacción», «endpoint», «token» |
| Directo: dice qué hacer | Vago: «algo salió mal» |
| Cercano: de **tú**, español de México | Formal: de usted, o con regionalismos de otro país |
| Tranquilo: el dinero es serio | Gracioso o con signos de exclamación de más |

### Tono según el momento

| Momento | Tono | Ejemplo en la web |
|---|---|---|
| Portada | Promesa corta | «Cobra con QR. Sin comisión.» |
| Indicación | Instrucción concreta | «Escanéalo desde la app de tu banco, en la opción CoDi» |
| Espera | Calma, sin presionar | «Si el cliente ya pagó, aquí te avisamos» |
| Éxito | Celebra el hecho, no a la persona | «Pago recibido» |
| Error | Qué pasó y qué hacer | «Sin conexión: no se puede cobrar. Revisa tu internet.» |
| Demostración | Honesto sobre lo que es | «Vista demo · Datos ficticios; no modifica cobros ni información real.» |

## 7. Reglas de escritura

- **Botones:** verbo en infinitivo o acción corta que dice exactamente qué pasa: «Cobrar», «Nuevo cobro», «Cancelar cobro», «Enviar al celular», «Descargar QR». Sin flecha ni signos al final.
- **La misma acción se llama igual en todo el flujo.** Si el botón dice «Cobrar», el título de la hoja dice «Cobrar».
- **Errores:** primero qué pasó y después qué hacer. Nunca culpan al usuario ni muestran códigos.
- **Siempre se dice dónde se paga:** el cliente paga en la app de su banco, en la opción CoDi; la cámara del teléfono no paga el QR (constitución, VII).
- **Sin palabras internas:** nada de números de issue, nombres de spec, «mock», «demo (#118)» ni nombres de variables (FE-13).
- **Lo de ejemplo dice que es de ejemplo:** «(ejemplo)», «ficticio», «demo» (FE-14).

### Formatos

| Dato | Formato | Ejemplo |
|---|---|---|
| Monto | Signo de pesos, punto decimal y dos decimales | `$85.00` |
| Hora | 24 horas, `hh:mm` | `10:45` |
| Tiempo restante | `m:ss` | `9:57` |
| Duración del QR | Número y unidad corta | `6 min`, `1 h`, `24 h`, `Sin vencimiento` |

## 8. Vocabulario

| Se dice | No se dice |
|---|---|
| cobro, cobrar | transacción, cargo, orden |
| pago recibido | pago exitoso, transacción aprobada |
| QR | código, código QR (salvo en nombres accesibles) |
| app de tu banco | aplicación bancaria |
| negocio | comercio, merchant, usuario |
| cliente | comprador, pagador |
| vence en | expira en, TTL |
| Salir | Cerrar sesión, Logout |
| Avisos | Notificaciones push |
