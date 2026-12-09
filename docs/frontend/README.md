---
tipo: indice
estado: aprobado
actualizado: 2026-12-09
etiquetas: [frontend, mapa]
---

# Frontend de PAGO FÁCIL: mapa de la documentación

Esta carpeta es la **fuente única** de cómo se diseña y se construye la web de cobro (`web/`). Cualquier persona o agente que toque una pantalla, un estilo, un texto o un icono trabaja con estos documentos. Si algo no está escrito aquí, no se decide sobre la marcha: se propone y se registra en [DECISIONES](DECISIONES.md) antes de construirlo.

> [!important] Empieza aquí
> ¿Vas a hacer o cambiar una pantalla, a mano o con un agente de IA? Sigue [FLUJO_DE_TRABAJO §3](FLUJO_DE_TRABAJO.md#3-pantalla-nueva-paso-a-paso): cada paso dice qué skill usar, cómo pedirla y qué entregar.
>
> No hace falta leer todo en cada tarea. Para lo demás, empieza por la fila de la tabla que responde tu pregunta y sigue sus enlaces.

La carpeta se abre como bóveda de Obsidian (`docs/frontend/.obsidian/`). También se lee bien en GitHub: los enlaces son relativos y en formato Markdown.

## Documentos

Cada documento es **dueño** de un tema. Lo que se repite en otro lado solo enlaza al dueño.

| Documento | Responde | Estado |
|---|---|---|
| [DESIGN](DESIGN.md) | Principios visuales, tokens (color, letra, espacio, radios, sombras), fondos, superficies, movimiento y escritorio | Aprobado |
| [BRANDING_MANUAL](BRANDING_MANUAL.md) | Nombre, marca gráfica, paleta de marca, voz, tono y vocabulario | Aprobado; la marca gráfica es provisional (#21) |
| [COMPONENTES](COMPONENTES.md) | Cada pieza de la interfaz: para qué sirve, anatomía, variantes, cuándo sí y cuándo no | Aprobado |
| [ICONOGRAFIA](ICONOGRAFIA.md) | Iconos propios: retícula, tonos, catálogo y cómo agregar uno | Aprobado |
| [PANTALLAS](PANTALLAS.md) | Cada vista y flujo: acción principal, dato clave, estados y composición en celular y escritorio | Aprobado |
| [IDIOMAS](IDIOMAS.md) | Español e inglés: cómo se elige el idioma, qué se traduce y cómo se agrega un texto | Aprobado |
| [REGLAS](REGLAS.md) | Lo que toda pantalla cumple: `NN-01`, `NN-02` y `FE-nn` | Aprobado |
| [FLUJO_DE_TRABAJO](FLUJO_DE_TRABAJO.md) | Entorno, cómo se usan las skills, pantalla nueva paso a paso, puertas y cómo se cambia el sistema | Aprobado |
| [SKILLS](SKILLS.md) | Skills de agentes que se usan, cuándo y cuál manda | Aprobado |
| [LISTA_DE_REVISION](LISTA_DE_REVISION.md) | Lo que se marca antes de entregar una pantalla | Aprobado |
| [DECISIONES](DECISIONES.md) | Registro de decisiones de diseño `DF-nn` con su motivo | Vivo |
| [GLOSARIO](GLOSARIO.md) | Qué significa cada término del sistema y cómo se llama en el código | Vivo |
| [plantillas/pantalla](plantillas/pantalla.md) | Ficha que se llena antes de diseñar una pantalla nueva | Plantilla |

Documentos de la web que viven junto al código: [web/ESTADOS.md](../../web/ESTADOS.md) (matriz de estados) y [web/ACCESIBILIDAD.md](../../web/ACCESIBILIDAD.md) (auditoría de accesibilidad).

## Quién manda

Cuando dos fuentes se contradicen, gana la de arriba:

1. [Constitución](../../.specify/memory/constitution.md) del proyecto.
2. Las specs aprobadas en `specs/`.
3. [REGLAS](REGLAS.md), empezando por `NN-01` y `NN-02`.
4. [DESIGN](DESIGN.md) y [BRANDING_MANUAL](BRANDING_MANUAL.md).
5. [COMPONENTES](COMPONENTES.md), [ICONOGRAFIA](ICONOGRAFIA.md) y [PANTALLAS](PANTALLAS.md).
6. Las skills de [SKILLS](SKILLS.md).

## Dónde vive cada cosa en el código

| Qué | Archivo |
|---|---|
| Tokens: el único lugar con colores literales | `web/tokens.css` |
| Estilos de todas las vistas | `web/estilos.css` |
| Armazón, barra superior y navegación | `web/index.html` |
| Vistas de cobro y de demostración | `web/js/vistas.js` |
| Acceso (iniciar sesión y crear cuenta) | `web/js/autenticacion.js` |
| Cobro al celular | `web/js/a_distancia.js` |
| Catálogo de iconos | `web/js/iconos.js` |
| Idiomas y selector ES/EN | `web/js/i18n.js` |
| Inglés de cada texto | `web/js/textos_en.js` |
| Fuente Host Grotesk y su licencia | `web/fuentes/` |
| Iconos de instalación de la PWA | `web/iconos/` |
| Pruebas de la web | `web/tests/` |
| Revisor de diseño | `.claude/skills/frontend-verificar/revisar_diseno.py` |
| Capturas en 320, 390 y 1440 px, español e inglés | `.claude/skills/frontend-verificar/capturar.py` |

## Mantener esta bóveda

- Cada documento empieza con su frontmatter (`tipo`, `estado`, `actualizado`, `etiquetas`). Al cambiar un documento se actualiza la fecha.
- Un cambio de token, pieza, icono o regla se documenta **en el mismo pull request** que lo construye.
- Las capturas de pantalla no se suben al repositorio.
- `.obsidian/` solo guarda `app.json`; el espacio de trabajo de cada quien queda fuera de git.
