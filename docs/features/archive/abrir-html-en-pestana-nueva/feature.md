# Abrir prototipo y capturas en una pestaña nueva

- Id: `abrir-html-en-pestana-nueva`

<!-- project-workflow:archive-v1 -->
## Resumen del cierre

**Cerrada** · 2026-12-12

- Validación funcional — Aprobada
- Revisión visual — Aprobada
- Escenarios con éxito automático sobre el total — 4 de 4
- Escenarios manuales — 0
- Hallazgos abiertos — 0
- Aplazados — 0
- Decisiones — 4

[Alcance](#alcance-acordado) · [Plan](plan.md) · [Decisiones](decisions.jsonl) · [Validación](validation.md) · [Revisión visual](visual-review.md) · [Escenarios](verification-plan.json) · [Resultados](verification-validator.json) · [Hallazgos](handoff-ledger.json) · [Progreso](progress.md)

<!-- project-workflow:metrics-v1 -->
### Métricas

- Validación funcional aprobada con limitaciones
- Suites complementarias — Sin datos estructurados. Consultar el informe de validación.
- Entregas — 2 · Reparaciones funcionales — 1 · Visuales — 0 · Hallazgos recurrentes — 0
- Verificaciones — 10 · Reintentos sobre el mismo candidato — 2
- Tiempos de fase — Sin datos

### Limitaciones

- Fallos conocidos — `__main__.BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`
- [Consultar informe de validación](validation.md#notes)

## Resumen

Añadir botones en las pestañas Prototipo y Capturas para abrir el HTML disponible en una pestaña nueva del navegador.

## Motivación

Facilitar la consulta completa del prototipo y del HTML de capturas, incluidas sus imágenes, en una pestaña independiente.

## Alcance acordado

- En la pestaña Prototipo, mostrar un botón cuando exista el HTML del prototipo; al pulsarlo, abrir ese HTML en una pestaña nueva.
- En la pestaña Capturas, mostrar un botón cuando exista el HTML de capturas; al pulsarlo, abrir el documento HTML completo con sus imágenes en una pestaña nueva.
- Si el HTML correspondiente no existe, no mostrar su botón.
- Mantener el comportamiento y el contenido actual de ambas pestañas.

## Client Summary

- Puedes abrir el prototipo en una pestaña independiente cuando está disponible.
- También puedes abrir la página completa de capturas con sus imágenes en otra pestaña cuando está disponible.
- Si falta alguna de estas páginas, no aparece su botón de apertura.
- Las pestañas Prototipo y Capturas conservan su contenido y sus funciones actuales.

## Job Story

Cuando reviso un elemento, quiero abrir su prototipo o sus capturas aparte para consultar el contenido completo sin perder la vista del tablero.

## Users And Permissions

- La persona que revisa un elemento puede abrir los documentos disponibles desde sus pestañas correspondientes.

## Non-Goals

- Crear o modificar el prototipo, las capturas o su contenido.
- Cambiar las funciones o el contenido actuales de las pestañas.

## Delta

### `docs/specs/ejecucion-y-revision.md`

#### Added

##### EJE-008 — Apertura independiente de prototipo y capturas

Las pestañas Prototipo y Capturas ofrecen abrir su documento HTML disponible en una nueva pestaña del navegador, conservando el contenido y comportamiento existentes del tablero.

- **Scenario: Abrir el prototipo disponible**
  - Dado un elemento con HTML de prototipo disponible,
  - cuando la persona abre Prototipo y pulsa el botón de apertura,
  - entonces el HTML del prototipo se abre en una pestaña nueva y el tablero permanece abierto.
- **Scenario: Abrir las capturas disponibles**
  - Dado un elemento con HTML de capturas disponible y con imágenes referenciadas,
  - cuando la persona abre Capturas y pulsa el botón de apertura,
  - entonces el documento HTML completo se abre en una pestaña nueva con sus imágenes visibles y el tablero permanece abierto.
- **Scenario: Documento ausente**
  - Dada una pestaña cuyo HTML correspondiente no existe,
  - cuando la persona consulta esa pestaña,
  - entonces no aparece su botón de apertura, independientemente de la disponibilidad del documento de la otra pestaña.
- **Scenario: Contenido existente**
  - Dado un elemento con contenido en Prototipo o Capturas,
  - cuando la persona consulta o utiliza las funciones existentes de esas pestañas,
  - entonces el contenido y comportamiento actuales permanecen disponibles.

## Acceptance Criteria

- [ ] Se cumplen todos los escenarios de EJE-008, incluyendo la disponibilidad independiente de cada botón y las imágenes de capturas.
- [ ] Los botones tienen etiquetas comprensibles, foco visible y pueden utilizarse con teclado; el diseño sigue `DESIGN.md`.
- [ ] La disposición se mantiene legible y operable en pantalla estrecha y con texto ampliado.
- [ ] Hay cobertura E2E persistente de los recorridos de apertura y ausencia, o el plan justifica su omisión.
- [ ] La evidencia se registra en `progress.md` y el repositorio sigue arrancando con `./init.sh`.

## Verification risks

- `EJE-008-prototipo` — Desde la pestaña Prototipo de un elemento con HTML, activar el botón y comprobar la nueva pestaña y su documento, manteniendo el tablero.
- `EJE-008-capturas` — Desde Capturas con HTML e imágenes referenciadas, activar el botón y comprobar el documento completo y la carga de imágenes en la nueva pestaña.
- `EJE-008-ausencia` — Abrir cada pestaña con su HTML ausente y el otro presente; comprobar que solo aparece el botón correspondiente al documento disponible.
- `EJE-008-contenido` — Consultar las pestañas con contenido existente y comprobar que sus funciones anteriores siguen disponibles.

## Visual states

- `prototipo/disponible` — contenido existente y botón de apertura.
- `prototipo/sin-html` — estado existente sin botón de apertura.
- `capturas/disponible` — contenido existente y botón de apertura.
- `capturas/sin-html` — estado existente sin botón de apertura.

## Open Questions

- Ninguna funcional pendiente; la ubicación y el texto concretos de los botones se precisan en el prototipo siguiendo el diseño existente.
