# Progreso — Abrir prototipo y capturas en una pestaña nueva

## 2026-12-12 — Feature specified

Plan y escenarios de riesgo preparados para revisión de propuesta. Sin preguntas funcionales abiertas; el prototipo concreta las acciones. Próximo paso: aprobación de diseño.

- Client summary approved (2026-12-12): `d8208bf2446f3b8a13eefe65e6309c62489befeec5e8ee8d46ac42eaf49f6ffe`

## 2026-12-12 — Apertura independiente de artefactos

- Done: EJE-008: acciones independientes con apertura aislada y recursos relativos autenticados; se conservan vista previa y cuadrícula. Pruebas Chromium de apertura, ausencia, teclado y carga real de imagen; prueba HTTP de autorización y límites.
- Pending verification: validación funcional y visual independientes. Ejecutar el tablero según README y abrir Prototipo o Capturas de un elemento con HTML; para ausencia, retirar solo el HTML manteniendo imágenes.
- Decisions or deviations: nueva ruta HTML con CSP sandbox y política sin referrer; mantiene límites del servidor. Se limitó el ancho del panel para zoom y se oculta el botón de propuesta detrás del panel. Primer gate sin FEATURE_FLOW_DIR falló por configuración y se repitió con la ruta indicada en ENVIRONMENT.md.
- Visual: `VISUAL_PYTHON=/opt/workflow-board-visual/bin/python scripts/dump_portal_screens.py abrir-html-en-pestana-nueva`; 4 estados × default 960, stress 320, desktop 1440 y large-text 960 (zoom 2); precheck sin hallazgos, fingerprint e768d5520d93392db05225ef8e0a5e52129c22a8aba81f4db4403b3adc6fc02f.
- Blockers: ninguno.
- Next step: revisar evidencia de gate y entregar a validación independiente.

## 2026-12-12 — Preparar evidencia final

- Done: los cuatro casos Chromium y la prueba HTTP focalizada pasan; precheck visual limpio en 16 mediciones.
- Pending verification: ejecutar verify-handoff sobre el árbol final y validaciones independientes.
- Decisions or deviations: el primer gate completo detectó `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan` también en la línea base; durante aquella ejecución se ajustó el ancho del panel, por lo que la evidencia se repetirá sobre el árbol final.
- Blockers: ninguno.
- Next step: entregar a validación independiente tras verify-handoff.

## 2026-12-12 — Reparar imágenes en portal autenticado

- Done: EJE-008-hosted-images corregido: el HTML autenticado incorpora imágenes relativas autorizadas, sin exigir cookie de sesión en peticiones de origen opaco. La prueba Chromium de portal inicia sesión real por HTTPS y verifica naturalWidth > 0 y 401 sin sesión; prueba HTTP comprueba límites de ruta. Cinco casos Chromium y check-tests pasan.
- Pending verification: revisión funcional independiente del hallazgo y revisión visual. Para reproducir: /opt/workflow-board-visual/bin/python scripts/test_artifact_browser.py; el tablero se abre según README y se elige Capturas del elemento.
- Decisions or deviations: imágenes embebidas solo para apertura mediante proxy; se conservan CSP sandbox y límites Board.asset. verify-handoff pasa los cuatro riesgos y la puerta con el fallo conocido de línea base test_TECH_the_planner_launched_again_shows_on_the_plan. Dump VISUAL_PYTHON=/opt/workflow-board-visual/bin/python scripts/dump_portal_screens.py abrir-html-en-pestana-nueva: 16 mediciones limpias default, stress, desktop, large-text; fingerprint 6475fb6e926ded4d1aa0f262eaa1a9e58b2629ab095888101f093c5b168d1c1a. Los servidores de fixture muestran BrokenPipe al cerrar el flujo SSE, sin fallos de ejecución.
- Blockers: ninguno.
- Next step: revalidar EJE-008-hosted-images y después revisar visualmente.

- Implementation approved on the board (2026-12-12): `4c0cde1a698ef5ccc3927a3944ca8b93e90aa9a2`
