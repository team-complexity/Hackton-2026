# Guía rápida de validación — Spec 006: Cuenta del negocio e historial

## 1. Pruebas automáticas

```bash
# Cuentas (#24) + historial y corte del día (#38)
uv run --directory backend pytest tests/test_cuentas.py tests/test_historial.py -q

# Pantalla de historial (#39)
uv run --directory backend pytest ../web/tests/test_historial_web.py -q

# Lint y formato
uv run --directory backend ruff check backend web
```

## 2. Validación manual (demo pública, $0.01 con autorización de Hugo)

1. Registra una cuenta de negocio nueva (contraseña ≥ 12 caracteres) y comprueba que entra al teclado mostrando tu negocio.
2. Haz 3 cobros: paga 1 real de `$0.01` desde la app del banco, deja 1 pendiente y cancela 1.
3. Abre **Historial**: comprueba que aparecen los 3 ordenados del más reciente al más antiguo, que el corte del día marca total cobrado `$0.01`, `1` pago, `1` pendiente, `1` cancelado y ahorro estimado, y que los filtros por fecha y estado funcionan desde 320 px.
4. Cierra sesión, entra con una segunda cuenta y confirma que el historial aparece vacío (aislamiento total).
