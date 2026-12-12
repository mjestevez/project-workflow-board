# Plan — Proponer features desde el tablero

## Repository Research

### Files Inspected

- `docs/features/proponer-features-desde-tablero/feature.md` y `prototype/prototype.html` — contrato, siete estados y elementos fijos.
- `plugins/feature-board/skills/feature-board/scripts/feature-board.py` — `Board.snapshot`, `Bot`, `Bot.prompt`, `Bot.turn` y `do_POST`: estado, sesión persistente, permisos y API autenticada.
- `plugins/feature-board/skills/feature-board/assets/board.html` — `renderBoard`, `renderFoot`, `renderBot`, `botPost`, `openBot`: carriles, respuestas de tarjetas y conversación.
- `scripts/test_feature_board.py` — `BoardCase`, `HttpBoard`, `test_TECH_the_operator_chats_asks_for_access_and_holds_the_board`: repositorio temporal y ejecutor simulado.
- `init.sh` — ejecuta las suites Python del tablero y servidor; no arranca un servidor persistente.
- `scripts/dump_portal_screens.py` — dump con Playwright parametrizado por `screens.json`, hoy prepara estados del portal.
- `DESIGN.md`, `ENVIRONMENT.md` y `feature-propose/SKILL.md` — diseño, herramientas y regla de confirmar antes de escribir.

### Existing Patterns To Follow

- El operador conserva sesión y mensajes en el almacén del tablero; sus turnos de escritura activan mantenimiento y la API requiere token.
- Las tarjetas presentan opciones recomendadas como botones y conservan texto libre. Los tests usan un ejecutor simulado y repositorios aislados.

### Current Gaps

- `Bot` se limita a asistencia del tablero y su resultado solo contiene respuesta y petición de permisos; no expresa decisiones ni confirmación de propuestas.
- No existe cobertura de navegador persistente del tablero para este recorrido; el dump actual prepara el portal, no estos estados.

## Technical Approach

- Extender el modo de conversación del operador con un protocolo estructurado de propuesta, manteniendo el modo de asistencia y sus permisos. Crear una sesión nueva ligada al proyecto abierto e instruir al operador para ejecutar `feature-propose`, pedir la idea y detenerse ante decisiones y confirmación. No permitir el registro antes de confirmación ni tras cancelación; validar el resultado y reflejar errores sin éxito falso.
- Encauzar botones y texto por la misma sesión, sin confundir la respuesta con la aprobación de permisos existente. Tras la confirmación, publicar el borrador solo al comprobar que el índice del proyecto lo contiene; actualizar el estado del tablero sin iniciar la feature. Manejar escrituras y colisiones con el índice actual sin perder entradas existentes.
- Añadir la entrada al carril Propuestas y los estados del panel según el prototipo; conservar la interacción y permisos del operador general. Los elementos con `data-id` del prototipo llevan el mismo valor en `data-testid`.
- Cubrir API, estado y concurrencia con pruebas de la suite y añadir un recorrido de navegador independiente con ejecutor simulado y proyecto temporal; comprueba entrada, sesiones, opciones, texto, confirmación, cancelación, error y teclado desde la interfaz hasta el índice real.

## Expected File Changes

- `plugins/feature-board/skills/feature-board/scripts/feature-board.py` — protocolo, estado, ejecución y API de propuestas.
- `plugins/feature-board/skills/feature-board/assets/board.html` — entrada y panel de propuesta.
- `scripts/test_feature_board.py` — pruebas funcionales y de API con IDs de requisitos.
- `scripts/test_proposal_browser.py` — recorrido persistente con Playwright, servidor y ejecutor simulados.
- `docs/features/proponer-features-desde-tablero/screens.json` — datos de estados para el dump visual.

## Visual Design Impact

- UI: sí. Fuente: `DESIGN.md` y `docs/features/proponer-features-desde-tablero/prototype/prototype.html`.
- Mantener `+` al final del carril con y sin elementos y borrador visible tras confirmar. Panel lateral de propuesta con título y cancelación; pregunta inicial y respuesta libre; pregunta y opciones seguidas de respuesta libre; revisión del alcance con confirmar y cancelar; error visible sin éxito falso. Los `data-id` fijos y su orden están en las notas del prototipo; ejemplos, dimensiones y acabado son indicativos.
- Para revisión: arrancar tablero de prueba con índice vacío y con borradores; abrir `+`, usar ejecutor simulado para producir inicio, decisión, confirmación y error; confirmar para obtener creada. Visual revisa los siete pares de `Visual states`, tamaño por defecto y ancho estrecho, y ampliación de texto para comprobar controles, desbordes y foco. El dump es responsabilidad del validador visual: adaptar el comando existente y sus datos para alcanzar el tablero, sin incorporarlo a `init.sh`.

## Durable Documentation Impact

- `AGENTS.md`, `ARCHITECTURE.md`, `CONSTRAINTS.md`: sin cambios previstos; no se añade una frontera general nueva.
- `ENVIRONMENT.md`: actualizar solo si el validador visual adapta el comando de dump existente para el tablero; usar las herramientas declaradas.
- Las especificaciones se actualizan al cierre mediante el delta.

## Implementation Phases

### Phase 1 — Protocolo y registro

- [ ] `feature-board.py` › `Bot.current`, `Bot.view`, `Bot.prompt`, `Bot.turn` — introducir modo y resultados estructurados para propuesta, manteniendo sesiones y permisos existentes.
- [ ] `feature-board.py` › `Bot.send`, `Bot.new`, `do_POST` — iniciar, responder, confirmar y cancelar explícitamente; impedir escritura prematura y éxito falso, y asegurar aislamiento del proyecto e índice.
- [ ] `scripts/test_feature_board.py` › `BoardTest.test_TECH_the_operator_chats_asks_for_access_and_holds_the_board` y `HttpBoard` — añadir casos `CON_004` y `EJE_004` con ejecutor simulado, fallos y conservación de entradas.
- Verifies: `PROP-DIALOG`, `PROP-CONFIRM`, `PROP-CANCEL`, `PROP-ERROR` a nivel de API y estado.
- Done when: el protocolo y sus pruebas focales permiten completar y cancelar una propuesta sin afectar la asistencia existente.

### Phase 2 — Interfaz y recorrido de navegador

- [ ] `board.html` › `renderBoard` — añadir `propuestas/con-elementos`, `propuestas/vacia` y `propuestas/creada`, con botón y IDs del prototipo.
- [ ] `board.html` › `renderBot`, `botPost`, `openBot` — implementar `conversacion/inicio`, `decision`, `confirmacion` y `error`, respuestas accesibles y controles del prototipo.
- [ ] `scripts/test_proposal_browser.py` (nuevo, junto a `test_feature_board.py`) — servidor y ejecutor simulados, entradas por navegador y aserciones de UI e índice para todos los riesgos, también teclado y ancho estrecho.
- [ ] `docs/features/proponer-features-desde-tablero/screens.json` (nuevo, siguiendo el formato de `scripts/dump_portal_screens.py`) — fixtures de los siete estados para revisión visual.
- Verifies: `PROP-ENTRY`, `PROP-DIALOG`, `PROP-CONFIRM`, `PROP-CANCEL`, `PROP-ERROR`, `PROP-ACCESS`.
- Done when: interfaz completa, pruebas persistentes y gate pasan; el implementador entrega `verify-handoff` sin capturas.

### Phase 3 — Disponibilidad e integración del borrador

- [ ] `feature-board.py` › `Bot.proposal_confirm`, `Board.index`, `Board.register` — resolver la persistencia del borrador en la rama base y su coexistencia con la integración, conservando entradas y cambios ajenos; evitar presentar como iniciable un borrador que no pueda abrirse.
- [ ] `scripts/test_feature_board.py` › `HttpBoard` — verificar API, confirmaciones concurrentes y convivencia con cambios concurrentes del índice, además de la apertura posterior del borrador.
- [ ] `scripts/test_proposal_browser.py` — completar los riesgos pendientes y ejecutar el gate y escenarios requeridos sobre el candidato final.
- [ ] `docs/features/proponer-features-desde-tablero/screens.json` — completar los pasos y fixtures de cada estado para el adaptador de dump del tablero.
- Verifies: `PROP-CONFIRM`, `PROP-CANCEL`, `PROP-ERROR`, `PROP-ENTRY` y compatibilidad con CON-002.
- Done when: el borrador confirmado está disponible para su uso posterior sin bloquear la integración ni perder cambios ajenos, y el candidato supera `verify-handoff`.

## Verification Plan

| Escenario / criterio | Cómo se verifica | Resultado |
|---|---|---|
| `PROP-ENTRY` / EJE-004 entradas e inicio | Suite `EJE_004` y `PROP-ACCESS` con índice vacío y con elementos | `+` al final y sesión nueva para proyecto abierto |
| `PROP-DIALOG` / EJE-004 decisión | Suite `EJE_004` y `PROP-ACCESS`, botón y texto en sesiones independientes | Respuestas llegan a la misma sesión |
| `PROP-CONFIRM` / CON-004 confirmación y EJE-004 revisión | Suite `CON_004` y `PROP-ACCESS` | Alcance antes de confirmar; un borrador visible |
| `PROP-CANCEL` / CON-004 cancelación | Suite `CON_004` y `PROP-ACCESS` | Sin borrador antes o después de cancelar |
| `PROP-ERROR` / CON-004 fallo y EJE-004 error | Suites `CON_004`, `EJE_004` y `PROP-ACCESS` con fallos simulados | Mensaje y ningún éxito falso |
| `PROP-ACCESS` | `PROP-ACCESS` en Chromium estrecho, teclado y etiquetas | Controles alcanzables y utilizables |
| Diseño y disposición de pantallas modificadas | Revisión visual contra prototipo, tamaños predeterminado y estrecho y texto ampliado | Sin solapamientos ni recortes; foco visible y acciones alcanzables |
| Criterios de evidencia y arranque | `verify-handoff` y `progress.md` | Gate y escenarios registrados; `init.sh` termina sin servidores persistentes |

- Gate estándar: `bash init.sh` con `FEATURE_FLOW_DIR` configurado; ejecuta ambas suites Python y termina sin iniciar servidores de larga duración.
- E2E: `"${VISUAL_PYTHON:-python3}" scripts/test_proposal_browser.py`, fuera del gate actual; usa Playwright y Chromium declarados en `ENVIRONMENT.md`, fixtures aislados y sale distinto de cero ante un fallo.

## Evidence To Capture

- Resultados de pruebas focales, gate y escenario de navegador, nombres y recuentos en `progress.md`.
- El validador visual registra dumps y capturas de todos los estados según su guía.

## Validator Checklist

- [ ] Cada escenario del delta, rutas negativas y accesibilidad verificables pasa.
- [ ] La sesión de asistencia y sus permisos no se rompen; no se pierde ninguna entrada del índice.
- [ ] El recorrido de navegador prueba la interfaz y el índice real con ejecutor simulado.
- [ ] `docs/specs/` queda sin cambios hasta el cierre.
