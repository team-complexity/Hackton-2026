# Contrato: tope diario de cuentas nuevas por IP

> Amplía `POST /api/auth/registro` de las cuentas de negocio de #24 (PR #167, sin spec propia). El resto del registro no cambia.

## 1. Propósito

Que nadie abra cuentas sin fin para saltarse el tope de 5 cobros al celular por cuenta gratuita (QA-2).

## 2. Requisitos

RF-069, RF-070, RF-072.

## 3. Comportamiento

- Se cuentan los registros **exitosos** (201) por IP y por día de calendario de la Ciudad de México. La IP se toma igual que el límite por minuto de hoy, con `PROXIES_CONFIABLES` (H-8).
- Con 3 registros exitosos de esa IP hoy, el siguiente se rechaza con 429 antes de validar el cuerpo.
- Un registro que falla (422, 409, 503) no cuenta.
- El contador vive en memoria (R-8, DP-7): se reinicia con el servidor y no guarda IPs en la base.
- El límite de 12 intentos por minuto de #24 sigue igual y se revisa primero.
- Toda cuenta nueva queda con `plan = 'gratis'` (RF-070), el valor por defecto de `negocios.plan`.

## 4. Respuestas nuevas

| Código | Cuándo | Cuerpo |
|---|---|---|
| 429 | Ya hay 3 cuentas nuevas hoy desde esa IP | `{"detail": "Ya se crearon 3 cuentas hoy desde esta conexión. Inténtalo mañana."}` |

## 5. Registros

Se registra el rechazo sin la IP completa (solo que se aplicó el tope).
