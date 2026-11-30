# Nota de implementación #89: ¿para qué se usa MongoDB?

- **Issue**: #89 (épica #4, Base de datos)
- **Fecha**: 2026-11-17
- **Decide**: Juan (base de datos), con la comparativa del principio IX
- **Relacionado**: #23 (tablas en Supabase, PR #97), #90 (guardar cobros en Supabase), #94 (de dónde sale la imagen del QR)

## Decisión

**MongoDB no entra al proyecto.** Todos los datos de PAGO FÁCIL se guardan en Supabase (PostgreSQL).

Si más adelante hace falta guardar archivos (por ejemplo, imágenes), se usa **Supabase Storage**, que viene en el mismo proyecto.

## Qué se pensaba guardar en MongoDB

El primer candidato era la **imagen del QR** (`qr_imagen`, un PNG en base64 que pey entrega si se pide `generateImage: true`).

## Dónde va la imagen del QR

Se usa la imagen que manda pey y se guarda en Supabase, en `cobros.qr_imagen` (spec 003, D-2; migración 0002; RF-010, RF-011 y RF-018). #94 se cerró con esa decisión. No se usan `qrcode` ni `segno`.

Esto no necesita MongoDB:

1. **Cabe en una columna.** Es un texto en base64 que se guarda en la misma fila del cobro, junto a `qr` (el `qrString`), el monto y el estado.
2. **Se consulta junto con el cobro.** La pantalla de cobro y el historial leen la fila completa con una sola consulta, sin juntar datos de dos bases.
3. **Pey puede no mandarla.** Si llega vacía (spec 002, DP-2 y C-3), la columna queda vacía y el sistema sigue funcionando con `qr`. Una base aparte no resuelve ese caso.

**Riesgo anotado:** pedir la imagen a pey es lento. Crear un cobro con imagen tardó entre 2.39 s y 9.09 s (plan 001, TK-5). Queda como riesgo del CE-003 (QR en menos de 3 segundos), no como motivo para usar otra base.

## Comparativa

| | **A. Todo en Supabase** (recomendada) | **B. Supabase + MongoDB** |
|---|---|---|
| Qué guarda | Tablas de #23, con la imagen de pey en `cobros.qr_imagen` | Tablas en Supabase; imágenes del QR en MongoDB |
| Ventajas | Una sola base, una sola credencial, una sola copia de seguridad. Los pagos, cobros y cupones viven juntos y se consultan con SQL. Ya está creada y probada (PR #97) | Guarda documentos sueltos sin esquema fijo |
| Desventajas | Ninguna para lo que necesita la demo | Otra cuenta, otra credencial en el backend que proteger (principio III), otra conexión que puede fallar y otra pieza que desplegar. Separa la imagen del cobro al que pertenece |
| Curva de aprendizaje | Ya la conoce el equipo: el esquema está hecho | Hay que aprender MongoDB y su driver de Python, y probarlo sin la base real (principio V) |
| Costo | Plan gratis de Supabase | Plan gratis de MongoDB Atlas, pero con más trabajo de mantenimiento |
| Riesgo para la demo | Bajo | Más piezas que se pueden romper antes del 12 de diciembre |

## Recomendación

**Opción A.** Cumple el principio IX ("lo más simple que gane la demo"): no se agrega una pieza que ninguna spec justifica. La imagen del QR que manda pey se guarda en `cobros.qr_imagen`, en Supabase, como dice la spec 003 (D-2).

## Cuándo se podría reconsiderar

Solo si aparece un dato que no encaja en tablas y que una spec justifique. Por ejemplo, un historial de conversaciones del chatbot (#92) con estructura muy variable. Aun así, primero se probaría con una columna `jsonb` en Supabase.

## Qué sigue

- No se crea issue de construcción: MongoDB no entra.
- La imagen del QR se guarda en `cobros.qr_imagen` con la migración 0002 (spec 003, D-2). La nota de #94 se escribe en el cierre de la spec 003.
- #90 conecta el backend a Supabase con las tablas de #23.
