---
tipo: proceso
estado: aprobado
actualizado: 2026-12-08
etiquetas: [frontend, flujo, calidad]
---

# FLUJO_DE_TRABAJO: cómo se trabaja en el frontend

El camino de una tarea de interfaz, desde que se toma hasta que se une a `main`. Sigue el flujo general de la [constitución](../../.specify/memory/constitution.md) («Flujo de desarrollo y calidad») y [docs/flujo-git-y-secretos.md](../flujo-git-y-secretos.md); aquí solo se agrega lo propio del frontend.

## 1. Preparar el entorno

```bash
uv run --directory backend uvicorn app.main:app --port 8000
```

```bash
uv run --directory backend python -m http.server 5173 --directory ../web
```

Con `servidor: "http://localhost:8000"` en `web/config.js` (ese cambio no se sube), la web abre en http://localhost:5173. Para revisar tamaños, usa el modo adaptable del navegador en 320, 390 y 1440 px.

Las pruebas de la web no necesitan el backend real: usan `web/tests/servidor_simulado.py`, que entrega como QR una imagen de 1 × 1 que no es un QR (NN-01).

## 2. Antes de la primera edición

Quien hace la tarea (persona o agente) escribe este encargo y resuelve las preguntas antes de tocar código:

```text
Tarea: <título>
Criterios:
1. <resultado que se ve, con la pantalla o el comando donde se comprueba>
Fuera de alcance: <lo que no se toca>
Supuestos: <lo decidido a partir de los documentos>
Preguntas: <ninguna, o la lista>
```

Si la tarea crea una pantalla, llena también la [ficha de pantalla](plantillas/pantalla.md).

## 3. Pasos

1. **Acordar el alcance.** Un issue o una spec. Una pantalla o un flujo por vez.
2. **Leer lo que manda.** [REGLAS](REGLAS.md), y de [DESIGN](DESIGN.md), [COMPONENTES](COMPONENTES.md) y [PANTALLAS](PANTALLAS.md) lo que toque la tarea.
3. **Diseñar primero.** En 390 px y después en 1440 px, solo con piezas del catálogo. Si hace falta algo que no existe, se detiene la tarea y se sigue la sección 5.
4. **Probar primero.** La prueba del comportamiento nuevo se escribe y se ve fallar antes de implementarlo (constitución, V). Un cambio solo visual no necesita prueba nueva, pero no puede romper las existentes.
5. **Implementar** con la skill `frontend-construir`. Se conservan los `data-prueba` y la lógica de `web/js/`: un rediseño no cambia el comportamiento.
6. **Revisar** con la skill `frontend-antislop` y la [lista de revisión](LISTA_DE_REVISION.md).
7. **Verificar** con la skill `frontend-verificar`: las puertas de la sección 4.
8. **Documentar** en el mismo pull request todo token, pieza, icono, regla o pantalla que cambió, con su fecha en el frontmatter.
9. **Entregar:** rama `feature/<número>-<descripción>`, commits `tipo(ámbito): descripción en español` (por ejemplo `feat(web): …`, `docs(frontend): …`), pull request con su guía QA y capturas antes y después.

## 4. Puertas

Todas se corren antes de cada commit que toque `web/` o esta carpeta. Un paso que no se pudo correr se declara como no corrido.

| Puerta | Comando o evidencia | Qué comprueba |
|---|---|---|
| Diseño | `python3 .claude/skills/frontend-verificar/revisar_diseno.py web` | Contraste de tokens, colores fuera de `tokens.css`, recursos externos, indicios de QR falsos |
| Pruebas | `uv run --directory backend pytest ../web -q` | Comportamiento, accesibilidad, iconos, tarjeta destacada, instalación y seguridad, en Chromium y WebKit |
| Lint | `uv run --directory backend ruff check --config pyproject.toml ../web` | Estilo de las pruebas |
| Formato | `uv run --directory backend ruff format --check --config pyproject.toml ../web` | Formato de las pruebas |
| Capturas | 320, 390 y 1440 px de cada vista tocada, antes y después | Desplazamiento horizontal, textos cortados, composición de escritorio, NN-01 |
| Teclado | Recorrer el flujo solo con teclado | Foco visible y orden lógico |
| Aprobación | Visto bueno de quien decide la web de cobro | Antes de unir a `main` |

Las capturas se adjuntan al pull request y **no se suben al repositorio**.

## 5. Cómo se cambia el sistema

Nada del sistema se cambia sobre la marcha (FE-28). Cada cambio sigue su camino:

| Quiero… | Pasos |
|---|---|
| Un color, medida, sombra o degradado nuevo | Registrar en [DECISIONES](DECISIONES.md) → agregar a `web/tokens.css` → documentar en [DESIGN](DESIGN.md) → si es texto o fondo, comprobar contraste con el revisor |
| Una pieza nueva | [COMPONENTES § Cómo se agrega una pieza](COMPONENTES.md#cómo-se-agrega-una-pieza) |
| Un icono nuevo | [ICONOGRAFIA § Cómo se agrega un icono](ICONOGRAFIA.md#7-cómo-se-agrega-un-icono) |
| Una pantalla nueva | [Ficha de pantalla](plantillas/pantalla.md) → aprobación → ficha en [PANTALLAS](PANTALLAS.md) → estados en [web/ESTADOS.md](../../web/ESTADOS.md) |
| Cambiar una regla | Registrar en [DECISIONES](DECISIONES.md) con el motivo → aprobación → editar [REGLAS](REGLAS.md) y la [lista de revisión](LISTA_DE_REVISION.md) |
| Un texto de pantalla | Seguir [BRANDING_MANUAL §6 a §8](BRANDING_MANUAL.md#6-voz); si nombra una acción, que se llame igual en todo el flujo |
| Una sección de demostración | Elegir su acento (o proponer uno nuevo), su icono y su tarjeta destacada; agregarla a la tabla de [PANTALLAS §3](PANTALLAS.md#3-secciones-de-demostración) |
| Una librería o herramienta nueva | Comparativa escrita en el pull request, como pide la constitución (IX). Decide el dueño de la web de cobro |

## 6. Trabajar con agentes de IA

- El agente lee primero [REGLAS](REGLAS.md) y la skill que corresponde ([SKILLS](SKILLS.md)).
- El agente no inventa piezas, tokens ni textos fuera de estos documentos: si los necesita, los propone y espera aprobación.
- Al terminar, el agente informa cada puerta con su resultado y sugiere el mensaje de commit.
- Cada persona decide qué puede hacer su agente con git y responde por ello (constitución).
