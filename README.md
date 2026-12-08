# Workflow Board

**Feature Board** es un plugin que abre un tablero web local para seguir el trabajo de los agentes y aprobar propuestas e implementaciones desde el navegador. Puedes conectarlo a cualquier conjunto de skills que publique un manifiesto compatible. El flujo decide qué trabajo aparece, qué roles lo ejecutan y en qué pasos interviene la persona.

![Tablero con seis agentes en paralelo, sus avatares en distintos pasos y dos features pendientes de aprobación](docs/tablero-demo.png)

La captura muestra el tablero real con seis agentes simulados trabajando en paralelo en el prototipo, el plan, la implementación, la reparación y las dos validaciones. Los avatares reflejan la actividad de cada rol mientras edita, lee, busca o ejecuta pruebas.

## Autonomía y cola

El selector **Autonomía** usa los modos del manifest. Puedes cambiarlo cuando no se ejecuta ninguna etapa. Cada tarea conserva el modo con el que arrancó. Con Project Workflow puedes mantener las aprobaciones, conservar solo la revisión final o dejar que el tablero cierre tras la validación funcional independiente.

**Tareas simultáneas** limita los arranques manuales y por cola, con una plaza por defecto. Cada tarea ocupa su plaza hasta cerrar, incluidas las pausas, bloqueos y revisiones. Puedes preparar la cola en pausa, reanudarla o retirar tareas pendientes. Puedes encolar tareas con dependencias sin cerrar: no se inician hasta que se cierran. **Pausa por cuota** activa o desactiva la pausa de las sesiones cuando la cuota llega al umbral. Las tareas cerradas se ordenan por fecha de cierre, la más reciente primero. La cola, el límite y la selección de modo se guardan por proyecto. Las integraciones se ejecutan de una en una.

Si un servicio existente pasa `--jobs` en su comando de arranque, retira ese argumento al actualizar y configura el límite en el tablero.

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

## Modo servidor para uso personal

Instala el board en una VM dedicada de Proxmox con Git, Python 3.9 o posterior y los workflows que uses. Para instalar las CLI desde el panel, añade Node.js 22 o posterior con npm 10 u 11 al `PATH` del servicio. Configura Git con esa misma cuenta. Las etapas pueden ejecutar comandos con los permisos de la cuenta del servicio. Dale acceso a los repositorios de confianza que quieras gestionar y arranca el servicio con una cuenta sin privilegios de administración.

El panel pide el usuario `board` y la contraseña de `WORKFLOW_BOARD_PASSWORD`. Guárdala fuera del repositorio y usa una contraseña aleatoria de al menos 16 caracteres. Elige un nombre que resuelva en tu LAN, como `board.home.arpa`, e instala en tus dispositivos la confianza necesaria para el certificado HTTPS de ese nombre.

Este ejemplo usa HTTPS directamente en la VM. Sustituye el nombre, las rutas y el puerto por los de tu instalación.

```bash
python3 -B /opt/workflow-board/plugins/feature-board/skills/feature-board/scripts/board-server.py \
  --data /var/lib/workflow-board \
  --workflow /opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow \
  --origin https://board.home.arpa:8765 --bind 0.0.0.0 --port 8765 \
  --cert /ruta/certificado.pem --key /ruta/clave.pem
```

Si ya tienes un proxy HTTPS en la misma VM, omite `--bind`, `--cert` y `--key`. El servidor escuchará en `127.0.0.1:8765`. El proxy debe preservar la cabecera `Host`, enrutar todo el sitio a ese puerto y transmitir los eventos sin buffering. `--origin` debe coincidir con la dirección HTTPS que abre el navegador, incluido el puerto si es distinto de 443.

Para dejarlo en marcha tras reiniciar la VM, ejecuta el comando con systemd. Una unidad de sistema puede declarar `User=workflow-board`, `StateDirectory=workflow-board`, `UMask=0077`, `EnvironmentFile=/etc/workflow-board.env`, `Restart=on-failure` y el comando anterior en `ExecStart=`. Guarda el archivo de entorno con permisos de lectura solo para root. Usa una única instancia del servicio por directorio de datos.

Limita el puerto HTTPS del panel en el firewall de la VM a tu LAN. Para acceder desde fuera de casa, permite también el acceso desde tus dispositivos autorizados por VPN y deja el puerto del panel sin redirigir en el router.

Para una instalación privada sin contraseña, añade `--allow-unauthenticated-from CIDR` al comando con TLS directo y sustituye `CIDR` por la subred autorizada. El panel verifica la dirección IP del cliente y exige que cada petición de escritura provenga del mismo origen HTTPS. En este modo puedes omitir `WORKFLOW_BOARD_PASSWORD`. Todos los dispositivos de la subred autorizada podrán gestionar los tableros y agentes.

Puedes repetir `--origin` para aceptar tanto el nombre como la IP. Incluye ambos como nombres alternativos en el certificado. Si el router no publica nombres locales, Avahi puede anunciar `workflow-board.local` mediante mDNS en la misma red. Permite UDP 5353 para mDNS en esa red, además del puerto HTTPS del panel.

### Instalar y conectar agentes

En **Agentes**, pulsa **Instalar** para descargar Codex, Claude Code u OpenCode 2 desde sus paquetes oficiales de npm. El panel instala las versiones fijadas en el código bajo `.agent-cli` en el directorio de datos, con la cuenta del servicio y sin `sudo`. También detecta las CLI que ya están en el `PATH` del servicio. La instalación requiere salida HTTPS al registro de npm.

- **Codex**. Pulsa **Conectar** y abre el enlace que muestra el panel. Introduce el código temporal en ChatGPT. El inicio de sesión por código de dispositivo debe estar habilitado en tu cuenta o en tu espacio de trabajo.
- **Claude Code**. Pulsa **Conectar** y sigue el enlace de Anthropic. Si el proveedor muestra un código, pégalo en el campo del panel. Si aún no aparece el enlace o el resultado, pulsa **Actualizar estado**.
- **OpenCode**. Introduce el identificador de tu proveedor y el método de autenticación. Por ejemplo, `anthropic` con `key` solicita una clave de API. Para OAuth, usa el identificador de método de la integración y sigue su enlace o código. El proveedor debe corresponder al modelo que usa tu workflow.

Las CLI conservan las credenciales en el entorno de la cuenta del servicio. El panel entrega los códigos y las claves a la sesión interactiva en curso. Puedes cancelar la sesión desde el panel. La página muestra la versión instalada y el estado que comunica cada CLI.

### Dependencias del sistema desde el operador

En una VM Debian, instala [el instalador de dependencias](scripts/workflow-board-install) como `/usr/local/sbin/workflow-board-install`, propiedad de root y con permisos `0755`. El comando usa la fuente `/etc/apt/sources.list.d/debian.sources` y acepta nombres de paquetes. Configura esta regla con `visudo -f /etc/sudoers.d/workflow-board-install` si la cuenta del servicio se llama `workflow-board`.

Instala también los brokers [`workflow-board-docker`](scripts/workflow-board-docker), que solo reinicia el motor Docker, y [`workflow-board-diag`](scripts/workflow-board-diag), que lee journal, estado, puertos y kernel ocultando secretos. Ambos van en `/usr/local/sbin`, son propiedad de root y tienen permisos `0755`. La regla queda así:

```sudoers
Cmnd_Alias WORKFLOW_BOARD_BROKERS = /usr/local/sbin/workflow-board-install, \
    /usr/local/sbin/workflow-board-docker restart, \
    /usr/local/sbin/workflow-board-diag, /usr/local/sbin/workflow-board-diag *
Defaults:workflow-board !log_output, !log_input
workflow-board ALL=(root) NOPASSWD: NOSETENV: WORKFLOW_BOARD_BROKERS
```

No concedas `ALL` a la cuenta del servicio: los agentes y el operador corren con ella. Cuando falte una herramienta del sistema, el operador identifica los paquetes y pide **Acceso total** para esa intervención. La instalación usa `sudo -n /usr/local/sbin/workflow-board-install paquete`. Cualquier otra acción de root, incluido reiniciar el servicio del tablero, la devuelve como bloqueo con la orden exacta para el administrador.

### Recuperar tareas desde el operador

El operador nunca edita los JSON del estado ni reinicia el servicio. Para una tarea atascada usa la API de recuperación, con compare-and-swap sobre el `rev` de la tarea (409 si algo cambió o la etapa sigue viva):

- `GET /api/features/<id>/recovery`: fase, viveza del lease, etapa, checkpoint, candidato (HEAD del worktree), intentos, cuarentena, bloqueo y `rev`.
- `POST /api/features/<id>/recover`: con `expect_rev`, `expect_stage`, `expect_candidate`, `instruction` y `quarantine` (intentos incompletos que se apartan a `quarantine/` sin borrarlos); reanuda desde el checkpoint por el flujo normal, sin saltarse validaciones ni aprobaciones.
- `POST /api/features/<id>/release`: pasa a `error/orphaned` una tarea en marcha sin lease vivo.
- `POST /api/features/<id>/rollback`: restaura un `rev` anterior desde el diario en `idle`, `error` o `blocked`; no toca Git ni worktrees.

Detalle en [`references/feature-board.md`](plugins/feature-board/skills/feature-board/references/feature-board.md).

El cortafuegos de ejemplo [`workflow-board-nftables.conf`](scripts/workflow-board-nftables.conf) solo gestiona su propia tabla, de modo que recargarlo no borra las reglas de Docker. Permite el tráfico entre contenedores de una misma red Compose, que antes había que añadir a mano por bridge y se perdía al reiniciar.

### Añadir y abrir un proyecto

1. Abre el panel y registra un nombre y una dirección Git. Puedes pegar `git@github.com:equipo/proyecto.git` para SSH o `github.com/equipo/proyecto.git` para HTTPS. También se aceptan las URL completas. El panel conserva las mayúsculas del nombre y comprueba su unicidad sin distinguir mayúsculas de minúsculas. El servidor consulta las ramas con sus propias credenciales de Git. Para repositorios privados, configura esas credenciales antes de añadirlos y usa una URL sin secretos.
2. Selecciona rama, agente y workflow. Puedes registrar varios workflows repitiendo `--workflow`. Activa **Publicar tras integrar** si quieres que esa instancia haga push según la política del proyecto.
3. Pulsa **Levantar tablero**. El servidor clona la rama la primera vez. Al reabrirla, trae la punta remota y actualiza el clon con fast-forward. Si las ramas divergen, muestra el error de Git para que puedas revisarlo antes de continuar.
4. El panel muestra los tableros activos primero. Puedes abrirlos o usar **Esperar y cerrar**. Cada proyecto admite un tablero activo a la vez. Cada rama conserva su clon, worktrees y estado, así que puedes cambiar de rama o agente después de cerrar el tablero. Tras reiniciar la VM, abre de nuevo los tableros que quieras recuperar.

El modo local sigue disponible desde la skill y desde la CLI. En modo servidor, las etapas y las pruebas manuales que lancen una aplicación se ejecutan en la VM. El panel sirve el board y sus artefactos, con las vistas previas propias de cada aplicación sujetas a cómo se publiquen en la VM.

## Pruebas

Indica a la suite la ruta de un checkout compatible de Project Workflow. Las pruebas crean repositorios temporales y simulan las sesiones del agente.

```bash
python -B scripts/test-feature-board.py /ruta/project-workflow-skills/plugins/project-workflow/skills/feature-flow
python -B scripts/test-board-server.py /ruta/project-workflow-skills/plugins/project-workflow/skills/feature-flow
```
