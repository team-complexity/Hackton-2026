# Modelo de datos: Spec 005 — Aviso de pago en todas partes

- **Plan**: [plan.md](plan.md) · **Migración**: `supabase/migraciones/0005_notificaciones.sql` (spec 003, RF-018, RF-062, `C-17`)

Todo lo nuevo se guarda solo desde el servidor:
- RLS activado y `revoke all` para `anon` y `authenticated` (spec 003, RF-022).
- Sin datos personales del dueño ni de quien paga (spec 003, RF-009).

---

## 1. `cobros.dispositivo_hash` (columna nueva)

| Campo | Tipo | Regla | Requisitos |
|---|---|---|---|
| `dispositivo_hash` | `char(64)`, opcional | SHA-256 en hex minúsculas del identificador que mandó la web al crear el cobro. Vacío si no lo mandó. Solo se escribe en el `insert`: no hay `update` en el código | RF-018, RF-051, RF-053; spec 001 RF-044, RF-045 |

- `Cobro.publico()` **no** lo incluye, así que nunca sale en `POST /api/cobros`, `GET /api/cobros/{id}`, los eventos del canal ni los registros (RF-052).
- La migración vuelve a crear `cobros_con_estado`, porque usa `c.*` (plan H-8).
- Check: `dispositivo_hash is null or dispositivo_hash ~ '^[0-9a-f]{64}$'`.

---

## 2. `dispositivos` (tabla nueva)

Una suscripción vigente por dispositivo (DP-4).

| Campo | Tipo | Regla | Requisitos |
|---|---|---|---|
| `dispositivo_hash` | `char(64)`, llave primaria | Hash del identificador (como en `cobros`) | RF-051 |
| `endpoint` | `text`, obligatorio | `https://`, máximo 2048, anfitrión permitido (research R-6) | RF-048 |
| `p256dh` | `text`, obligatorio | 87 caracteres base64url | RF-048 |
| `auth` | `text`, obligatorio | 22 caracteres base64url | RF-048 |
| `creado_en` | `timestamptz`, obligatorio | Primera suscripción | RF-008 |
| `confirmado_en` | `timestamptz`, obligatorio | Última vez que la web la mandó (alta o confirmación) | RF-012 |
| `retirado_en` | `timestamptz`, opcional | Cuando el servicio respondió 404 o 410. Una suscripción nueva del mismo dispositivo lo vuelve a vaciar | RF-024 |

**Estados de la suscripción:**

```text
(sin fila) ──alta──► vigente ──404/410 del servicio──► retirada
                       ▲                                  │
                       └──────────confirmación────────────┘
```

**Vigente** significa `retirado_en is null`. El `endpoint` no es único entre dispositivos: el mismo navegador con un identificador nuevo crea otra fila, y la vieja se retira al primer 404 o 410.

---

## 3. `notificaciones` (tabla nueva)

Una fila por pago notificado: es la constancia que evita repetir (RF-020) y que permite retomar después de un reinicio (spec 003, RF-063).

| Campo | Tipo | Regla | Requisitos |
|---|---|---|---|
| `transaccion_id` | `text`, llave primaria, `references pagos (transaccion_id)` | Un pago, una notificación | RF-020 |
| `cobro_id` | `text`, obligatorio, `references cobros (id)` | Para el registro | RF-025 |
| `dispositivo_hash` | `char(64)`, obligatorio, `references dispositivos (dispositivo_hash)` | El dispositivo del cobro | RF-017, RF-018 |
| `estado` | `text` | `pendiente`, `mandada`, `fallida` o `vencida` | RF-023, RF-024 |
| `intentos` | `int`, ≥ 0 | Envíos hechos (1 + reintentos, máximo 4) | RF-023 |
| `creada_en` | `timestamptz` | Reserva | — |
| `actualizada_en` | `timestamptz` | Último cambio | — |
| `clase_error` | `text`, opcional | `temporal`, `rechazada` o `vencida`. Nunca el cuerpo de la respuesta ni el `endpoint` | RF-025 |

**Estados de la notificación:**

```text
reservar (insert … on conflict do nothing)
   │  si ya existía → no se manda (RF-020)
   ▼
pendiente ──201/200──────────────► mandada
   │ ──404/410───────────────────► vencida   (y dispositivos.retirado_en = ahora)
   │ ──429/5xx/tiempo agotado────► pendiente (intentos + 1; reintento a los 5, 20 y 60 s, nunca antes de que termine el anterior)
   │ ──otro 4xx, o 4 intentos────► fallida
```

**Reserva:** el oyente de `registrar_pago` espera el `insert` antes de programar el envío. Así, si el servidor se cae después, la fila ya existe y se retoma (plan DP-16). Si la reserva falla por la base, se manda igual sin fila (QT-3).

**Al arrancar** se mandan las `pendiente` con `intentos < 4` y `creada_en` de hace menos de 24 h (el `TTL` del mensaje), con los reintentos que les queden. Las más viejas pasan a `fallida`. Al apagar, los envíos en curso se cancelan y quedan en `pendiente` (plan DP-16).

**Cuándo no se crea fila:**
- si el cobro no tiene `dispositivo_hash`;
- si su dispositivo no tiene suscripción vigente.

En ambos casos queda solo el registro «Pago sin dispositivo suscrito cobro=…».

---

## 4. Lo que no se guarda

| Dato | Dónde vive | Por qué |
|---|---|---|
| Identificador del dispositivo en claro | Solo en el `localStorage` del navegador | Plan DP-3 |
| Avisos de prueba | No se guardan; solo dejan registro | No son pagos (RF-015) |
| Límites por IP y por dispositivo | Memoria del servidor; empiezan de cero al reiniciar | Igual que la spec 001 (RF-034) |
| Preferencia de la bocina | `localStorage` del dispositivo | RF-044 |
| Pagos ya notificados en la página abierta, por `cobro_id` y `numero` | Memoria de la página (`postMessage` del trabajador, solo si la página no estaba a la vista) | Plan DP-9, QP-1, QT-1 |
| `transaccion_id` de pey en el navegador | No sale del servidor: el mensaje, la URL y el `tag` usan `cobro_id` y `numero` | Contrato de la spec 001, QP-1 |
