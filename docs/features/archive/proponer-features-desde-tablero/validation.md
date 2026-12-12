# Validation

- Verdict: accept

- Criterion: PROP-ENTRY | pass — entrada con lista vacía y con elementos y apertura de sesión, verificación del candidato
- Criterion: PROP-DIALOG | pass — opción y respuesta libre mantienen la sesión, verificación del candidato
- Criterion: PROP-CONFIRM | pass — alcance previo y registro único, verificación del candidato
- Criterion: PROP-CANCEL | pass — cancelación sin borrador, verificación del candidato
- Criterion: PROP-ERROR | pass — errores de inicio, continuación y registro; prueba focal de continuación y verificación del candidato
- Criterion: PROP-ACCESS | pass — recorrido funcional de teclado y etiquetas en ancho estrecho; disposición y acabado reservados a revisión visual

# Validation — Proponer features desde el tablero

- Date: 2026-12-12

## Client Summary

- Puedes iniciar una propuesta desde Propuestas aunque la lista esté vacía.
- El operador conversa contigo y acepta opciones o respuestas propias para concretar la idea.
- Puedes revisar el alcance y confirmar o cancelar antes de crear el borrador.
- Si hay un error se comunica sin anunciar una creación; la conversación anterior del operador se puede recuperar.
- Sin diferencias funcionales respecto al resumen aprobado; la revisión de disposición visual queda pendiente.

## Scenarios


## Regressions

- `ejecucion-y-revision.md`: sesión y permisos del operador preservados tras cancelar o confirmar, mediante prueba focal; sin regresiones detectadas.
- `contrato-y-admision.md`: registro y arranque del borrador y conservación del índice cubiertos por pruebas; sin regresiones detectadas.

## Checks Rerun

- Prueba focal `BoardTest.test_EJE_004_operator_session_and_permission_survive_proposals`: pass.
- Prueba focal `ProposalBrowser.test_EJE_004_continuation_failure_is_visible_without_draft`: pass.
- `verify-handoff proponer-features-desde-tablero --actor validator`: seis escenarios pass; gate estático y estándar reutilizados para el árbol actual.
- Gate estándar: fallo conocido de baseline `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`.
- `check-tests`: 12 pruebas nombradas, sin problemas.
- `check-delta`: revisión `05e1e3b477966a0efc5910b037dcd32326e5e82133bf38c4e5cacaeff16532c4`; `docs/specs/` sin cambios.

## Notes

- Seguridad revisada en los cambios de entrada, persistencia, renderizado y rutas HTTP; sin hallazgos adicionales.
- La revisión visual y las capturas quedan para el validador visual.

## Earlier Rounds

Round 1 — revise: VAL-OPERATOR-SESSION, VAL-ERROR-CONTINUATION
Round 2 — accept: reparaciones verificadas.

## Revalidación tras ajustes visuales

El cambio mueve el botón de cancelación y oculta paneles cerrados. `verify-handoff` pasó nuevamente los seis recorridos para el árbol `87fae3c7a5282c5cb794841b9668611ba994769e`; reutilizó el gate del implementador con el mismo fallo conocido de baseline. La revisión de los cambios al adaptador de capturas y al entorno no reveló regresiones funcionales.

## Revalidación de estilos

`verify-handoff` pasó nuevamente los seis escenarios en el árbol `c64a76336144851c9b24df07040b09e2b6882942`. El cambio afecta al espacio y desplazamiento de la conversación. Gate reutilizado con el mismo fallo conocido de baseline. La revisión de geometría corresponde al validador visual.

## Revalidación del área desplazable

`verify-handoff` pasó nuevamente los seis escenarios en el árbol `d8f134442df2d0cd1adcffb3117d35f3202c4da4`. El cambio reúne conversación y controles en un área desplazable. Gate reutilizado con el mismo fallo conocido de baseline. La revisión de geometría corresponde al validador visual.

## Revalidación de la confirmación

`verify-handoff` pasó nuevamente los seis escenarios en el árbol `cb61e95a01ae048d33b8894afa9aa42d1da9d96a`. La confirmación presenta título, resumen y alcance con historial y detalles ampliables. Gate reutilizado con el mismo fallo conocido de baseline. La revisión de geometría corresponde al validador visual.

## Revalidación tras adaptar capturas

`verify-handoff` pasó los seis escenarios en el árbol `ead452985e4ff6841f64212b55b017c25450c4a9`. El único cambio desde la aceptación anterior es el adaptador de capturas; el gate se ejecutó y mantuvo el mismo fallo conocido de baseline. El primer intento falló porque faltaba FEATURE_FLOW_DIR; la repetición con la ruta declarada completó la verificación.
