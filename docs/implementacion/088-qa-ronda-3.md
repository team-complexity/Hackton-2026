# QA ronda 3 (S4): regresión completa (#88)

- **Fecha:** 2026-12-09 *(regresión automatizada; medición física en demo pendiente de ventana con Hugo)*
- **Quién ejecuta:** Leonel Mendiola (`mendiolaleonel2002-debug`)
- **Commit base:** `33b87fd` (`main`)
- **Demo pública:** https://pago-facil.tail8d44cb.ts.net

## 1. Regresión automatizada (ejecutada el 2026-12-09)

| Suite | Comando | Resultado | Notas |
|---|---|---|---|
| Backend completo (cobros, webhooks, cuentas, avisos, cobro a distancia, migraciones) | `backend/.venv/bin/pytest backend/tests -q` | ✅ **460 passed, 78 skipped** | Las 78 omitidas requieren PostgreSQL local (corren en CI con Postgres 17) |
| Seguridad y arquitectura núcleo 001–003 | Revisión `#114` (`docs/revision-arquitectura-001-003.md`) | ⚠️ 7 bugs abiertos (`#178`–`#184`) | Todos asignados a su dueño |

## 2. Regresión manual en Android y iPhone (`docs/qa/`)

| # | Flujo / guía QA | Android | iPhone | Estado | Evidencia / observaciones |
|---|---|---|---|---|---|
| 1 | `/salud` responde `ok`, `llave_pey: true`, `secreto_aviso_pey: true`, `base_de_datos: responde` | ⏳ | ⏳ | Pendiente | Ejecutar con demo pública encendida |
| 2 | Registro e inicio de sesión (contraseña ≥ 12 caracteres) y cierre de sesión | ⏳ | ⏳ | Pendiente | Verificar tras corregir #183 |
| 3 | Cobro QR en mostrador (`docs/qa/guia-cobro-qr.md`): teclado, calculadora, duración, QR completo sin scroll (#163) | ⏳ | ⏳ | Pendiente | Comprobar que #161 y #163 siguen resueltos |
| 4 | Cobro real de $0.01 QR: sonido, animación «Pago recibido» y bocina de voz | ⏳ | ⏳ | Pendiente | Solo con cuentas propias y autorización de Hugo |
| 5 | Notificación push con web instalada en segundo plano (spec 005) | ⏳ | ⏳ | Pendiente | En iPhone requiere PWA instalada (iOS 16.4+) |
| 6 | Cobro al celular (`docs/qa/guia-cobro-al-celular.md`): push CoDi + enlace de respaldo | ⏳ | ⏳ | Pendiente | — |
| 7 | Regresión tras unir PRs nuevos (`#174` cuentas, `#188` cupones, `#192` entregas) | ⏳ | ⏳ | Pendiente | Ejecutar cuando se unan a `main` |

## 3. Medición de «menos de 3 segundos» en la demo pública

> **Meta (Constitución Principio VII):** QR en pantalla en `< 3 s` y aviso «Pago recibido» en `< 3 s` tras confirmación de pey.  
> **Estado:** ⏳ Pendiente de medición física con cronómetro sobre `https://pago-facil.tail8d44cb.ts.net` (en Ronda 1 el QR tuvo mediana de `3.6 s`, 9/10 en ≤ 5 s).

| Fecha y hora | Equipo y navegador | Red | Tiempo hasta QR (s) | Tiempo confirmación → aviso (s) | Cumple (< 3 s) |
|---|---|---|---:|---:|---|
| *Por medir* | *Android / Chrome* | *Datos móviles* | — | — | ⏳ |
| *Por medir* | *iPhone / Safari* | *Datos móviles* | — | — | ⏳ |
