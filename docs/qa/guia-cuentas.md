# Guía QA — F-11, cuentas de recepción

**Spec:** 010 · **Ejecución automatizada:** 4 de diciembre de 2026

## Resultado de la ejecución local

Las pruebas usan cuentas, CLABEs y respuestas de pey ficticias. Ninguna prueba automática llama a pey ni genera un pago real.

**Ejecución final:** backend `338 passed, 51 skipped`; web dirigida `87 passed, 16 skipped`; `ruff check` y `ruff format --check` pasaron. PostgreSQL no se probó porque no hay `PRUEBAS_DATABASE_URL`. La suite web completa se intentó, pero el entorno la detuvo por timeout; los flujos de cuentas, instalación, navegación y animación relacionados se ejecutaron aparte.

| Caso | Verificación | Resultado |
|---|---|---|
| QA-010-01 | Registrar cuenta; validar CLABE y ocultar la entrada al terminar. | Pasó en Chromium y WebKit. |
| QA-010-02 | Mostrar alias, banco, últimos cuatro dígitos y estado, sin nombre legal ni CLABE. | Pasó en pruebas API y web. |
| QA-010-03 | Rechazar CLABE inválida antes de llamar a pey. | Pasó en prueba API. |
| QA-010-04 | Deshabilitar cuentas no activas y no generar QR con ellas. | Pasó en Chromium y WebKit. |
| QA-010-05 | Seleccionar cuenta activa y comprobar que su ID llega al QR de pey. | Pasó con pey simulado en Chromium y WebKit. |
| QA-010-06 | Impedir que otro negocio vea o use una cuenta. | Pasó en prueba API. |
| QA-010-07 | Comprobar el formulario en 320 px sin desplazamiento horizontal. | Pasó en Chromium y WebKit. |
| QA-010-08 | Pagar un QR real de $0.01 desde CoDi y confirmar el abono en la cuenta propia. | **Pendiente:** requiere entorno pey real y app bancaria del titular. |

Comandos ejecutados:

```text
uv run --directory backend pytest tests/test_almacen.py tests/test_cuentas_bancarias.py -q
uv run --directory backend pytest ..\web\tests\test_cuentas_web.py -q
uv run --directory backend pytest ..\web\tests\test_animacion.py -k archivo -q
uv run --directory backend pytest ..\web\tests\test_demos_web.py ..\web\tests\test_panel_navegacion.py -q
```

## Recorrido manual pendiente en entorno real

1. Iniciar sesión con el negocio autorizado y abrir **Cuentas**.
2. Registrar solo una cuenta cuyo titular sea el propietario de la llave API de pey. No escribir la CLABE en tickets, capturas, logs ni documentación.
3. Confirmar que el listado solo muestra alias, banco, últimos cuatro dígitos y estado. Una cuenta `PENDING` o `PROCESSING` no debe poder seleccionarse.
4. Cuando pey indique `ACTIVE`, abrir **Cobrar**, seleccionar esa cuenta y generar un QR de **$0.01 MXN**.
5. Pagar desde la app bancaria propia con CoDi. Confirmar el abono en la cuenta seleccionada y el estado visual/sonoro de pago.
6. Repetir el recorrido en un Android y un iPhone instalados, si están disponibles.

La autorización de Hugo para la prueba real fue confirmada en esta sesión; no se ejecutó el pago porque este entorno no ofrece acceso verificado a la cuenta/llave pey ni a una app bancaria del titular. La guía queda parcialmente ejecutada hasta completar QA-010-08 y el recorrido móvil.