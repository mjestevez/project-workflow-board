# Workflow Board

**Feature Board** es un plugin que abre un tablero web local para seguir el trabajo de los agentes y aprobar propuestas e implementaciones desde el navegador. Puedes conectarlo a cualquier conjunto de skills que publique un manifiesto compatible. El flujo decide qué trabajo aparece, qué roles lo ejecutan y en qué pasos interviene la persona.

![Tablero con seis agentes en paralelo, sus avatares en distintos pasos y dos features pendientes de aprobación](docs/tablero-demo.png)

La captura muestra el tablero real con seis agentes simulados trabajando en paralelo en el prototipo, el plan, la implementación, la reparación y las dos validaciones. Los avatares reflejan la actividad de cada rol mientras edita, lee, busca o ejecuta pruebas.

## Instalación del tablero

Necesitas Git, Python 3.9 o posterior y la CLI del agente instalada y autenticada.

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

Clona `https://github.com/mjestevez/workflow-board.git` y añade la ruta absoluta de las skills del tablero a la lista `skills` de `opencode.json(c)`. Añade también la carpeta de tus propias skills si quieres poder invocarlas desde el chat.

```json
{
  "skills": [
    "/ruta/mis-flujos/skills",
    "/ruta/workflow-board/plugins/feature-board/skills"
  ]
}
```

Si ya tenías una entrada para Feature Board, cambia su ruta a la del nuevo clon. Comprueba el descubrimiento con `opencode api skill.list`.

## Conecta tu propio conjunto de skills

Elige una skill como punto de entrada. Publica el manifiesto en `assets/workflow.json` dentro de esa skill y coloca las skills de los roles como carpetas hermanas. Esta es la estructura del ejemplo de revisión de documentos.

```text
skills/
├── doc-flow/
│   ├── SKILL.md
│   ├── assets/workflow.json
│   └── scripts/docs.py
└── doc-writer/
    └── SKILL.md
```

1. **Define la cola.** En `items`, indica la ruta del índice JSON dentro del proyecto, el nombre de sus campos, la carpeta de cada elemento y qué estados permiten iniciarlo o lo dan por terminado. Confirma los elementos iniciales en la rama base, que es de donde el tablero lee la cola.
2. **Conecta los roles y los pasos.** Usa `"contract": 6`. En `roles`, `skill: "doc-writer"` resuelve a `doc-writer/SKILL.md` junto a `doc-flow`. En `nodes`, `actions` y `steps`, define las columnas, la acción inicial `plan`, los pasos y el siguiente destino para cada resultado del agente.
3. **Declara las comprobaciones y el cierre.** `cli.script` se resuelve dentro de `doc-flow`. Los comandos se ejecutan con Python desde el worktree del elemento y devuelven JSON cuando el tablero recoge datos. `checks` define las comprobaciones previas a la aprobación. `close` y `git` describen cómo terminar el elemento y qué hacer con su rama.
4. **Entrega el control al tablero.** En el `SKILL.md` de entrada, indica al agente que invoque `feature-board` con la ruta absoluta de `doc-flow`. Para arrancarlo desde la terminal, ejecuta este comando en el checkout del proyecto.

```bash
python /ruta/workflow-board/plugins/feature-board/skills/feature-board/scripts/feature-board.py --workflow /ruta/mis-flujos/skills/doc-flow --executor codex --base main --browser open
```

Elige la rama base de tu proyecto y el ejecutor que uses (`codex`, `claude` u `opencode`). Añade `--push` si la política del proyecto publica la rama después de integrar. Puedes cerrar el servidor con **Cerrar tablero** o con el subcomando `stop` desde el mismo checkout. [Opciones del tablero](plugins/feature-board/skills/feature-board/references/feature-board.md)

### Ejemplo de revisión de documentos

En el proyecto, crea `reviews/index.json` con esta cola y `reviews/intro/log.md` con `# Registro`. Incluye ambos en un commit de la rama base.

```json
[{"slug": "intro", "name": "Revisar la introducción", "state": "todo", "after": []}]
```

En `doc-writer/SKILL.md`, define el rol con el nombre `doc-writer` y una descripción. Indícale que redacte `reviews/<id>/draft.md`, cambie la entrada correspondiente a `written` y devuelva `outcome: written`, un resumen y un asunto de commit. Si necesita una decisión, indícale que devuelva `outcome: blocked` con la pregunta. En una revisión, el rol actualiza el borrador a partir de los comentarios.

<details>
<summary>Manifiesto y CLI del ejemplo</summary>

Guarda este manifiesto como `doc-flow/assets/workflow.json`.

```json
{
  "contract": 6,
  "ui": {
    "title": "Doc review",
    "ready": "Listo para redactar."
  },
  "items": {
    "index": "reviews/index.json",
    "folder": "reviews/{id}",
    "fields": {
      "id": "slug",
      "title": "name",
      "status": "state",
      "depends_on": "after"
    },
    "ready": [
      "todo"
    ],
    "done": [
      "published"
    ]
  },
  "cli": {
    "script": "scripts/docs.py",
    "commands": {
      "check": [
        "check",
        "{id}"
      ],
      "publish": [
        "publish",
        "{id}"
      ]
    }
  },
  "git": {
    "branch": "doc/{id}",
    "squash": true,
    "integrate": true
  },
  "protected": [
    "published/"
  ],
  "close": {
    "record": {
      "file": "{folder}/log.md",
      "line": "- Aprobado ({date})"
    },
    "run": [
      "publish"
    ],
    "paths": [
      "{folder}/",
      "{index}",
      "published/"
    ],
    "status": "published"
  },
  "nodes": [
    {
      "id": "cola",
      "label": "Cola",
      "kind": "rest",
      "icon": "<path/>",
      "stages": [
        "new"
      ]
    },
    {
      "id": "redaccion",
      "label": "Redacción",
      "kind": "work",
      "icon": "<path/>",
      "statuses": [
        "drafting"
      ]
    },
    {
      "id": "lectura",
      "label": "Lectura",
      "kind": "gate",
      "icon": "<path/>",
      "stages": [
        "reading"
      ],
      "approve": "Publicar"
    },
    {
      "id": "publicado",
      "label": "Publicado",
      "kind": "rest",
      "icon": "<path/>",
      "stages": [
        "integration",
        "done"
      ]
    }
  ],
  "roles": {
    "writer": {
      "skill": "doc-writer",
      "label": "Redactor",
      "result": "outcome: written or blocked."
    }
  },
  "actions": {
    "plan": {
      "start": [
        {
          "step": "write"
        }
      ]
    },
    "reading:revise": {
      "start": [
        {
          "step": "write",
          "task": "Rewrite {id} with the reader's notes."
        }
      ]
    },
    "reading:approve": {
      "close": true
    }
  },
  "steps": {
    "write": {
      "role": "writer",
      "node": "redaccion",
      "text": "Redacta",
      "task": "Write {folder}/draft.md.",
      "on": {
        "written": {
          "subject": true,
          "end": "reading"
        },
        "blocked": {
          "block": true
        }
      }
    }
  },
  "checks": {
    "reading": [
      {
        "type": "command",
        "run": "check",
        "record": {
          "words": "words"
        }
      },
      {
        "type": "status",
        "status": "written"
      },
      {
        "type": "only-paths",
        "paths": [
          "{folder}/",
          "{index}"
        ]
      }
    ]
  }
}
```

Guarda este script como `doc-flow/scripts/docs.py`.

```python
import json, sys
from pathlib import Path
command, ident = sys.argv[1], sys.argv[2]
index = Path("reviews/index.json")
entries = json.loads(index.read_text(encoding="utf-8"))
entry = next(item for item in entries if item["slug"] == ident)
if command == "check":
    print(json.dumps({"words": len(Path(f"reviews/{ident}/draft.md").read_text(encoding="utf-8").split())}))
elif command == "publish":
    Path("published").mkdir(exist_ok=True)
    Path(f"published/{ident}.md").write_text(Path(f"reviews/{ident}/draft.md").read_text(encoding="utf-8"),
                                             encoding="utf-8")
    entry["state"] = "published"
    index.write_text(json.dumps(entries), encoding="utf-8")
    print(json.dumps({"published": ident}))
```

</details>

Al pulsar **Iniciar**, el tablero abre un worktree en `doc/intro` y ejecuta el rol de redacción. Comprueba el borrador y deja la tarjeta en **Lectura**. Puedes pedir cambios o pulsar **Publicar** para que el cierre genere `published/intro.md` e integre el resultado. [Prueba de integración de este flujo](scripts/test-feature-board.py#L1740)

### Integración con Project Workflow

[Project Workflow](https://github.com/mjestevez/project-workflow-skills) ya incluye un manifiesto para `feature-flow`. Si tienes ambos plugins instalados, invoca `feature-flow` y elige el modo interactivo. Su [referencia del manifiesto](https://github.com/mjestevez/project-workflow-skills/blob/main/plugins/project-workflow/skills/feature-flow/references/workflow-manifest.md) documenta opciones adicionales como prototipos, validaciones y ramas en paralelo.

## Cómo funciona por dentro

1. **El flujo lo define la skill.** El tablero lee `assets/workflow.json` de la carpeta indicada por `--workflow`. El manifiesto declara el índice de trabajo, los comandos de la skill, los roles, las transiciones, las comprobaciones y el cierre.
2. **Python sirve la interfaz y controla la ejecución.** `feature-board.py` sirve `board.html` en `127.0.0.1`, expone una API con token y transmite eventos a la interfaz. Cada etapa ejecuta el rol declarado en una sesión no interactiva de la CLI y registra su actividad. El estado se guarda en `project-workflow-board/` dentro del directorio común de Git.
3. **Cada elemento usa su propio worktree.** El tablero crea la rama que declara `git.branch` y ejecuta los pasos. Al cerrar, aplica las operaciones del manifiesto y, si el flujo habilita la integración, incorpora el resultado a la rama base.

## Pruebas

Indica a la suite la ruta de un checkout compatible de Project Workflow. Las pruebas crean repositorios temporales y simulan las sesiones del agente.

```bash
python -B scripts/test-feature-board.py /ruta/project-workflow-skills/plugins/project-workflow/skills/feature-flow
```
