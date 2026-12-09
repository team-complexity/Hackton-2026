# QA ronda 2: registro, cobro al celular, historial y apps (#88)

- **Fecha:** 2026-12-09
- **Quién ejecuta:** Leonel Mendiola (`mendiolaleonel2002-debug`)
- **Commit base:** `33b87fd` (`main`)
- **Entorno probado:** Local automatizado (`pytest`, `ruff`) + revisión de código y guías QA (`docs/qa/guia-cobro-al-celular.md`). Las pruebas físicas en Android/iPhone con dinero real ($0.01) quedan marcadas como pendientes hasta encender la demo pública (`https://pago-facil.tail8d44cb.ts.net`).

## Equipos

| Papel | Equipo | Sistema | Navegador o app | Red |
|---|---|---|---|---|
| QA automatizada | Mac local | macOS | Python 3.13 / `pytest` (460 pruebas) | Local |
| Celular Android (físico) | *Pendiente* | Android | Chrome + app banco CoDi | Datos móviles |
| Celular iPhone (físico) | *Pendiente* | iOS 16.4+ | Safari (PWA instalada) + app banco CoDi | Datos móviles |

## Resultados

| # | Qué se probó | Entorno | Resultado | Evidencia o bug |
|---|---|---|---|---|
| 1 | Registro, inicio de sesión, cierre de sesión y aislamiento entre negocios (#24, #30) | Backend (`pytest`) | ✅ | `backend/tests/test_cuentas.py` en verde (parte de `460 passed`) |
| 2 | Cierre de sesión limpia `localStorage` y detiene escuchas ante `401` | Revisión web (`web/js/`) | ❌ | No borra `pago_facil_escucha`/`pago_facil_avisados`. Bug **#183** (Leonel) |
| 3 | Navegación a vistas demo (historial, cuentas, cupones) con QR activo o teclado físico | Revisión web (`web/js/app.js`) | ❌ | `estado.vista` no se actualiza; timer de 250 ms expulsa al QR. Bug **#183** (Leonel) |
| 4 | Cobro a distancia: push CoDi y enlace de pago de respaldo (#36, spec 007) | Backend (`pytest`) | ✅ | Pruebas automatizadas en verde con pey simulado |
| 5 | Seguridad CSRF en `POST /api/auth/*` y límite de tamaño de cuerpo | Revisión backend | ❌ | `/api/auth/cerrar-sesion` fuera de `OrigenEnPosts` y sin tope de bytes. Bug **#179** (Hugo) |
| 6 | Paridad memoria vs PostgreSQL en `crear_cuenta` y vistas SQL encadenadas | Revisión BD (`0008`) | ❌ | `_SQL_CREAR_CUENTA` ignora `plan`/`Reloj` y `cobros_con_estado` usa `SELECT c.*`. Bug **#184** (Juan / Hugo) |
| 7 | Guía `docs/qa/guia-cobro-al-celular.md` en Android y iPhone con $0.01 real | Demo pública | ⏳ Pendiente | Requiere demo encendida y autorización de Hugo para $0.01 |
| 8 | App Android (#78/#79) y App iOS (#82/#83) | Celulares físicos | ⏳ Pendiente | Pendiente de compilación instalable |

## Errores encontrados y reportados

- **#178** (`@HugoAI23`): `CARPETA_WEB=../web` expone `web/tests/*` y docs en la URL pública.
- **#179** (`@HugoAI23`): Logout CSRF en `POST /api/auth/*` y falta de límite de cuerpo en rutas públicas.
- **#180** (`@HugoAI23`): Condición de carrera en `RepositorioCobros.cancelar` frente a pagos concurrentes.
- **#181** (`@HugoAI23`): HTTP 500 no controlados en `pey.py` (`_pago_de`) y `autenticacion.py` (`hash_token`).
- **#182** (`@HugoAI23`): Crecimiento no acotado en RAM (`RepositorioCobros`, `eventos.py`, `ReintentosDeAvisos`).
- **#183** (`@mendiolaleonel2002-debug`): Fuga de `localStorage` al cerrar sesión y `estado.vista` desincronizado en vistas demo.
- **#184** (`@Altairtm`, `@HugoAI23`): Paridad en `crear_cuenta` y vistas SQL encadenadas con `SELECT c.*`.
