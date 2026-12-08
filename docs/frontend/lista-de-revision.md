# Lista de revisión antes de entregar una pantalla

Resume el [sistema visual](sistema-visual.md) y las [reglas](reglas.md). Se marca con las capturas a la vista.

## No negociable
- [ ] Ningún QR a la vista que no sea el de un cobro real (NN-01).

## Apariencia
- [ ] Colores, radios, sombras y degradados salen de `tokens.css`.
- [ ] Una sola acción principal.
- [ ] El monto domina en cobrar, QR y pago recibido.
- [ ] Sin cajas dentro de cajas ni encabezados repetidos.

## Medidas
- [ ] 320, 390 y 1440 px sin desplazamiento horizontal ni texto cortado.
- [ ] En 390×844, Cobrar cabe completo.
- [ ] Zonas táctiles de 44 px.
- [ ] En escritorio la composición es propia.

## Estados y acceso
- [ ] Carga, vacío, error, sin conexión y sin sesión.
- [ ] QR vencido y pago tardío.
- [ ] Teclado, foco visible, nombres accesibles y movimiento reducido.
- [ ] Consola sin errores.

## Textos y datos
- [ ] Español de México, sin palabras internas ni números de issue.
- [ ] Los datos de ejemplo dicen que son de ejemplo.

## Documentación
- [ ] Si cambió un token, una pieza o una regla, su documento cambió en el mismo pull request.
