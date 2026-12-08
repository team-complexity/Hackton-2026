# Reglas de frontend

## NO NEGOCIABLE

### NN-01 Solo se muestra un QR si es real

- Un QR en pantalla es **siempre** el de un cobro real, el que entrega el servidor (`qr_imagen`).
- **Está prohibido** cualquier QR ilustrativo, de ejemplo, de relleno, borroso, atenuado o dibujado a mano, y también poner un QR real como ilustración.
- Aplica a todo: pantallas, vistas previas, portadas, estados vencidos, prototipos, datos de prueba que se vean, capturas, documentación y material de presentación.
- Cuando no hay un QR real que mostrar, no se dibuja un sustituto: la vista muestra el fondo del estado y, si hace falta, un icono propio (ver [sistema visual](sistema-visual.md#piezas)).
- No admite excepciones por tarea, plazo ni demostración.

*Por qué:* quien ve un QR intenta pagarlo. Uno falso confunde al negocio y a su cliente.

## Diseño

- **FE-01** Todo color, radio, espacio y sombra sale de `tokens.css`.
- **FE-02** Una acción principal por pantalla.
- **FE-03** El monto es el elemento de texto más grande en cobrar, QR y pago recibido.
- **FE-04** El QR real (NN-01) va negro sobre blanco, con margen, y la pantalla dice que se paga en la app del banco, opción CoDi (constitución, VII).
- **FE-05** El estado nunca se comunica solo con color.
- **FE-20** En escritorio la pantalla se recompone: Inicio en dos columnas, Cobrar con vista previa de la tarjeta, QR con tarjeta y datos lado a lado.
- **FE-21** Todo control visible hace algo. Lo que no existe en el producto no se dibuja como si existiera.

## Medidas y acceso

- **FE-06** Funciona desde 320 px sin desplazamiento horizontal. Se revisa en 320, 390 y 1440 px.
- **FE-07** En 390×844, el teclado de cobro y su botón caben sin desplazar.
- **FE-08** Zonas táctiles de 44 px o más.
- **FE-09** Contraste de 4.5:1 en texto y 3:1 en texto grande. Sobre degradado se mide en su punto más claro.
- **FE-10** Se usa con teclado, con foco visible y nombres accesibles.

## Estados

- **FE-11** Cada pantalla define carga, vacío, error, sin conexión y sin sesión. La tabla está en [web/ESTADOS.md](../../web/ESTADOS.md).

## Textos

- **FE-12** Español de México, para el dueño del negocio. Los errores dicen qué pasó y qué hacer.
- **FE-13** Nada interno a la vista: números de issue, nombres de spec o palabras como «mock».
- **FE-14** Los datos de ejemplo se marcan como ejemplo. No se presentan funciones que no existen como si funcionaran.

## Código

- **FE-15** HTML, CSS y JavaScript sin framework, con nombres en español (constitución).
- **FE-16** La CSP se mantiene en `default-src 'self'`: fuentes, iconos e imágenes viven en `web/`.
- **FE-17** Los atributos `data-prueba` no se renombran sin actualizar sus pruebas.
- **FE-18** Todo archivo nuevo que la web necesite sin conexión se agrega a `ARCHIVOS` en `sw.js` y a `_ARCHIVOS_CACHE` en su prueba. El nombre del caché lo fija la spec 005.
- **FE-19** La web no decide si un cobro está pagado (constitución, I).
