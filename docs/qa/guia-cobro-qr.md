# Guía QA — Cobro QR

## 1. Datos generales

- **Funcionalidad / issue**: Cobro QR web (flujo principal)
- **Área**: frontend
- **Responsable**: 
- **Revisor QA**: 
- **Fecha**: 
- **Versión / commit**: 
- **Entorno**: local
- **Dispositivos/navegadores**: Chromium desktop, Pixel 7, iPhone 13/WebKit

## 2. Alcance

- **Qué incluye**: teclado, monto libre, concepto, duración, crear cobro, QR, cuenta regresiva, pago recibido, vencido, error, cancelar, nuevo cobro.
- **Qué no incluye**: auth real, historial real, cupones reales, backend pey real.
- **Dependencias**: `backend` o servidor simulado de pruebas.

## 3. Precondiciones

- Web servida en `http://localhost:8000` o servidor simulado.
- `web/config.js` apuntando al servidor correcto.

## 4. Casos de prueba

| ID | Caso | Pasos | Resultado esperado | Resultado real | Estado | Evidencia |
|---|---|---|---|---|---|---|
| QA-COBRO-001 | Crear cobro | Escribir monto, tocar Cobrar | Muestra Generando QR y luego QR con monto/concepto |  | Pendiente |  |
| QA-COBRO-002 | Monto inválido | Dejar monto vacío | Cobrar deshabilitado |  | Pendiente |  |
| QA-COBRO-003 | Sin conexión | Cortar red, cobrar | Mensaje claro, conserva datos |  | Pendiente |  |
| QA-COBRO-004 | Pago recibido | Simular pago | Pantalla verde, sonido/animación, datos visibles |  | Pendiente |  |
| QA-COBRO-005 | QR vencido | Dejar expirar | Vista QR vencido, sin imagen QR |  | Pendiente |  |
| QA-COBRO-006 | Accesibilidad | Navegar por teclado | Foco visible, controles alcanzables |  | Pendiente |  |

## 5. Accesibilidad y UX

- [ ] Teclado físico funciona en vista cobro.
- [ ] Botones con área táctil adecuada.
- [ ] Sin scroll horizontal en 320 px.
- [ ] Mensajes de error claros.

## 6. Resultado

- **Estado final**: 
- **Observaciones**: