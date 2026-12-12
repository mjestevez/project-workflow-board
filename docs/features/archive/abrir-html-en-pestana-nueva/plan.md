# Plan — Abrir prototipo y capturas en una pestaña nueva

## Repository Research

### Files Inspected

- `plugins/feature-board/skills/feature-board/assets/board.html` — `renderPanel`, `artifactOf`, `shotsKey` y `renderBody` construyen las pestañas, vista previa aislada y rutas de imágenes.
- `plugins/feature-board/skills/feature-board/scripts/feature-board.py` — `Board.artifact`, `Board.asset`, `Board.artifacts` y `handler.do_GET` identifican y sirven archivos por etapa, validan imágenes y token.
- `scripts/test_feature_board.py` — `BoardCase`, `HttpBoard` y `BoardTest.test_GIT_003_GIT_001_CON_003_feature_goes_through_the_board_and_integrates_linearly` ofrecen un proyecto, servidor y artefactos de ejemplo.
- `scripts/test_proposal_browser.py` — patrón Playwright con servidor real y fixtures aislados; no forma parte de `init.sh`.
- `scripts/dump_portal_screens.py` — `board_fixture`, `run_steps` y `capture` generan geometría desde `screens.json`; tamaños y configuración están en `ENVIRONMENT.md`.
- `init.sh`, `ENVIRONMENT.md`, `DESIGN.md` y `prototype/prototype.html` — puerta de suites, entorno visual, accesibilidad y diseño acordado.

### Existing Patterns To Follow

- El tablero obtiene HTML con `api(base)` y lo presenta en `iframe sandbox="allow-scripts"` tras resolver referencias relativas de imágenes; un directorio con imágenes sin HTML se muestra como cuadrícula.
- Los GET de artefactos usan token de consulta o cabecera; sus archivos se restringen por etapa y las imágenes por carpeta, extensión y ruta. La nueva vista debe mantener estos límites.
- `init.sh` ejecuta las suites de Python sin iniciar servidores persistentes; las pruebas de navegador usan su propio comando con Playwright.

### Current Gaps

- La URL del HTML sin transformación no propaga el token a imágenes relativas; abrirla directamente no prueba que las imágenes carguen. El dump de tablero necesita datos que creen ambos documentos o su ausencia en el proyecto aislado.

## Technical Approach

Añadir en el área de cada artefacto la acción solo si el archivo servido es HTML y está disponible; derivar la disponibilidad de cada artefacto de su propia respuesta y preservar vista previa, cuadrícula y controles existentes. Usar una ruta de apertura que resuelva imágenes relativas autenticadas y mantenga el aislamiento del HTML ejecutable, sin otorgar permisos adicionales ni ampliar rutas admitidas. Evitar exponer el token en acciones de escritura y conservar la política de validación de activos. Verificar que la pestaña original siga abierta y que el documento abierto represente el HTML completo, no una captura de la vista previa.

## Expected File Changes

- `plugins/feature-board/skills/feature-board/assets/board.html` — acciones, vista y estilo accesibles.
- `plugins/feature-board/skills/feature-board/scripts/feature-board.py` — si hace falta, servir una vista aislada y sus recursos relativos con los límites existentes.
- `scripts/test_feature_board.py` — pruebas de rutas, límites de acceso y fixtures.
- `scripts/test_artifact_browser.py` (nuevo, junto a `scripts/test_proposal_browser.py`) — pruebas E2E Chromium con servidor real.
- `scripts/dump_portal_screens.py` — extender `board_fixture` si es necesario para crear artefactos reproducibles.
- `docs/features/abrir-html-en-pestana-nueva/screens.json` — estados y pasos de captura visual.

## Visual Design Impact

- UI: sí. Fuente: `DESIGN.md` y `docs/features/abrir-html-en-pestana-nueva/prototype/prototype.html`.
- Fijo: acción junto al título del panel; `data-testid` `prototipo.acciones.contenedor`, `prototipo.acciones.abrir`, `capturas.acciones.contenedor`, `capturas.acciones.abrir` según `data-id` del prototipo. Las acciones solo aparecen cuando existe su HTML. Textos: «Abrir prototipo en una pestaña nueva ↗» y «Abrir capturas en una pestaña nueva ↗». La acción permite foco y teclado.
- Estados: `prototipo/disponible`, `prototipo/sin-html`, `capturas/disponible`, `capturas/sin-html`. Preparar fixtures en el proyecto aislado con etapa, artefactos y HTML adecuados; navegar desde el tablero hasta la tarjeta y la pestaña correspondiente. El estado de capturas sin HTML debe mantener imágenes para que la pestaña y cuadrícula existan; para prototipo sin HTML preparar una pestaña de artefacto visible según el manifiesto sin inventar otra funcionalidad.
- Capturar cada estado con `default`, `stress`, `desktop` y `large-text`; el encabezado puede envolver o apilarse sin solapar ni truncar. La revisión de contraste se activa solo si cambian colores o tokens.

## Durable Documentation Impact

- `AGENTS.md`, `ARCHITECTURE.md`, `CONSTRAINTS.md`, `ENVIRONMENT.md`: sin cambios previstos; no se introducen límites arquitectónicos ni herramientas nuevas.
- Las especificaciones se actualizan desde el delta al cerrar.

## Implementation Phases

### Phase 1 — Abrir los documentos y verificar los recorridos

- [ ] `board.html` › `renderBody`, `renderPanel` — implementar acciones y contenedores del prototipo en los cuatro estados, conservando el contenido existente.
- [ ] `feature-board.py` › `handler.do_GET`, `Board.artifact`, `Board.asset` — resolver apertura y recursos autenticados con aislamiento y límites existentes, cuando corresponda.
- [ ] `scripts/test_artifact_browser.py` (nuevo junto a `ProposalBrowser`) — casos independientes `test_EJE_008_prototipo`, `test_EJE_008_capturas`, `test_EJE_008_ausencia`, `test_EJE_008_contenido`; ejercitar navegador y servidor real, teclado, pestaña abierta y carga real de imagen.
- [ ] `scripts/test_feature_board.py` › `HttpBoard`, `BoardTest` — comprobar límites de rutas, autorización y regresiones necesarias.
- [ ] `scripts/dump_portal_screens.py` › `board_fixture` y `docs/features/abrir-html-en-pestana-nueva/screens.json` — preparar datos y pasos de los cuatro estados, tamaños y selectores del prototipo.
- Verifies: `EJE-008-prototipo`, `EJE-008-capturas`, `EJE-008-ausencia`, `EJE-008-contenido`, accesibilidad y geometría.
- Done when: los recorridos y fixtures están implementados, las pruebas focalizadas pasan y el precheck visual mide los estados previstos.

## Verification Plan

| Escenario / criterio | Cómo se verifica | Resultado esperado |
|---|---|---|
| `EJE-008-prototipo` | Prueba Chromium `test_EJE_008_prototipo` del plan ejecutable, activando con teclado | Nueva pestaña con HTML y tablero original abierto. |
| `EJE-008-capturas` | `test_EJE_008_capturas`, HTML con imagen relativa servida por el tablero | Documento completo y `naturalWidth > 0` de imagen, tablero abierto. |
| `EJE-008-ausencia` | `test_EJE_008_ausencia`, disponibilidad cruzada y cuadrícula sin HTML | Solo la acción del documento existente aparece. |
| `EJE-008-contenido` | `test_EJE_008_contenido`, vistas y controles existentes | Vista previa y cuadrícula conservadas y utilizables. |
| Accesibilidad | Casos Chromium y revisión visual del foco, nombres y teclado | Etiquetas y foco visibles; activación posible por teclado. |
| Geometría: cambio de panel | Dump de los cuatro estados en `default`, `stress`, `desktop`, `large-text` y `check-visual --stage precheck` | Acción y contenido legibles, sin solapes ni recortes. |
| Contraste: cambio de colores o tokens | Revisar contraste en capturas si se modifica la paleta | Se mantienen los objetivos de diseño. |
| Puerta estándar | `FEATURE_FLOW_DIR=/opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow bash init.sh` | Suites superadas; inicio no bloqueante y sin servidores persistentes. |

## Evidence To Capture

- Comandos y resultados de cada caso Chromium, suites y precheck visual; rutas y tamaños de capturas y evidencia de carga de imagen, token y teclado en `progress.md`.

## Validator Checklist

- [ ] Delta, exclusiones y cuatro escenarios cubiertos, incluyendo ausencia independiente y recursos relativos.
- [ ] Pruebas E2E y rutas de seguridad comprobadas; sin cambio de permisos.
- [ ] Prototipo, accesibilidad y geometría revisados para los estados y tamaños previstos.
- [ ] `docs/specs/` intacto hasta el cierre; progreso y estado registrados.
