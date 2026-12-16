# Seguir y operar tareas desde el móvil

- Id: `tablero-movil`

<!-- project-workflow:archive-v1 -->
## Resumen del cierre

**Cerrada** · 2026-12-13

- Validación funcional — Aprobada
- Revisión visual — Aprobada
- Escenarios con éxito automático sobre el total — 9 de 9
- Escenarios manuales — 0
- Hallazgos abiertos — 0
- Aplazados — 0
- Decisiones — 1

[Alcance](#agreed-scope) · [Plan](plan.md) · [Decisiones](decisions.jsonl) · [Validación](validation.md) · [Revisión visual](visual-review.md) · [Escenarios](verification-plan.json) · [Resultados](verification-validator.json) · [Hallazgos](handoff-ledger.json) · [Progreso](progress.md)

<!-- project-workflow:metrics-v1 -->
### Métricas

- Suites complementarias — Sin datos estructurados. Consultar el informe de validación.
- Entregas — 2 · Reparaciones funcionales — 0 · Visuales — 1 · Hallazgos recurrentes — 0
- Verificaciones — 6 · Reintentos sobre el mismo candidato — 0
- Tiempos de fase — Sin datos

### Limitaciones

- [Consultar informe de validación](validation.md#notes)

## Summary

Seguir y operar tareas desde el móvil desde la webapp instalada y el navegador.

## Motivation

Solicitud del usuario del 13 de diciembre de 2026 para mejorar la legibilidad y aprovechar el espacio móvil.

## Agreed Scope

- Mostrar primero tarjetas por etapa con acceso al grafo y controles de cola.
- Consultar detalle, historial y evidencias, responder y decidir permisos sin perder la posición.
- Usar el operador con teclado abierto y distinguir acciones disponibles, bloqueadas o pendientes.
- Conservar funciones, identidad y escritorio. Verificar en Chromium y WebKit sin intervenir en la VM.

## Client Summary

- En el móvil ves primero las tareas por etapa y puedes pasar al grafo, consultar la actividad o ajustar la cola. En el escritorio sigues entrando por el grafo.
- Puedes abrir una tarjeta, revisar sus resultados y volver al punto donde estabas.
- Puedes responder, aprobar o pedir cambios con el teclado abierto. Si el agente pide permiso, puedes leer la orden completa y responder sin autorizarla.
- Puedes hablar con el operador, decidir si le concedes un permiso puntual o iniciar una propuesta desde el tablero.

## Job Story

Cuando sigo un proyecto desde el teléfono, quiero ver qué hace cada agente y resolver las solicitudes sin perder de vista la tarea a la que corresponden.

## Users And Permissions

La persona que accede al tablero conserva las acciones que ofrecen el flujo y el estado de cada elemento. Los permisos puntuales de una tarea y del operador son independientes.

## Non-Goals

- Cambiar las reglas de ejecución, admisión, aprobación, cierre, permisos o entrega.
- Modificar el portal, instalar servicios o añadir funcionamiento sin conexión.

## Delta

### `docs/specs/ejecucion-y-revision.md`

#### Added

##### EJE-010 — Seguimiento e intervención desde el móvil

El tablero en el navegador y la aplicación instalada permite seguir las tareas y actuar sobre ellas con una mano en una pantalla estrecha. El contenido respeta las áreas seguras. Con el teclado abierto se puede leer el campo enfocado y alcanzar las acciones y mensajes sin cerrar el panel. El grafo y los documentos anchos pueden desplazarse dentro de su propia vista sin ensanchar la página.

- **Scenario: Tarjetas y grafo**
  - Dado un flujo con varias etapas y tareas en distintos estados,
  - cuando se abre el tablero en móvil,
  - entonces aparecen primero las tarjetas agrupadas por etapa, con título, estado y rol activo cuando corresponda. Se puede consultar el grafo completo y volver a las tarjetas. Ambas vistas reflejan los cambios en directo y abren la misma tarea. En escritorio se mantiene el grafo inicial.
- **Scenario: Actividad, cola y cierre**
  - Dado un tablero con actividad,
  - cuando se consultan el proyecto, la conexión, la rama, el ejecutor, la cuota y la cola,
  - entonces se identifican el trabajo en curso y las acciones disponibles, incluidos los ajustes de autonomía, simultaneidad y pausa cuando proceden. Se puede abrir y cancelar la confirmación de cierre sin detener trabajo.
- **Scenario: Detalle y regreso**
  - Dada una tarjeta en una lista larga o en el grafo desplazado,
  - cuando se abren su resumen, resultados, cambios, actividad, decisiones, reparaciones e historial disponibles,
  - entonces cada sección es alcanzable, el contenido extenso se puede leer y las acciones permanecen accesibles. Al cerrar se recuperan la vista y el punto de lectura con el foco en la tarjeta si sigue presente.
- **Scenario: Acciones y revisión**
  - Dada una tarjeta cuyo estado cambia,
  - cuando se inicia, encola, pausa, reanuda, reintenta o revisa según corresponda,
  - entonces se distinguen el estado actual y las acciones pendientes o permitidas. En una puerta se puede leer la evidencia y aprobar o pedir cambios. Si falta texto obligatorio o falla el envío, se ve el error y se puede corregir y reintentar sin perder el texto.
- **Scenario: Pregunta y permiso de tarea**
  - Dada una tarea que espera respuesta,
  - cuando se lee la pregunta,
  - entonces se puede responder con texto o con una opción ofrecida. Si se solicita ejecutar una orden, se puede leer completa y elegir entre responder sin permitir y permitir esa orden una vez. Escribir o pulsar Intro no concede permiso.
- **Scenario: Conversación y permiso del operador**
  - Dado el operador disponible,
  - cuando se abre su conversación y se escribe con el teclado visible,
  - entonces se identifican el nivel de acceso, los mensajes, el progreso y los errores. Se puede enviar o detener según el estado. Ante una solicitud se leen la acción y el nivel solicitado y se puede denegar o permitir esa vez sin ampliar el acceso habitual.
- **Scenario: Propuesta con el tablero vacío**
  - Dado un flujo que admite propuestas sin tareas visibles,
  - cuando se consulta el tablero,
  - entonces se indica que no hay tareas y sigue disponible iniciar una propuesta. Con o sin tarjetas se puede conversar, revisar y confirmar o cancelar sin confundir la propuesta con una consulta al operador.

## Acceptance Criteria

- [ ] Pasan los escenarios de EJE-010 y se conservan las funciones de escritorio, la preparación del proyecto, las propuestas, las evidencias y la revisión de puertas.
- [ ] Con datos habituales a 390 × 844 se ve una tarjeta completa sin desplazar la pantalla. Desde 320 px se leen títulos largos y mensajes sin solapamientos, también en horizontal, con altura reducida y texto ampliado.
- [ ] Se conserva la identidad de DESIGN.md. Los controles táctiles tienen un área de al menos 44 × 44 px, nombre accesible, foco visible y uso por teclado. El estado se comunica además del color y se respeta el movimiento reducido.
- [ ] Pruebas persistentes en Chromium y WebKit con móvil y escritorio, capturas de las vistas y resultados de init.sh registrados en progress.md. Las simulaciones de teclado, áreas seguras y modo instalado se identifican como tales. Se usan proyectos aislados sin intervenir en la VM.

## Verification risks

- `EJE-010-cards` — Abrir el tablero con tareas variadas, alternar tarjetas y grafo y actualizar una etapa en directo. Comprobar identidad, estado, ubicación y vista inicial por tamaño.
- `EJE-010-queue` — En la cabecera con actividad, cambiar un ajuste, pausar la cola y cancelar el cierre. Comprobar estado y continuidad.
- `EJE-010-detail` — Abrir una tarjeta desplazada con varias pestañas y evidencias extensas, leerlas y cerrar. Comprobar foco y posición en ambas vistas.
- `EJE-010-actions` — Desde el detalle con distintas capacidades, encolar, quitar, iniciar, solicitar pausa, reanudar y reintentar en casos aislados. Verificar acciones y estados resultantes.
- `EJE-010-review` — Abrir una puerta, revisar resultados, pedir cambios sin texto y luego con texto, simular rechazo y reintentar. Contrastar con aprobación independiente.
- `EJE-010-permission` — Abrir tareas bloqueadas con opciones o una orden larga. Verificar por separado respuesta sugerida, libre y permiso único contra la acción recibida.
- `EJE-010-operator` — Conversar desde Operador con altura reducida, simular trabajo, parada, fallo y solicitud de acceso. Comprobar ambos resultados de permiso y nivel conservado.
- `EJE-010-proposal` — Desde Nueva propuesta con y sin tareas, completar una conversación simulada y cancelar otra. Verificar que solo la confirmada se registra.
- `EJE-010-layout` — Recorrer tablero y paneles con áreas seguras, teclado simulado, texto ampliado y tamaños móviles y de escritorio. Medir controles, foco, desbordes y visibilidad.

## Visual states

- `tablero/tarjetas` — Etapas con tareas activas, en espera y terminadas.
- `tablero/grafo` — Recorrido con ramas y tarjetas.
- `tablero/controles` — Actividad y ajustes de cola.
- `tablero/vacio` — Sin tareas y con entrada a propuesta.
- `detalle/revision` — Evidencia de puerta y acciones de decisión.
- `detalle/historial` — Varias pestañas y actividad extensa.
- `detalle/permiso` — Orden larga y opciones de autorización.
- `detalle/error` — Mensaje de envío fallido con respuesta editable.
- `operador/conversacion` — Mensajes, nivel de acceso y campo de respuesta.
- `operador/permiso` — Petición de acceso puntual.
- `operador/propuesta` — Conversación de propuesta con opciones.

## Open Questions

- Ninguna funcional pendiente.
