# Guía rápida: comprobar la spec 005 de punta a punta

- **Plan**: [plan.md](plan.md) · **Contratos**: [contracts/](contracts/) · **Modelo**: [data-model.md](data-model.md)
- Es una guía de comprobación, no de implementación. Los pasos con dinero real son de **$0.01**, con cuentas propias y con la autorización de Hugo en ese momento (AGENTS.md §6).

---

## 1. Requisitos previos

- Las dependencias del backend instaladas con la librería nueva (`uv sync`; `pywebpush` queda fijada en `uv.lock`).
- La migración `0005` aplicada en la base de desarrollo, y en la de la demo antes de F6, con el comando de la spec 003 (RF-017), después de exportar la copia que pide RF-051 de la 003.
- Llaves VAPID generadas sin imprimirlas:

```bash
cd backend && uv run python scripts/generar_llaves_vapid.py
```

- `VAPID_CONTACTO` puesto por Hugo en `backend/.env` (y en `.env.demo`).
- Para comprobar sin ver los valores que las llaves están puestas, `GET /api/avisos/llave` debe responder 200.
- Demo encendida por el túnel con HTTPS (spec 003, `docs/operacion-demo.md`): los navegadores no instalan ni suscriben sin HTTPS.
- Un Android con Chrome, un iPhone con iOS 16.4 o posterior y una computadora con Chrome o Edge.

## 2. Pruebas automáticas (desde la raíz)

```bash
uv run --directory backend pytest -q
```

```bash
uv run --directory backend pytest ../web -q
```

```bash
uv run --directory backend ruff check .
```

```bash
uv run --directory backend ruff format --check .
```

**Resultado esperado:** todo en verde, con las pruebas nuevas de [plan §7](plan.md#7-estrategia-de-pruebas). Ninguna llama a pey ni a un servicio de notificaciones real.

## 3. Comprobación manual del corte 1

| # | Paso | Resultado esperado | CE |
|---|---|---|---|
| 1 | Abrir la demo en Android (Chrome), instalarla y abrirla desde el ícono | Abre como PAGO FÁCIL a pantalla completa, sin barra del navegador | CE-010 |
| 2 | Lo mismo en iPhone (Safari → Compartir → Agregar a pantalla de inicio) y en la computadora | Igual que el paso 1 | CE-010 |
| 3 | En el iPhone, abrir la demo en Safari **sin** instalar | Se ven los pasos para agregarla a la pantalla de inicio | — |
| 4 | En la web instalada, tocar «Activar avisos de pago» y aceptar | «Avisos de pago activados» | — |
| 5 | Tocar «Probar aviso» en Android y en iPhone; tocarlo 4 veces seguidas | Llega «Aviso de prueba…» sin monto, y cada uno vuelve a sonar; el cuarto intento dice «Espera un minuto para volver a probar» | CE-012 |
| 6 | Crear un cobro real de $0.01 **desde la web instalada** (en iPhone, Safari y la web instalada guardan sus datos aparte: un cobro creado en Safari no avisa a la web instalada), bloquear la pantalla y pagarlo desde la app del banco (en CoDi) | «PAGO FÁCIL · Recibiste $0.01 · <concepto> · <día> · <hora>» en menos de 5 s, en 9 de cada 10 intentos. Anotar los tiempos, con cronómetro desde que la app del banco confirma el pago (QT-4) | CE-001, CE-002 |
| 7 | Cerrar la web, pagar otro cobro de $0.01 y tocar la notificación | La web abre en el aviso de ese pago en menos de 3 s y sin volver a sonar | CE-003 |
| 8 | Con la web a la vista, pagar un cobro de $0.01 | Suena la página; la notificación aparece en silencio. En iPhone puede sonar también: anotarlo | — |
| 9 | Con la web instalada sin conexión, abrirla | «Sin conexión: no se puede cobrar. Revisa tu internet.» | — |
| 10 | Publicar una versión nueva y abrir la web instalada dos veces | La segunda apertura (o antes) ya trae la versión nueva | — |
| 11 | En un lugar con ruido, 4 integrantes oyen el sonido de pago y una notificación común | 4 de 4 los distinguen | CE-013 |
| 12 | Activar "reducir movimiento" y simular un pago | Pago recibido sin animación de movimiento | — |

## 4. Comprobación manual del corte 2

| # | Paso | Resultado esperado | CE |
|---|---|---|---|
| 1 | Con la página abierta y la bocina sin tocar, simular un pago de $150.00 en Android y en iPhone | Se oye «Recibiste ciento cincuenta pesos» después del sonido | CE-014 |
| 2 | Apagar la bocina y repetir | Solo el sonido | — |
| 3 | En un dispositivo sin voz en español | Solo el sonido, sin voz en otro idioma | — |
| 4 | Con la autorización de Hugo, pagar un cobro real de $0.01 con la página abierta | Se oye «Recibiste un centavo» después del sonido | #124 |

La bocina solo se construye si el corte 1 cerró a más tardar el jueves 3 de diciembre (plan QP-6).

## 5. Si algo falla

- **No llega ninguna notificación:** revisar `GET /api/avisos/llave` (200; si responde 503, faltan las llaves o `VAPID_CONTACTO` no empieza con `mailto:` o `https:`) y el registro del servidor («Notificación cobro=… resultado=…»). Después, «Probar aviso».
- **iPhone dejó de recibir:** abrir la web instalada (confirma la suscripción) y probar de nuevo.
- **El pago no aparece:** es un problema de la spec 001 o 003 (aviso de pey o consulta), no de esta.
