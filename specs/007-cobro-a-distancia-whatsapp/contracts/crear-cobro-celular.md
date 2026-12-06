# Contrato: crear un cobro al celular (y objeto cobro ampliado)

> Amplía el objeto cobro de [specs/004-cobro-rapido/contracts/crear-cobro-duracion.md](../../004-cobro-rapido/contracts/crear-cobro-duracion.md). `POST /api/cobros` (cobro con QR) **no cambia** (DP-1).

## 1. Método, ruta y propósito

`POST /api/cobros/celular`: el negocio con sesión manda un cobro de monto fijo al celular del cliente. Primero se intenta el push CoDi; si pey no puede crearlo, la web ofrece crear el mismo cobro solo con enlace de respaldo (DP-13). En el corte 2 también avisa por WhatsApp.

## 2. Requisitos

RF-001, RF-003 a RF-008, RF-019, RF-027, RF-054, RF-056, RF-058, RF-062, RF-064, RF-066 a RF-068, RF-071, RF-072, RF-081 a RF-083; CE-001.

## 3. Petición

Sesión obligatoria (cookie de las cuentas de negocio de #24, PR #167) y `Origin` permitido (H-9).

| Campo | Tipo | Obligatorio | Validación | Requisitos |
|---|---|---|---|---|
| `monto` | número | Sí | Mayor que 0, máximo 2 decimales, hasta `MONTO_MAXIMO`. `null`, ausente o `0` se rechaza: no hay monto libre a distancia | RF-003, RF-067 |
| `concepto` | texto o `null` | No | Igual que la spec 001: hasta 40 letras imprimibles; `"Cobro"` si falta | RF-003 |
| `celular` | texto | Sí | Se quitan espacios y guiones; deben quedar exactamente 10 dígitos | RF-004 |
| `duracion_segundos` | entero o `null` | No | Ausente o `null` → 600. Entero entre 360 y 86 400; `0` se rechaza | RF-058, RF-081 |
| `avisar_whatsapp` | booleano | No | Por defecto `false`. **[C2]**; en C1 se acepta y se ignora | RF-019, RF-066 |
| `dispositivo` | texto o `null` | No | Misma validación que `POST /api/cobros` (spec 005); se guarda solo su hash, para que el pago mande la notificación y la bocina al teléfono del dueño (QP-3) | RF-006 |
| `respaldo` | `"enlace"` o `null` | No | Con `"enlace"` no se pide push: se crea el cobro con su enlace de una vez (DP-13). La web solo lo manda después de un 502 con `puede_usar_enlace: true` | RF-062, RF-064 |

## 4. Orden de las comprobaciones

1. `Origin` (403) y sesión (401), antes de leer el cuerpo.
2. Validación del cuerpo (422). No guarda nada ni llama a pey. **[C2]** Con `avisar_whatsapp`, también se revisa que el concepto y el nombre del negocio no parezcan direcciones (DP-16).
3. Se toman los candados del celular y, después, de la cuenta (DP-15). Con ellos tomados: topes (429), por celular (RF-068) y, si la cuenta es gratuita, por cuenta (RF-056), contando los cobros `canal = 'celular'` creados desde la medianoche de la Ciudad de México; y se guarda el cobro (DP-2). Luego se sueltan.
4. Sin `respaldo`: `POST /codi/pn`. Con `respaldo = "enlace"`: `POST /payment-link/create` (ver [enlace-de-respaldo.md](enlace-de-respaldo.md) §4).
5. Si pey **rechaza** (4xx) o la llave falta, el cobro se descarta y no cuenta para los topes. Si la respuesta es **dudosa** (tiempo agotado o 500 en el push), el cobro queda *cancelado*, cuenta para los topes y su pago, si llega, entra como pago tardío (DP-2, QP-1). Con `respaldo`, cualquier falla del enlace descarta el cobro: el dueño nunca recibió la dirección.
6. **[C2]** Con `avisar_whatsapp` y el push aceptado, se manda el aviso ([webhook-whatsapp.md](webhook-whatsapp.md) §5). Una falla de Meta no cambia la respuesta: queda en `whatsapp.aviso = "no_llego"` (RF-023).

## 5. Respuestas

| Código | Cuándo | Cuerpo |
|---|---|---|
| 201 | Cobro creado y push aceptado por pey (o enlace creado, con `respaldo`) | [Objeto cobro ampliado](#objeto-cobro-ampliado) |
| 401 | Sin sesión o sesión vencida | `{"detail": "Inicia sesión para continuar"}` (#24) |
| 403 | `Origin` no permitido | `{"detail": "Origen no permitido"}` |
| 422 | Monto | `{"detail": "Escribe el monto que vas a cobrar"}` |
| 422 | Celular | `{"detail": "Escribe los 10 dígitos del celular, sin +52"}` |
| 422 | Duración | `{"detail": "Elige una duración entre 6 minutos y 24 horas"}` |
| 422 | Concepto | Mensajes de la spec 001 |
| 422 | Concepto con dirección y aviso por WhatsApp **[C2]** | `{"detail": "Para avisar por WhatsApp, el concepto no puede llevar direcciones de internet"}` |
| 422 | Nombre del negocio con dirección y aviso por WhatsApp **[C2]** | `{"detail": "El nombre de tu negocio parece una dirección de internet. Envía sin avisar por WhatsApp"}` |
| 422 | Dispositivo | Mensaje de la spec 005 |
| 429 | Tope por celular | `{"detail": "Ese celular ya recibió 3 cobros hoy. Prueba mañana o cobra con QR."}` |
| 429 | Tope por cuenta gratuita | `{"detail": "Llegaste a 5 cobros al celular hoy, el tope de la cuenta gratuita. Puedes seguir cobrando con QR."}` |
| 429 | Límite por minuto de la spec 001 | `{"detail": "Demasiados cobros seguidos. Espera un minuto."}` |
| 502 | pey rechazó el push (400) | `{"detail": "No se pudo enviar el cobro a ese celular.", "puede_usar_enlace": true}` |
| 502 | pey no contestó a tiempo o respondió 500 (el cobro queda *cancelado*) | `{"detail": "No se pudo confirmar el envío con pey. Intenta de nuevo.", "puede_usar_enlace": false}` |
| 502 | pey está ocupado (429) | `{"detail": "pey está ocupado. Intenta de nuevo en un minuto.", "puede_usar_enlace": false}` |
| 502 | pey rechazó la llave | `{"detail": "pey rechazó la llave del servidor", "puede_usar_enlace": false}` |
| 503 | Sin llave de pey, pey en mantenimiento, falla del almacén o, con `respaldo`, `WEB_ORIGIN` sin HTTPS | Mensajes de la spec 001 y de [enlace-de-respaldo.md](enlace-de-respaldo.md) |

Ninguna respuesta trae el celular completo (RF-083).

<a id="objeto-cobro-ampliado"></a>
## 6. Objeto cobro ampliado

Lo devuelven `POST /api/cobros/celular`, `POST /api/cobros/{id}/enlace`, `GET /api/cobros/{id}`, `POST /api/cobros/{id}/cancelar` y los eventos de `GET /api/cobros/{id}/eventos`. No hay ruta que liste cobros: la web guarda sus cobros anteriores y pide cada uno con `GET /api/cobros/{id}`. Mantiene todos los campos de hoy y agrega:

| Campo | Tipo | Cuándo | Requisitos |
|---|---|---|---|
| `canal` | `"qr"` o `"celular"` | Siempre | RF-080 |
| `celular_ultimos4` | texto de 4 dígitos | Solo con `canal = "celular"`; `null` en QR | RF-009, RF-010 |
| `enlace_url` | texto | Si hay enlace de respaldo; si no, `null` | RF-002 |
| `pagado_dos_veces` | booleano | Siempre; `true` solo con `canal = "celular"` y 2 pagos o más | RF-061 |
| `whatsapp` | objeto o `null` | `null` si no se pidió aviso. Si se pidió: `{"aviso": "pendiente" \| "enviado" \| "no_llego", "confirmacion": null \| "enviado" \| "no_llego"}` **[C2]** | RF-023, RF-025 |

Cada pago de `pagos[]` agrega `metodo`: `"CODI"` o `"CARD"` (RF-060). Los pagos anteriores a la 0007 dicen `"CODI"`.

En un cobro al celular, `qr` y `qr_imagen` son `null`.

### Eventos del canal

El canal de eventos no cambia: `estado`, `pago`, `cancelado`, `vencido` y `fin` llevan el objeto ampliado. **[C2]** Se agrega el evento `whatsapp`, con el objeto ampliado, cuando cambia `whatsapp.aviso` o `whatsapp.confirmacion`.

## 7. Ejemplos

Petición:

```json
{"monto": 1.5, "concepto": "Pastel", "celular": "55 1234 5678", "duracion_segundos": 1800, "avisar_whatsapp": true, "dispositivo": "<id del dispositivo>"}
```

Respuesta 201 (recortada):

```json
{
  "id": "c_01J…",
  "monto": 1.5,
  "concepto": "Pastel",
  "estado": "pendiente",
  "canal": "celular",
  "celular_ultimos4": "5678",
  "qr": null,
  "qr_imagen": null,
  "enlace_url": null,
  "duracion_segundos": 1800,
  "pagado_dos_veces": false,
  "whatsapp": {"aviso": "enviado", "confirmacion": null},
  "pagos": []
}
```

## 8. Lo que pey recibe

`POST /codi/pn` con `amount`, `phoneNumber` (10 dígitos), `concept`, `expiration = duracion_segundos`, `numRef` y `metadata: {"cobro_id": …}` (research R-2). pey devuelve esa `metadata` en el aviso dentro de `metadata.externalMetadata`. El registro de la llamada lleva el id del cobro, el `requestId` de pey y los últimos 4 dígitos del celular (RF-054).
