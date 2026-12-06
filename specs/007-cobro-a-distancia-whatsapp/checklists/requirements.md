# Checklist de calidad de la spec: 007 Cobro a distancia y asistente de WhatsApp

**Propósito**: validar que la spec esté completa y bien escrita antes de la entrevista y del plan
**Creada**: 2026-12-06
**Spec**: [spec.md](../spec.md)

## Calidad del contenido

- [x] Sin detalles de implementación (lenguajes, frameworks, APIs)
- [x] Centrada en el valor para el negocio y su cliente
- [x] Escrita para personas no técnicas
- [x] Todas las secciones obligatorias completas

## Completitud de los requisitos

- [x] No quedan marcas `[NECESITA ACLARACIÓN]` en los cortes 1 y 2. Quedan 2 del corte 3, diferidas por decisión de Hugo (E-5)
- [x] Los requisitos se pueden probar y no son ambiguos
- [x] Los criterios de éxito se pueden medir
- [x] Los criterios de éxito no dependen de la tecnología
- [x] Todos los escenarios de aceptación están definidos
- [x] Los casos límite están identificados, incluidos los cuatro del principio VIII
- [x] El alcance está delimitado (§5)
- [x] Las dependencias y los supuestos están identificados (§7)

## Lista para el plan

- [x] Cada requisito funcional tiene criterio de aceptación claro
- [x] Las historias cubren los recorridos principales
- [x] La funcionalidad cumple los resultados medibles de los criterios de éxito
- [x] No se filtran detalles de implementación a la spec

## Notas

- Como en la spec 001, se nombran pey, CoDi, push CoDi, el enlace de pago, Meta, WhatsApp, la ventana de 24 horas y las plantillas porque son parte del dominio y de las reglas del hackathon, no decisiones de implementación. Los nombres de eventos de pey (`codi.pn.payment_received`, `payment_link.status_updated`) y Tailscale Funnel solo aparecen en §7, como supuestos que la QA comprueba.
- Se corrigió en la redacción que el push de pey es `POST /codi/pn` (no `/codi/push`, como decían el plan del hackathon y la entrada). La spec no nombra la ruta: eso va en el plan.
- El modelo de IA y el diseño de las tablas quedan fuera de la spec, en `plan.md` y en #169.
- Las 3 marcas abiertas se resuelven en `/entrevista-spec 007` antes de `/qa-spec 007`. Solo la de RF-002 toca los cortes 1 y 2; las otras dos son del corte 3.
- 2026-12-06, segunda iteración: por decisión de Hugo, la spec se partió en tres cortes (§1.2). El asistente del giro pasó al corte 3 y no condiciona a los otros dos. Se agregó la Historia 3 (el dueño cobra por WhatsApp desde la web, sin IA) y se renumeraron los RF (RF-001 a RF-056) y los CE (CE-001 a CE-010). Se revisó otra vez cada punto del checklist: sigue pasando todo salvo las 3 marcas.
- 2026-12-06, entrevista (E-1 a E-5): el enlace de pago pasa a ser respaldo del push y sin propina; la duración usa el selector de la spec 004 sin *sin vencimiento*; push y WhatsApp son una acción con casilla; el cobro a distancia vive en la pantalla de cobro; las dudas del corte 3 se contestan antes de planearlo. Nuevos RF-057 a RF-066 (se agregaron al final de la numeración para no mover los demás) y caso nuevo de cobro pagado dos veces (RF-061).
- 2026-12-06, QA (QA-1 a QA-7) aplicada y spec **Aprobada**: monto fijo a distancia; topes diarios (5 por cuenta gratuita, 3 por celular, 3 cuentas por IP) con cuenta Premium sin el tope por cuenta; reglas del enlace de respaldo; vista de espera como el QR; celular completo solo para su cobro; dependencias externas con dueño. Nuevos RF-067 a RF-084. Errata "Generar QR" → "Cobrar" corregida. Se comprobó que RF-001 a RF-084 se definen una sola vez y que toda cita apunta a un RF o CE existente.
- 2026-12-06, plan: C-19 (QP-5 del plan) aplicado a RF-002, RF-062 e Historia 1 escenario 3: el enlace de pey no tiene campo de concepto, así que el concepto se muestra en la web y en WhatsApp. Sin otros cambios a la spec.
