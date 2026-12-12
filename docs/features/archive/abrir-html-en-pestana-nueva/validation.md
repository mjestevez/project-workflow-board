# Validation

- Verdict: accept

- Criterion: EJE-008-prototipo | pass — recorrido de teclado abre el documento y conserva el tablero, verificado en el árbol actualizado.
- Criterion: EJE-008-capturas | pass — apertura e imagen verificadas, incluida sesión real HTTPS del portal; la galería incrustada también carga imágenes autenticadas.
- Criterion: EJE-008-ausencia | pass — combinaciones independientes de disponibilidad verificadas.
- Criterion: EJE-008-contenido | pass — vistas y controles existentes comprobados en los recorridos y en la galería del portal.

# Validación — Abrir prototipo y capturas en una pestaña nueva

- Date: 2026-12-12

## Client Summary

- Puedes abrir el prototipo en una pestaña independiente y mantener el tablero abierto.
- Puedes abrir la página de capturas con sus imágenes, incluso desde el portal con sesión.
- Cada botón aparece solo si existe su documento correspondiente.
- Las vistas y funciones existentes siguen disponibles en los recorridos comprobados. Sin diferencias respecto al resumen aprobado.

## Scenarios


## Earlier Rounds

Round 1 — revise: EJE-008-hosted-images
Round 2 — accept: reparación verificada.

## Regressions

- EJE-008: revisados cambios de base en panel y galería autenticada, sin regresiones detectadas. read_guard.py y sus pruebas afectan al registro de actividad, no a los recorridos de artefactos.

## Checks Rerun

- verify-handoff --actor validator: cuatro escenarios y puerta estática pasan; puerta estándar clasificada baseline por BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan, reproducido en línea base.
- scripts/test_review_browser.py: pasa; imágenes de galería con sesión.
- scripts/test_artifact_browser.py ArtifactBrowser.test_EJE_008_capturas_sesion_portal: pasa con sesión HTTPS, imagen y 401 sin sesión.
- check-delta: revisión c8741afe967241db7f4f5d161243bfcd2abca655f21370af8e7f37e60e3e5e36; check-tests pasa sin problemas.
- El primer verify-handoff no ejecutó la puerta porque FEATURE_FLOW_DIR no estaba configurado; se repitió con el valor indicado en ENVIRONMENT.md y pasó.

## Notes

- Seguridad: las imágenes se solicitan desde el panel autenticado, se exige contenido image/* y el iframe conserva origen opaco; el test de portal comprueba rechazo sin sesión. Sin regresión detectada en el alcance revisado.
- El cambio de docs/specs procede de la actualización de develop, no de esta implementación. La revisión de foco, geometría y presentación corresponde al validador visual.
