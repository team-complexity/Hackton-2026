# Plantilla de guía QA

Usa esta plantilla para cada funcionalidad antes de marcarla como lista para demo/entrega.

## 1. Datos generales

- **Funcionalidad / issue**:
- **Área**: frontend / backend / android / ios / ux-ui / integraciones
- **Responsable**:
- **Revisor QA**:
- **Fecha**:
- **Versión / commit**:
- **Entorno**: local / staging / demo
- **Dispositivos/navegadores**:

## 2. Alcance

- **Qué incluye**:
- **Qué no incluye**:
- **Dependencias**: API, mock, diseño, feature flag, datos de prueba.

## 3. Precondiciones

- Configuración necesaria (`.env`, `config.js`, usuario de prueba, etc.).
- Datos de prueba.
- Estado inicial del sistema.

## 4. Casos de prueba

| ID | Caso | Pasos | Resultado esperado | Resultado real | Estado | Evidencia |
|---|---|---|---|---|---|---|
| QA-001 | Happy path |  |  |  | Pendiente |  |
| QA-002 | Validación / error |  |  |  | Pendiente |  |
| QA-003 | Borde / vacío |  |  |  | Pendiente |  |
| QA-004 | Sin conexión / timeout |  |  |  | Pendiente |  |
| QA-005 | Accesibilidad |  |  |  | Pendiente |  |

## 5. Accesibilidad y UX

- [ ] Navegable por teclado.
- [ ] Foco visible.
- [ ] Labels/nombres accesibles.
- [ ] Mensajes de estado/error comprensibles.
- [ ] Funciona en 320 px sin scroll horizontal inesperado.
- [ ] Respeta `prefers-reduced-motion` si hay animación.
- [ ] Contraste revisado.

## 6. Regresión

- [ ] No rompe flujo de cobro.
- [ ] No rompe pruebas existentes.
- [ ] No expone secretos/datos sensibles.

## 7. Evidencia

- Capturas/video:
- Logs/consola:
- Casos automatizados ejecutados:

## 8. Resultado

- **Estado final**: Aprobado / Aprobado con observaciones / Rechazado
- **Observaciones**:
- **Bugs abiertos**: