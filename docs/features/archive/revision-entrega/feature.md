# Revisar la entrega con evidencias, comparación y métricas

- Id: `revision-entrega`

<!-- project-workflow:archive-v1 -->
## Resumen del cierre

**Cerrada** · 2026-12-16

- Validación funcional — Aprobada
- Revisión visual — Aprobada
- Escenarios con éxito automático sobre el total — 7 de 7
- Escenarios manuales — 0
- Hallazgos abiertos — 0
- Aplazados — 0
- Decisiones — 2

[Alcance](#agreed-scope) · [Plan](plan.md) · [Decisiones](decisions.jsonl) · [Validación](validation.md) · [Revisión visual](visual-review.md) · [Escenarios](verification-plan.json) · [Resultados](verification-validator.json) · [Hallazgos](handoff-ledger.json) · [Progreso](progress.md)

<!-- project-workflow:metrics-v1 -->
### Métricas

- Consumo del ejecutor · 5/5 · Python local
- Entregas — 2 · Reparaciones funcionales — 1 · Visuales — 0 · Hallazgos recurrentes — 0
- Verificaciones — 4 · Reintentos sobre el mismo candidato — 0
- Trabajo — 1376.2 s · Repetición — 354.8 s
- Aprobaciones previstas — 0 · Pausas — 0
- Cierre listo al primer intento — Sí

### Limitaciones

- [Consultar informe de validación](validation.md#notes)

## Resumen

En la revisión de la tarea, consultar la cobertura y las métricas disponibles y cotejar el prototipo con la aplicación sin salir del tablero.

## Motivación

El caso de Bebuna y la petición de Workflow Board 1.1.0 muestran que una validación técnica puede ocultar desviaciones y que parte de la evidencia se descarta al preparar la decisión.

## Agreed Scope

- En el resumen de revisión, distinguir escenarios, suites, fallos previos, límites y fidelidad visual con adaptaciones y puntos pendientes.
- Comparar prototipo y captura de la misma pantalla y estado en paralelo, elegir tamaño y mantener la revisión utilizable en móvil y por teclado.
- Reunir tiempo de trabajo y esperas, consumo por rol y reparaciones en la revisión, indicando qué se pudo medir y sin sumar dos veces los mismos datos.
- Mantener la navegación y apertura independientes y el aislamiento de artefactos. Con evidencia parcial o ausente conservar el flujo existente sin inventar datos.
- Publicar Workflow Board 1.1.0 sobre el contrato 10, sin exigir cambios de manifiesto a terceros ni lanzar nuevos agentes para presentar la evidencia.

## Client Summary

- Antes de decidir, puedes ver qué se probó, qué fallaba antes y qué queda pendiente.
- Puedes revisar las adaptaciones del diseño y comparar el prototipo con la aplicación en el mismo estado y tamaño disponible.
- El resumen reúne el tiempo de trabajo, las esperas, el consumo por rol y las reparaciones.
- Si faltan datos, puedes revisar lo disponible y seguir abriendo los documentos por separado.

## Job Story

Al revisar una entrega quiero cotejar el resultado y sus pruebas para decidir si autorizo el cierre o pido cambios.

## Users And Permissions

La persona que revisa la tarjeta conserva sus permisos y las acciones de la puerta.

## Non-Goals

Quedan fuera generar capturas, repetir validaciones, estimar costes, cambiar puertas o exigir nuevos datos a los flujos.

## Delta

### `docs/specs/ejecucion-y-revision.md`

#### Added

##### EJE-011 — Evidencia de la entrega

El resumen final presenta la evidencia disponible de la tarea junto al resultado y permite consultar el informe completo sin lanzar agentes.

- **Scenario: Cobertura y fidelidad**
  - Dada una entrega con resultados funcionales y visuales,
  - cuando se consulta el resumen,
  - entonces se distinguen los escenarios comprobados de las suites ejecutadas, sus resultados, fallos previos y límites de la verificación. La revisión visual distingue la fidelidad observada, las adaptaciones y los puntos pendientes.
- **Scenario: Informe parcial o anterior**
  - Dada una tarea sin alguno de esos resultados o con un informe antiguo,
  - cuando se abre la revisión,
  - entonces se conserva el contenido disponible, los avisos y las acciones de la puerta sin presentar la falta de evidencia como éxito o fallo.

##### EJE-012 — Comparación de la entrega

La revisión permite cotejar el prototipo y la captura de la misma tarea, pantalla y estado sin abandonar el tablero.

- **Scenario: Selección de una pareja**
  - Dados varios estados y tamaños de captura disponibles para una pantalla con prototipo,
  - cuando la persona elige pantalla, estado y tamaño,
  - entonces se ven en paralelo el prototipo correspondiente y la captura elegida con sus etiquetas. La selección es operable por teclado y en móvil, donde se pueden apilar las vistas sin perder la correspondencia.
- **Scenario: Correspondencia no acreditada**
  - Dados documentos sin pareja identificable o con tamaños ausentes,
  - cuando se revisa la entrega,
  - entonces solo se ofrecen coincidencias comprobables y sigue disponible la navegación y apertura independiente de cada documento existente.
- **Scenario: Aislamiento durante la comparación**
  - Dado un prototipo interactivo o una referencia a un fichero fuera del artefacto,
  - cuando se abre la comparación,
  - entonces el prototipo permanece aislado del tablero y solo se sirven recursos permitidos para la tarea, etapa y artefacto.

##### EJE-013 — Métricas de la entrega

El resumen reúne las mediciones de la tarea y permite reconocer su cobertura.

- **Scenario: Tiempo, consumo y reparaciones**
  - Dada una tarea con trabajo, esperas, consumo registrado y devoluciones,
  - cuando se consulta el resumen,
  - entonces se distingue el tiempo de trabajo de las esperas, se identifica el consumo por rol disponible y se muestran las rondas según el historial de reparaciones.
- **Scenario: Mediciones solapadas o incompletas**
  - Dados totales y desgloses de una misma actividad, reenvíos o roles sin medición,
  - cuando se actualiza la revisión,
  - entonces se cuenta cada dato una sola vez, los reenvíos no suman rondas y se distingue la falta de medición de un cero observado sin atribuir consumo desconocido.

## Acceptance Criteria

- [ ] Pasan los escenarios y las pruebas persistentes de revisión, comparación y regresión de apertura independiente.
- [ ] Se puede leer y decidir con teclado, foco visible, ancho estrecho y texto ampliado sin solapamientos ni desbordamiento de página.
- [ ] Workflow Board 1.1.0 aprovecha la evidencia de Project Workflow 1.1.2 con contrato 10 y mantiene la compatibilidad con los manifiestos admitidos sin exigir esa integración.

## Verification risks

- `EJE-011-evidencia` — Abrir Resumen con evidencia funcional y visual de la entrega y comprobar resultados diferenciados, adaptaciones, límites y pendientes.
- `EJE-011-legado` — Abrir una tarjeta con informe anterior y manifiesto compatible sin datos adicionales. Comprobar texto, avisos y acciones sin lanzar agentes.
- `EJE-012-pareja` — Elegir con teclado pantalla, estado y tamaño en una tarea con varias capturas. Comprobar ambos contenidos en escritorio y móvil.
- `EJE-012-incompleta` — Revisar documentos sin coincidencia y comprobar que no se emparejan y se abren por separado.
- `EJE-012-aislamiento` — Abrir un prototipo interactivo y solicitar una imagen externa a su carpeta. Verificar aislamiento y rechazo.
- `EJE-013-medidas` — Consultar una tarea con tiempos, consumo por rol y devoluciones conocidos. Contrastar las cifras del resumen con los registros.
- `EJE-013-parcial` — Actualizar una tarea con totales y desglose parcial, reenvío y rol sin datos. Verificar cobertura y ausencia de duplicados.

## Visual states

- `revision/resumen` — Resultado, cobertura, fidelidad, métricas y acciones de puerta.
- `revision/comparacion` — Pareja seleccionada con controles de pantalla, estado y tamaño.
- `revision/parcial` — Evidencia limitada, métricas incompletas y documentos sin pareja verificable.

## Open Questions

Ninguna.
