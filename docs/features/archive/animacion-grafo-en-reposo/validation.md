# Validation

- Verdict: accept

- Criterion: EJE-009-idle | pass — Chromium comprueba movimiento continuo en las variantes normal, lateral y reparación, con período de 3,2 s frente a 0,8 s durante el trabajo.
- Criterion: EJE-009-queue | pass — actualizar tareas en cola y pausadas conserva los mismos trazos y animaciones activas.
- Criterion: EJE-009-transition | pass — con dos agentes cambia a trabajo, permanece así hasta terminar el último y vuelve a reposo sin recarga.
- Criterion: EJE-009-reduced-motion | pass — al activar movimiento reducido se detienen todos los trazos y al desactivarlo se reanudan sin recarga.

# Validation — Animar las conexiones del grafo cuando no haya agentes trabajando

- Date: 2026-12-12

## Client Summary

- Las conexiones del grafo se mueven lentamente cuando no hay agentes trabajando.
- El movimiento continúa si hay tareas pausadas o en cola.
- Cuando comienza el trabajo cambia al ritmo habitual y vuelve al terminar el último agente.
- En reposo, la preferencia de movimiento reducido detiene las conexiones y se aplica en vivo.
- Sin diferencias funcionales respecto al resumen confirmado; la revisión visual independiente comprobará el aspecto y los controles.

## Scenarios


## Regressions

- `ejecucion-y-revision.md`: la selección de trabajo sigue basada en el estado de las tareas; la modificación se limita a clases y animación de conexiones. Las pruebas del gate cubren el resto de rutas existentes. No se modificó `docs/specs/`.
- El portal y la ejecución de tareas no se modificaron; los cambios al capturador afectan únicamente a fixtures y preferencias de captura.

## Checks Rerun

- `verify-handoff animacion-grafo-en-reposo --actor validator` — cuatro escenarios pasan; reutiliza el gate estático y el estándar del mismo árbol.
- `check-delta animacion-grafo-en-reposo` — revisión `b8a2f2250f077687bdf3365fb24ea628306807c636a9747b18e9c37a2a40f04f`.
- `check-tests animacion-grafo-en-reposo` — cuatro pruebas nombradas; sin problemas.
- Gate estándar: resultado `baseline`; el fallo `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan` también se reprodujo en la base.

## Notes

- La revisión visual, legibilidad y acceso a controles corresponden al validador visual.
- El diff no introduce superficie de seguridad.
- No hay rondas anteriores de validación funcional.
