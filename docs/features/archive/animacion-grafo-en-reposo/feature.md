# Animar las conexiones del grafo cuando no haya agentes trabajando

- Id: `animacion-grafo-en-reposo`

<!-- project-workflow:archive-v1 -->
## Resumen del cierre

**Cerrada** · 2026-12-12

- Validación funcional — Aprobada
- Revisión visual — Aprobada
- Escenarios con éxito automático sobre el total — 4 de 4
- Escenarios manuales — 0
- Hallazgos abiertos — 0
- Aplazados — 0
- Decisiones — 1

[Alcance](#alcance-acordado) · [Plan](plan.md) · [Decisiones](decisions.jsonl) · [Validación](validation.md) · [Revisión visual](visual-review.md) · [Escenarios](verification-plan.json) · [Resultados](verification-validator.json) · [Hallazgos](handoff-ledger.json) · [Progreso](progress.md)

<!-- project-workflow:metrics-v1 -->
### Métricas

- Validación funcional aprobada con limitaciones
- Suites complementarias — Sin datos estructurados. Consultar el informe de validación.
- Entregas — 1 · Reparaciones funcionales — 0 · Visuales — 0 · Hallazgos recurrentes — 0
- Verificaciones — 3 · Reintentos sobre el mismo candidato — 0
- Tiempos de fase — Sin datos

### Limitaciones

- Fallos conocidos — `__main__.BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`
- [Consultar informe de validación](validation.md#notes)

## Resumen

Animar lentamente todas las líneas que conectan los nodos del grafo mientras el tablero esté abierto y ningún agente trabaje.

## Motivación

La persona que consulta el tablero cuando no hay agentes trabajando quiere que el grafo mantenga una animación sutil, para que el estado de reposo se perciba visualmente. Idea propuesta por la persona usuaria.

## Alcance acordado

- Cuando el tablero esté abierto y ningún agente esté trabajando, animar todas las líneas que conectan los nodos del grafo a un ritmo más lento que la animación normal.
- Mantener la animación mientras no haya agentes trabajando, incluso si hay tareas pausadas o en cola.
- Detener la animación de reposo cuando un agente empiece a trabajar.
- Respetar la preferencia del sistema por movimiento reducido y el diseño existente del tablero.
- Aplicar el cambio al grafo del tablero; no modificar el funcionamiento de las tareas ni las conexiones del portal.

## Client Summary

- Al abrir el tablero sin agentes trabajando, las conexiones del grafo se mueven de forma sutil y más lenta que durante el trabajo.
- El movimiento de reposo continúa aunque haya tareas pausadas o en cola, y termina cuando un agente empieza a trabajar.
- Si el sistema solicita movimiento reducido, las conexiones permanecen quietas en reposo.
- Las tareas conservan su funcionamiento y las conexiones del portal no cambian.

## Job Story

Cuando consulto el tablero sin agentes trabajando, quiero ver un movimiento sutil en las conexiones del grafo para percibir su estado de reposo.

## Users And Permissions

- Persona que consulta el tablero: ve el estado del grafo sin necesitar ninguna acción o permiso nuevo.

## Non-Goals

- Cambiar la ejecución, cola, pausa o estado de las tareas.
- Cambiar las conexiones del portal o la estructura del grafo del manifiesto.

## Delta

### `docs/specs/ejecucion-y-revision.md`

#### Added

##### EJE-009 — Conexiones del grafo en reposo

El grafo del tablero anima sutilmente todas sus conexiones mientras ningún agente trabaja, a un ritmo más lento que la animación habitual durante el trabajo. La animación de reposo respeta la preferencia del sistema por movimiento reducido y conserva el diseño existente.

- **Scenario: Grafo en reposo**
  - Dado un tablero abierto sin agentes trabajando y sin preferencia de movimiento reducido,
  - cuando se muestra el grafo,
  - entonces todas las líneas que conectan sus nodos se animan de forma continua a un ritmo más lento que durante el trabajo.
- **Scenario: Tareas pausadas o en cola**
  - Dado un tablero sin agentes trabajando con tareas pausadas o en cola,
  - cuando se muestra el grafo o se actualizan esas tareas sin iniciar un agente,
  - entonces todas sus conexiones mantienen la animación de reposo.
- **Scenario: Inicio y fin del trabajo**
  - Dado un tablero cuyo grafo está en reposo,
  - cuando un agente empieza a trabajar,
  - entonces termina la animación de reposo y se muestra la animación habitual de trabajo; cuando deja de trabajar el último agente, vuelve la animación de reposo.
- **Scenario: Movimiento reducido**
  - Dado un tablero sin agentes trabajando y con la preferencia del sistema de movimiento reducido activa,
  - cuando se muestra el grafo o cambia esa preferencia mientras está abierto,
  - entonces las conexiones permanecen quietas en reposo; al desactivar la preferencia vuelve la animación de reposo.

## Acceptance Criteria

- [ ] Se cumplen todos los escenarios de EJE-009, incluidas las transiciones sin recargar el tablero.
- [ ] El movimiento de reposo es sutil, más lento que el de trabajo y coherente con `DESIGN.md`; todas las variantes de líneas del grafo participan.
- [ ] Se respeta movimiento reducido en reposo y se conserva la legibilidad y el acceso a los controles del tablero.
- [ ] Se añade o actualiza cobertura persistente del recorrido visible, o se justifica su ausencia en el plan.
- [ ] Se registra la evidencia en `progress.md` y el repositorio sigue arrancando con `./init.sh`.

## Verification risks

- `EJE-009-idle`: abrir el tablero con un grafo de varias clases de conexiones y ningún elemento trabajando; todas las líneas se animan continuamente a una velocidad inferior a la de trabajo.
- `EJE-009-queue`: actualizar el estado del tablero con tareas pausadas y en cola, sin agentes trabajando; las conexiones siguen en reposo animado.
- `EJE-009-transition`: enviar estados sucesivos de trabajo y ausencia de trabajo al tablero abierto; cambia a la animación habitual y vuelve al reposo al terminar el último agente.
- `EJE-009-reduced-motion`: alternar la preferencia de movimiento reducido con el tablero abierto en reposo; las conexiones se detienen y reanudan según la preferencia.

## Visual states

- `tablero/grafo-en-reposo` — todas las variantes de conexiones animadas lentamente sin agentes trabajando, también con tareas pausadas o en cola.
- `tablero/grafo-en-trabajo` — animación habitual cuando al menos un agente trabaja.
- `tablero/grafo-reposo-movimiento-reducido` — conexiones quietas sin agentes trabajando con movimiento reducido.

## Open Questions

- Ninguna funcional pendiente. La duración y el tratamiento visual concretos se determinarán en el prototipo respetando el ritmo más lento y el diseño existente.
