# Workflow Board

**Feature Board 1.5.1** permite abrir un tablero web en local o en un servidor privado para seguir el trabajo de los agentes y aprobar propuestas e implementaciones desde el navegador. Puedes conectarlo a cualquier conjunto de skills que publique un manifiesto compatible. El flujo decide qué trabajo aparece, qué roles lo ejecutan y en qué pasos interviene la persona.

En **Tarjetas**, pulsa el título de una sección para plegarla o desplegarla. El contador sigue visible y la sección conserva su estado al cambiar de vista hasta que recargues la página. **Cerrar tablero** está a la izquierda de **Operador**.

Desde una tarea, **Consultar al operador** prepara un mensaje editable con su nombre y el problema detectado. Cada tarea conserva su propio borrador mientras la página siga abierta. Revisa el texto antes de enviarlo.

Con Project Workflow 1.3.0 puedes pedir al operador una **iniciativa** de varias funcionalidades. Revisa el objetivo, los elementos comunes, las dependencias, los archivos previstos y las pruebas conjuntas antes de confirmar todos los borradores. Desde el detalle, **Añadir iniciativa a la cola** incorpora los miembros pendientes y conserva el orden de las tareas ya en cola. El tablero espera a que se integren las dependencias y se liberen los archivos declarados que coincidan, incluso entre iniciativas. Las demás tareas pueden avanzar. Las coincidencias se calculan por ruta exacta sin distinguir mayúsculas. Los cambios imprevistos siguen sujetos a las comprobaciones de integración habituales.

[![Grafo de Workflow Board con 14 tarjetas y seis agentes trabajando en el delta, el prototipo, el plan, una reparación y las validaciones funcional y visual](docs/tablero-demo.png)](docs/tablero-demo.png)

*Seis agentes simulados trabajan en paralelo. Mientras uno corrige la exportación a CSV, otros prueban permisos y revisan el contraste en móvil. Dos tareas esperan tu aprobación.*

## Demo de Workflow Board

En 1 min 29 s, sigue la creación de Órbita, un temporizador de concentración, desde el brief hasta la prueba de la web terminada.

https://github.com/user-attachments/assets/4fac29a3-4aa7-4f53-baba-5613fae11d1c

[Descargar el vídeo en MP4](docs/workflow-board-demo.mp4)

La música es un fragmento de [«Loopster» de Kevin MacLeod](https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1800007), con volumen ajustado y fundidos, bajo licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Modelo y esfuerzo

En **Controles → Agentes** elige el modelo y el esfuerzo del orquestador. Al abrir un tablero nuevo desde la skill, esta pasa la selección de la sesión con `--model` y `--effort`. Desde el panel, la primera apertura usa el modelo de mayor nivel y el esfuerzo más alto de la tabla del ejecutor. Con Project Workflow son `gpt-6.2-sol` u `opus` con esfuerzo alto. Puedes cambiar los ajustes cuando no haya agentes en ejecución. El tablero recuerda los cambios por proyecto y ejecutor.

- **Ahorro** está activo por defecto. Aplica los perfiles de cada rol y limita por separado el modelo y el esfuerzo. Si eliges Terra con esfuerzo medio, un planificador que pide Sol baja a Terra y un validador que pide esfuerzo alto baja a medio. El operador conserva Luna.
- **Boost** usa el modelo y el esfuerzo seleccionados para todos los agentes, incluido el operador del chat.

El selector incluye los perfiles del flujo y los modelos del ejecutor. Codex lee los modelos visibles de `$CODEX_HOME/models_cache.json` (por defecto, `~/.codex/models_cache.json`) y recoge las actualizaciones de la CLI sin reiniciar el tablero. Si falta la caché, usa el catálogo incluido. Claude Code ofrece sus alias y versiones concretas del catálogo incluido. Ambos catálogos se verificaron el 16 de diciembre de 2026. La disponibilidad efectiva depende de la cuenta y del proveedor. Al cambiar de modelo, el esfuerzo se adapta a los niveles compatibles.

Los niveles de modelo siguen los perfiles `light`, `standard` y `strong`. Si el tablero desconoce el orden entre dos modelos, usa el seleccionado. Los controles aparecen cuando hay modelos declarados para el ejecutor o la skill aporta una selección. Para definir perfiles propios, por ejemplo para OpenCode, usa `--models` con un archivo JSON que siga la estructura de `models` del manifiesto.

## Autonomía y cola

El selector **Autonomía** usa los modos del manifiesto. Puedes cambiarlo cuando no se ejecuta ninguna etapa. Cada tarea conserva el modo con el que arrancó. Con Project Workflow puedes mantener las aprobaciones, conservar solo la revisión final o dejar que el tablero cierre tras la validación funcional independiente.

**Tareas simultáneas** limita los arranques manuales y por cola, con una plaza por defecto. Cada tarea ocupa su plaza hasta cerrar, incluidas las pausas, salvo mientras está bloqueada o espera tu aprobación en una puerta: entonces puede empezar la siguiente de la cola. Si la desbloqueas sin plaza libre, pasa la primera de la cola y sigue en cuanto se libere una. Puedes preparar la cola en pausa, reanudarla o retirar tareas pendientes. Puedes encolar tareas con dependencias sin cerrar: no se inician hasta que se cierran. En móvil, **Grafo** centra la primera decisión pendiente o la tarea activa al entrar y conserva el desplazamiento al cambiar de vista. Desde el detalle puedes consultar al operador sobre esa tarea. **Pausa por cuota** muestra el porcentaje de uso y activa o desactiva la pausa de las sesiones cuando la cuota llega al umbral. Las tareas cerradas se ordenan por fecha de cierre, la más reciente primero. La cola, el límite y la selección de modo se guardan por proyecto. Solo se cierra una tarea por proyecto a la vez. Las demás esperan su turno mientras se actualiza la rama, se revalidan los cambios y se integra la tarea. Si el cierre se pausa, se bloquea o falla, se libera el turno.

Si un servicio existente pasa `--jobs` en su comando de arranque, retira ese argumento al actualizar y configura el límite en el tablero.

### Integración y capacidad

Con Project Workflow, el tablero actualiza la base al aprobar el diseño, al recibir `wait: validate` antes de la validación independiente y antes de mostrar la revisión final. El turno exclusivo vuelve a comprobar la base al cerrar. Si cambia el alcance, el plan de verificación, los riesgos manuales o queda una comprobación pendiente, la tarea vuelve a revisión. **Eficiencia de la tarea** muestra los conflictos, las revalidaciones y los tiempos de espera. El informe de métricas incluye estos datos en `flow` para las ejecuciones nuevas.

El límite de tareas del proyecto sigue aplicándose. Dentro de ese límite, las variables `WORKFLOW_PLANNING_LIMIT`, `WORKFLOW_IMPLEMENTATION_LIMIT` y `WORKFLOW_VALIDATION_LIMIT` permiten por defecto 3 turnos de planificación, 2 de implementación y 1 de validación por proyecto. En Linux, si el contenedor supera el 85 % de su memoria o quedan menos de 1,5 GiB en el sistema, espera a que acaben los turnos activos antes de admitir otro. El cierre sigue siendo exclusivo.

Para compartir capacidad entre proyectos del mismo host, el CLI usa `WORKFLOW_RESOURCE_DIR`, por defecto `~/.workflow-board/limits` en el tablero. `WORKFLOW_BACKEND_LIMIT` y `WORKFLOW_BROWSER_LIMIT` admiten de 1 a 64 plazas, una por defecto. Los límites cubren los arranques y comprobaciones gestionados por el CLI. Los comandos lanzados directamente por las herramientas del proyecto quedan fuera de esos bloqueos. `WORKFLOW_TOOL_PATH` antepone directorios de herramientas al PATH de los agentes y las comprobaciones. Usa las mismas rutas en el arranque y en las sesiones de inicio de sesión.

El [adaptador de Tomcat](plugins/feature-board/skills/feature-board/scripts/tomcat_identity.py) es opcional y específico de los proyectos aislados de Bebuna. Para habilitarlo, define `WORKFLOW_INTEGRATION_PREFIX=bebuna-live-` y `WORKFLOW_INTEGRATION_ADAPTER` con la ruta absoluta de solo lectura al adaptador en el contenedor. Requiere el comando de inicio de Bebuna, Gradle y el servicio Compose `tomcat`. Verifica los fuentes, el WAR montado, las clases y `WEB-INF/web.xml`. Si difieren, ejecuta la compilación incremental y fuerza al script del proyecto a recrear el despliegue aislado. La comprobación de identidad se repite antes de darlo por disponible.

## Preguntas y permisos

Cuando el agente necesita una decisión, **Resumen** reúne la pregunta, su contexto y las respuestas sugeridas. Pulsa una opción para enviarla o escribe otra respuesta. En **Más información** puedes consultar las dependencias, la iniciativa, los archivos compartidos y los datos de ejecución.

Si el agente pide permiso, revisa la orden completa en el recuadro desplazable. **Permitir una vez** autoriza esa orden para una ejecución. También puedes responder sin autorizarla.

## Resumen de las aprobaciones

Al aprobar la **propuesta**, verás qué se va a hacer, qué incluye el cambio, qué queda fuera y las preguntas abiertas. Puedes consultar el diseño en **Prototipo** cuando esté disponible.

En la **revisión final**, verás qué ha cambiado, cuántos escenarios se han superado y cómo probarlo cuando haya instrucciones. Los problemas detectados, las limitaciones documentadas y las comprobaciones manuales o aplazadas quedan a la vista. Si hay una galería, puedes recorrerla en **Capturas**.

En ambas paradas, abre **Más información** para consultar el entorno, la eficiencia, las dependencias y las referencias de diseño. En la propuesta encontrarás también el plan y los cambios de cada especificación con **Ver delta completo**. En la entrega podrás consultar la implementación, las pruebas por escenario y suite, la revisión visual, los informes y las métricas. Las tareas antiguas sin secciones reconocibles conservan el resumen original.

Las métricas distinguen el trabajo (incluidas las repeticiones) de las esperas y cuentan las rondas de reparación. El consumo usa los intervalos medidos por rol o, si faltan, las sesiones del ejecutor. Los totales compartidos figuran sin atribuir. La entrada ya incluye la caché. Los datos ausentes se indican como tales. Esta vista aprovecha Project Workflow 1.1.2 con contrato 10 y sigue admitiendo manifiestos del contrato 9 sin exigir estos datos.

### Revisión visual y aplicación de prueba

El resumen de la propuesta empieza por **Qué se va a hacer**. Si hay referencias de diseño, puedes abrirlas en **Más información** para consultar los criterios. La pestaña **Prototipo** conserva la navegación entre estados y **Capturas** muestra la galería de la implementación.

Para ofrecer **Probar la aplicación**, abre el worktree de implementación del commit que sirve tu entorno de prueba y registra su dirección. Sustituye la ruta al script, el identificador y la URL por los del proyecto.

```sh
python3 /ruta/feature-board.py preview registrar-unificado --url https://demo.example.org/registrar
python3 /ruta/feature-board.py preview registrar-unificado --clear
```

El segundo comando retira el enlace. El tablero lo muestra durante la aprobación de la implementación mientras coincida el commit. El servicio debe estar en marcha, ser accesible desde el navegador del revisor y usar datos sintéticos. Se admite HTTPS o HTTP local sin credenciales, parámetros ni fragmentos. En modo servidor, localhost apunta al dispositivo del revisor. El tablero no inicia la aplicación ni comparte su sesión.

### Pruebas en paralelo

Cada turno del orquestador y sus subagentes comparte un puerto de pruebas propio (`PLAYWRIGHT_PORT` y `WORKFLOW_TEST_PORT`) y un directorio temporal (`WORKFLOW_RUN_DIR`, `TMPDIR`, `TEMP` y `TMP`). El tablero comprueba la disponibilidad TCP local al asignarlo y reserva el número entre turnos mediante UDP. Otro proceso externo aún puede ocupar el puerto TCP antes de que arranque el servidor.

Usa el puerto heredado o `PLAYWRIGHT_PORT=${PLAYWRIGHT_PORT:-5173}` para permitir la ejecución fuera del tablero. Project Workflow 1.1.3 adapta también las asignaciones numéricas simples al inicio de los comandos de escenario antiguos. Los scripts que fijan internamente otro puerto necesitan adoptar la variable. Guarda las evidencias en el worktree. El tablero libera la reserva y elimina los temporales al salir del turno, incluso si se cancela. El entorno de integración mantiene su propio puerto y ciclo de vida.

## Actividad de los subagentes

En una tarea en marcha, la tarjeta muestra el último paso y la pestaña **Agente** conserva los últimos 40. Para Codex, el tablero identifica el rol y resume cada solicitud de herramienta, incluso mientras el orquestador espera. Por ejemplo, puede mostrar «Implementador · Lee app.py» o «Validador · Ejecuta pruebas». El paso indica el inicio de la acción. El resultado de las pruebas se consulta en la validación.

## Historial de reparaciones

Todas las tarjetas incluyen **Reparaciones** entre **Decisiones** e **Historial** cuando ambas están disponibles, incluso si todavía no hay devoluciones. La pestaña muestra las devoluciones funcionales y visuales del registro de entregas de la tarea, incluso después de archivarla. Los reenvíos con los mismos hallazgos antes de una nueva entrega y los informes incompletos se muestran por separado y quedan fuera del contador de rondas. Para tareas antiguas sin entregas registradas se conserva el historial del tablero.

En las métricas, `defect_returns` cuenta envíos, `rounds` agrupa las rondas por resultado y `resubmissions` e `invalid_returns` indican los envíos repetidos o incompletos. Las pausas por cuota y los reintentos de ejecución no generan devoluciones de validación.

## Instalación del tablero

Para gestionar proyectos desde el navegador, consulta [Desplegar el portal](#desplegar-el-portal). Para instalar la skill en tu agente necesitas Git, Python 3.9 o posterior y la CLI del agente instalada y autenticada.

### Codex

```powershell
codex plugin marketplace add mjestevez/project-workflow-board
codex plugin add feature-board@mjestevez-workflow-board
```

Si usabas la copia del marketplace anterior, retira esa instalación con `codex plugin remove feature-board@mjestevez-workflows`. Comprueba la nueva con `codex plugin list` y abre un chat nuevo.

### Claude Code

```bash
claude plugin marketplace add mjestevez/project-workflow-board
claude plugin install feature-board@mjestevez-workflow-board
```

Si usabas la copia anterior, ejecuta `claude plugin uninstall feature-board@mjestevez-workflows`. Recarga los plugins con `/reload-plugins` o abre una sesión nueva.

### OpenCode 2

Clona `https://github.com/mjestevez/project-workflow-board.git` y añade la ruta absoluta de las skills del tablero a la lista `skills` de `opencode.json(c)`. Añade también la carpeta de tus propias skills si quieres poder invocarlas desde el chat.

```json
{
  "skills": [
    "/ruta/mis-flujos/skills",
    "/ruta/project-workflow-board/plugins/feature-board/skills"
  ]
}
```

Si ya tenías una entrada para Feature Board, cambia su ruta a la del nuevo clon. Comprueba el descubrimiento con `opencode api skill.list`.

## Conecta tu propio conjunto de skills

El tablero ejecuta un agente orquestador por elemento, por turnos, y le da los roles del flujo como subagentes nativos del ejecutor. Elige una skill como punto de entrada, publica el manifiesto en `assets/workflow.json` dentro de esa skill y coloca las skills de los roles como carpetas hermanas.

```text
skills/
├── doc-flow/
│   ├── SKILL.md
│   ├── assets/workflow.json
│   ├── references/orchestrator.md
│   └── scripts/docs.py
└── doc-writer/
    └── SKILL.md
```

1. **Define la cola.** En `items`, indica la ruta del índice JSON dentro del proyecto, el nombre de sus campos, la carpeta de cada elemento y qué estados permiten iniciarlo o lo dan por terminado. Confirma los elementos iniciales en la rama base, que es de donde el tablero lee la cola.
2. **Escribe la guía del orquestador.** Usa `"contract": 10`. `orchestrator.guide` apunta a un documento de la skill que explica al orquestador qué roles lanzar, en qué orden, cómo comprobar sus resultados con la CLI y cuándo pedir cada aprobación. `orchestrator.profile` elige su perfil de modelo.
3. **Declara los roles.** En `roles`, cada nombre es el del subagente: `skill: "doc-writer"` resuelve a `doc-writer/SKILL.md` junto a `doc-flow`, con `label`, `report`, `node` (la columna donde se ve la tarjeta mientras trabaja), `avatar` y `profile`. `deny_read` y `max_read_lines` limitan lo que lee cada rol.
4. **Declara los gates, las comprobaciones y el cierre.** `nodes` dibuja las columnas y los gates, y `edges` las conexiones entre ellos (`next`, `optional` y `repair`, que se pinta como bucle de vuelta); el tablero solo pinta esas. `gates` dice qué hace el tablero al aprobar cada gate (comandos de la CLI, actualizar con la rama base, cerrar). `checks` define las comprobaciones que el tablero ejecuta antes de mostrar un gate. `budgets` limita lanzamientos de roles, minutos y tokens por elemento. `cli.script` se resuelve dentro de `doc-flow` y debe ofrecer `brief` (el estado del elemento para el orquestador) y `stage-plan` (qué ficheros nuevos pertenecen al elemento). `close` y `git` describen cómo terminar el elemento y qué hacer con su rama.
5. **Entrega el control al tablero.** En el `SKILL.md` de entrada, indica al agente que invoque `feature-board` con la ruta absoluta de `doc-flow`. Para arrancarlo desde la terminal, ejecuta este comando en el checkout del proyecto.

```bash
python /ruta/project-workflow-board/plugins/feature-board/skills/feature-board/scripts/feature-board.py --workflow /ruta/mis-flujos/skills/doc-flow --executor codex --base main --browser open
```

Elige la rama base de tu proyecto y el ejecutor que uses (`codex`, `claude` u `opencode`). Añade `--push` si la política del proyecto publica la rama después de integrar. Puedes cerrar el servidor con **Cerrar tablero** o con el subcomando `stop` desde el mismo checkout. [Opciones del tablero](plugins/feature-board/skills/feature-board/references/feature-board.md)

### Ejemplo de manifiesto

[Abre el manifiesto completo de `doc-flow`](examples/skills/doc-flow/assets/workflow.json) para ver un flujo de documentación con un único redactor. El tablero lee la [cola del proyecto](examples/project/docs/queue.json) y muestra **Pendiente → Redacción → Revisión → Cierre**. Este fragmento conecta la columna de revisión con la acción de aprobar.

```json
{
  "nodes": [
    {
      "id": "review",
      "kind": "gate",
      "label": "Revisión",
      "stages": ["implementation"],
      "approve": "Aprobar y cerrar",
      "icon": "<path d='M4 12l5 5L20 6'/>"
    }
  ],
  "gates": {
    "implementation": {"update_base": true, "close": true}
  }
}
```

El campo `stages` vincula la columna con `gates.implementation`. El [orquestador](examples/skills/doc-flow/references/orchestrator.md) encarga la guía a [`doc-writer`](examples/skills/doc-writer/SKILL.md). La [CLI de ejemplo](examples/skills/doc-flow/scripts/docs.py) comprueba que el redactor haya sustituido `PENDIENTE`. Al aprobar, el Board actualiza la rama con la base, registra la aprobación en `progress.md`, ejecuta `close` para marcar la guía como `done` e integra los cambios.

Para probarlo sin publicar el proyecto, ejecuta desde la raíz del Board con Git configurado y Codex autenticado. La prueba usa una copia temporal de [`examples/project`](examples/project) y deja el original intacto.

```bash
board="$PWD"
demo=$(mktemp -d)
cp -R examples/project/docs "$demo/"
git -C "$demo" init -b main
git -C "$demo" add docs
git -C "$demo" commit -m "docs: queue the first guide"
cd "$demo"
python3 "$board/plugins/feature-board/skills/feature-board/scripts/feature-board.py" \
  --workflow "$board/examples/skills/doc-flow" --executor codex --base main --browser open
```

Abre la tarjeta, pulsa **Iniciar** y revisa el resultado. Puedes pedir cambios o pulsar **Aprobar y cerrar**. Para adaptar el ejemplo, cambia la cola y la CLI junto con el manifiesto. El Board valida el contrato al arrancar y comprueba que existan la guía y el script.

### Integración con Project Workflow

[Project Workflow](https://github.com/mjestevez/project-workflow-skills) ya incluye un [manifiesto para `feature-flow`](https://github.com/mjestevez/project-workflow-skills/blob/main/plugins/project-workflow/skills/feature-flow/assets/workflow.json). Si tienes ambos plugins instalados, invoca `feature-flow` y elige el modo tablero. Su [referencia del manifiesto](https://github.com/mjestevez/project-workflow-skills/blob/main/plugins/project-workflow/skills/feature-flow/references/workflow-manifest.md) describe el contrato, y su [guía del orquestador](https://github.com/mjestevez/project-workflow-skills/blob/main/plugins/project-workflow/skills/feature-flow/references/orchestrator.md) el flujo que sigue el agente.

## Cómo funciona por dentro

1. **El flujo lo define la skill.** El tablero lee `assets/workflow.json` de la carpeta indicada por `--workflow`: el índice de trabajo, los comandos de la skill, la guía del orquestador, los roles, los gates, las comprobaciones, los presupuestos y el cierre.
2. **Un orquestador por elemento.** Cada evento (iniciar, aprobar, pedir cambios, responder, reintentar) es un turno de la sesión del orquestador del elemento, que lanza los roles como subagentes y termina pidiendo una aprobación, preguntando o pidiendo una orden de sistema. La tarjeta se mueve a la columna de cada subagente lanzado.
3. **Python sirve la interfaz y es el dueño de Git.** `feature-board.py` sirve `board.html` en `127.0.0.1`, expone una API con token y transmite eventos a la interfaz. Tras cada turno comprueba que ningún agente cambió la rama, hizo commits, tocó entradas ajenas del índice o `docs/specs/`, y hace él el commit. Un guard en cada herramienta bloquea Git, las órdenes de sistema sin permiso y las lecturas fuera de los límites de cada rol. El estado se guarda en `project-workflow-board/` dentro del directorio común de Git.
4. **Cada elemento usa su propio worktree.** El tablero crea la rama que declara `git.branch`. Al cerrar, aplica las operaciones del manifiesto y, si el flujo habilita la integración, incorpora el resultado a la rama base.

## Desplegar el portal

El portal permite gestionar varios proyectos desde el navegador. Elige **local** para usar las herramientas instaladas en tu equipo o **Docker Compose** para mantener los datos y las CLI en un contenedor. Para un solo checkout también puedes [abrir el tablero directamente](#ejemplo-de-manifiesto).

Ejecuta los comandos desde la raíz de este repositorio en Bash. En ambos casos, define una contraseña de al menos 16 caracteres antes de arrancar. El usuario predeterminado es `board`. Puedes cambiarlo con `WORKFLOW_BOARD_USER`.

```bash
read -rsp 'Contraseña del portal: ' WORKFLOW_BOARD_PASSWORD
echo
export WORKFLOW_BOARD_PASSWORD
```

### En local

Necesitas Git con identidad configurada, Python 3.9 o posterior, Bash y OpenSSL con soporte para `-addext`. Para instalar agentes desde el portal necesitas también Node.js 22 o posterior y npm 10 u 11. El [script de arranque](examples/start-local.sh) usa `doc-flow` por defecto y guarda los datos en `~/.workflow-board`. Puedes elegir otro directorio con `BOARD_DATA`.

```bash
bash examples/start-local.sh
```

Para usar Project Workflow en su lugar, indica la ruta de la skill que contiene `assets/workflow.json`.

```bash
bash examples/start-local.sh ../project-workflow-skills/plugins/project-workflow/skills/feature-flow
```

Detén el servidor con Ctrl+C. Usa una cuenta sin privilegios de administración y repositorios de confianza. Los agentes ejecutan comandos con los permisos de esa cuenta.

### Con Docker Compose

El [docker-compose.yml](docker-compose.yml) usa Docker Compose v2 y la imagen `node:24-bookworm`. Incluye Git, Python y OpenSSL. El proceso se ejecuta como `node`, monta las skills en modo de solo lectura y publica el puerto únicamente en `127.0.0.1`.

```bash
docker compose up -d
docker compose logs -f board
```

Pulsa Ctrl+C para salir de los logs. Para usar Project Workflow en lugar de `doc-flow`, monta la carpeta de **todas** las skills hermanas, ya que el orquestador necesita encontrar los roles. Sustituye la ruta si tienes el clon en otro directorio.

```bash
export WORKFLOW_SKILLS_DIR="../project-workflow-skills/plugins/project-workflow/skills"
export WORKFLOW_NAME=feature-flow
docker compose up -d
```

El volumen `board-home` conserva proyectos, worktrees, certificados, agentes y credenciales al ejecutar `docker compose down`. Evita `down -v` si quieres conservarlos. Vuelve a definir las variables en cada terminal nueva. Puedes personalizar la identidad de los commits con `GIT_AUTHOR_NAME` y `GIT_AUTHOR_EMAIL` antes de levantar el servicio.

### Primer acceso

Abre [https://localhost:8765](https://localhost:8765). El primer arranque genera un certificado autofirmado para localhost, por lo que el navegador mostrará un aviso hasta que confíes en él. Los dos ejemplos usan el mismo puerto, así que ejecuta solo uno a la vez.

1. Inicia sesión y [conecta un agente](#instalar-y-conectar-agentes). En Docker, las credenciales de Git y de los agentes se configuran dentro del contenedor.
2. [Añade un proyecto](#añadir-y-abrir-un-proyecto). Para probar `doc-flow` en el portal, usa un repositorio remoto con el contenido de `examples/project` en su raíz. Confirma `docs/queue.json` y la carpeta `docs/guide` en la rama que elijas. El portal no copia esos archivos automáticamente.
3. Selecciona la rama, el agente y el flujo. Pulsa **Levantar tablero** y después **Abrir tablero**.

### Avisos de tarjetas en iPhone y escritorio

En el portal HTTPS, inicia sesión y abre un tablero. En **Controles**, despliega **Notificaciones** y pulsa **Activar avisos**. Acepta el permiso y pulsa **Probar aviso**. Repite el proceso en cada dispositivo. En el iPhone necesitas iOS 16.4 o posterior y abrir la webapp desde el icono de la pantalla de inicio. En el ordenador usa un navegador compatible con Web Push y permite sus notificaciones en el sistema operativo.

Los avisos cubren todos los proyectos activos del portal, incluso con la página cerrada. Se envían al detectar aprobaciones, preguntas, solicitudes de permiso, errores y pausas que requieren intervención. Las esperas en cola y las pausas manuales o con reanudación prevista quedan fuera. Al activar los avisos por primera vez puedes recibir los que ya estén pendientes.

El aviso incluye el proyecto, el título de la tarjeta y el tipo de atención. Puede aparecer en la pantalla bloqueada. Al pulsarlo se abre la tarjeta si el tablero sigue activo. **Desactivar avisos** afecta solo al dispositivo actual. Si cierras sesión o esta caduca, vuelve a activarlos al iniciar sesión.

El portal necesita autenticación, HTTPS con un certificado de confianza, Node.js 22 o posterior y salida HTTPS al servicio Web Push del navegador. La imagen de Docker ya incluye Node.js. El portal guarda la clave VAPID y las suscripciones en su base de datos privada. Usa el primer origen como contacto VAPID. Si solo tienes un origen local, configura `WORKFLOW_BOARD_PUSH_CONTACT` con una URL HTTPS pública o un correo con el prefijo `mailto:` para que Apple acepte el contacto.

### Otras configuraciones HTTPS

Para usar un certificado propio o registrar varios flujos, llama al servidor directamente. Adapta las rutas y repite `--workflow` por cada skill de entrada.

```bash
python3 -B plugins/feature-board/skills/feature-board/scripts/board-server.py \
  --data "$HOME/.workflow-board/projects" \
  --workflow examples/skills/doc-flow \
  --origin https://localhost:8765 --bind 127.0.0.1 --port 8765 \
  --cert /ruta/certificado.pem --key /ruta/clave.pem
```

Si ya tienes un proxy HTTPS en el mismo equipo, omite `--bind`, `--cert` y `--key`. El servidor escuchará en `127.0.0.1:8765`. El proxy debe preservar la cabecera `Host`, enrutar todo el sitio a ese puerto y transmitir los eventos sin buffering. `--origin` debe coincidir con la dirección HTTPS que abre el navegador, incluido el puerto si es distinto de 443.

En Linux puedes gestionar el proceso local con systemd. Una unidad de sistema puede declarar `User=workflow-board`, `StateDirectory=workflow-board`, `UMask=0077`, `EnvironmentFile=/etc/workflow-board.env`, `Restart=on-failure` y el comando anterior en `ExecStart=`. Guarda el archivo de entorno con permisos de lectura solo para root. Usa una única instancia del servicio por directorio de datos.

Limita el puerto HTTPS del panel en el cortafuegos del servidor a tu LAN. Para acceder desde fuera de casa, permite también el acceso desde tus dispositivos autorizados por VPN y deja el puerto del panel sin redirigir en el router.

Después de iniciar sesión en el formulario del portal, el mismo navegador mantiene el acceso durante 30 días, incluso al cerrar el navegador o reiniciar el servicio. Usa **Cerrar sesión** en la navegación para terminar la sesión de ese navegador. Configura la cuenta y sus credenciales en la máquina.

Tras cinco intentos fallidos desde una misma dirección en un intervalo de quince minutos, el formulario pide esperar hasta que termine ese intervalo. Abrir la pantalla de acceso no consume intentos. Si publicas el panel en internet a través de un proxy inverso en otra máquina, añade `--origin` con su dirección pública y `--trusted-proxy IP` con la IP desde la que llega el proxy: el panel toma entonces la dirección del cliente de la última entrada de `X-Forwarded-For`, la que añade el proxy. Sin esa opción, todos los clientes compartirían el bloqueo del proxy.

Para una instalación privada sin contraseña, añade `--allow-unauthenticated-from CIDR` al comando con TLS directo y sustituye `CIDR` por la subred autorizada. El panel verifica la dirección IP del cliente y exige que cada petición de escritura provenga del mismo origen HTTPS. En este modo puedes omitir `WORKFLOW_BOARD_PASSWORD`. Todos los dispositivos de la subred autorizada podrán gestionar los tableros y agentes.

Puedes repetir `--origin` para aceptar tanto el nombre como la IP. Incluye ambos como nombres alternativos en el certificado. Si el router no publica nombres locales, Avahi puede anunciar `workflow-board.local` mediante mDNS en la misma red. Permite UDP 5353 para mDNS en esa red, además del puerto HTTPS del panel.

### Instalar y conectar agentes

En **Agentes**, pulsa **Instalar** para descargar Codex, Claude Code u OpenCode 2 desde sus paquetes oficiales de npm. El panel instala las versiones fijadas en el código bajo `.agent-cli` en el directorio de datos, con la cuenta del servicio y sin `sudo`. También detecta las CLI que ya están en el `PATH` del servicio. La instalación requiere salida HTTPS al registro de npm.

- **Codex**. Pulsa **Conectar** y abre el enlace que muestra el panel. Introduce el código temporal en ChatGPT. El inicio de sesión por código de dispositivo debe estar habilitado en tu cuenta o en tu espacio de trabajo.
- **Claude Code**. Pulsa **Conectar** y sigue el enlace de Anthropic. Si el proveedor muestra un código, pégalo en el campo del panel. Si aún no aparece el enlace o el resultado, pulsa **Actualizar estado**.
- **OpenCode**. En **Agentes → OpenCode**, selecciona tu `opencode.json` y pulsa **Cargar configuración**. OpenCode usa el proveedor y el modelo que definas en ese archivo al iniciar sus sesiones. El panel guarda el archivo en `.agent-config/opencode.json` dentro del directorio de datos, con permisos de lectura y escritura para la cuenta del servicio. **Reemplazar configuración** aplica el nuevo archivo a las siguientes sesiones. Si el servicio ya arrancó un tablero con un `OPENCODE_CONFIG` propio, vuelve a abrir ese tablero tras la primera carga. [Configuración de OpenCode 2](https://opencode.ai/docs/config/)
- **Inicio de sesión de OpenCode**. También puedes pulsar **Conectar** e indicar el proveedor y el método. Por ejemplo, `anthropic` con `key` solicita una clave de API. Para OAuth, usa el identificador de método de la integración y sigue su enlace o código.

Las CLI conservan las credenciales en el entorno de la cuenta del servicio. El panel entrega los códigos y las claves a la sesión interactiva en curso. Puedes cancelar la sesión desde el panel. La página muestra la versión instalada y el estado que comunica cada CLI.

### Opcional en Debian · Dependencias del sistema desde el operador

Para un despliegue local en Debian, instala [el instalador de dependencias](scripts/workflow-board-install) como `/usr/local/sbin/workflow-board-install`, propiedad de root y con permisos `0755`. El comando usa la fuente `/etc/apt/sources.list.d/debian.sources` y acepta nombres de paquetes. Configura esta regla con `visudo -f /etc/sudoers.d/workflow-board-install` si la cuenta del servicio se llama `workflow-board`.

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
4. Con Project Workflow, si falta el brief o la preparación del repositorio (harness), responde a las preguntas del operador y revisa el plan antes de confirmarlo. El brief recoge los requisitos y las referencias. El harness prepara el diseño y el inventario visual. Si el proyecto usa una versión anterior, completa la migración que indique el panel antes de entrar al tablero.
5. El panel muestra los tableros activos primero. Puedes abrirlos o usar **Esperar y cerrar**. Cada proyecto admite un tablero activo a la vez. Cada rama conserva su clon, worktrees y estado, así que puedes cambiar de rama o agente después de cerrar el tablero. Tras reiniciar el servicio, abre de nuevo los tableros que quieras recuperar. **Borrar proyecto** (con el tablero cerrado y escribiendo su nombre para confirmar) elimina el proyecto con todas sus ramas descargadas, worktrees y estado, incluido el trabajo sin publicar; no se puede deshacer.

El modo local sigue disponible desde la skill y desde la CLI. En modo servidor, las etapas y las pruebas manuales que lancen una aplicación se ejecutan donde corre el servidor. El portal sirve el tablero y sus artefactos. En Docker, publica por separado los puertos de las aplicaciones que quieras abrir desde el navegador.

## Diagnóstico, coordinación y cierre

Al arrancar y al presentar el plan, la tarjeta muestra **Entorno del proyecto**. El tablero consulta el diagnóstico del workflow, detecta Compose y comprueba el motor, la disponibilidad de un puerto de prueba y las imágenes `:local` del Dockerfile. Las consultas a Docker se reutilizan un minuto dentro del proyecto. No se descargan imágenes ni se arrancan servicios durante el diagnóstico.

Para añadir comprobaciones, incluye una sección como esta en `ENVIRONMENT.md`.

```markdown
## Board checks

- `tool:ffmpeg`
- `file:fixtures/example.png`
- `image:example:local`
- `manual:VM de pruebas`
```

El orquestador puede devolver `wait=blocked` y `details=environment:docker,compose,file:Dockerfile`. También se admiten `port`, `tool:nombre` e `image:etiqueta`. **Comprobar y reanudar** vuelve a medir las condiciones indicadas y solo inicia un turno si se cumplen todas. El puerto se comprueba en el host del tablero. La publicación y el acceso desde otra red requieren una prueba del proyecto. Las autorizaciones de órdenes siguen siendo explícitas y de un solo uso. Un bloqueo repetido se señala al operador en la tarjeta.

El tablero reserva las rutas de **Expected File Changes** al aprobar el diseño. Los archivos `DESIGN.md` y `ENVIRONMENT.md` de la raíz se pueden editar en paralelo tanto en iniciativas como en tareas individuales. Los conflictos se comprueban al integrar. Si otra implementación conserva alguna de ellas, la aprobación se guarda en la cola hasta que se liberen. **Eficiencia de la tarea** muestra tiempos de las etapas, espera, bloqueo, consumo, intervenciones, reintentos, lecturas bloqueadas y las versiones disponibles. Las tareas anteriores sin registro de bloqueos incluyen ese tiempo en la espera.

Antes de integrar, el tablero detiene el cierre ante exclusiones sospechosas. Comprueba el commit en un worktree limpio, vuelve a ejecutar el gate de Project Workflow si existe `init.sh` y verifica la presencia del Dockerfile predeterminado para compilaciones Compose sencillas en la raíz. Los archivos sin seguimiento que Git no ignora y quedan fuera del commit se guardan en `$(git rev-parse --git-common-dir)/project-workflow-board/excluded/<id>-<commit>/`. El siguiente cierre después de siete días elimina esa copia privada.

## Pruebas

Puedes desarrollar el Board directamente con Git y Python. Las pruebas de integración usan el manifiesto y los scripts de Project Workflow. Crean repositorios temporales, simulan las sesiones de agente y no requieren Docker ni iniciar un agente.

Desde la raíz, ajusta la ruta si tienes Project Workflow en otra carpeta.

```bash
export FEATURE_FLOW_DIR="$PWD/../project-workflow-skills/plugins/project-workflow/skills/feature-flow"
python3 -B scripts/test_feature_board.py "$FEATURE_FLOW_DIR"
python3 -B scripts/test_board_server.py "$FEATURE_FLOW_DIR"
python3 -B scripts/test_notifications.py
node scripts/test_web_push.mjs
```

Para las pruebas móviles, instala Playwright en un entorno virtual con `python3 -m pip install playwright` y descarga los navegadores con `python3 -m playwright install chromium webkit`. Con la variable anterior definida, ejecuta las suites o genera capturas en una carpeta temporal.

```bash
python3 -B scripts/test_notifications_browser.py
python3 -B scripts/test_portal_mobile.py
python3 -B scripts/test_board_mobile.py
python3 -B scripts/dump_portal_screens.py scripts/fixtures/board-mobile.json --output "$(mktemp -d)"
```

Para consultar el catálogo visual sin conexión, ejecuta `python3 -B scripts/render_ui_catalog.py > /tmp/workflow-board-ui.html` y abre el HTML en el navegador.

## Galería del equipo

Ejecuta `node scripts/galeria.cjs` desde la raíz y abre `docs/equipo/equipo.html` en el navegador. Selecciona una actividad para comparar las animaciones o pulsa un nombre para ver todos sus estados. Los nombres se usan solo en la galería. El manifiesto sigue asignando los personajes por rol.

## Decisiones agrupadas y tiempos

El tablero reúne hasta cuatro decisiones independientes con opciones y respuesta libre por pregunta. El orquestador usa `wait=user` y el prefijo `batch:` en `options` seguido de una lista JSON de objetos con `question` y `options`. La aplicación comprueba todas las respuestas antes de continuar. Los permisos y las aprobaciones se tramitan por separado.

El panel de eficiencia y el comando `metrics` distinguen ejecución, reparación, espera humana, espera técnica y tiempo sin clasificar. Los intervalos del flujo tienen prioridad en la revisión. Si faltan, se cruzan los intentos del tablero con las devoluciones y esperas registradas. El tiempo de reparación del tablero abarca la actividad entre una devolución válida y la entrega siguiente, descontando esperas identificadas. Los datos parciales se indican expresamente.
