# Modelo de datos: Spec 007 — Cobro a distancia y WhatsApp (C1 y C2)

- **Fecha**: 2026-12-06
- **Plan**: [plan.md](plan.md)
- **Migración**: `supabase/migraciones/0007_cobro_a_distancia.sql` (una sola para C1 y C2, DP-3). Revisado con la QA del plan (QP-1 a QP-9). La #169 usa `0008` o la siguiente libre (DP-4).
- **Almacén en memoria**: tiene los mismos campos y las mismas reglas; las pruebas corren contra los dos.

El estado del cobro **no se guarda**: se sigue calculando en `cobros.py` y en la vista `cobros_con_estado` (pagado, cancelado, vencido, pendiente). Esta spec no agrega estados.

---

## 1. `cobros` (columnas nuevas)

| Columna | Tipo | Nulo | Por defecto | Para qué | Requisitos |
|---|---|---|---|---|---|
| `canal` | `text` | no | `'qr'` | `'qr'` o `'celular'`. Los cobros existentes quedan en `'qr'` | RF-005, RF-080 |
| `celular` | `char(10)` | sí | — | Los 10 dígitos del cliente; solo con `canal = 'celular'`. Nunca sale en `publico()` ni en registros (DP-11) | RF-004, RF-082, RF-083 |
| `pn_transaccion_id` | `text` | sí | — | `transactionId` que devolvió `POST /codi/pn`; único. Con él llega el aviso y se consulta `GET /transaction/{id}` | RF-006, RF-007 |
| `enlace_id` | `text` | sí | — | `id` del enlace de respaldo de pey; único. Con él llega `payment_link.status_updated` | RF-002, RF-073 |
| `enlace_url` | `text` | sí | — | URL del enlace para copiar y compartir | RF-002, RF-063 |
| `avisar_whatsapp` | `boolean` | no | `false` | La casilla "Avisar también por WhatsApp" al crear el cobro | RF-019, RF-065 |
| `whatsapp_aviso` | `text` | sí | — | Estado del aviso: vacío (no se pidió), `'pendiente'`, `'enviado'` o `'no_llego'` | RF-020, RF-023 |
| `whatsapp_confirmacion` | `text` | sí | — | Estado de la confirmación: vacío, `'enviado'` o `'no_llego'` | RF-024, RF-025 |
| `whatsapp_aviso_id` | `text` | sí | — | Id (`wamid…`) que Meta dio al aviso; con él se reconoce un estado `failed` posterior | RF-023 |
| `whatsapp_confirmacion_id` | `text` | sí | — | Id que Meta dio a la confirmación | RF-025 |

### Restricciones

```text
check (canal in ('qr', 'celular'))
check (celular is null or celular ~ '^[0-9]{10}$')
check (canal = 'qr' or (celular is not null and monto is not null and expira_en is not null))
check (canal = 'celular' or (celular is null and pn_transaccion_id is null and enlace_id is null))
check (whatsapp_aviso is null or whatsapp_aviso in ('pendiente', 'enviado', 'no_llego'))
check (whatsapp_confirmacion is null or whatsapp_confirmacion in ('enviado', 'no_llego'))
unique (pn_transaccion_id)
unique (enlace_id)
```

- Un cobro al celular siempre tiene monto (RF-067, QA-1) y vencimiento (RF-058, RF-081).
- `codi_qr_id` y `qr` quedan vacíos en un cobro al celular (H-4).
- Un push que pey **rechazó** (400) no deja fila: el cobro se descarta (DP-2). Si el dueño elige el enlace de respaldo, se crea un cobro nuevo con `canal = 'celular'`, sin `pn_transaccion_id` y con su enlace (DP-13).
- Un push con respuesta **dudosa** (tiempo agotado o 500) deja la fila con `cancelado_en` y sin `pn_transaccion_id`. Cuenta para los topes, y si el push sí salió y el cliente paga, el aviso la encuentra por `metadata.externalMetadata.cobro_id` (DP-2, DP-14, QP-1).

### Índice nuevo para los topes

```text
create index cobros_celular_por_fecha on cobros (celular, creado_en desc) where canal = 'celular';
```

El tope por cuenta usa el índice que ya existe, `cobros_por_negocio_y_fecha` (`0001`), con `canal = 'celular'`.

### Índices para los estados de Meta (C2)

```text
create unique index cobros_por_whatsapp_aviso on cobros (whatsapp_aviso_id) where whatsapp_aviso_id is not null;
create unique index cobros_por_whatsapp_confirmacion on cobros (whatsapp_confirmacion_id) where whatsapp_confirmacion_id is not null;
```

Con ellos se encuentra el cobro cuando Meta avisa que un mensaje quedó `failed`.

---

## 2. `pagos` (columna nueva)

| Columna | Tipo | Nulo | Para qué | Requisitos |
|---|---|---|---|---|
| `metodo` | `text` | sí | `'CODI'` o `'CARD'`, del `paymentMethod` de pey. Los pagos anteriores quedan vacíos y se leen como CoDi | RF-060 |

```text
check (metodo is null or metodo in ('CODI', 'CARD'))
```

- `monto_recibido` guarda lo que pey reporta como `amount`; `monto_base` guarda `amountBreakdown.base`. Con tarjeta, `amount` incluye la comisión, así que "monto distinto" compara `monto_base` (H-6, RF-076).
- `fuente` sigue siendo `'aviso'` o `'consulta'`.
- `transaccion_id` sigue siendo único en todo el sistema: un mismo pago que llega por aviso y por consulta se cuenta una vez (principio II).

---

## 3. `contactos_whatsapp` (tabla nueva, C2)

| Columna | Tipo | Nulo | Para qué | Requisitos |
|---|---|---|---|---|
| `celular` | `char(10)` | no (llave) | 10 dígitos, ya normalizados desde el `wa_id` (R-7) | RF-016 |
| `ultimo_mensaje_en` | `timestamptz` | no | Hora del último mensaje **del cliente**; decide texto libre o plantilla (ventana de 24 h) | RF-016, RF-021, RF-022 |

```text
check (celular ~ '^[0-9]{10}$')
```

- Una fila por teléfono, no por negocio: la demo usa **un solo número** de WhatsApp para todos los negocios, y la ventana de 24 h es entre ese número y el cliente.
- No se guarda el texto de los mensajes (§10 del plan).
- Se actualiza con `insert … on conflict (celular) do update set ultimo_mensaje_en = greatest(…)`, para que un mensaje viejo reenviado no mueva la hora hacia atrás.

---

## 4. `avisos_webhook` (sin cambios de esquema)

Guarda también el id de cada mensaje entrante de WhatsApp (`wamid…`) con `tipo = 'whatsapp.mensaje'` (DP-9). Es la misma barrera contra reenvíos que el `webhook-id` de pey.

---

## 5. `negocios` (sin cambios de esquema)

`negocios.plan` ya existe desde la `0006` con `'gratis'` por defecto. Lo nuevo es que el código lo lee: la clase `Cuenta` gana el campo `plan` (H-7). El paso a `'premium'` es manual, en la base (RF-071).

---

## 6. Vista `cobros_con_estado`

Se vuelve a crear con `drop view` y `create view`, igual que la `0005` (H-5), para que aparezcan las columnas nuevas de `c.*`. La lógica del estado no cambia. Se agrega:

| Columna | Cálculo | Requisitos |
|---|---|---|
| `pagado_dos_veces` | `c.canal = 'celular' and p.numero_de_pagos >= 2` | RF-061, DP-5 |

---

## 7. Seguridad de las tablas

Igual que en la `0005` y la `0006`:

```text
alter table contactos_whatsapp enable row level security;
revoke all on contactos_whatsapp, cobros_con_estado from anon, authenticated;
```

Solo el backend, con su propia conexión, lee y escribe.

---

## 8. Objeto `Cobro` en el código

```text
Cobro
├── (campos de hoy: id, monto, concepto, num_ref, creado_en, expira_en, fin_ventana,
│    codi_qr_id, qr, qr_imagen, cancelado_en, dispositivo_hash, negocio_id, pagos)
├── canal: "qr" | "celular"
├── celular: str | None            # nunca en publico()
├── pn_transaccion_id: str | None
├── enlace_id: str | None
├── enlace_url: str | None
├── avisar_whatsapp: bool
├── whatsapp_aviso: str | None
├── whatsapp_confirmacion: str | None
├── whatsapp_aviso_id: str | None        # nunca en publico()
└── whatsapp_confirmacion_id: str | None # nunca en publico()

Pago
└── metodo: "CODI" | "CARD" | None
```

`Cobro.publico()` agrega (contrato en [contracts/crear-cobro-celular.md](contracts/crear-cobro-celular.md)):
- `canal`;
- `celular_ultimos4` (por ejemplo `"4321"`), solo si `canal = 'celular'`;
- `enlace_url`, si hay enlace;
- `pagado_dos_veces`;
- `whatsapp`: `{ "aviso": …, "confirmacion": … }` o `null` si no se pidió.

---

## 9. Transiciones

### 9.1 Cobro al celular

```text
                 POST /api/cobros/celular
                          │
                ┌─────────┴──────────┐
         pey acepta push       pey rechaza (400)          respuesta dudosa (tiempo o 500)
                │                    │                          │
                │              (se descarta; 502 con    cancelado, sin enlace (DP-2);
                │               la opción de enlace)    un pago posterior entra como tardío
                │                    │
                │        POST /api/cobros/celular con respaldo = "enlace"
                │                    │
           pendiente ◀──── pendiente con enlace, sin push (DP-13)
                │
   ┌────────────┼──────────────┬────────────────┐
 aviso o      vence           cancela      POST …/enlace (solo pendiente)
 consulta       │                │              │
 PAID           │                │         pendiente con enlace
   │         vencido         cancelado          │
 pagado         │                │         aviso PAID del push o del enlace
   │         pago tardío     pago tardío        │
 segundo      (pagado)        (pagado)       pagado
 pago PAID
   │
 pagado dos veces
```

- Un pago que llega después de vencer o de cancelar se registra igual y el cobro pasa a pagado, como en la spec 001 (RF-074).
- `PROCESSING` y `PARTIAL` del enlace no cambian nada (RF-075).

### 9.2 Aviso por WhatsApp (`whatsapp_aviso`)

```text
(vacío) ── casilla marcada y push aceptado ──▶ pendiente ── Meta acepta ──▶ enviado
                                                  │                          │
                                            Meta rechaza          estado "failed" de Meta
                                                  ▼                          ▼
                                              no_llego                   no_llego
```

### 9.3 Confirmación por WhatsApp (`whatsapp_confirmacion`)

```text
(vacío) ── primer pago del cobro, con avisar_whatsapp ──▶ enviado
                                    │                        │
                              Meta rechaza          estado "failed" de Meta
                                    ▼                        ▼
                                no_llego                 no_llego
```

Un segundo pago no manda otra confirmación (DP-8).

---

## 10. Validaciones

| Dato | Regla | Error | Requisitos |
|---|---|---|---|
| Monto | Número mayor que 0, hasta `monto_maximo` (H-10); obligatorio | 422 | RF-003, RF-067 |
| Concepto | Regla de la spec 001 (hasta 40 letras imprimibles) | 422 | spec 001 |
| Celular | Se quitan espacios y guiones; quedan exactamente 10 dígitos. `+52` u otro prefijo se rechaza | 422 | RF-004 |
| Duración | Entera, entre 360 y 86 400 s; sin `0` (*sin vencimiento*) | 422 | RF-058, RF-081 |
| `avisar_whatsapp` | Booleano; por defecto `false` en el API (la web lo manda marcado, RF-066) | 422 | RF-019, RF-065 |
| Concepto y nombre del negocio con `avisar_whatsapp` | No coinciden con `https?://`, `www\.` ni `\b[a-z0-9-]+\.[a-z]{2,}\b`, sin distinguir mayúsculas (DP-16) | 422 | RF-019, RF-020 |
| `dispositivo` | Opcional; misma validación que `POST /api/cobros`; se guarda solo su hash en `dispositivo_hash` | 422 | RF-006, spec 005 |
| Topes | 5 por cuenta gratuita al día, 3 por celular al día, 3 cuentas por IP al día | 429 | RF-056, RF-068, RF-069 |
| Mensaje entrante | Texto recortado a 1 000 caracteres; no se guarda | — | RF-018 |
