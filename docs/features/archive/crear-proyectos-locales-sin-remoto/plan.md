# Plan — Crear proyectos locales sin remoto

## Repository Research

### Files Inspected

- `plugins/feature-board/skills/feature-board/scripts/board-server.py` — `Catalog.add`, `config`, `projects`, `refresh`, `start`, `dashboard`, `handler.project_action`; el catálogo exige `remote`, consulta ramas y clona/fetch desde origin.
- `plugins/feature-board/skills/feature-board/scripts/feature-board.py` — `Board.register`, `Board.integrate`, sincronización de base y `--push`: el trabajo usa worktrees y la publicación es opcional.
- `scripts/test_board_server.py` — `RemoteBoardTest`, servidor HTTP temporal, autenticación, y prueba de registro/apertura remota.
- `scripts/test_feature_board.py` — `test_GIT_003_GIT_001_CON_003_feature_goes_through_the_board_and_integrates_linearly` cubre el ciclo de Git y cierre.
- `scripts/test_ui_browser.py` y `scripts/dump_portal_screens.py` — pruebas de navegador y capturas reales en HTTPS temporal con fixtures y `screens.json`.
- `init.sh`, `scripts/gate_report.py`, `ENVIRONMENT.md` — dos suites unittest reportan nombres de método y entorno `python`; el navegador usa el entorno visual declarado.
- `DESIGN.md`, `docs/specs/operacion-local-y-remota.md`, `docs/specs/aislamiento-y-entrega.md`, `docs/features/crear-proyectos-locales-sin-remoto/feature.md` y `prototype/prototype.html` — contrato, interfaz y estados.

### Existing Patterns To Follow

- `Catalog.lock`, directorios temporales bajo el almacenamiento y rename al publicar protegen alta y concurrencia; los formularios pasan por `handler` con sesión y comprobación de origen.
- El nombre se normaliza a minúsculas para la carpeta y conserva su forma visible; ramas/workspaces usan el hash SHA-256 de la rama. Las configuraciones remotas existentes carecen de discriminador.

### Current Gaps

- El catálogo y la ficha acceden directamente a `remote`; la reapertura hace fetch de origin y el formulario ofrece publicación. No existe alta de repositorio local ni su cobertura E2E.

## Technical Approach

- Registrar explícitamente el origen local en `project.json`, leyendo como remotos los registros existentes sin discriminador; no alterar el formato ni las opciones del flujo remoto. La misma validación de nombre y bloqueo cubren ambos tipos y evitan duplicados sin distinguir mayúsculas.
- Crear en una ubicación temporal bajo el catálogo, con Git inicializado sin remoto y un `README.md` mínimo; hacer el commit inicial con identidad explícita solo para ese comando, sin modificar la configuración Git del usuario. Derivar la rama real de `git symbolic-ref --short HEAD` tras `git init`, respetando `init.defaultBranch`. Preparar el checkout bajo `branch-<sha256(rama)>/checkout`, como repositorio principal local, escribir el catálogo solo después del commit, reservar el destino con mkdir exclusivo y mover el checkout y finalmente project.json al destino, sin sobrescribir. Cualquier fallo elimina solo el temporal propio y permite reintentar; un destino existente nunca se reemplaza.
- `Catalog.start` para local abre o reutiliza ese checkout en la rama registrada, sin clone, fetch, consulta de remoto ni `--push`; rechazar en servidor solicitudes manipuladas de refresco o publicación. Registrar la rama inicial real para selección y abrirla con ejecutor y workflow habituales. Conservar las protecciones de sesión y origen de la ruta.
- La integración utiliza la base local del checkout y el aislamiento por worktree existentes. Comprobar el flujo real hasta integración con repositorio sin remotos; si alguna operación de sincronización consulta `origin`, omitirla explícitamente para local sin cambiar remotos.
- Presentar selección de tipo, nombre, ayuda y error con reintento; ficha local identificada y sin URL, refresco ni publicación. Respetar CSP del portal y mantener alta remota accesible. Usar `data-testid` de los `data-id` del prototipo y componentes compartidos.

## Expected File Changes

- `plugins/feature-board/skills/feature-board/scripts/board-server.py` — origen local, creación atómica, apertura y representación del portal.
- `plugins/feature-board/skills/feature-board/scripts/feature-board.py` — solo si la prueba revela una consulta a remoto en la operación local.
- `plugins/feature-board/skills/feature-board/assets/portal.css`, `assets/ui.css`, `docs/ui.html` — composición y ejemplo compartido si se introduce componente reutilizable.
- `scripts/test_board_server.py`, `scripts/test_feature_board.py`, `scripts/test_ui_browser.py` — pruebas persistentes de contratos, integración y recorrido visual real.
- `docs/features/crear-proyectos-locales-sin-remoto/screens.json` — navegación, fixtures y tamaños para capturas.

## Visual Design Impact

- UI: sí. Diseño: `DESIGN.md` y `docs/features/crear-proyectos-locales-sin-remoto/prototype/prototype.html`.
- `portal/create-local`: selector de tipo local, campo Nombre, ayuda y acción de creación; `portal/create-local-error`: error visible junto al formulario y reintento; `portal/local-project`: ficha con identificador de origen local y selectores de rama, agente y workflow, sin controles de remoto. Mantener los once identificadores `data-id` del prototipo como `data-testid`; textos de error, iconos y medidas son indicativos.
- Preparar `screens.json` con fixture de catálogo vacío, acceso al formulario local, envío que provoque error controlado y ficha local con rama y agente disponibles. Capturar los tres estados en `default`, `stress`, `desktop` y `large-text`; añadir anchos a ambos lados del breakpoint real. Revisar acción completa, foco, desbordamiento y texto legible. La revisión de contraste se activa si cambian colores/tokens.

## Durable Documentation Impact

- `AGENTS.md`, `ARCHITECTURE.md`, `CONSTRAINTS.md`, `ENVIRONMENT.md`: sin cambios previstos; no hay nuevo runtime ni frontera de arquitectura. Documentar en `README.md` solo si hace falta explicar cómo crear desde el portal.

## Implementation Phases

### Phase 1 — Catálogo y repositorio local

- [ ] `board-server.py` › `Catalog.add`, `Catalog.project`, `Catalog.projects` — alta local atómica, normalización, commit inicial y compatibilidad con entradas remotas.
- [ ] `board-server.py` › `Catalog.start`, `Catalog.refresh`, `handler.project_action` — selección y reapertura local sin origin, defensa de acciones remotas y mismos controles de seguridad.
- [ ] `scripts/test_board_server.py` › `RemoteBoardTest` — casos `test_OPE_004_local_create`, `test_OPE_004_local_invalid`, `test_OPE_004_local_failure_retry`, `test_OPE_002_local_open`, verificando HTTP y Git real; conservar el caso remoto existente.
- Verifies: LOCAL-CREATE, LOCAL-INVALID, LOCAL-FAIL, LOCAL-OPEN, REMOTE-REGRESSION.
- Done when: alta y apertura locales pasan con Git temporal y fallos inducidos sin pérdida de archivos; siguen pasando las pruebas focales remotas.

### Phase 2 — Portal y ciclo de entrega

- [ ] `board-server.py` › `dashboard`, `handler.project_action` — implementar los tres estados del prototipo, etiquetas y selectores, con los identificadores y restricciones locales.
- [ ] `assets/portal.css` › `.workspace`, `.add-project`; `assets/ui.css` y `docs/ui.html` si procede — composición responsive y componentes compartidos.
- [ ] `scripts/test_ui_browser.py` › pruebas del portal — añadir recorrido con navegador real de selección, alta, error, ficha y apertura; teclado, estrecho y texto ampliado.
- [ ] `scripts/test_feature_board.py` › `test_GIT_003_GIT_001_CON_003_feature_goes_through_the_board_and_integrates_linearly` — añadir `test_GIT_001_GIT_003_local_checkout_and_integration` con repositorio sin origin, worktree y cierre integrados; corregir `Board.register`/`Board.integrate` o sincronización si es necesario.
- [ ] `docs/features/crear-proyectos-locales-sin-remoto/screens.json` junto a `prototype/prototype.html` — capturas y fixtures para los estados y tamaños indicados.
- Verifies: LOCAL-GIT, LOCAL-CREATE, LOCAL-INVALID, LOCAL-FAIL, LOCAL-OPEN, REMOTE-REGRESSION y accesibilidad/visual.
- Done when: recorrido persistente de navegador y entrega local pasan; capturas medidas disponibles; gate completo ejecutado en el candidato.

## Verification Plan

| Escenario / criterio | Cómo se verifica | Resultado esperado |
|---|---|---|
| OPE-004 Crear / LOCAL-CREATE | `test_OPE_004_local_create` por HTTP y Git; navegador real | Carpeta, README, commit, catálogo y cero remotos. |
| OPE-004 Nombre / LOCAL-INVALID | `test_OPE_004_local_invalid` | Vacío, inválido y duplicado de distinta capitalización dan error y preservan datos. |
| OPE-004 Fallo / LOCAL-FAIL | `test_OPE_004_local_failure_retry` | Fallos de carpeta, init y commit no registran ni sobrescriben; reintento funciona. |
| OPE-004 Catálogo y OPE-002 Apertura / LOCAL-OPEN | `test_OPE_002_local_open` y navegador | Rama, agente y workflow abren y reabren sin llamadas a remoto; peticiones forzadas de refresco/publicación se rechazan. |
| GIT-001 Checkout y GIT-003 Integración / LOCAL-GIT | `test_GIT_001_GIT_003_local_checkout_and_integration` | Rama/worktree aislados, integración en base y cero publicación o remoto. |
| OPE-002 y regresión remota / REMOTE-REGRESSION | `test_OPE_002_OPE_003_register_clone_open_stream_and_reopen` | Flujo y acciones remotos conservados. |
| Accesibilidad y fidelidad | `scripts/test_ui_browser.py`, dump y revisión visual; disparador: cambio de layout portal | Teclado, foco, etiquetas y acción visibles sin desbordamiento en estrecho, escritorio y texto ampliado; contraste si cambian colores. |

- Gate estándar: `FEATURE_FLOW_DIR=/opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow bash init.sh`. `init.sh` conserva comprobaciones no bloqueantes y no inicia servidores persistentes.
- Los cinco casos locales aún no existen: el implementador debe crearlos con los nombres y clases indicados. `verification-plan.json` los ejecuta mediante comandos unittest focales que fallan si el caso falta; tras existir pueden incorporarse como evidencia gate con nombres declarados.
- E2E persistente: ampliar `scripts/test_ui_browser.py` con portal HTTPS temporal y Git real; ejecutarlo con `VISUAL_PYTHON` y `FEATURE_FLOW_DIR` configurados. Las pruebas unittest atraviesan HTTP real y aseguran cada fallo y Git.

## Evidence To Capture

- En `progress.md`: comandos, nombres de pruebas, resultados, rama y ausencia de remotos observadas, tamaños/capturas y límites; sin volcar salidas completas.

## Validator Checklist

- [ ] Cada escenario del delta y la regresión remota pasa; las acciones forzadas no producen remoto ni publicación.
- [ ] E2E persistente, accesibilidad y estados visuales cubiertos; `init.sh` pasa.
- [ ] La implementación respeta no objetivos; `docs/specs/` queda sin cambios hasta el cierre.
