# Guía rápida de validación — Spec 008: Cupones por pagar con QR

---

## 1. Pruebas automáticas (sin dinero real)

```bash
# Emisión automática, promoción, página pública y aislamiento (#128)
uv run --directory backend pytest tests/test_cupones.py -q

# Suite completa y lint
uv run --directory backend pytest -q
uv run --directory backend ruff check .
uv run --directory backend ruff format --check .
```

---

## 2. Validación manual de punta a punta (demo pública, $0.01 con autorización de Hugo)

1. **Activar promoción:** con sesión iniciada, configurar promoción activa (ej. `10 %`, vigencia 7 días, monto mínimo `$0.00`) vía `PUT /api/cupones/promocion`.
2. **Cobro real que emite cupón (#128 / `CE-001`):** crear un cobro QR de `$0.01` y pagarlo desde la app del banco (CoDi). Confirmar con `GET /api/cobros/{id}/cupon` que se emitió exactamente un cupón `PF-...` con `usos_maximos: 1` y `url_publica`.
3. **Página pública del cliente (#129 / `CE-005`):** abrir `/cupon/{token}` en otro celular sin sesión (320 px+) y confirmar negocio, beneficio, código en grande, vigencia y estado *Vigente*.
4. **Canje en siguiente compra (#37 / `CE-003`):** crear un nuevo cobro con `cupon_codigo` (ej. `$1.00` con 10 % → QR por `$0.90`), comprobar que antes de pagar el cupón sigue *Vigente* y al pagarse pasa a *Usado* y rechaza un segundo canje (`422`).
