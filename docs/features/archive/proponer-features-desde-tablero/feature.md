# Proponer features desde el tablero

- Id: `proponer-features-desde-tablero`

<!-- project-workflow:archive-v1 -->
## Resumen del cierre

**Cerrada** · 2026-12-12

- Validación funcional — Aprobada
- Revisión visual — Aprobada
- Escenarios con éxito automático sobre el total — 6 de 6
- Escenarios manuales — 0
- Hallazgos abiertos — 0
- Aplazados — 0
- Decisiones — 8

[Alcance](#alcance-acordado) · [Plan](plan.md) · [Decisiones](decisions.jsonl) · [Validación](validation.md) · [Revisión visual](visual-review.md) · [Escenarios](verification-plan.json) · [Resultados](verification-validator.json) · [Hallazgos](handoff-ledger.json) · [Progreso](progress.md)

<!-- project-workflow:metrics-v1 -->
### Métricas

- Validación funcional aprobada con limitaciones
- Suites complementarias — Sin datos estructurados. Consultar el informe de validación.
- Entregas — 6 · Reparaciones funcionales — 1 · Visuales — 4 · Hallazgos recurrentes — 1
- Verificaciones — 27 · Reintentos sobre el mismo candidato — 1
- Tiempos de fase — Sin datos

### Limitaciones

- Fallos conocidos — `__main__.BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`
- [Consultar informe de validación](validation.md#notes)

## Resumen

Iniciar y completar una propuesta de feature desde el tablero de un proyecto mediante una conversación con el operador.

## Motivación

La persona mantenedora quiere registrar nuevas ideas desde el mismo tablero donde consulta y gestiona las propuestas. La propuesta fue acordada con el usuario.

## Alcance acordado

- Mostrar un botón `+` al final de Propuestas, también cuando la lista esté vacía.
- Al pulsarlo, abrir una conversación nueva con el operador, invocar `feature-propose` para el proyecto abierto y pedir que la persona describa su idea.
- Cuando el operador pida una decisión, mostrar las opciones como botones al igual que en las tarjetas de features y permitir también una respuesta de texto libre.
- Presentar el alcance acordado y pedir confirmación. Tras confirmarlo, registrar la feature como borrador y mostrarla en Propuestas. Si la persona cancela, descartar la propuesta sin crear el borrador.

## Client Summary

- Puedes empezar una propuesta desde el botón `+` situado al final de Propuestas, incluso cuando aún no hay ninguna.
- El operador te pide la idea y conversa contigo para concretar su alcance en el proyecto abierto.
- Puedes responder a sus decisiones con una opción propuesta o con tus propias palabras.
- Antes de registrar la propuesta, ves el alcance acordado y decides si confirmarlo o cancelarlo.
- Al confirmar aparece un nuevo borrador en Propuestas; al cancelar no se crea ninguno. Si ocurre un error se muestra y no se anuncia una creación que no haya terminado.

## Job Story

Cuando quiero registrar una idea mientras reviso el tablero, quiero conversarla con el operador y confirmar su alcance para verla como propuesta del proyecto.

## Users And Permissions

- Persona que opera el tablero del proyecto abierto: inicia y responde la conversación, confirma o cancela la propuesta.

## Non-Goals

- Iniciar automáticamente el trabajo de la feature creada o aprobar su diseño.
- Editar o eliminar propuestas existentes desde esta conversación.

## Delta

### `docs/specs/contrato-y-admision.md`

#### Added

##### CON-004 — Registro de propuestas confirmadas

Una propuesta acordada en el tablero se registra como borrador del proyecto abierto solo después de la confirmación de la persona.

- **Scenario: Confirmación de la propuesta**
  - Dado que el operador ha presentado el alcance acordado de una propuesta para el proyecto abierto,
  - cuando la persona confirma su registro,
  - entonces se registra una feature en estado borrador para ese proyecto y aparece en su lista de Propuestas.
- **Scenario: Cancelación de la propuesta**
  - Dado que hay una conversación de propuesta sin registrar,
  - cuando la persona cancela la propuesta,
  - entonces se descarta sin crear un borrador ni añadirlo a Propuestas.
- **Scenario: Fallo al registrar**
  - Dado que la persona confirma una propuesta,
  - cuando no se puede completar su registro,
  - entonces se informa del fallo y no se presenta la propuesta como creada.

### `docs/specs/ejecucion-y-revision.md`

#### Added

##### EJE-004 — Conversación para proponer una feature

El tablero permite iniciar una conversación nueva con el operador para definir una propuesta mediante `feature-propose` en el contexto del proyecto abierto.

- **Scenario: Entrada con propuestas existentes**
  - Dada la lista de Propuestas de un proyecto con elementos,
  - cuando la persona la consulta,
  - entonces ve un botón `+` al final de la lista para iniciar una propuesta.
- **Scenario: Entrada con lista vacía**
  - Dada la lista de Propuestas de un proyecto sin elementos,
  - cuando la persona la consulta,
  - entonces también ve el botón `+` para iniciar una propuesta.
- **Scenario: Inicio de la conversación**
  - Dado el tablero de un proyecto abierto,
  - cuando la persona pulsa `+`,
  - entonces se abre una conversación nueva con el operador, se invoca `feature-propose` para ese proyecto y se pide describir la idea.
- **Scenario: Respuesta a una decisión**
  - Dada una decisión solicitada por el operador durante la propuesta,
  - cuando la persona consulta la conversación,
  - entonces ve las opciones como botones y puede elegir una o enviar una respuesta de texto libre; la respuesta se entrega al operador para continuar la misma conversación.
- **Scenario: Revisión antes del registro**
  - Dada una idea cuyo alcance ha quedado acordado en la conversación,
  - cuando el operador termina de concretarla,
  - entonces presenta ese alcance y pide confirmación antes de registrar el borrador, ofreciendo cancelar.
- **Scenario: Error de conversación**
  - Dada una conversación de propuesta,
  - cuando no se puede iniciar o continuar el operador,
  - entonces el tablero informa del error y no presenta la propuesta como registrada.

## Acceptance Criteria

- [ ] Pasan todos los escenarios del delta en el proyecto abierto, incluidas las decisiones con botón y texto libre y las rutas de confirmación, cancelación y error.
- [ ] Las acciones tienen etiquetas accesibles, foco visible y funcionamiento con teclado; los estados no dependen solo del color y respetan la preferencia de movimiento reducido, según `DESIGN.md`.
- [ ] Los estados y la disposición implementados corresponden al prototipo aprobado y se mantienen utilizables en tamaños estrechos.
- [ ] Se añade o actualiza cobertura E2E persistente de los recorridos visibles, o el plan justifica su ausencia.
- [ ] Se registra la evidencia en `progress.md` y `init.sh` sigue verificando el checkout.

## Verification risks

- `PROP-ENTRY` — Entrada: lista de Propuestas del proyecto, con cero y varios elementos; el botón `+` aparece al final y abre una conversación nueva para ese proyecto.
- `PROP-DIALOG` — Entrada: conversación con una decisión del operador; elegir una opción y enviar texto libre en conversaciones independientes entrega cada respuesta y mantiene el turno.
- `PROP-CONFIRM` — Entrada: alcance acordado en la conversación; confirmar registra un único borrador del proyecto y lo muestra en Propuestas.
- `PROP-CANCEL` — Entrada: conversación sin registrar, incluido el momento de confirmación; cancelar no crea ni muestra un borrador.
- `PROP-ERROR` — Entrada: inicio, continuación o registro con fallo simulado; se informa del error sin presentar la propuesta como creada.
- `PROP-ACCESS` — Entrada: lista y conversación en tamaños estrechos con navegación por teclado; controles y respuestas permanecen visibles, etiquetados y operables.

## Visual states

- `propuestas/con-elementos` — lista con el botón `+` al final.
- `propuestas/vacia` — lista vacía con el botón `+`.
- `conversacion/inicio` — solicitud de descripción de la idea.
- `conversacion/decision` — opciones y respuesta libre.
- `conversacion/confirmacion` — alcance acordado con confirmación y cancelación.
- `conversacion/error` — fallo comunicado durante la conversación o el registro.
- `propuestas/creada` — borrador confirmado visible en la lista.

## Open Questions

- Ninguna pendiente para definir el alcance acordado.
