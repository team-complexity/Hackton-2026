---
tipo: checklist
estado: aprobado
actualizado: 2026-12-09
etiquetas: [frontend, revisión, calidad]
---

# LISTA_DE_REVISION: antes de entregar una pantalla

Resume [REGLAS](REGLAS.md), [DESIGN](DESIGN.md) y [COMPONENTES](COMPONENTES.md). Se marca con las capturas de 320, 390 y 1440 px a la vista. Un «no» se corrige antes de entregar.

Lo que no aplica a la pantalla se marca «no aplica» con su motivo; no se borra.

## No negociable
- [ ] Ningún QR a la vista que no sea el de un cobro real, tampoco en capturas ni en datos de prueba (NN-01).
- [ ] Ningún texto escrito a mano: todo texto nuevo lleva `data-i18n` o pasa por `poner`, `atributo` o `t`, y tiene su inglés. `test_textos_traducidos.py` en verde (NN-02).

## Fondos y color
- [ ] Los fondos son degradados con nombre y con grano; no hay franjas, retículas ni figuras (FE-22).
- [ ] Colores, radios, sombras y degradados salen de `tokens.css` (FE-01).
- [ ] La sección usa su acento y solo ese; ningún acento en texto ni en botones (FE-26).
- [ ] El estado no depende solo del color (FE-05).

## Piezas
- [ ] Todo sale del catálogo de [COMPONENTES](COMPONENTES.md); nada nuevo sin decisión registrada (FE-28).
- [ ] Una sola acción principal (FE-02).
- [ ] Controles con la misma forma: radio, alto, sin borde (FE-23).
- [ ] La tarjeta destacada marca solo el dato clave, una o dos por vista, y no toca campos ni el importe (FE-24).
- [ ] Iconos del catálogo propio, decorativos, con el tamaño de su uso (FE-25).
- [ ] Sin cajas dentro de cajas del mismo color ni encabezados repetidos.

## Composición
- [ ] El monto domina en Cobrar, QR y Pago recibido (FE-03).
- [ ] 320, 390 y 1440 px sin desplazamiento horizontal ni texto cortado (FE-06).
- [ ] En 390 × 844, Cobrar cabe completo (FE-07).
- [ ] En escritorio la pantalla se recompone como dice [PANTALLAS](PANTALLAS.md) (FE-20).
- [ ] Zonas táctiles de 44 px o más (FE-08).
- [ ] Navegación: máximo 4 pestañas en celular, riel completo en escritorio, oculta durante el cobro (FE-29).

## Estados y acceso
- [ ] Carga, vacío, error, sin conexión y sin sesión, como en [web/ESTADOS.md](../../web/ESTADOS.md) (FE-11).
- [ ] QR vencido y pago tardío.
- [ ] Teclado, foco visible, nombres accesibles y movimiento reducido (FE-10).
- [ ] Contraste en el punto más claro de cada degradado (FE-09).
- [ ] Consola sin errores.

## Textos y datos
- [ ] Español de México, de tú; errores con qué pasó y qué hacer (FE-12).
- [ ] La misma acción se llama igual en todo el flujo.
- [ ] Mayúsculas solo en sus tres usos (FE-27).
- [ ] Probado en inglés sin español a la vista (FE-33).
- [ ] «Cerrar sesión» sigue lejos de lo que se toca al cobrar (FE-30).
- [ ] Sin palabras internas ni números de issue (FE-13).
- [ ] Los datos de ejemplo dicen que son de ejemplo (FE-14).

## Documentación
- [ ] Si cambió un token, pieza, icono, pantalla o regla, su documento cambió en el mismo pull request, con la fecha al día.
- [ ] Toda decisión nueva está en [DECISIONES](DECISIONES.md).
