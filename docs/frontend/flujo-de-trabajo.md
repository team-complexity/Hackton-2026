# Flujo de trabajo de frontend

## Antes de la primera edición

El agente escribe en el chat este encargo y espera si hay preguntas:

```text
Tarea: <título>
Criterios:
1. <resultado que se ve, con la pantalla o el comando donde se comprueba>
Fuera de alcance: <lo que no se toca>
Supuestos: <lo decidido a partir de los documentos>
Preguntas: <ninguna, o la lista>
```

## Pasos

1. **Acordar el alcance.** Issue o spec. Una pantalla o un flujo por vez.
2. **Diseñar primero.** Prototipo navegable en 390 y 1440 px, aprobado antes de tocar `web/`.
3. **Documentar.** Si cambia el sistema visual o una regla, se edita su documento en el mismo pull request.
4. **Probar primero.** La prueba se escribe y se ve fallar (constitución, V).
5. **Implementar** con la skill `frontend-construir`.
6. **Revisar** con `frontend-antislop`.
7. **Verificar** con `frontend-verificar`.
8. **Entregar** según la constitución: pull request con la plantilla y guía QA. Se une a `main` solo con los cambios aprobados.

## Puertas

| Puerta | Comando o evidencia | Cuándo |
|---|---|---|
| Diseño | `python3 .claude/skills/frontend-verificar/revisar_diseno.py <carpeta>` | Antes de cada commit |
| Pruebas | `uv run --directory backend pytest ../web` | Antes de cada commit |
| Formato | `uv run --directory backend ruff check --config pyproject.toml ../web` | Antes de cada commit |
| Capturas | 320, 390 y 1440 px, antes y después | En el pull request |
| Aprobación | Visto bueno de quien decide la web de cobro | Antes de unir |

Las capturas generadas no se suben al repositorio.

## Qué se toma de `sypha-frontend` y qué no

| Se adopta | Se adapta | No se adopta |
|---|---|---|
| Estilos solo por tokens | El contraste se revisa con un script de Python | Monorepo con React y Astro |
| Cada pantalla con todos sus estados | Las skills viven dentro del repositorio | Trabajo directo en `main` |
| Documentación antes que código | Textos en español, no en inglés | Textos por catálogo ES/EN |
| Capturas locales, nunca en git | Puertas manuales; hooks de git en una segunda etapa | |
