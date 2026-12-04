# Workflow Board

**Feature Board** es un plugin que abre un tablero web local para seguir el trabajo de los agentes y aprobar propuestas e implementaciones desde el navegador. Con Project Workflow puedes iniciar features, ver sus dependencias y revisar el resumen, el diff y, cuando corresponda, el prototipo antes de dar cada aprobación.

![Tablero con seis agentes en paralelo, sus avatares en distintos pasos y dos features pendientes de aprobación](docs/tablero-demo.png)

La captura muestra el tablero real con seis agentes simulados trabajando en paralelo en el prototipo, el plan, la implementación, la reparación y las dos validaciones. Los avatares reflejan la actividad de cada rol mientras edita, lee, busca o ejecuta pruebas.

## Configuración en tus skills

Necesitas Git, Python 3.9 o posterior y la CLI del agente instalada y autenticada. Para ejecutar el flujo de features, instala también [Project Workflow](https://github.com/mjestevez/project-workflow-skills).

### Codex

```powershell
codex plugin marketplace add mjestevez/workflow-board
codex plugin add feature-board@mjestevez-workflow-board
```

Si usabas la copia del marketplace anterior, retira esa instalación con `codex plugin remove feature-board@mjestevez-workflows`. Comprueba la nueva con `codex plugin list` y abre un chat nuevo.

### Claude Code

```bash
claude plugin marketplace add mjestevez/workflow-board
claude plugin install feature-board@mjestevez-workflow-board
```

Si usabas la copia anterior, ejecuta `claude plugin uninstall feature-board@mjestevez-workflows`. Recarga los plugins con `/reload-plugins` o abre una sesión nueva.

### OpenCode 2

Clona `https://github.com/mjestevez/workflow-board.git` y añade la ruta absoluta de las skills del tablero a la lista `skills` de `opencode.json(c)`. Conserva también la entrada de Project Workflow.

```json
{
  "skills": [
    "/ruta/project-workflow-skills/plugins/project-workflow/skills",
    "/ruta/workflow-board/plugins/feature-board/skills"
  ]
}
```

Si ya tenías una entrada para Feature Board, cambia su ruta a la del nuevo clon. Comprueba el descubrimiento con `opencode api skill.list`.

## Uso

Desde el checkout de tu proyecto, pide al agente «Usa la skill `feature-flow`» y elige el tablero web. También puedes invocar directamente la skill `feature-board` o abrir el tablero desde una terminal.

```bash
python /ruta/workflow-board/plugins/feature-board/skills/feature-board/scripts/feature-board.py --workflow /ruta/project-workflow-skills/plugins/project-workflow/skills/feature-flow --executor codex --base main --browser open
```

Adapta `--base` a la rama principal del proyecto y `--executor` a `codex`, `claude` u `opencode`. Añade `--push` si la política del proyecto publica la rama después de integrar. Puedes cerrar el servidor con el botón **Cerrar tablero** o con el subcomando `stop` desde el mismo checkout. [Opciones y contrato del ejecutor](plugins/feature-board/skills/feature-board/references/feature-board.md)

## Cómo funciona por dentro

1. **El flujo lo define la skill.** El tablero lee `assets/workflow.json` de la carpeta indicada por `--workflow`. El manifiesto declara el índice de trabajo, los comandos de la skill, los roles, las transiciones, las comprobaciones y el cierre. Otra skill puede publicar un manifiesto compatible para usar el mismo tablero. [Contrato del manifiesto de Project Workflow](https://github.com/mjestevez/project-workflow-skills/blob/main/plugins/project-workflow/skills/feature-flow/references/workflow-manifest.md)
2. **Python sirve la interfaz y controla la ejecución.** `feature-board.py` sirve `board.html` en `127.0.0.1`, expone una API con token y transmite eventos a la interfaz. Cada etapa ejecuta el rol declarado en una sesión no interactiva de la CLI y registra su actividad. El estado se guarda en `project-workflow-board/` dentro del directorio común de Git.
3. **Cada feature usa su propio worktree.** El tablero crea una rama `feature/<id>`, ejecuta los pasos y espera en los puntos de aprobación. Tras la aprobación final aplica el cierre, rebasa sobre la rama principal, concentra los cambios en un commit, integra con fast-forward y retira el worktree.

## Pruebas

Indica a la suite la ruta de un checkout compatible de Project Workflow. Las pruebas crean repositorios temporales y simulan las sesiones del agente.

```bash
python -B scripts/test-feature-board.py /ruta/project-workflow-skills/plugins/project-workflow/skills/feature-flow
```
