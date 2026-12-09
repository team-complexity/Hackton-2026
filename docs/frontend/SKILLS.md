# Skills de frontend

Viven en `.claude/skills/` y, con el mismo contenido, en `.agents/skills/`.

## Propias

| Skill | Cuándo |
|---|---|
| `frontend-construir` | Al crear o cambiar una pantalla |
| `frontend-antislop` | Revisión propia de PAGO FÁCIL antes de entregar |
| `frontend-verificar` | Antes de cada commit que toque `web/` o el diseño |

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

## Quién manda cuando se contradicen

1. [Constitución](../../.specify/memory/constitution.md)
2. `docs/frontend/`
3. `antislop`
4. `humanizer`

`antislop` desconfía de degradados, retículas, texturas y mayúsculas puestas por defecto. Aquí tienen un motivo escrito: vienen de la referencia aprobada y están definidos en el [sistema visual](sistema-visual.md). No se quitan por esa regla; tampoco se agregan otros.

## Ajustes del proyecto

- `antislop` se usa en modo `during`: se aplica mientras se construye.
- Ninguna skill descarga ni actualiza nada sola. Actualizar es un cambio revisado: se reemplaza la carpeta y se anota aquí la versión.
