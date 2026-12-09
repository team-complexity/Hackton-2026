# Investigación — Spec 008: Cupones por pagar con QR

**Fecha:** 2026-12-09 · **Rama:** `feature/136-spec-008-cupones-por-pagar-qr`

Decisiones técnicas investigadas sobre `main` (`supabase/migraciones/0001_esquema_inicial.sql`, `backend/app/cobros.py`, `backend/app/main.py`) y alineadas con el PR #188 (N-13 / #128).

---

## R-1 · Aprovechar la tabla `cupones` y columnas de `cobros` existentes desde `0001`

- **Decisión:** Reutilizar la tabla `cupones` (`0001_esquema_inicial.sql:31-48`) y las columnas `cobros.monto_original` + `cobros.cupon_id` (`0001_esquema_inicial.sql:59-60, 73`), añadiendo en `0009_cupones_por_pago.sql` únicamente la tabla `promociones_cupon` y las columnas aditivas `cupones.cobro_origen_id` y `cupones.token_publico` con índices únicos parciales.
- **Por qué:** Evita alterar `cobros` o recrear la vista `cobros_con_estado` (de la cual depende `historial_transacciones` en `0008`), mantiene compatibilidad total con `historial_transacciones.uso_cupon` (`c.cupon_id is not null`) y garantiza a nivel SQL un máximo de 1 cupón emitido por cobro pagado (Principio II).
- **Alternativas descartadas:**
  - *Crear una tabla separada `cupones_emitidos`:* duplicaría el modelo y obligaría a validar dos tablas al canjear en `#37`.

---

## R-2 · Emisión y consumo de usos colgados del oyente de `RepositorioCobros` (Principio II)

- **Decisión:** Conectar `ServicioCupones.al_pagar` en `cobros.agregar_oyente(...)` (`backend/app/cobros.py:460-465`) para dos acciones estrictamente en `pago.numero == 1`:
  1. **Consumo de uso (#37):** si `cobro.cupon_id` está presente, ejecutar `UPDATE cupones SET usos = usos + 1 WHERE id = %s AND (usos_maximos IS NULL OR usos < usos_maximos)` (y no emitir otro cupón en cadena, `E-1` / `RF-008`).
  2. **Emisión automática (#128):** si `cobro.cupon_id is None`, `cobro.canal == "qr"`, la promoción está activa y `pago.monto_recibido >= promocion.monto_minimo`, insertar el cupón con `ON CONFLICT (cobro_origen_id) DO NOTHING`.
- **Por qué:** Garantiza que ni la creación del QR ni su cancelación consumen usos, y que reenvíos de webhooks nunca duplican cupones ni superan `usos_maximos` (`RF-005`, `RF-017`, `RF-018`).
- **Alternativas descartadas:**
  - *Descontar el uso al crear el cobro:* violaría el Principio II y el comentario explícito de `0001_esquema_inicial.sql:50`.

---

## R-3 · Cálculo del descuento en el servidor en centavos exactos (`Decimal`)

- **Decisión:** Al recibir `cupon_codigo` en `POST /api/cobros` (#37), normalizar con `.strip().upper()`, validar existencia/propiedad/vigencia/activo/usos en `ServicioCupones`, calcular `descuento` con `Decimal` redondeado a 2 decimales (`ROUND_HALF_UP`), y rechazar con `422` si `monto_original - descuento <= Decimal("0.00")` (`E-2` / `RF-016`). Enviar únicamente `monto_final` a `pey.crear_qr(...)`.
- **Por qué:** CoDi/pey no admite cobros de `$0.00` ni descuentos negativos, y todo cálculo financiero vive exclusivamente en el servidor con aritmética decimal exacta.
- **Alternativas descartadas:**
  - *Calcular el descuento en JavaScript del navegador:* vulnerable a manipulación y desalineado con los principios del proyecto.

---

## R-4 · Página pública anónima y protección XSS/abuso

- **Decisión:** Servir `GET /api/cupones/publico/{token}` (JSON) y `GET /cupon/{token}` (HTML responsivo 320 px+) desde `backend/app/cupones.py`, usando `secrets.token_urlsafe(24)` (192 bits), `html.escape` en todos los campos dinámicos, CSP estricta (`default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'`) y `LimitePorIp(30, reloj)`.
- **Por qué:** Cero dependencias nuevas, carga instantánea al escanear con la cámara normal del celular, y protección completa contra XSS y enumeración (`RF-009`–`RF-012`).
- **Alternativas descartadas:**
  - *Exponer `/cupon/{codigo}` con el código corto:* permitiría adivinar cupones de otros clientes.
