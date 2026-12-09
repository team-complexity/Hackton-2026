---
tipo: referencia
estado: aprobado
actualizado: 2026-12-09
etiquetas: [frontend, skills, agentes]
---

# SKILLS: skills de agentes para el frontend

Las skills guían cada paso del [flujo de trabajo](FLUJO_DE_TRABAJO.md): un agente de IA las carga y una persona las lee como lista de pasos. Cómo se invocan y qué decirle al agente al empezar: [FLUJO_DE_TRABAJO §2](FLUJO_DE_TRABAJO.md#2-cómo-se-usan-las-skills). Qué skill va en cada paso de una pantalla nueva: [FLUJO_DE_TRABAJO §3](FLUJO_DE_TRABAJO.md#3-pantalla-nueva-paso-a-paso).

Viven en `.claude/skills/` (las lee Claude Code) y en `.agents/skills/` (las leen otros agentes). Las de esta página son idénticas en las dos carpetas, salvo los scripts de `frontend-verificar` (`revisar_diseno.py` y `capturar.py`), que solo viven en `.claude/skills/`; los comandos los llaman por esa ruta. `web/tests/test_flujo_de_skills.py` falla si las copias se separan, si falta una skill de las tablas o si una ruta citada en el flujo deja de existir.

## Propias de PAGO FÁCIL

| Skill | Cuándo | Qué hace |
|---|---|---|
| `frontend-construir` | Al crear o cambiar una pantalla, un estilo o un texto de `web/` | Lee los documentos que mandan, define acción principal, dato clave y estados, diseña en 390 y 1440 px con piezas del catálogo |
| `frontend-antislop` | Antes de entregar, después de las skills `antislop` | Revisa las capturas contra las reglas propias: NN-01, NN-02, fondos, controles, tarjeta destacada, textos |
| `frontend-verificar` | Antes de cada commit que toque `web/` o el diseño | Corre las puertas: revisor de diseño, pruebas, lint, formato, capturas (`capturar.py`) y teclado |

## De terceros (copiadas sin cambios)

| Skill | Origen | Versión | Licencia | Cuándo |
|---|---|---|---|---|
| `antislop` | [miqdadbadjuber/anti-slop](https://github.com/miqdadbadjuber/anti-slop) | 3.2.23, `6732aee3015e8012054cdf51b320774bc0075bbb` | [MIT](licencias/anti-slop-MIT.txt) | Siempre que se toque interfaz |
| `antislop-ui` | ídem | ídem | ídem | Color, composición y piezas |
| `antislop-human` | ídem | ídem | ídem | Contraste, teclado y estados |
| `antislop-layoutmobile` | ídem | ídem | ídem | Cambios de tamaño |
| `antislop-copywriting` | ídem | ídem | ídem | Textos de pantalla |
| `antislop-code` | ídem | ídem | ídem | Comentarios |
| `humanizer` | [blader/humanizer](https://github.com/blader/humanizer) | 3.1.0, `8c307f367c91bd974002f10f2be2965d642c13df` | [MIT](licencias/humanizer-MIT.txt) | Textos largos y documentación |

Las licencias MIT exigen conservar su aviso: los textos completos están en [licencias/](licencias/).

## Orden de uso

```text
frontend-construir + antislop en modo during (con antislop-ui, -human, -layoutmobile, -copywriting)
→ frontend-antislop → frontend-verificar
```

`antislop` acompaña a `frontend-construir` desde el principio: en modo *during* se aplica mientras se diseña y se escribe. `humanizer` se usa al escribir o editar documentación y textos largos.

## Specs (opcionales)

Hacer spec, plan y tareas es opcional y lo decide quien construye (constitución). Quien los hace usa las skills de spec-kit (`speckit-*`, `entrevista-spec` y `qa-spec`) en el orden de la [constitución](../../.specify/memory/constitution.md) («Flujo de specs»), que empieza con `/speckit-specify` y aprueba cada paso antes del siguiente. Esas skills son del flujo general del equipo, no de esta bóveda, y su copia en `.agents/skills/` difiere en el frontmatter. En una pantalla, la spec no sustituye a la ficha ni a las skills de frontend: se usan las dos.

## Quién manda cuando se contradicen

1. [Constitución](../../.specify/memory/constitution.md)
2. `docs/frontend/` (esta bóveda)
3. `antislop` y sus skills
4. `humanizer`

`antislop` desconfía por defecto de degradados, texturas y mayúsculas. En PAGO FÁCIL tienen un motivo escrito y una regla: los degradados con grano son la identidad de la marca ([DESIGN §4](DESIGN.md#4-fondos)) y las mayúsculas tienen tres usos permitidos ([BRANDING_MANUAL §5](BRANDING_MANUAL.md#5-tipografía-de-marca)). No se quitan por esa skill; tampoco se agregan otros.

## Ajustes del proyecto

- `antislop` se usa en modo `during`: se aplica mientras se construye. Se le dice en el primer mensaje («antislop en modo during»); si no, pregunta. Si ofrece escribirse en `AGENTS.md` o `CLAUDE.md`, se contesta que no: en este repositorio esos archivos son personales y no se suben.
- Ninguna skill descarga ni actualiza nada sola. Actualizar es un cambio revisado: se reemplaza la carpeta en `.claude/skills/` y en `.agents/skills/`, y se anota aquí la versión.
- Una skill nueva se registra en [DECISIONES](DECISIONES.md) y en esta tabla antes de usarse.
