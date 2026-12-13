# Validation

- Verdict: accept

- Criterion: EJE-010-cards | pass — Tarjetas y cambios de etapa en directo
- Criterion: EJE-010-queue | pass — Ajuste de simultaneidad, pausa y reanudación, cancelación del cierre y conexión intacta
- Criterion: EJE-010-detail | pass — Navegación y retorno a la tarea
- Criterion: EJE-010-actions | pass — Acciones válidas sin duplicados
- Criterion: EJE-010-review | pass — Reintento y decisión de revisión
- Criterion: EJE-010-permission | pass — Respuestas y autorización explícita
- Criterion: EJE-010-operator | pass — Acceso puntual independiente y reintento
- Criterion: EJE-010-proposal | pass — Creación y cancelación de propuestas
- Criterion: EJE-010-layout | pass — Pruebas automáticas de ancho y foco con teclado simulado. Contraste pendiente del rol visual

# Validation — Seguir y operar tareas desde el móvil

- Date: 2026-12-13

## Client Summary

- En móvil entras por las tarjetas y puedes consultar el grafo y la cola. En escritorio se abre el grafo.
- Puedes revisar una tarea y volver a ella aunque haya cambiado de etapa.
- Puedes corregir una respuesta fallida y decidir por separado los permisos de la tarea y del operador.
- Puedes crear o cancelar una propuesta. Sin diferencias funcionales respecto al resumen aprobado. Se simularon teclado y áreas seguras.

## Scenarios

## Regressions

La reparación solo modifica los colores de borde de la cola y del cierre en board.html. Se mantienen los componentes del catálogo y los eventos. No se detectan regresiones en pausa, reanudación, simultaneidad ni cancelación del cierre. Los demás recorridos validados en h-3 siguen pasando.

## Checks Rerun

- gate --status y verify-handoff --actor validator para bf25e312c1cfee5e77e30432a73a5b19ad829a16. Estático e init.sh reutilizados para el mismo candidato, sin fallos conocidos. Nueve escenarios ejecutados con Chromium y WebKit, incluida la cola a 390 y 1440 px.
- check-tests, check-delta y git diff --check correctos. EJE-010 integrable, revisión 8778a3e6d9d8af5eaca7e5bb2103b21a6e6dc7ac385fe0ec76d9e83ba9b6d61c. Sin cambios en docs/specs/.

## Notes

La corrección CSS carece de superficie de seguridad nueva. Se mantienen permisos, solicitudes y validación de entradas. La revisión de contraste queda a cargo del validador visual.

## Earlier Rounds

Round 1 — accept: h-3 sin hallazgos funcionales. La revisión visual h-4 pidió corregir VIS-001 y VIS-002.
