# Plan — Restaurar el scroll interno de la conversación de propuesta

## Repository Research

### Files Inspected

- `docs/features/restaurar-scroll-conversacion-propuesta/feature.md` — alcance, criterios, riesgos y estados visuales.
- `docs/specs/ejecucion-y-revision.md` › EJE-004 — comportamiento vigente de propuesta.
- `DESIGN.md` — diseño del tablero, accesibilidad y foco visible.
- `plugins/feature-board/skills/feature-board/assets/board.html` › `.proposal-scroll`, `#bot-body`, `renderBot` — composición del panel compartido y estados de propuesta.
- `scripts/test_proposal_browser.py` › `ProposalBrowser` — recorrido Chromium con servidor temporal y operador simulado.
- `scripts/test_feature_board.py` › `test_EJE_004_CON_004_proposal_session_confirm_cancel_and_errors` — flujo y errores en backend.
- `scripts/test_ui_browser.py` › `VisualSystem.test_components` — comprobación de anchos y panel compartido.
- `scripts/dump_portal_screens.py` y `ENVIRONMENT.md` — capturas con fixtures, tamaños y entorno visual disponible en el board.
- `init.sh` — ejecuta las suites Python de servidor y tablero, sin servidor persistente ni navegador.

### Existing Patterns To Follow

- El panel de operador y propuesta comparte HTML; `data-testid="conversacion.panel.propuesta"` identifica la variante de propuesta. `renderBot` controla qué acciones aparecen y desplaza `#bot-body` al fondo cuando corresponde.
- Las pruebas de navegador usan `HttpBoard`, `BoardCase`, `patch` de `execute`, Chromium y selectores `data-testid`; los tests no forman parte de `init.sh`.

### Current Gaps

- La regla `.proposal-scroll` desplaza juntos `.body` y `.foot`, y anula el overflow de `.body`; el historial no dispone de scroll independiente.
- La suite de navegador cubre los estados y acciones, pero no comprueba el scroll con contenido largo y sus controles fijos.

## Technical Approach

Limitar la altura disponible de la composición flex de propuesta y permitir que `#bot-body` se contraiga y sea el área desplazable; mantener el pie como hermano no desplazable dentro del panel. Ajustar o eliminar la regla de propuesta que agrupa ambos en un scroll, preservando la distribución y scroll del operador general. Mantener el comportamiento de `renderBot` y sus mensajes y acciones; en confirmación las acciones existentes forman parte del contenido y deben poder alcanzarse mediante el scroll.

Ampliar `ProposalBrowser` con cinco métodos identificados abajo. Usar mensajes y alcance suficientemente largos para desbordar, entradas y respuestas reales a través del tablero y `execute` simulado, y verificar que el scroll del historial cambia y llega a ambos extremos; en inicio y decisión medir que el pie y sus controles visibles permanecen dentro del panel y en la misma posición al recorrerlo. Verificar opciones y acciones de confirmación/cancelación y el error real de inicio o continuación. En ancho de 320 y 390 px y texto ampliado, comprobar que controles visibles son alcanzables, no están recortados ni solapados y se pueden operar con teclado, sin desbordamiento horizontal del documento. Preservar el recorrido existente y probar el panel de operador compartido para detectar regresiones.

## Expected File Changes

- `plugins/feature-board/skills/feature-board/assets/board.html` — ajustar composición y overflow de propuesta.
- `scripts/test_proposal_browser.py` — añadir pruebas persistentes de los cinco riesgos.
- `docs/features/restaurar-scroll-conversacion-propuesta/screens.json` — fixtures y pasos para capturas de los cuatro estados.
- `docs/features/restaurar-scroll-conversacion-propuesta/progress.md` — evidencia y resultados.

## Visual Design Impact

- UI: sí. Fuente: `DESIGN.md`; restauración de composición existente, sin prototipo porque no se añaden ni trasladan elementos de pantalla.
- Estados: `conversacion/inicio`, `conversacion/decision`, `conversacion/confirmacion`, `conversacion/error`. Usar fixtures del tablero con respuestas extensas; abrir propuesta desde `propuestas.lista.agregar`, enviar idea y elegir opción para progresar; simular error de continuación o inicio para error. En confirmación expandir historial si corresponde.
- `screens.json`: capturar cada estado con `default` (960), `stress` (320), `narrow` (390), `before-mobile` (429), `after-mobile` (431), `large-text` (960, texto doble) y `desktop` (1440); registrar geometría de panel, historial y controles disponibles. Revisar acceso a extremos, visibilidad del pie, ausencia de solapamiento o recorte y foco visible. `large-text` y ancho estrecho son relevantes por panel compartido. No cambian colores ni tokens: no se dispara revisión de contraste por cambio de paleta.
- Dump: `"${VISUAL_PYTHON:-python3}" scripts/dump_portal_screens.py restaurar-scroll-conversacion-propuesta`.

## Durable Documentation Impact

- `AGENTS.md`, `ARCHITECTURE.md`, `CONSTRAINTS.md`, `ENVIRONMENT.md`: sin cambios; no cambian flujo de agentes, arquitectura ni herramientas necesarias.
- `docs/specs/ejecucion-y-revision.md`: sin delta de requisitos; cierre conserva la especificación.

## Implementation Phases

### Phase 1 — Restaurar y proteger el scroll

- [ ] `plugins/feature-board/skills/feature-board/assets/board.html` › `.proposal-scroll`, `#bot-body`, `.foot`, `renderBot` — limitar el scroll al historial de propuesta manteniendo controles y comportamiento del operador.
- [ ] `scripts/test_proposal_browser.py` › `ProposalBrowser.test_EJE_004_CON_004_proposal_flow_and_accessibility` — añadir junto a él `test_EJE_004_scroll_start`, `test_EJE_004_scroll_decision`, `test_EJE_004_scroll_confirm`, `test_EJE_004_scroll_error` y `test_EJE_004_scroll_access` con las aserciones indicadas.
- [ ] `docs/features/restaurar-scroll-conversacion-propuesta/screens.json` junto a `docs/features/archive/proponer-features-desde-tablero/screens.json` — configurar estados, fixtures y tamaños anteriores para el dump.
- [ ] `docs/features/restaurar-scroll-conversacion-propuesta/progress.md` — registrar resultados, tamaños medidos y huella geométrica del precheck.
- Verifies: `PROP-SCROLL-START`, `PROP-SCROLL-DECISION`, `PROP-SCROLL-CONFIRM`, `PROP-SCROLL-ERROR`, `PROP-SCROLL-ACCESS`, `VIS-LAYOUT`, gate y regresión de operador.
- Done when: implementación, pruebas persistentes, capturas y precheck visual están listos para revisión independiente.

## Verification Plan

| Escenario / criterio | Cómo verificar | Resultado esperado |
|---|---|---|
| `PROP-SCROLL-START` | `ProposalBrowser.test_EJE_004_scroll_start`, Chromium con mensajes largos | Ambos extremos alcanzables y pie fijo y operable. |
| `PROP-SCROLL-DECISION` | `ProposalBrowser.test_EJE_004_scroll_decision`, opciones y mensajes largos | Scroll independiente, pie fijo y opción utilizable. |
| `PROP-SCROLL-CONFIRM` | `ProposalBrowser.test_EJE_004_scroll_confirm`, alcance largo | Contenido y ambas acciones alcanzables y utilizables. |
| `PROP-SCROLL-ERROR` | `ProposalBrowser.test_EJE_004_scroll_error`, fallo simulado con historial largo | Error y controles disponibles alcanzables y utilizables. |
| `PROP-SCROLL-ACCESS` | `ProposalBrowser.test_EJE_004_scroll_access`, 320/390 px y texto ampliado, teclado | Sin recortes ni solapamientos que impidan lectura o uso. |
| `VIS-LAYOUT` | Trigger: cambio de composición del panel; dump de los cuatro estados en los tamaños indicados y precheck `check-visual --stage precheck` | Pie, historial y acciones accesibles; geometría sin defectos. |
| Regresión de flujo y operador | `"${VISUAL_PYTHON:-python3}" -B scripts/test_proposal_browser.py` y `"${VISUAL_PYTHON:-python3}" -B scripts/test_ui_browser.py` con `FEATURE_FLOW_DIR` | Flujo, acciones y panel compartido conservados. |
| Gate | `FEATURE_FLOW_DIR=/opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow bash init.sh` | Suites pasan; `init.sh` no inicia servidores persistentes. |

E2E: los cinco métodos focalizados usan la entrada y el renderizado reales del tablero y el operador simulado, en Chromium. `verification-plan.json` ejecuta cada método por separado para que cada riesgo tenga evidencia propia y falle si falta el método.

## Evidence To Capture

- Comandos y resultados por escenario, suite, gate y navegador; estados y tamaños capturados, geometría y huella del precheck, y cualquier limitación observada.

## Validator Checklist

- [ ] Cada riesgo y criterio cumple el alcance; flujo y operador general se conservan.
- [ ] Cobertura de navegador persistente, sin selección vacía, y evidencia en `progress.md`.
- [ ] Capturas y geometría cubren estados y tamaños; controles utilizables con teclado.
- [ ] `docs/specs/` intacto hasta cierre; sin trabajo ajeno.
