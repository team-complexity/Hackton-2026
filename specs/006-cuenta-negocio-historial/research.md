# Investigación — Spec 006: Cuenta del negocio e historial

**Fecha:** 2026-12-09 · **Rama:** `feature/134-spec-006-cuenta-negocio-historial`

---

## R-1 · Reutilizar la vista `historial_transacciones` de `0008` y `AlmacenEnMemoria`

- **Decisión:** Leer el historial y el corte del día en PostgreSQL directamente desde `historial_transacciones` (`supabase/migraciones/0008_asistente_e_historial.sql:67-84`) y `pagos`, y replicar exactamente la misma agregación en `AlmacenHistorialEnMemoria` (compartiendo `almacen.datos` en memoria) sin agregar ninguna migración SQL nueva.
- **Por qué:** `historial_transacciones` ya expone `negocio_id, cobro_id, fecha, monto, estado, concepto, uso_cupon, canal, solicitud_id` con `security_invoker = true` y RLS en tablas subyacentes; cero migraciones nuevas reduce riesgo en vísperas del cierre del 10 dic.
- **Alternativas descartadas:**
  - *Crear una tabla duplicada `historial`:* rompería la única fuente de verdad y podría desincronizar totales.

---

## R-2 · Día comercial en zona horaria `America/Mexico_City` (`zoneinfo`)

- **Decisión:** Usar `zoneinfo.ZoneInfo("America/Mexico_City")` (stdlib de Python 3.11+) para convertir el parámetro `fecha=AAAA-MM-DD` (por defecto hoy según `Reloj.ahora()` en hora CDMX) al intervalo `[inicio_utc, fin_utc)` en UTC.
- **Por qué:** Evita que cobros nocturnos en México (18:00–23:59 hora local) caigan en el día siguiente en UTC (`RF-008`, `RF-011`, `E-1`), sin dependencias externas.

---

## R-3 · Aislamiento modular en `backend/app/historial.py` y `web/js/historial.js`

- **Decisión:** Exponer los endpoints (`GET /api/historial`, `GET /api/historial/corte`, `GET /api/historial/exportar.csv`) en un `APIRouter` dedicado `backend/app/historial.py` (`incluir_historial(...)`), y sustituir el prototipo demo de historial en la web por un módulo dedicado `web/js/historial.js` (sin `innerHTML`, 320 px+).
- **Por qué:** Evita engrosar `main.py`, `almacen.py`, `app.js` y `vistas.js` (`ARQ-09`, `ARQ-12`), manteniendo pruebas rápidas y limpias.

---

## R-4 · Protección contra inyección de fórmulas en CSV (`RF-017`)

- **Decisión:** Al generar CSV opcional (`csv.writer` en memoria), prefijar con `'` cualquier celda de texto que comience con `=`, `+`, `-`, `@`, `\t` o `\r`.
- **Por qué:** Previene CSV Injection al abrir el archivo en Excel o Google Sheets.
