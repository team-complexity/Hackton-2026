---
tipo: referencia
estado: aprobado
actualizado: 2026-12-08
etiquetas: [frontend, skills, agentes]
---

# SKILLS: skills de agentes para el frontend

Las skills guían a los agentes de IA en cada paso del [flujo de trabajo](FLUJO_DE_TRABAJO.md). Viven en `.claude/skills/` y, con el mismo contenido, en `.agents/skills/`. El script del revisor de diseño solo vive en `.claude/skills/frontend-verificar/`.

## Propias de PAGO FÁCIL

| Skill | Cuándo | Qué hace |
|---|---|---|
| `frontend-construir` | Al crear o cambiar una pantalla, un estilo o un texto de `web/` | Lee los documentos que mandan, define acción principal, dato clave y estados, diseña en 390 y 1440 px con piezas del catálogo |
| `frontend-antislop` | Antes de entregar, después de las skills `antislop` | Revisa las capturas contra las reglas propias: NN-01, NN-02, fondos, controles, tarjeta destacada, textos |
| `frontend-verificar` | Antes de cada commit que toque `web/` o el diseño | Corre las puertas: revisor de diseño, pruebas, lint, formato, capturas y teclado |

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
frontend-construir → antislop (+ antislop-ui, -human, -layoutmobile, -copywriting)
→ frontend-antislop → frontend-verificar
```

`humanizer` se usa al escribir o editar documentación y textos largos.

## Quién manda cuando se contradicen

1. [Constitución](../../.specify/memory/constitution.md)
2. `docs/frontend/` (esta bóveda)
3. `antislop` y sus skills
4. `humanizer`

`antislop` desconfía por defecto de degradados, texturas y mayúsculas. En PAGO FÁCIL tienen un motivo escrito y una regla: los degradados con grano son la identidad de la marca ([DESIGN §4](DESIGN.md#4-fondos)) y las mayúsculas tienen tres usos permitidos ([BRANDING_MANUAL §5](BRANDING_MANUAL.md#5-tipografía-de-marca)). No se quitan por esa skill; tampoco se agregan otros.

## Ajustes del proyecto

- `antislop` se usa en modo `during`: se aplica mientras se construye.
- Ninguna skill descarga ni actualiza nada sola. Actualizar es un cambio revisado: se reemplaza la carpeta en `.claude/skills/` y en `.agents/skills/`, y se anota aquí la versión.
- Una skill nueva se registra en [DECISIONES](DECISIONES.md) y en esta tabla antes de usarse.
