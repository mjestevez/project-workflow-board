# Plan — Animar las conexiones del grafo en reposo

## Repository Research

### Files Inspected

- `docs/features/animacion-grafo-en-reposo/feature.md` — EJE-009 y cuatro riesgos de verificación.
- `docs/features/animacion-grafo-en-reposo/prototype/prototype.html` — tres estados, líneas y notas fijas e indicativas.
- `DESIGN.md` y `docs/specs/ejecucion-y-revision.md` — diseño existente y contrato de ejecución.
- `plugins/feature-board/skills/feature-board/assets/board.html` — estilos `.wires`, `.flowing`, `@keyframes wire`, `renderBoard` y `drawWires`.
- `scripts/test_ui_browser.py` — Playwright, Chromium y patrones de comprobación de interfaz.
- `scripts/test_feature_board.py` — `BoardCase` y `HttpBoard`, fixtures de servidor aislado.
- `scripts/dump_portal_screens.py` — `board_fixture`, `capture`, tamaños y capturas JSON; actualmente fuerza `reduced_motion="reduce"`.
- `ENVIRONMENT.md` e `init.sh` — entorno visual existente, gate con dos suites Python y dump; el gate no incluye pruebas externas de navegador.

### Existing Patterns To Follow

- `renderBoard` decide `flowing` con `state.features.some(f => f.status === "working")` y preserva las líneas si no cambia su geometría; `drawWires` genera trazos normales, opcionales y de reparación del manifiesto.
- La animación de trabajo usa `wire` a 0,8 s; los colores y la geometría provienen de los estilos y del manifiesto. El dump usa fixtures locales y tamaños `default`, `stress`, `desktop` y `large-text`.

### Current Gaps

- Las conexiones están quietas cuando no hay trabajo. Falta cobertura de navegador de la animación y su transición en vivo.
- El dump necesita permitir por marco tanto preferencia normal como reducida para representar fielmente los tres estados sin alterar los valores predeterminados de otras features.

## Technical Approach

Conservar la detección de actividad existente y añadir un estado visual de reposo exclusivo cuando ningún elemento está `working`. Animar todos los `path` de `.wires` en reposo con `wire`, duración inicial 3,2 s lineal e infinita, sin brillo adicional; mantener los colores, geometría, opacidad y puntos existentes. La duración es ajustable si sigue siendo sutil y claramente más lenta que trabajo. Mantener el estilo de trabajo de 0,8 s sin cambios y limitar la regla de movimiento reducido al reposo. Usar la media query del sistema para que los cambios en vivo surtan efecto sin recarga. Mantener la optimización que evita reiniciar las líneas al llegar actualizaciones sin cambios.

Añadir el identificador `data-testid="tablero.grafo.conexiones"` al SVG real. Las comprobaciones de Chromium deben partir del tablero real servido con fixture aislado, generar conexiones normales, opcionales y de reparación y aplicar actualizaciones de estado al tablero abierto mediante la vía real de eventos del cliente; comprobar estilos calculados y desplazamiento de guiones a lo largo del tiempo, no solo nombres de clase. Comprobar que hay trazos de cada variante para evitar selecciones vacías. Probar estados en cola/pausa, múltiples agentes (solo vuelve a reposo al acabar el último) y cambios de preferencia en vivo. Conservar el comportamiento de tarjetas y portal.

## Expected File Changes

- `plugins/feature-board/skills/feature-board/assets/board.html` — estilos de reposo e identificador del SVG, sin alterar los flujos.
- `scripts/test_graph_browser.py` (nuevo, junto a `scripts/test_ui_browser.py`) — escenarios persistentes de Chromium con servidor y fixture de Board.
- `scripts/dump_portal_screens.py` — preferencia de movimiento configurable por marco, con el valor anterior por defecto.
- `docs/features/animacion-grafo-en-reposo/screens.json` — fixtures y pasos de captura de los tres estados.
- `docs/features/animacion-grafo-en-reposo/progress.md` — evidencia de implementación.

## Visual Design Impact

- UI: sí. Fuente: `DESIGN.md` y `docs/features/animacion-grafo-en-reposo/prototype/prototype.html`; sus notas distinguen los detalles indicativos.
- Decisión fija: conexiones detrás de nodos, variantes normales cian, opcionales violetas y reparación magenta; todas animadas en reposo, quietas en reposo reducido; trabajo conserva animación habitual. El prototipo presenta 3,2 s como valor inicial indicativo y no añade controles al producto.
- Marcos `tablero/grafo-en-reposo`, `tablero/grafo-en-trabajo` y `tablero/grafo-reposo-movimiento-reducido`: abrir Board aislado con fixtures de grafo y estados apropiados; capturar con preferencia `no-preference` los dos primeros y `reduce` el último. Preparar `screens.json` para `default`, `stress`, `desktop` y `large-text`. La revisión visual comprobará continuidad, sutileza y acceso a controles; en ancho estrecho, desplazamiento horizontal del grafo y sin superposición de controles.
- Ajustar `capture` para aceptar preferencia por marco (preservando `reduce` por defecto), ya que forzarla impide capturar los dos estados animados. No son controles de usuario.

## Durable Documentation Impact

- `AGENTS.md`, `ARCHITECTURE.md`, `CONSTRAINTS.md`, `ENVIRONMENT.md`: sin cambios; no cambia el entorno ni las fronteras del sistema.
- Especificación funcional: el cierre aplica EJE-009; no editar `docs/specs/` durante implementación.

## Implementation Phases

### Phase 1 — Movimiento y cobertura del grafo

- [ ] `plugins/feature-board/skills/feature-board/assets/board.html` › `.wires`, `.flowing`, `renderBoard`, `drawWires` — reposo, preferencia del sistema e identificador del prototipo en los tres estados.
- [ ] `scripts/test_graph_browser.py` junto a `scripts/test_ui_browser.py` › `VisualSystem` y `HttpBoard` — añadir pruebas Chromium independientes `test_idle`, `test_queue`, `test_transition`, `test_reduced_motion` que prueben entradas y renderizado real.
- [ ] `scripts/dump_portal_screens.py` › `capture`, `board_fixture` — soportar selección de movimiento por marco y datos de estado necesarios, conservando compatibilidad.
- [ ] `docs/features/animacion-grafo-en-reposo/screens.json` junto a `prototype/prototype.html` — fixtures y capturas para tres marcos y cuatro tamaños.
- Verifies: `EJE-009-idle`, `EJE-009-queue`, `EJE-009-transition`, `EJE-009-reduced-motion`, revisión visual y gate.
- Done when: comportamiento, pruebas y configuración visual presentes; verificación de entrega ejecutada y evidencia registrada.

## Verification Plan

| Escenario / criterio | Cómo se verifica | Resultado esperado |
|---|---|---|
| `EJE-009-idle` | `GraphBrowser.test_EJE_009_idle` en Chromium con todos los tipos de trazo | Movimiento continuo en cada variante, más lento que trabajo |
| `EJE-009-queue` | `GraphBrowser.test_EJE_009_queue` actualiza tareas pausadas y en cola en tablero abierto | Reposo continúa sin reinicios por cambios irrelevantes |
| `EJE-009-transition` | `GraphBrowser.test_EJE_009_transition` inicia y finaliza varios agentes en tablero abierto | Trabajo habitual hasta acabar el último y vuelta al reposo |
| `EJE-009-reduced-motion` | `GraphBrowser.test_EJE_009_reduced_motion` alterna preferencia con tablero abierto | Líneas quietas en reposo reducido y reanudadas al desactivarlo |
| Fidelidad visual | Dump de los tres marcos en desktop y default; revisión visual de ritmo y trazo | Coherencia con prototipo y diseño, sin cambios del portal |
| Geometría y controles | Si cambia la disposición, dump stress y large-text de los tres marcos | Etiquetas y acciones accesibles; grafo desplazable sin solapes |
| Contraste | Solo si cambian colores o tokens; inspección visual y medición | Contraste conforme a `DESIGN.md` |
| Arranque | `FEATURE_FLOW_DIR=/opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow bash init.sh` | Gate pasa; verificaciones no bloqueantes, sin servidores persistentes |

- Gate estándar: `bash init.sh` con `FEATURE_FLOW_DIR` configurado. No inicia servidores de larga duración.
- E2E: `${VISUAL_PYTHON:-python3} scripts/test_graph_browser.py` ejecuta las cuatro pruebas de Chromium; los comandos focales se registran en `verification-plan.json`.

## Evidence To Capture

- Comandos, nombres de pruebas, resultados y número de casos; evidencia de estados, preferencia y transición; capturas y geometría por marco/tamaño; cualquier desviación del prototipo.

## Validator Checklist

- [ ] Contrato EJE-009, criterios y exclusiones satisfechos, con evidencia de cada escenario.
- [ ] Pruebas de navegador persistentes recorren entrada y renderizado sin selecciones vacías.
- [ ] Pantallas, controles y movimiento reducido se revisan; portal y tareas conservan su comportamiento.
- [ ] `docs/specs/` intacto hasta el cierre; progreso actualizado y sin trabajo ajeno.
