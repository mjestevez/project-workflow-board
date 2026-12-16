# Ejecución y revisión

- Prefix: `EJE`
- Status: active

## Purpose

Describe el trabajo de los agentes y las intervenciones humanas durante el flujo.

## Domain Concepts

Orquestador, rol, puerta, ejecución, entrega, devolución y ronda de reparación.

## Business Rules

Las puertas y su comportamiento dependen del manifiesto y del modo de autonomía del elemento. En Project Workflow, la aprobación de la propuesta autoriza su implementación. La aprobación final autoriza el cierre del candidato revisado. Confirmar una idea para crear un borrador es una decisión anterior e independiente de ambas puertas.

## Requirements

### EJE-001 — Turnos del orquestador

El Board entrega los eventos al orquestador del elemento y conserva la sesión para continuar la conversación.

- **Scenario: Turnos del orquestador**
  - Dado un elemento con sesión iniciada,
  - cuando la persona envía un evento que requiere al orquestador,
  - entonces el Board usa la sesión de ese elemento para tramitar el siguiente turno.
- **Scenario: Actividad durante la espera del orquestador**
  - Dado un subagente de Codex que trabaja mientras el orquestador espera,
  - cuando el subagente solicita varias herramientas consecutivas,
  - entonces la tarjeta muestra el rol, su avatar y la última acción, y la pestaña **Agente** muestra los últimos 40 pasos disponibles, del más reciente al más antiguo, aunque el proceso principal no emita mensajes.
- **Scenario: Identificación de cada paso**
  - Dada una lectura, búsqueda, edición o ejecución de pruebas,
  - cuando el tablero recibe el evento del subagente,
  - entonces resume la acción y, si puede identificarlo, el fichero o la operación del flujo. El resumen de actividad no copia órdenes completas, argumentos privados ni contenido de parches. Una solicitud bloqueada se identifica como tal y el inicio de una prueba no implica que haya pasado.
- **Scenario: Modelo del agente activo**
  - Dado un flujo con perfiles por rol para Codex o Claude,
  - cuando el orquestador delega o recupera el control,
  - entonces la tarjeta muestra el modelo y esfuerzo configurados para quien actúa. Las variantes mantienen la skill, las restricciones de lectura, el avatar y el contrato de entrega del rol original.
- **Scenario: Elección de perfil según el trabajo**
  - Dada una tarea de Project Workflow con los perfiles predeterminados,
  - cuando se prepara el plan, se implementa o se valida,
  - entonces el orquestador reserva Sol u Opus Medium para planes complejos y reparaciones del mismo hallazgo abierto en dos entregas distintas. La implementación ordinaria y las revisiones completas usan Terra o Sonnet High. La revisión focalizada con evidencia reutilizable usa Terra o Sonnet Medium. El delta y el plan ordinario usan Medium y el prototipo usa Terra Medium o Sonnet High.
- **Scenario: Continuidad del mismo rol**
  - Dadas varias acciones del mismo subagente sin cambio de rol,
  - cuando el tablero vuelve a consultar el registro, incluso si la última línea estaba incompleta,
  - entonces incorpora cada paso completo una sola vez, sin contar cada acción como otro lanzamiento o reparación.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `agent_definitions`, `Board.show_actor`, `Board.turn`, `Board.refresh_log`, `guard_launches`, `Board.agent_view`. [read_guard.py](../../plugins/feature-board/skills/feature-board/scripts/read_guard.py) — `activity`.

### EJE-002 — Decisión en una puerta

Una aprobación ejecuta la acción declarada para la puerta.

- **Scenario: Decisión en una puerta**
  - Dado un elemento detenido en una puerta con una acción configurada,
  - cuando se aprueba esa puerta,
  - entonces el Board tramita la acción del manifiesto, incluida la actualización de base o el cierre si corresponde.
- **Scenario: Personaje de la persona que decide**
  - Dada una aprobación pendiente fuera de la cola,
  - cuando se muestra la tarjeta, el Product Owner consulta el plan, el prototipo si lo hay o el informe de revisión final. Ante una pregunta aparece en el aviso y conserva el personaje del agente bloqueado en la tarjeta si lo hay.
  - Cuando el servidor confirma la aprobación o la petición de cambios, se muestra brevemente el gesto correspondiente. El personaje no ejecuta tareas ni ocupa un nodo.
- **Scenario: Resumen para aprobar la propuesta**
  - Dada una tarea de Project Workflow que espera aprobación de diseño,
  - cuando la persona abre **Resumen**,
  - entonces puede consultar qué se va a hacer, el alcance acordado, las exclusiones, los cambios en las especificaciones y el plan de implementación. Las preguntas abiertas documentadas permanecen visibles.
- **Scenario: Inspección de los deltas**
  - Dado un delta con requisitos añadidos, modificados o eliminados,
  - cuando la persona revisa los cambios por especificación,
  - entonces ve la operación y el requisito, con la explicación del cambio si existe. **Ver delta completo** permite leer el texto propuesto y sus escenarios en `feature.md`. El detalle abierto se conserva al actualizar la misma vista.
- **Scenario: Propuesta sin cambios de requisitos**
  - Dado un ajuste cuyo delta explica que no cambia requisitos,
  - cuando la persona consulta las especificaciones,
  - entonces ve esa explicación. Si falta el delta, la vista indica que no se ha documentado.
- **Scenario: Plan y alcance de la propuesta vigente**
  - Dados el contrato y el plan de la tarea en revisión,
  - cuando la persona consulta el resumen,
  - entonces el tablero reconoce secciones en español o inglés, presenta el alcance de `feature.md`, respeta el orden de las fases de `plan.md` y muestra la síntesis del plan o el enfoque disponible. El texto generado no sustituye el delta del contrato.
- **Scenario: Resumen para autorizar el cierre**
  - Dado el informe de implementación de la tarea completa,
  - cuando la persona revisa el resultado antes del cierre,
  - entonces ve primero qué se ha hecho para el usuario y cómo se ha hecho a nivel técnico, incluidas las desviaciones comunicadas. Puede desplegar **Cómo probarlo** si hay instrucciones e **Informe completo** para leer los criterios, las decisiones y las validaciones disponibles.
- **Scenario: Evidencia pendiente y consulta posterior**
  - Dada una aprobación final con problemas, fallos previos, comprobaciones manuales o aplazamientos registrados,
  - cuando la persona abre **Resumen**,
  - entonces puede ver los avisos sin desplegar el informe. Tras el cierre se conserva la síntesis del resultado en las tarjetas con informe. Si un informe antiguo carece de secciones reconocibles se muestra su texto original.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `Board.request_gate`, `Board.approve`, `proposal_review`, `delivery_review`. [board.html](../../plugins/feature-board/skills/feature-board/assets/board.html) — `reviewContent`, `renderBody`.

### EJE-003 — Pausa y reanudación

El Board conserva el estado necesario para reanudar trabajo pausado. «Pausar al terminar el agente» deja terminar al agente actual y detiene la tarjeta antes del siguiente, aunque compartan una sesión del orquestador. «No pausar» cancela la petición pendiente.

- **Scenario: Pausa entre validación y reparación**
  - Dada una validación en curso,
  - cuando la persona solicita pausar al terminar el agente y el validador pide cambios,
  - entonces la tarjeta conserva el informe y espera la reanudación manual antes de iniciar la reparación.

- **Scenario: Pausa y reanudación**
  - Dado una ejecución activa,
  - cuando la persona pausa el elemento y después solicita reanudarlo,
  - entonces el Board conserva su estado y tramita el regreso al flujo.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `Board.pause`, `Board.resume`.

### EJE-004 — Conversación para proponer una feature

El tablero permite iniciar una conversación nueva con el operador para definir una propuesta mediante `feature-propose` en el contexto del proyecto abierto.

- **Scenario: Entrada con propuestas existentes**
  - Dada la lista de Propuestas de un proyecto con elementos,
  - cuando la persona la consulta,
  - entonces ve un botón `+` al final de la lista para iniciar una propuesta.
- **Scenario: Entrada con lista vacía**
  - Dada la lista de Propuestas de un proyecto sin elementos,
  - cuando la persona la consulta,
  - entonces también ve el botón `+` para iniciar una propuesta.
- **Scenario: Perfil del operador**
  - Dado el perfil ligero de Project Workflow,
  - cuando se inicia o continúa un chat o una propuesta,
  - entonces el operador usa Luna Medium en Codex o Haiku Medium en Claude, salvo personalización del perfil.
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
- **Scenario: Regreso al operador tras una propuesta**
  - Dada una conversación previa con el operador,
  - cuando la persona cancela o confirma la nueva propuesta y vuelve a abrir el operador,
  - entonces recupera la conversación anterior sin mezclarla con la sesión de propuesta.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `Bot.turn`, `Bot.proposal_new`, `Bot.proposal_restore`, `Bot.proposal_cancel`. [Pruebas del recorrido](../../scripts/test_proposal_browser.py).

### EJE-005 — Historial de reparaciones

Todas las tarjetas muestran **Reparaciones** entre **Decisiones** e **Historial** cuando ambas están disponibles, con el número de rondas. La pestaña sigue disponible en pantallas estrechas.

- **Scenario: Reparación activa en Implementación**
  - Dado un rol con `repair_avatar` que atiende una devolución funcional o visual,
  - cuando trabaja en el nodo de destino de la reparación,
  - entonces la tarjeta muestra ese personaje, «Reparando» y el número de ronda. Las fases ordinarias recuperan el avatar habitual aunque haya reparaciones anteriores. Sin `repair_avatar` se conserva la presentación habitual.
- **Scenario: Consulta de una devolución**
  - Dadas devoluciones funcionales (`revise`) o visuales (`polish`),
  - cuando la persona abre **Reparaciones**,
  - entonces ve primero la más reciente, con fecha, rol, resultado, motivo y correcciones solicitadas según los datos conservados.
- **Scenario: Tarea sin detalle**
  - Dada una tarjeta sin eventos de reparación disponibles,
  - cuando se consulta su historial,
  - entonces la vista distingue entre ausencia de reparaciones registradas y un contador positivo sin detalle conservado.
- **Scenario: Recuperación del historial al cerrar**
  - Dada una tarea con entregas en `handoff-ledger.json`,
  - cuando se consulta en ejecución o después de retirar el worktree, incluso si se cerró en otra sesión,
  - entonces el tablero busca las entregas en la carpeta activa o archivada. Si no hay devoluciones recuperables utiliza el historial anterior `repair_log`, sin sumar ambas fuentes.
- **Scenario: Reenvíos y entregas incompletas**
  - Dados dos informes con el mismo resultado y los mismos hallazgos antes de otra entrega del implementador o aceptación,
  - cuando se calcula el contador,
  - entonces el segundo figura como reenvío. Los informes con problemas de formato se distinguen como entregas incompletas. Ninguno incrementa las rondas. Una devolución válida tras otra entrega puede iniciar una ronda nueva.
- **Scenario: Métricas de devolución**
  - Dada una tarea con reenvíos, informes incompletos, reintentos o pausas por cuota,
  - cuando se consultan las métricas,
  - entonces los envíos se distinguen de las rondas por resultado, los reenvíos y los informes incompletos. Una pausa o un reintento de ejecución por sí solo no constituye una devolución.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `workflow_ledger`, `repair_history`, `repair_rounds`, `Board.closed_elsewhere`, `board_metrics`. [board.html](../../plugins/feature-board/skills/feature-board/assets/board.html) — `renderPanel`, `renderBody`.

### EJE-006 — Lectura de decisiones

La pestaña **Decisiones** permite leer el motivo, la elección y la aprobación registrada de cada decisión disponible.

- **Scenario: Orden y contexto**
  - Dada una tarea cuyo registro de decisiones está disponible,
  - cuando la persona abre **Decisiones**,
  - entonces ve hasta las 20 decisiones más recientes en orden cronológico inverso, con fecha y tipo sobre el motivo y la respuesta.
- **Scenario: Respuesta extensa**
  - Dada una decisión con varias líneas, rutas largas o una aprobación extensa,
  - cuando se consulta desde una pantalla estrecha o con texto ampliado,
  - entonces el motivo y la respuesta ocupan filas de ancho completo, conservan los saltos de línea y permiten partir palabras largas sin superposición ni desplazamiento horizontal.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `Board.decisions`. [board.html](../../plugins/feature-board/skills/feature-board/assets/board.html) — `renderBody`, `.steps.decisions li`.

### EJE-007 — Preparación y revisión de una entrega de Project Workflow

Con Project Workflow 0.32.0, el implementador comprueba el candidato antes de entregarlo. Los validadores juzgan la evidencia de forma independiente. El tablero conserva la función de presentar el estado y tramitar las decisiones del flujo.

- **Scenario: Del alcance acordado a las pruebas**
  - Dada una propuesta amplia con resultados que pueden entregarse por separado,
  - cuando se define el alcance y se prepara el plan,
  - entonces se identifican las entregas independientes y se mantienen juntos los estados de un mismo recorrido. El plan distingue las variantes de acceso, error y recuperación que exigen aserciones distintas y utiliza los perfiles, dispositivos y entornos pertinentes del proyecto.
- **Scenario: Estados visuales compartidos**
  - Dada una propuesta que afecta a varios estados de un panel,
  - cuando se prepara el prototipo o se concreta el plan visual,
  - entonces se describe qué controles deben seguir accesibles con poco ancho o texto ampliado y se identifican los estados y tamaños que se deben medir.
- **Scenario: Verificación funcional por riesgo**
  - Dada una tarea con varias fases y escenarios de riesgo,
  - cuando el implementador termina una fase intermedia,
  - entonces ejecuta las pruebas focalizadas de esa fase. Antes de entregar el candidato revisa el cambio conjunto, la entrada real, los datos que distinguen cada caso y la aserción observable. Ejecuta `verify-handoff` y corrige fallos u omisiones antes de entregar.
- **Scenario: Medición visual previa**
  - Dada una tarea con revisión visual habilitada y un comando de captura configurado,
  - cuando el implementador prepara la entrega,
  - entonces genera los estados y tamaños previstos y usa `check-visual <id> --stage precheck` para corregir problemas de geometría, orden, solapamiento o truncamiento. Informa de los tamaños sin medir y de las herramientas que falten. La medición previa no emite un veredicto visual.
- **Scenario: Reutilización de capturas**
  - Dada una medición previa sin hallazgos con los pares de datos e imágenes completos,
  - cuando el validador visual comprueba que la huella coincide y siguen cubiertos los estados, tamaños, entorno y datos previstos,
  - entonces puede reutilizar la captura y la revisa de forma independiente. Si cambia un panel compartido revisa sus estados afectados, incluidos ancho estrecho y texto ampliado cuando correspondan. Regenera los resultados incompletos o desactualizados.
- **Scenario: Defecto recurrente**
  - Dado un hallazgo que vuelve después de una reparación,
  - cuando se prepara la siguiente intervención,
  - entonces el orquestador transmite la evidencia anterior y el implementador reproduce el defecto, explica por qué persistió y comprueba los casos relacionados. El validador distingue los defectos observados de la falta de evidencia y de las regresiones tras actualizar la base.
- **Scenario: Decisión sobre rondas adicionales**
  - Dadas tres rondas en una categoría o dos reapariciones del mismo hallazgo,
  - cuando el orquestador determina cómo continuar,
  - entonces consulta a la persona y registra su decisión sobre otra ronda, la revisión del plan o la presentación de los hallazgos pendientes. La cifra de rondas no constituye una aceptación.
- Evidence: Project Workflow `440a3fa` — `feature-propose/SKILL.md`, `feature-delta/SKILL.md`, `feature-prototyper/SKILL.md`, `feature-implementer/SKILL.md`, `feature-validator/SKILL.md`, `feature-visual-validator/SKILL.md`, `feature-flow/references/orchestrator.md` y `feature-flow/scripts/workflow.py` (`check_visual`, `handoff_submit`).

### EJE-008 — Apertura independiente de prototipo y capturas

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

### EJE-009 — Conexiones del grafo en reposo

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

### EJE-010 — Seguimiento e intervención desde el móvil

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

### EJE-011 — Evidencia de la entrega

El resumen final presenta la evidencia disponible de la tarea junto al resultado y permite consultar el informe completo sin lanzar agentes.

- **Scenario: Cobertura y fidelidad**
  - Dada una entrega con resultados funcionales y visuales,
  - cuando se consulta el resumen,
  - entonces se distinguen los escenarios comprobados de las suites ejecutadas, sus resultados, fallos previos y límites de la verificación. La revisión visual distingue la fidelidad observada, las adaptaciones y los puntos pendientes.
- **Scenario: Informe parcial o anterior**
  - Dada una tarea sin alguno de esos resultados o con un informe antiguo,
  - cuando se abre la revisión,
  - entonces se conserva el contenido disponible, los avisos y las acciones de la puerta sin presentar la falta de evidencia como éxito o fallo.

### EJE-012 — Comparación de la entrega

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

### EJE-013 — Métricas de la entrega

El resumen reúne las mediciones de la tarea y permite reconocer su cobertura.

- **Scenario: Tiempo, consumo y reparaciones**
  - Dada una tarea con trabajo, esperas, consumo registrado y devoluciones,
  - cuando se consulta el resumen,
  - entonces se distingue el tiempo de trabajo de las esperas, se identifica el consumo por rol disponible y se muestran las rondas según el historial de reparaciones.
- **Scenario: Mediciones solapadas o incompletas**
  - Dados totales y desgloses de una misma actividad, reenvíos o roles sin medición,
  - cuando se actualiza la revisión,
  - entonces se cuenta cada dato una sola vez, los reenvíos no suman rondas y se distingue la falta de medición de un cero observado sin atribuir consumo desconocido.

## Related Areas

- [contrato-y-admision](./contrato-y-admision.md)
- [operacion-local-y-remota](./operacion-local-y-remota.md)

## History

| Fecha | Origen | Cambio |
| --- | --- | --- |
| 2026-12-12 | spec-baseline | Línea base del comportamiento existente |
| 2026-12-12 | proponer-features-desde-tablero | +EJE-004 |
| 2026-12-12 | 9fd9df0 | EJE-001 · Actividad de los subagentes |
| 2026-12-12 | 3325a74 | EJE-002 · Resumen de propuesta y cierre |
| 2026-12-12 | 332820a | EJE-004 · Recuperación de la sesión del operador |
| 2026-12-12 | d8aaa9b, 556ae47 | +EJE-005 · Reparaciones y métricas |
| 2026-12-12 | 6e111bf | +EJE-006 · Lectura de decisiones |
| 2026-12-12 | Revisión de referencias | EJE-003 · Evidencia de pausa y reanudación |
| 2026-12-12 | Project Workflow 440a3fa | +EJE-007 · Medición previa, revisión independiente y recurrencia |
| 2026-12-12 | Project Workflow 0.33.0 | EJE-001 y EJE-004 · Perfiles por rol, variante y operador |
| 2026-12-12 | abrir-html-en-pestana-nueva | +EJE-008 |
| 2026-12-12 | animacion-grafo-en-reposo | +EJE-009 |
| 2026-12-13 | tablero-movil | +EJE-010 |
| 2026-12-16 | revision-entrega | +EJE-011, +EJE-012, +EJE-013 |
