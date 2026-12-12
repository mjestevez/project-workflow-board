# Contrato y admisión

- Prefix: `CON`
- Status: active

## Purpose

Define el contrato del flujo, la admisión de elementos y la evidencia que el ejecutor aporta a la verificación.

## Domain Concepts

Manifiesto, índice y elemento de trabajo.

## Business Rules

El flujo declara qué estados habilitan el inicio y cuáles completan una dependencia.

## Requirements

### CON-001 — Compatibilidad del manifiesto

El Board comprueba la versión y la coherencia del manifiesto al cargarlo.

- **Scenario: Compatibilidad del manifiesto**
  - Dado un manifiesto con contrato 9 o 10 que cumple sus reglas,
  - cuando se abre el Board con ese flujo,
  - entonces puede cargarlo y, si el contrato queda fuera de las versiones admitidas, informa del error.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `Manifest.__init__`, `Manifest.check_manifest`.

### CON-002 — Admisión desde la rama base

El elemento tiene que figurar en el índice en un estado que el flujo considere listo.

- **Scenario: Admisión desde la rama base**
  - Dado un identificador ausente del índice o en un estado que no permite arrancar,
  - cuando la persona intenta iniciar el elemento,
  - entonces el tablero rechaza el inicio e indica los estados admitidos.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `Board.startable`.

### CON-003 — Dependencias de la cola

Los elementos encolados esperan a que se cierren sus dependencias.

- **Scenario: Dependencias de la cola**
  - Dado un elemento en cola que depende de otro abierto,
  - cuando se buscan elementos listos para iniciar,
  - entonces el elemento dependiente se excluye hasta que el índice marque cerradas todas sus dependencias.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `Board.ready_queue`, `Board.deps_done`.

### CON-004 — Registro de propuestas confirmadas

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
- **Scenario: Edición concurrente del índice**
  - Dado un borrador pendiente de registro,
  - cuando el índice cambia entre la lectura inicial y la comprobación previa a la escritura,
  - entonces se informa del conflicto y se conserva la modificación ajena sin registrar el borrador.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `Bot.proposal_confirm`. [Pruebas de registro](../../scripts/test_feature_board.py) — `BoardTest.test_CON_004_index_change_during_registration_is_not_overwritten`.

### CON-005 — Evidencia de ejecución por caso

Al verificar el propio Board con Project Workflow 0.32.0, las dos suites de `init.sh` publican los resultados observados cuando reciben la ruta `PROJECT_WORKFLOW_GATE_REPORT`. El flujo utiliza ese informe para evaluar los escenarios declarados con `mode: gate`.

- **Scenario: Identificación de las pruebas ejecutadas**
  - Dada una ejecución estándar que solicita informe,
  - cuando las suites del Board ejecutan las pruebas,
  - entonces añaden un registro JSONL por caso con el nombre exacto del método en `test`, el entorno `python` en `environment` y el resultado `passed`, `failed` o `skipped` en `status`. Los procesos de prueba anidados no heredan la ruta del informe principal.
- **Scenario: Prueba declarada pero no ejecutada**
  - Dado un escenario que referencia una prueba existente,
  - cuando el comando general termina correctamente pero el informe no acredita que la prueba haya pasado en el entorno indicado,
  - entonces el flujo no da por verificado el escenario. Esto incluye selección vacía, omisión, fallo, entorno distinto, resultados contradictorios e informe ausente o inválido.
- **Scenario: Reutilización de evidencia válida**
  - Dado un escenario cuyas pruebas declaradas tienen resultados aprobados en el entorno solicitado,
  - cuando el validador revisa el mismo árbol y entorno con evidencia vigente,
  - entonces puede reutilizar el resultado sin repetir la suite. El validador comprueba además que las aserciones demuestran el comportamiento exigido.
- **Scenario: Ejecutor sin informe por caso**
  - Dado un proyecto cuya suite no publica resultados por caso,
  - cuando se prepara el plan de verificación de un riesgo automatizable,
  - entonces se utiliza un comando focalizado que falla si no selecciona pruebas. La ejecución ordinaria de las suites del Board sigue disponible sin la variable del informe.
- **Scenario: Conservación de la cobertura**
  - Dado un plan abierto que depende de nombres de pruebas o entornos concretos,
  - cuando se migra el plan o se propone eliminar o combinar pruebas,
  - entonces se comprueban las referencias, las entradas, las aserciones y los entornos. Se mantienen los casos que aportan una variante necesaria y se actualizan los selectores y la evidencia del plan afectado.
- Evidence: [init.sh](../../init.sh), [gate_report.py](../../scripts/gate_report.py) — `GateResult`, `main`. [Prueba del informe](../../scripts/test_feature_board.py) — `VerificationAttemptsTest.test_CON_005_report_records_case_results_without_inheriting_the_outer_report`. Project Workflow `440a3fa` — `feature-flow/scripts/workflow.py` (`gate_cases`, `run_verification`, `verification_status`).

## Related Areas

- [ejecucion-y-revision](./ejecucion-y-revision.md)
- [aislamiento-y-entrega](./aislamiento-y-entrega.md)

## History

| Fecha | Origen | Cambio |
| --- | --- | --- |
| 2026-12-12 | spec-baseline | Línea base del comportamiento existente |
| 2026-12-12 | proponer-features-desde-tablero | +CON-004 |
| 2026-12-12 | Revisión de referencias | CON-001 a CON-003 · Evidencia de compatibilidad e inicio |
| 2026-12-12 | 332820a, d8aaa9b | CON-004 · Registro concurrente |
| 2026-12-12 | d8aaa9b y Project Workflow 440a3fa | +CON-005 · Evidencia de ejecución por caso |
