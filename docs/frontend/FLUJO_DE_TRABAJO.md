---
tipo: proceso
estado: aprobado
actualizado: 2026-12-09
etiquetas: [frontend, flujo, calidad, skills]
---

# FLUJO_DE_TRABAJO: cómo se trabaja en el frontend

El camino de una tarea de interfaz, desde que se toma hasta que se une a `main`, para una persona o para un agente de IA. Sigue el flujo general de la [constitución](../../.specify/memory/constitution.md) («Flujo de desarrollo y calidad») y [docs/flujo-git-y-secretos.md](../flujo-git-y-secretos.md); aquí solo se agrega lo propio del frontend.

**Si vas a hacer una pantalla nueva, sigue la sección 3 en orden.** Cada paso dice qué skill usar y qué entregar.

## 1. Preparar el entorno (una vez)

Los comandos se corren desde la raíz del repositorio. Necesitas [uv](https://docs.astral.sh/uv/) y Python 3.11 o superior.

```bash
uv sync --directory backend
```

```bash
uv run --directory backend playwright install chromium webkit
```

El segundo instala los navegadores de las pruebas y de las capturas. Sin ellos, las pruebas fallan con «Looks like Playwright was just installed».

**Abrir la web en local.** El backend sirve la web en su mismo origen: la política de seguridad de la página (`connect-src 'self'`) no deja que la web hable con un servidor en otro puerto. Copia `backend/.env.example` a `backend/.env` como dice el [README](../../README.md#cómo-correrlo-en-local) y pon:

```text
CARPETA_WEB=../web
WEB_ORIGIN=http://localhost:8000
```

```bash
uv run --directory backend uvicorn app.main:app --port 8000
```

Abre http://localhost:8000 y crea una cuenta. `web/config.js` se queda con `servidor: ""`. Para revisar tamaños, usa el modo adaptable del navegador en 320, 390 y 1440 px.

**Las pruebas y las capturas no necesitan el backend real ni llaves:** usan `web/tests/servidor_simulado.py`, que entrega como QR una imagen de 1 × 1 que no es un QR (NN-01).

## 2. Cómo se usan las skills

Las skills son instrucciones escritas en `.claude/skills/<nombre>/SKILL.md`, con la misma copia en `.agents/skills/`. Cuáles hay y cuál manda: [SKILLS](SKILLS.md).

| Quién trabaja | Cómo usa una skill |
|---|---|
| Claude Code | La carga sola cuando la tarea coincide con su descripción. Para pedirla, escribe su nombre con barra: `/frontend-construir` |
| Otro agente que lee `.agents/skills/` | Pídela por su nombre: «usa la skill `frontend-construir`» |
| Un agente que no lee skills | Pídele que lea `.claude/skills/frontend-construir/SKILL.md` y lo siga |
| Una persona sin IA | Abre el `SKILL.md` y síguelo como lista de pasos. Los comandos son los mismos |

**Mensaje para arrancar con un agente.** Cópialo al empezar la sesión y cambia lo que va entre `<>`:

```text
Vamos a trabajar en el frontend de PAGO FÁCIL: <tarea, con su issue #nnn>.
Sigue docs/frontend/FLUJO_DE_TRABAJO.md §3 paso por paso.
Usa la skill frontend-construir y antislop en modo during.
Si antislop ofrece instalarse en AGENTS.md o CLAUDE.md, la respuesta es no.
Antes de diseñar, muéstrame la ficha de pantalla y espera mi aprobación.
Al final usa frontend-antislop y frontend-verificar, e infórmame cada puerta con su resultado.
```

Dos avisos sobre `antislop`:

- **Modo.** Pregunta si se usa *during* (mientras se construye) o *after* (auditoría al final). En PAGO FÁCIL es **during**: dilo en el primer mensaje, como arriba, y no vuelve a preguntar.
- **Instalación.** Puede ofrecer escribir un bloque en `AGENTS.md` o `CLAUDE.md`. En este repositorio esos archivos son personales y no se suben (`.gitignore`): contesta que no. Las skills ya están instaladas.

## 3. Pantalla nueva, paso a paso

| Paso | Qué haces | Skill o documento | Qué queda |
|---|---|---|---|
| 1. Tomar la tarea | Asígnate el issue en GitHub y crea la rama `feature/<número>-<descripción>` desde `main` al día ([flujo de trabajo §4](../../flujo-de-trabajo.md#4-cómo-se-trabaja-un-issue)). Si haces spec, plan y tareas (opcional), es con spec-kit: [SKILLS](SKILLS.md#specs-opcionales) | — | La rama |
| 2. Escribir el encargo | Llena el bloque de abajo y resuelve las preguntas antes de tocar código | — | El encargo, en el issue |
| 3. Llenar la ficha | Copia [la ficha de pantalla](plantillas/pantalla.md) en un comentario del issue y llénala: acción principal, dato clave, contenido, composición en 390 y 1440 px, estados. Si usas spec-kit, va en la carpeta de la spec | `frontend-construir`, sección «Antes de diseñar» | La ficha |
| 4. **Aprobación** | Aprueba la ficha, y toda pieza, token, icono o regla nueva que pida ([§5](#5-cómo-se-cambia-el-sistema)), quien es dueño de la web de cobro: Hugo, o Leonel si Hugo no está (constitución, «Equipo y responsabilidades»). La ficha aprobada cuenta como el mockup de la pantalla. **No se diseña ni se construye antes** | — | El visto bueno, en el issue |
| 5. Probar primero | Escribe en `web/tests/` la prueba del comportamiento nuevo y mírala fallar (constitución, V) | `frontend-construir` | La prueba en rojo |
| 6. Construir | Diseña en 390 px y después en 1440 px solo con piezas del catálogo. Conecta la vista como dice [PANTALLAS §5](PANTALLAS.md#5-cómo-se-agrega-una-vista). Todo texto con su inglés (NN-02) | `frontend-construir` con `antislop`, `antislop-ui`, `antislop-human`, `antislop-layoutmobile` y `antislop-copywriting` en modo during | La vista y sus pruebas en verde |
| 7. Revisar | Mira las capturas contra las reglas propias y marca la [lista de revisión](LISTA_DE_REVISION.md) | `frontend-antislop` | Lista marcada |
| 8. Verificar | Corre las puertas de la [§4](#4-puertas) | `frontend-verificar` | Cada puerta con su resultado |
| 9. Documentar | En el mismo cambio: la ficha resumida en [PANTALLAS](PANTALLAS.md), sus estados en [web/ESTADOS.md](../../web/ESTADOS.md), su nombre en el código en [GLOSARIO](GLOSARIO.md), las decisiones en [DECISIONES](DECISIONES.md) y todo lo que cambió, con su fecha en el frontmatter | `humanizer` para textos largos | Documentos al día |
| 10. Guía QA | Miguel escribe la guía QA de cada pantalla (constitución) en `docs/qa/guia-<pantalla>.md`, a partir de [la plantilla](../qa/plantilla-guia-qa.md); si no está, Juan, su respaldo. Quien construye se la pide en un comentario del issue en cuanto se aprueba la ficha, con la ficha y el «Cómo probarlo», para que esté lista antes de unir | — | La guía, enlazada en el pull request |
| 11. Entregar | Commits `tipo(ámbito): descripción en español` (`feat(web): …`, `docs(frontend): …`). Pull request hacia `main` con [la plantilla](../../.github/pull_request_template.md), `Closes #<número>` y las capturas adjuntas | — | El pull request |
| 12. Unir | Lo une quien lo hizo, con el CI en verde y su diff revisado (constitución). Después lo revisan Juan y Leonel; si algo salió mal, comentan o abren un issue | — | La pantalla en `main` |

**El encargo:**

```text
Tarea: <título>
Criterios:
1. <resultado que se ve, con la pantalla o el comando donde se comprueba>
Fuera de alcance: <lo que no se toca>
Supuestos: <lo decidido a partir de los documentos>
Preguntas: <ninguna, o la lista>
```

Para cambiar una pantalla que ya existe se siguen los mismos pasos. La ficha se puede omitir si no cambia su acción principal, su dato clave ni sus estados. Un cambio solo visual no necesita prueba nueva, pero no puede romper las existentes.

Si un paso no aplica (por ejemplo, «QR vencido» en una pantalla sin cobro), se anota «no aplica» con el motivo en la lista de revisión. Una puerta que no se pudo correr se anota en «Qué quedó pendiente» del pull request.

## 4. Puertas

Todas se corren antes de cada commit que toque `web/` o esta carpeta. Un paso que no se pudo correr se declara como no corrido.

| Puerta | Comando o evidencia | Qué comprueba |
|---|---|---|
| Diseño | `python3 .claude/skills/frontend-verificar/revisar_diseno.py web` | Contraste de tokens, colores fuera de `tokens.css`, recursos externos, indicios de QR falsos |
| Pruebas | `uv run --directory backend pytest ../web -q` | Comportamiento, accesibilidad, textos traducidos, iconos, tarjeta destacada, instalación, seguridad y este flujo, en Chromium y WebKit. Tarda unos 6 minutos; mientras trabajas, corre solo tu archivo: `uv run --directory backend pytest ../web/tests/<archivo>.py` |
| Pruebas del backend | `uv run --directory backend pytest -q` | Unos 20 segundos. Algunas leen `web/`: por ejemplo, que las páginas a las que regresa pey no tengan scripts (spec 007). Un cambio en la web puede romperlas |
| Lint | `uv run --directory backend ruff check --config pyproject.toml ../web` | Estilo de las pruebas |
| Formato | `uv run --directory backend ruff format --check --config pyproject.toml ../web` | Formato de las pruebas |
| Capturas | `uv run --directory backend python ../.claude/skills/frontend-verificar/capturar.py` | Cada vista en 320, 390 y 1440 px, en español y en inglés, fuera del repositorio. Falla si la consola tiene errores. Revisa desplazamiento horizontal, textos cortados, composición de escritorio y NN-01. Con `--movimiento-reducido` se ve sin animaciones; con `--vistas` se eligen las vistas |
| Teclado | Recorrer el flujo solo con teclado | Foco visible y orden lógico |

Las capturas se adjuntan al pull request y **no se suben al repositorio**. En un cambio a una vista que ya existía, se capturan antes (desde `main`) y después.

## 5. Cómo se cambia el sistema

Nada del sistema se cambia sobre la marcha (FE-28). Cada cambio necesita la aprobación del paso 4 y sigue su camino:

| Quiero… | Pasos |
|---|---|
| Una pantalla nueva | La [§3](#3-pantalla-nueva-paso-a-paso) completa |
| Un color, medida, sombra o degradado nuevo | Registrar en [DECISIONES](DECISIONES.md) → agregar a `web/tokens.css` → documentar en [DESIGN](DESIGN.md) → si es texto o fondo, comprobar contraste con el revisor |
| Una pieza nueva | [COMPONENTES § Cómo se agrega una pieza](COMPONENTES.md#cómo-se-agrega-una-pieza) |
| Un icono nuevo | [ICONOGRAFIA § Cómo se agrega un icono](ICONOGRAFIA.md#7-cómo-se-agrega-un-icono) |
| Cambiar una regla | Registrar en [DECISIONES](DECISIONES.md) con el motivo → aprobación → editar [REGLAS](REGLAS.md) y la [lista de revisión](LISTA_DE_REVISION.md) |
| Un texto de pantalla | Seguir [BRANDING_MANUAL §6 a §8](BRANDING_MANUAL.md#6-voz) y [IDIOMAS](IDIOMAS.md); si nombra una acción, que se llame igual en todo el flujo |
| Una sección de demostración | Elegir su acento (o proponer uno nuevo), su icono y su tarjeta destacada; agregarla a la tabla de [PANTALLAS §3](PANTALLAS.md#3-secciones-de-demostración) |
| Una librería o herramienta nueva | Comparativa escrita en el pull request, como pide la constitución (IX). Decide el dueño de la web de cobro |
| Una skill nueva o actualizada | [SKILLS § Ajustes del proyecto](SKILLS.md#ajustes-del-proyecto) |

## 6. Reglas para agentes de IA

- El agente lee primero [REGLAS](REGLAS.md) y la skill que corresponde.
- No inventa piezas, tokens, iconos ni textos fuera de estos documentos: si los necesita, los propone y espera aprobación.
- Al terminar informa cada puerta con su resultado y sugiere el mensaje de commit.
- Cada persona decide qué puede hacer su agente con git y responde por ello (constitución).
