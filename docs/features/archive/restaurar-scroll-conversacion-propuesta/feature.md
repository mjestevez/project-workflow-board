# Restaurar el scroll interno de la conversación de propuesta

- Id: `restaurar-scroll-conversacion-propuesta`

<!-- project-workflow:archive-v1 -->
## Resumen del cierre

**Cerrada** · 2026-12-12

- Validación funcional — Aprobada
- Revisión visual — Aprobada
- Escenarios con éxito automático sobre el total — 5 de 5
- Escenarios manuales — 0
- Hallazgos abiertos — 0
- Aplazados — 0
- Decisiones — 4

[Alcance](#alcance-acordado) · [Plan](plan.md) · [Decisiones](decisions.jsonl) · [Validación](validation.md) · [Revisión visual](visual-review.md) · [Escenarios](verification-plan.json) · [Resultados](verification-validator.json) · [Hallazgos](handoff-ledger.json) · [Progreso](progress.md)

<!-- project-workflow:metrics-v1 -->
### Métricas

- Validación funcional aprobada con limitaciones
- Suites complementarias — Sin datos estructurados. Consultar el informe de validación.
- Entregas — 3 · Reparaciones funcionales — 0 · Visuales — 1 · Hallazgos recurrentes — 0
- Verificaciones — 12 · Reintentos sobre el mismo candidato — 1
- Tiempos de fase — Sin datos

### Limitaciones

- Fallos conocidos — `__main__.BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`
- [Consultar informe de validación](validation.md#notes)

## Resumen

Corregir la regresión para que el historial de la conversación se desplace dentro de su propia área y la caja de chat y sus botones permanezcan abajo, fuera del scroll.

## Motivación

La conversación de propuesta debe permitir consultar su contenido sin que la caja de chat ni sus botones se desplacen junto con el historial. Ese comportamiento ya está definido en EJE-004 y en la feature archivada, pero actualmente no funciona.

## Alcance acordado

- Hacer que el historial de la conversación de propuesta se desplace dentro de un área propia cuando su contenido exceda el espacio disponible.
- Mantener la caja de chat y sus botones en la parte inferior del panel, visibles y fuera del área desplazable.
- Conservar este comportamiento en los estados de inicio, decisión, confirmación y error de la conversación.
- Mantener utilizables el historial y los controles en pantallas estrechas y con texto ampliado.
- No cambiar el flujo, los mensajes ni las acciones de la propuesta.

## Client Summary

- Puedes recorrer una conversación larga dentro de su panel y consultar tanto el contenido anterior como el más reciente.
- La caja de respuesta y sus botones, cuando están disponibles, permanecen visibles en la parte inferior mientras recorres la conversación.
- Los controles de cada paso siguen disponibles también en pantallas estrechas y con texto ampliado.
- La propuesta conserva sus mensajes, decisiones y acciones actuales.

## Job Story

Cuando una conversación de propuesta ocupa más espacio que el panel, quiero recorrer su contenido y mantener a mano los controles disponibles para poder continuar o revisar la propuesta.

## Users And Permissions

- La persona que opera el tablero puede iniciar, consultar y responder la conversación, y confirmar o cancelar según el paso actual.

## Non-Goals

- Cambiar el flujo de propuesta, sus mensajes, opciones o acciones.
- Cambiar la conversación general del operador u otras pantallas del tablero.

## Delta

Esta corrección restaura el comportamiento existente de EJE-004 y no cambia requisitos de `docs/specs/ejecucion-y-revision.md`.

## Acceptance Criteria

- [ ] En inicio y decisión, con contenido que excede el espacio, el historial se desplaza dentro de su área y permite alcanzar sus extremos; la caja de respuesta y los botones disponibles permanecen visibles abajo y fuera de esa área mientras se desplaza.
- [ ] En confirmación y error, el contenido largo se puede recorrer y los controles disponibles del estado se pueden alcanzar y utilizar; la caja y sus botones permanecen abajo y fuera del área desplazable cuando están disponibles.
- [ ] En ancho estrecho y con texto ampliado, el historial y los controles disponibles siguen legibles, accesibles y utilizables, sin solapamiento ni recorte que impida su uso.
- [ ] El flujo, los mensajes y las acciones existentes de la propuesta se conservan; el foco visible y la navegación por teclado siguen funcionando.
- [ ] Se añade o actualiza cobertura persistente del recorrido en navegador y se registra la evidencia en `progress.md`.
- [ ] El repositorio sigue verificándose con `bash init.sh`.

## Verification risks

- `PROP-SCROLL-START` — Entrada: nueva propuesta en inicio con mensajes largos; desplazar el historial hasta ambos extremos deja visibles y operables la caja y sus controles disponibles.
- `PROP-SCROLL-DECISION` — Entrada: decisión con historial largo y opciones; recorrer el historial permite alcanzar las opciones y mantiene visibles y operables la caja y sus controles disponibles.
- `PROP-SCROLL-CONFIRM` — Entrada: confirmación con alcance y conversación largos; recorrer el contenido permite leerlo y alcanzar y utilizar confirmar y cancelar.
- `PROP-SCROLL-ERROR` — Entrada: error al iniciar o continuar con contenido largo; el error y los controles disponibles se pueden alcanzar y utilizar mientras el historial se desplaza.
- `PROP-SCROLL-ACCESS` — Entrada: los cuatro estados con ancho estrecho y texto ampliado; contenido y controles disponibles se mantienen legibles y utilizables, también con teclado.

## Visual states

- `conversacion/inicio` — inicio con historial largo y caja de respuesta disponible.
- `conversacion/decision` — decisión con opciones e historial largo.
- `conversacion/confirmacion` — alcance largo con acciones de confirmación y cancelación.
- `conversacion/error` — error de conversación con contenido largo y controles disponibles.

## Open Questions

- Ninguna pendiente.
