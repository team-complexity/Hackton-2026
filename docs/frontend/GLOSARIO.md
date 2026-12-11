---
tipo: referencia
estado: vivo
actualizado: 2026-12-09
etiquetas: [frontend, glosario]
---

# GLOSARIO

Términos del sistema de diseño y cómo se llaman en el código.

| Término | Significa | En el código |
|---|---|---|
| Acento | Color que identifica a una sección | `--acento` |
| Aurora | Degradado de fondo del escritorio | `--aurora` |
| Abismo | Degradado del resumen de Inicio | `--abismo` |
| Barra de pestañas | Navegación inferior del celular | `#navegacion-panel`, `.elemento-navegacion` |
| Barra superior | Franja negra con marca, negocio y selector de idioma | `.barra-superior` |
| Selector de idioma | Botones «ES» y «EN» | `.idiomas`, `montar_selector` |
| Cabecera de sección | Franja de color con icono y título de una sección | `.cabecera-seccion` |
| Cielo | Degradado de la portada, del pago recibido y de las páginas aparte | `--cielo` |
| Cobro activo / detenido | Degradados de fondo con un cobro en curso / vencido o con error | `--cobro-activo`, `--cobro-detenido` |
| Control | Botón, campo, tecla, selector o casilla | `--r-control`, `--alto-control` |
| Avisar también por WhatsApp | Casilla marcada al abrir el formulario de un cobro al celular | `.casilla-whatsapp`, `data-prueba="avisar-whatsapp"` |
| Aviso por WhatsApp | Estado del mensaje del cobro o su enlace en la espera | `data-prueba="aviso-whatsapp"`, `whatsapp.aviso` |
| Confirmación por WhatsApp | Estado del mensaje de pago al cliente en el recibo | `data-prueba="confirmacion-whatsapp"`, `whatsapp.confirmacion` |
| `data-prueba` | Atributo que las pruebas usan para encontrar elementos; no se renombra sin cambiar la prueba | `data-prueba="…"` |
| Demo | Vista o dato de ejemplo, sin efecto real | `vista-demo`, `.etiqueta-demo` |
| Ficha de sección | Cuadro blanco con el icono de la sección | `.ficha-seccion` |
| Grano | Ruido fino sobre cada degradado | `--grano` |
| Hoja | Superficie blanca de datos y controles | `.hoja`, `--hoja` |
| Historial real | Cobros del negocio y corte del día, con datos del servidor (spec 006, #39) | `vista-historial`, `web/js/historial.js` |
| Importe | Zona de Cobrar que muestra la expresión y el monto tecleado | `.importe`, `data-prueba="monto"` |
| Luces | Degradados difusos teñidos por el acento | `--luces` |
| Más | Pestaña que abre el menú con las demás secciones | `data-prueba="panel-mas"`, `#mas-secciones` |
| Mosaico | Acceso directo grande de Inicio | `.mosaico` |
| Página de texto largo | Página aparte con el título sobre `--cielo` y el texto sobre negro, como la política de privacidad | `.pagina-texto` |
| NN | Regla no negociable | `NN-01`, `NN-02` |
| FE | Regla de frontend | `FE-nn` |
| DF | Decisión de frontend registrada | `DF-nn` |
| Riel | Navegación lateral del escritorio | `.barra-lateral` (desde 1024 px) |
| Sello de estado | Círculo blanco con el icono del estado del cobro | `.sello-estado` |
| Sello de pago | Círculo blanco con la palomita | `.sello-pago`, `data-prueba="palomita-pago"` |
| Selector segmentado | Grupo de opciones en un contenedor | `.selector-duracion`, `.demo-filtros` |
| Tarjeta del QR | Cuadro blanco que contiene el QR real | `.tarjeta-qr` |
| Tarjeta destacada | Tarjeta con luces de color para el dato clave | `.destacada` |
| Tono | Papel de un trazo dentro de un icono | `t-m`, `t-l`, `t-k`, `t-w`, `t-g` |
| Vista | Cada pantalla de la app dentro de `#vistas` | `data-prueba="vista-…"` |
