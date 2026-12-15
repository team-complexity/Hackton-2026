# Guía para jueces — PAGO FÁCIL

## ¿Qué es PAGO FÁCIL?

Una web app para que pequeños comercios cobren con **CoDi**: el vendedor teclea el monto, la app genera un código QR y el cliente paga escaneándolo desde la app de su banco. Sin terminal ni comisiones por tarjeta.

## Antes de empezar

- Abre la app en tu computadora o celular: **https://pago-facil.tail8d44cb.ts.net/**
- Inicia sesión con la cuenta de prueba para jueces. El correo y la contraseña vienen en la entrega del portal del hackatón. Si eres tester voluntario o voluntaria, te los daremos por mensaje privado.
- La app abre en el idioma de tu sistema; cámbialo con **ES / EN** arriba a la derecha.
- En computadora usa el menú lateral; en el celular, la barra de abajo y el botón **Más**. Las secciones con la etiqueta **"demo"** usan datos de ejemplo y no mueven dinero, excepto Historial (paso 7).
- **Límite de la demo: $100 por cobro.** Si pones más, la app te avisa.
- No necesitas pagar ningún QR para evaluar la app.

## Recorrido sugerido (≈5 minutos)

### 1. Genera un cobro

1. Entra a **Cobrar** (es la pantalla de inicio).
2. En **Vence en**, elige cuánto dura el cobro: 6 min, 10 min, 30 min, 1 h, 24 h o sin vencimiento.
3. Escribe un **Concepto** (opcional), por ejemplo "Tacos".
4. Teclea un monto de $100 o menos, por ejemplo **50**. En computadora también sirve el teclado: números, `+`, `*` y Enter para cobrar.
5. Pulsa **Cobrar**.

**Qué deberías ver:** "Generando QR…" durante unos segundos y luego el QR con el monto, el concepto y un contador regresivo.

### 2. Prueba las opciones del QR

- **Descargar QR**: guarda la imagen para imprimirla o compartirla.
- **Cancelar cobro**: invalida el QR y regresa al teclado.
- **Nuevo cobro**: empieza otro cobro.

### 3. Usa la calculadora integrada

En el teclado de Cobrar, teclea **10 + 15**. Arriba del monto aparece la operación y el total ($25.00). También funciona la multiplicación (**×**), útil para "3 tacos × $15". Usa **⌫** para borrar un dígito y **C** para limpiar todo.

### 4. Genera un cobro con monto libre

Con el monto **vacío**, pulsa **Monto libre**. La app genera un QR donde el cliente decide cuánto pagar (útil para propinas o donativos). El botón se desactiva si ya tecleaste un monto.

### 5. Envía el cobro al celular

Pulsa **Nuevo cobro**, teclea un monto y pulsa **Enviar al celular**. Usa tu propio número, porque se envía un cobro real. La casilla **Avisar también por WhatsApp** viene marcada, pero el WhatsApp de esta demo solo llega a los celulares del equipo. La cuenta de prueba permite 5 envíos al día en total, y máximo 3 al mismo número. Si no quieres enviar nada, pulsa **Volver al cobro**.

### 6. Revisa los avisos

En la tarjeta **Avisos** puedes activar las notificaciones de pago recibido. El sonido y la voz salen cuando entra un pago; **Probar aviso** solo muestra la notificación. En iPhone, los avisos solo funcionan si agregas la web a la pantalla de inicio (Compartir → Agregar a pantalla de inicio, iOS 16.4 o posterior).

### 7. Revisa el historial

En **Historial** ves los cobros reales del comercio: corte del día, filtros por fecha y estado (pagados, pendientes, vencidos, cancelados) y **Descargar CSV**. Aunque en el menú tenga la etiqueta **demo**, aquí aparecen los cobros que generaste en los pasos anteriores.

### 8. Explora las secciones demo (versión Premium)

- **Inicio**: resumen del día y movimientos de ejemplo (pagados y pendientes).
- **Cuentas**: manejar varias cuentas de cobro (por ejemplo, una por sucursal).
- **Cupones**: descuentos que se pagan con QR.
- **Premium**: comparación entre el plan gratuito y el Premium.
- **Asistente**: chatbot de ayuda para el comercio.

## Qué es funcional y qué es demostración

| Funcional | Demostración (datos de ejemplo) |
| --- | --- |
| Cobrar con QR CoDi | Inicio |
| Vigencia del cobro | Cuentas |
| Calculadora (+ y ×) | Cupones |
| Monto libre | Premium |
| Descargar / cancelar QR | Asistente |
| Enviar al celular y avisos | |
| Historial y corte del día | |
| Idioma ES / EN | |

## Puntos que te sugerimos evaluar

- **Problema que resuelve**: cobrar sin terminal ni efectivo en comercios pequeños.
- **Facilidad de uso**: ¿puedes generar un cobro en menos de 10 segundos sin instrucciones?
- **Funcionalidad real**: el flujo de cobro con QR funciona de punta a punta.
- **Modelo de negocio**: versión gratuita para cobrar y Premium con varias cuentas, cupones y asistente.

## Componentes de terceros y licencias

**Propios del equipo (sin licencia de terceros):** íconos (dibujados por el equipo), sonido de pago (generado por código), animaciones e interfaz.

| Componente | Uso | Licencia |
| --- | --- | --- |
| Host Grotesk (tipografía) | Texto de la app | SIL Open Font License 1.1 |
| FastAPI | Servidor | MIT |
| Uvicorn | Servidor web | BSD-3-Clause |
| HTTPX | Conexión con pey | BSD-3-Clause |
| Pydantic Settings | Configuración | MIT |
| psycopg y psycopg-pool | Conexión a la base de datos | LGPL-3.0 |
| pywebpush | Notificaciones de pago | MPL-2.0 |
| standardwebhooks | Avisos de pago de pey | MIT |

**Servicios externos:** pey (cobros CoDi), Supabase (base de datos PostgreSQL), Tailscale Funnel (publicación de la demo con HTTPS).

## Uso de inteligencia artificial

El equipo usó **Claude Code** (Anthropic) como asistente de programación para escribir, revisar y probar código y documentación. Todo el código fue revisado y aprobado por los integrantes del equipo.

## Integrantes — Team Complexity

- Hugo Alberto Portillo Garcia
- Jesus M Vasquez L
- Miguel Beer
- Juan Manuel Torres Arjona
- Leonel Antonio Mendiola Canela

¿Dudas? Pregúntale al equipo durante la presentación.
