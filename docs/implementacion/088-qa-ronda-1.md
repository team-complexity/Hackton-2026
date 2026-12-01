# QA ronda 1: web de cobro (#88)

- Fecha: 2026-11-30
- Quién prueba: Juan (Altairtm)
- Demo: https://pago-facil.tail8d44cb.ts.net

## Equipos

| Papel | Equipo | Sistema | Navegador o app | Red |
|---|---|---|---|---|
| Negocio | Computadora | Windows 11 | Chrome 158.0.8127.38 | Wifi de casa |
| Cliente y celular | iPhone 13 Pro max | iOS 27.2.1 | Safari y app de BBVA | Datos móviles (Telcel) |

## Resultados

| # | Qué se probó | Equipo | Resultado | Evidencia o bug |
|---|---|---|---|---|
| 1 | /salud responde con estado ok | Compu | ✅ | HTTP 200 en 1.7 s (30 nov, 21:40 aprox.) |
| 2 | /salud con las dos llaves en true | Compu | ✅ | `llave_pey: true`, `secreto_aviso_pey: true` |
| 3 | /salud con base_de_datos "responde" | Compu | ✅ | `base_de_datos: "responde"` |
| 4 | /salud con datos móviles y sin advertencia | iPhone | ✅ | Sin aviso de seguridad; `ok`, `true`, `true`, `responde` |
| 5 | La pantalla principal muestra PAGO FÁCIL y el teclado | Compu | ✅ | Se ven el nombre, el teclado completo y el botón Cobrar; nada cortado |
| 6 | La pantalla principal muestra PAGO FÁCIL y el teclado | iPhone | ✅ | Se ve completa, sin cortes ni desplazamiento de lado |
| 7 | Escribir un monto de más de 5 cifras enteras | iPhone | ✅ Por diseño | Se ignora el sexto dígito: lo pide la spec 002 (RF-068, QA-7). Para montos mayores se usa `×`. Observación: la tecla no da ninguna señal al ignorarse |
| 8 | Tocar dos veces seguidas el mismo número (por ejemplo, 77) | iPhone | ❌ | El segundo toque hace zoom en Safari. Bug #161 (Leonel) |
| 9 | Calculadora: `2 × 0.01 + 0.01 + 0.01` da un total de $0.04 | Compu | ✅ | |
| 10 | Calculadora: `⌫` borra solo el último carácter | Compu | ✅ | |
| 11 | Calculadora: `C` borra todo | Compu | ✅ | |
| 12 | Escribir el monto con el teclado físico de la computadora | Compu | ⚠️ Mejora | No responde: hay que hacer clic botón por botón. Ninguna spec lo pide (el PR #72 lo dejó pendiente). Propuesta de mejora: #162 (Leonel) |
| 13 | Al pulsar Cobrar aparece el QR | Compu | ✅ | 10 de 10 intentos, sin mensajes de error |
| 14 | El QR completo cabe en la pantalla | Compu | ❌ | El QR mide `70vw` (web/estilos.css), así que en una pantalla horizontal es más alto que la ventana. Ni con el zoom de Chrome al 25 % se ve completo: hay que hacer scroll. Bug #163 (Leonel, prioridad alta) |
| 15 | Cancelar cobro regresa al teclado | Compu | ✅ | 10 de 10 intentos |
| 16 | Pago real de $0.01 con la app de un banco: suena y muestra «Pago recibido» (spec 004, CE-001) | Compu + iPhone | ⏳ Pendiente | Juan no puede hacer el pago por ahora. Lo hace otro integrante con su propia cuenta |

## Medición de tiempo del QR (meta: 5 s o menos en 9 de 10)

| Intento | Segundos |
|---|---|
| 1 | 8.00 |
| 2 | 4.48 |
| 3 | 3.78 |
| 4 | 3.58 |
| 5 | 3.51 |
| 6 | 3.71 |
| 7 | 3.45 |
| 8 | 3.56 |
| 9 | 3.60 |
| 10 | 3.71 |

**Resultado:** 9 de 10 en 5 s o menos. ✅ Cumple la meta (spec 004, CE-007). Solo el primer intento tardó más (8.00 s), probablemente porque fue el primer cobro tras un rato sin uso. La mediana es 3.6 s. Medido a mano con cronómetro, en la compu (Chrome 158, wifi de casa), con cobros de $0.01 cancelados sin pagar.

## Mejoras propuestas

- #162 (asignado a Leonel): usar el teclado físico de la computadora en la pantalla de cobro.

## Errores encontrados

- #161 (asignado a Leonel): Safari en iPhone hace zoom al tocar dos veces seguidas una tecla del teclado de cobro.
- #163 (asignado a Leonel, prioridad alta): el QR no cabe en la pantalla de la computadora y hay que hacer scroll para verlo.
