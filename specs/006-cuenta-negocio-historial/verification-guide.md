# Guía de verificación: Spec 006

Actualizada el 9 de diciembre de 2026. La verificación cubre el backend de historial y corte diario (F3).

## F3: historial, corte y CSV

### Pruebas automáticas

- Antes de implementar las rutas, `backend/tests/test_historial.py` ejecutó 11 pruebas y todas fallaron porque `/api/historial`, `/api/historial/corte` y `/api/historial/exportar.csv` aún no existían.
- Después de implementar F3, el mismo archivo pasó: 11 pruebas aprobadas.
- Suite completa ejecutada con `PYTHONPATH=backend /tmp/junie-session-261209-193533-1oze/venv/bin/pytest -c backend/pyproject.toml backend/tests -q`: 546 aprobadas, 80 omitidas y una advertencia de deprecación de `starlette.testclient` con `httpx`.
- Los casos cubren filtros, aislamiento de negocios, autorización, límites, cortes calculados desde pagos reales, pagos tardíos, múltiples pagos, límites de medianoche en `America/Mexico_City`, redondeo del ahorro y protección contra fórmulas en CSV.

### Lint y formato

- `ruff check backend web` reportó 24 problemas, incluidos tres en los archivos de F3. Se corrigieron los tres señalados en el módulo y las pruebas de historial.
- `ruff format --check backend web` reportó 30 archivos que requieren formato, incluidos archivos fuera de esta tarea. No se reformatearon archivos ajenos.
- **Cierre T006 (2026-12-10):** repetido el 10 de diciembre — suite backend completa (546 pasaron, 80 omitidas), `ruff check` y `ruff format --check` en verde en `web`, `backend/app` y los archivos de F3/F4. El SQL contra PostgreSQL real sigue sin validar (`PRUEBAS_DATABASE_URL` sin configurar).

### PostgreSQL

- `PRUEBAS_DATABASE_URL` no estaba configurada. Por ello, las pruebas que requieren PostgreSQL se omitieron y las consultas de `AlmacenHistorialPostgres` todavía no se han validado contra una base real.

## F4: pantalla web

Implementada el 2026-12-10 (T007, T008) con la ficha aprobada `ficha-historial.md`:

- `web/js/historial.js`: vista real sin `innerHTML` (el concepto del negocio se escribe como texto, nunca por `poner`), corte del día destacado con ahorro 3.5 %, selector de fecha, filtro por estado, enlace de descarga CSV y estados de carga, error con reintento, sin conexión conservando lo último y lista vacía.
- Conectada en `web/js/app.js`: la navegación «Historial» abre la vista real; al llegar un pago (`mostrar_pago_anterior` / `mostrar_pago_en_pantalla`) se vuelve a consultar si la vista está abierta (RF-015).
- `web/tests/test_historial_web.py`: corte/filtros/vacío a 320 px, error 503 con reintento y actualización al recibir un pago, contra los endpoints nuevos del servidor simulado (`GET /api/historial`, `/corte`).
- Verificación de frontend: `revisar_diseno.py` en verde, suite web completa en Chromium (400 pasaron; 2 de `test_animacion.py` fallaron por timeout bajo carga y pasaron al repetirlos en aislamiento), capturas de `historial` en 320/390/1440 en español e inglés sin errores de consola, revisadas visualmente. WebKit no se instaló en esta computadora (faltan librerías del sistema): declarado, no corrido.
- **T009 pendiente:** la validación manual con 3 cobros reales de $0.01 requiere autorización de Hugo (quickstart). No se ejecutó.