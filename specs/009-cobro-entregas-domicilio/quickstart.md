# Guía rápida de validación — Spec 009: Cobro en entregas a domicilio

Esta guía comprueba de punta a punta el **Corte 1 (MVP)** de la spec 009, tanto en local (con pey simulado) como en la demo pública (con cobro real de $0.01).

---

## Prerrequisitos

- Backend corriendo en un solo proceso (`uv run --directory backend uvicorn app.main:app --port 8000`) con `CARPETA_WEB=../web` y `WEB_ORIGIN=http://localhost:8000`.
- Migración `0009_entregas_a_domicilio.sql` aplicada (si se usa `DATABASE_URL`).
- Cuenta de negocio creada con sesión iniciada en `http://localhost:8000`.

---

## 1. Pruebas automáticas (sin dinero real)

```bash
# Backend (pedidos, aislamiento por cuenta, transición de entrega, privacidad y SSE)
uv run --directory backend pytest tests/test_entregas.py -q

# Web (vista del repartidor en 320 px, desbloqueo de sonido, «Pagado: entrega el pedido» y «Entregado»)
uv run --directory backend pytest ../web/tests/test_repartidor.py -q

# Lint y formato
uv run --directory backend ruff check backend web
```

---

## 2. Validación manual de punta a punta (demo pública, $0.01 con autorización de Hugo)

1. **Crear pedido (celular/PC del dueño):**
   - Entra a la web del negocio con tu cuenta, abre la sección **Entregas** y crea un pedido de **$0.01**, concepto `"Prueba entrega"`, nombre `"Cliente Demo"`, dirección `"Calle Prueba 123"`.
   - Comprueba que aparece en la lista como *Pendiente de pago* y *Pendiente de entrega*, con botón **Copiar enlace del repartidor**.
2. **Abrir vista del repartidor (segundo celular, sin sesión):**
   - Abre el enlace copiado (`/repartidor.html?t=...`) en un celular distinto (sin iniciar sesión).
   - Comprueba que se ve bien en pantalla angosta (320 px+): negocio, monto `$0.01`, resumen, cliente, dirección, QR grande, aviso de pagar desde la app del banco (CoDi) y botón **«Entregado» deshabilitado**.
   - Pulsa **«Activar aviso sonoro»** para habilitar el audio del navegador.
3. **Pagar $0.01 real:**
   - Escanea el QR desde la app de tu banco (opción CoDi) y completa el pago.
   - Comprueba que en menos de 3 segundos el celular del repartidor **suena**, muestra **«Pagado: entrega el pedido»**, oculta el QR y **habilita el botón «Entregado»**.
4. **Marcar «Entregado» y comprobar privacidad (`RF-027`):**
   - Pulsa **«Entregado»** en el celular del repartidor.
   - Comprueba que el nombre y la dirección del cliente **desaparecen de inmediato**, quedando solo el comprobante de pedido entregado, monto y hora.
   - Recarga la vista del repartidor y confirma que sigue en *Entregado* sin datos personales ni QR.
   - En la web del dueño, comprueba que el pedido aparece como **Pagado** y **Entregado** con su hora.
5. **Cancelación (sin pago):**
   - Crea un segundo pedido de prueba, ábrelo en el celular del repartidor y cancélalo desde la cuenta del dueño.
   - Comprueba que el celular del repartidor cambia a **Cancelado**, oculta el QR y oculta los datos del cliente.
