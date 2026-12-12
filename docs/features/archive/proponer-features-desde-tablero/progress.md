# Progreso — Proponer features desde el tablero

## 2026-12-12 — Feature specified

Delta, prototipo y plan preparados para aprobación de diseño. No hay preguntas funcionales abiertas. El plan mantiene el flujo del operador y prevé pruebas de API y navegador, con revisión visual independiente.

- Client summary approved (2026-12-12): `eecd221aa5845bca2d698eb2b998b0e25b3d884ca93e6645063c82cf44f0274b`

## 2026-12-12 — Protocolo de propuestas

- Done: CON-004 y EJE-004: conversación estructurada en sesión de solo lectura, revisión, cancelación, registro y errores; pruebas focales de sesión, colisión y asistencia existente (3 pasaron). `check-tests`: sin problemas.
- Pending verification: PROP-DIALOG, PROP-CONFIRM, PROP-CANCEL y PROP-ERROR por HTTP y concurrencia; gate completo y recorrido de navegador en fase 2.
- Decisions or deviations: el tablero registra el borrador tras confirmar y muestra entradas nuevas del índice de trabajo, ya que el índice previo solo consultaba la referencia Git de la rama base. Esto requiere revisar en la siguiente fase cómo hacer que el borrador quede disponible al iniciar posteriormente una feature y frente a escritores externos del índice; el registro actual serializa con la integración del tablero.
- Blockers: ninguno externo.
- Next step: completar comprobaciones de HTTP y concurrencia y resolver la disponibilidad del borrador en la rama base; después implementar fase 2, interfaz y recorrido de navegador.

## 2026-12-12 — Interfaz de propuestas

- Done: EJE-004 y CON-004: botón de entrada, conversación accesible, opciones, respuesta libre, revisión, cancelación y error. El recorrido Playwright en proyecto temporal pasó 2 pruebas (ancho estrecho, teclado, lista vacía y con elementos); confirmación concurrente pasó. `check-tests`: sin problemas.
- Pending verification: gate final, HTTP y concurrencia con escritores externos; completar fixtures de screens.json para el adaptador visual. La ejecución anticipada de verify-handoff falló: una regresión del formato de ID del operador se corrigió y su prueba focal pasó; `test_TECH_the_planner_launched_again_shows_on_the_plan` también falló en baseline. La ejecución anterior no prueba el árbol actual.
- Decisions or deviations: añadida fase 3 al plan: el índice de trabajo difiere de la rama base usada por arranque e integración, y se necesita resolver su persistencia sin perder cambios ajenos. El dump visual existente sirve al portal y requiere adaptación para el tablero.
- Blockers: ninguno externo.
- Next step: implementar fase 3 y ejecutar de nuevo verify-handoff y la cobertura completa.

## 2026-12-12 — Registro integrado y candidato verificado

- Done: CON-004 y EJE-004: el tablero registra el borrador confirmado en la rama principal mediante un commit limitado a los archivos de la propuesta; conserva otros cambios preparados y comunica errores cuando el índice tiene cambios pendientes. El borrador puede abrirse en su worktree. Pruebas focales de API, concurrencia, colisiones y fallo de registro pasaron; navegador: 2 pruebas, lista vacía y completa, teclado, opción, texto libre, confirmación, cancelación y error. `check-tests`: 10 pruebas nombradas, sin problemas.
- Pending verification: revisión funcional y visual independientes; el validador visual debe adaptar el dump existente al tablero y a los fixtures de screens.json.
- Decisions or deviations: añadido commit del tablero al confirmar para mantener compatible el índice con la rama base, arranque e integración; se rechaza un índice modificado para preservar cambios ajenos. Los comandos de escenarios usan VISUAL_PYTHON según el entorno declarado.
- Verification: verify-handoff implementer pasó los seis escenarios y el gate estático; el gate estándar identifica como fallo de baseline `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`. Árbol `0be669525c7f0bfedbad2a0efff79c998a0b41ef`.
- Blockers: ninguno.
- Next step: validación independiente funcional y visual; revisar las capturas con el adaptador del tablero.

## 2026-12-12 — Reparación de sesión y error de continuación

- Done: VAL-OPERATOR-SESSION: la propuesta conserva la conversación anterior del operador, su sesión y la petición de permisos; se restaura al abrir el operador tras confirmar o cancelar. VAL-ERROR-CONTINUATION: prueba de navegador con fallo simulado en continuación, error visible y ningún borrador creado.
- Pending verification: revalidación independiente de ambos hallazgos y revisión visual.
- Decisions or deviations: se guarda el identificador de la conversación anterior en la propuesta y se añade una acción explícita de restauración; no se alteran los permisos existentes.
- Verification: pruebas focales de sesión y navegador pasaron; `check-tests` sin problemas, 12 pruebas nombradas. `verify-handoff --actor implementer` pasó estático y seis escenarios, con fallo conocido de baseline `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`; árbol `aef4ad492a405f4cfd45f90b0634f80e16d71e7e`.
- Blockers: ninguno.
- Next step: validador funcional comprueba ambos hallazgos y validador visual revisa los estados.

## 2026-12-12 — Ajustes visuales del panel de propuesta

- Done: VIS-ORDER-RESPONSE: respuesta antes de cancelar y enviar; VIS-LARGE-TEXT-PANEL: anchura y altura del panel limitadas al espacio disponible; VIS-OVERLAP-ADD: controles del carril ocultos mientras el panel está abierto; VIS-CREATED-OFFSCREEN: panel cerrado invisible y sin interacción.
- Pending verification: revisión visual independiente de los cuatro hallazgos con los tamaños y filtros indicados por el validador.
- Decisions or deviations: ajuste de presentación en board.html; el botón de cancelar conserva la misma acción al trasladarse al pie. No se cambiaron estado, datos ni navegación.
- Verification: 3 pruebas de navegador pasaron y check-tests no tiene problemas. verify-handoff pasó los seis escenarios y el gate estático; el gate estándar conserva el fallo de baseline `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`. Árbol `87fae3c7a5282c5cb794841b9668611ba994769e`. Una ejecución previa quedó obsoleta al ajustar la altura durante su ejecución.
- Blockers: ninguno.
- Next step: validador visual repite los estados afectados y juzga las medidas y capturas.

## 2026-12-12 — Espacio para texto ampliado

- Done: VIS-DECISION-LARGE-OVERLAP y VIS-CONFIRM-LARGE-OVERLAP: la conversación usa espacio flexible con áreas desplazables y el pie de respuesta conserva su espacio; la revisión distribuye su alcance y acciones dentro del panel.
- Pending verification: revisión visual independiente de decisión y confirmación con texto ampliado y sus filtros.
- Decisions or deviations: ajuste limitado a CSS en board.html; mensajes, datos y acciones no cambian.
- Verification: 3 pruebas de navegador pasaron; verify-handoff pasó los seis escenarios y el gate estático. El gate estándar mantiene el fallo de baseline `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`. Árbol `c64a76336144851c9b24df07040b09e2b6882942`.
- Blockers: ninguno.
- Next step: validador visual comprueba los dos hallazgos con los dumps afectados.

## 2026-12-12 — Contenido ampliado desplazable

- Done: VIS-DECISION-LARGE-TRUNCATED y VIS-CONFIRM-LARGE-TRUNCATED: se eliminó el encogimiento de mensajes, opciones y alcance; su contenido y acciones crecen en una zona desplazable común, con la cabecera fuera de ella.
- Pending verification: revisión visual independiente con texto ampliado; verificar el contenido y las acciones desplazando la zona de conversación cuando queden fuera de la primera vista.
- Decisions or deviations: ajuste de presentación en board.html, sin cambios de datos ni acciones. El desplazamiento sustituye a los bloques con tamaño reducido. Una ejecución previa quedó obsoleta al ajustar el contenedor durante su ejecución.
- Verification: 3 pruebas de navegador pasaron; verify-handoff pasó los seis escenarios y el gate estático. El gate estándar mantiene el fallo de baseline `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`. Árbol `d8f134442df2d0cd1adcffb3117d35f3202c4da4`.
- Blockers: ninguno.
- Next step: validador visual revisa los dos estados ampliados y el desplazamiento del contenido.

## 2026-12-12 — Confirmación compacta y accesible

- Done: VIS-CONFIRM-LARGE-OVERLAP: la confirmación muestra la última respuesta, título, resumen y alcance; el historial y el detalle completo de registro siguen disponibles en secciones desplegables. Los bloques conservan su altura natural y la zona de conversación sigue siendo desplazable.
- Pending verification: medición visual independiente de confirmación con texto ampliado y comprobación del acceso a historial y detalle desplegables.
- Decisions or deviations: ajuste de presentación en board.html para reducir la altura inicial sin recortar contenido; no se modificaron datos ni acciones. Una ejecución previa quedó obsoleta al compactar el detalle durante su ejecución.
- Verification: 3 pruebas de navegador pasaron; verify-handoff pasó los seis escenarios y el gate estático. El gate estándar mantiene el fallo de baseline `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`. Árbol `cb61e95a01ae048d33b8894afa9aa42d1da9d96a`.
- Blockers: ninguno.
- Next step: validador visual comprueba la geometría y los detalles desplegables.

- Implementation approved on the board (2026-12-12): `a1ddf77c56b5628a90a7e232ec2233d2c8c7c1fb`
