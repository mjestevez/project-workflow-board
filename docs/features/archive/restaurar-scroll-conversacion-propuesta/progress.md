# Progreso — Restaurar el scroll interno de la conversación de propuesta

## 2026-12-12 — Feature specified

Plan y escenarios de verificación preparados para restaurar el scroll interno de propuesta. No hay preguntas abiertas. Siguiente paso: revisión y aprobación de la propuesta por el tablero.

- Contract confirmed automatically [automatic] (2026-12-12): `653a35b2daa2a906e32ad441f378f7c3a5c1742df228f6325c741f3a1affd53f`

## 2026-12-12 — Restaurar scroll de propuesta

- Done: EJE-004: historial desplazable, pie fijo, ajustes de anchura y texto ampliado; cinco pruebas Chromium y fixtures de cuatro estados.
- Pending verification: revisión funcional y visual independientes. `verify-handoff --actor implementer`: cinco riesgos y gate aprobados; gate estándar con fallo conocido en base `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`. Suite de propuesta: 8 pruebas OK; `test_ui_browser.py`: 2 OK; `check-tests`: sin problemas.
- Decisions or deviations: compactar cabecera y pie en móvil y ajustar controles del tablero detrás del panel para zoom 200 %. El precheck de 28 capturas no genera huella: reporta solapes de rectángulos completos de mensajes largos que se recortan en el historial; revisar con scroll real. A 320x900: panel 320x900, caja 295x52 y botones 153x40/89x40; a 960x900 con zoom 200 %: caja 878x160 y botones 305x80/178x80.
- Blockers: ninguno.
- Next step: validación independiente y revisión visual. Para reproducir: abrir el tablero con README, Propuestas > +; enviar una idea y elegir opción para confirmación; simular error de operador para error. Dump: `FEATURE_FLOW_DIR=/opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow VISUAL_PYTHON=/opt/workflow-board-visual/bin/python /opt/workflow-board-visual/bin/python scripts/dump_portal_screens.py restaurar-scroll-conversacion-propuesta`.

## 2026-12-12 — Corregir medición de recorte visual

- Done: EJE-004: el historial conserva scroll propio y controles accesibles. Para VIS-SCROLL-INICIO, VIS-SCROLL-DECISION, VIS-SCROLL-CONFIRMACION y VIS-SCROLL-ERROR, el generador mide la intersección con cada antepasado que recorta, en cada eje; la prueba TECH cubre recorte anidado, solape visible y elemento totalmente oculto.
- Pending verification: revisión funcional y visual independientes. `verify-handoff --actor implementer`: cinco riesgos y gate aprobados; fallo conocido en base `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`. `check-tests`: sin problemas. `check-visual` precheck e implementation: 28 dumps, sin hallazgos; huella `90441cbb13f027697f4d2d8e6363aecc81a8cd000cc6644d757f766950b18aa8`.
- Decisions or deviations: se corrigió `scripts/dump_portal_screens.py`, fuera de los archivos previstos, porque sus rectángulos completos producían falsos solapes; `scripts/test_ui_browser.py` protege la geometría. El generador ahora mide visibilidad sin ocultar intersecciones reales. El servidor temporal del dump emitió trazas al cerrar fixtures, pero terminó con éxito.
- Blockers: ninguno.
- Next step: revisar funcionalmente el cambio del generador compartido y repetir revisión visual de los cuatro hallazgos. Reproducción: abrir tablero según README, Propuestas > +, enviar idea y elegir opción; simular error para cuarto estado. Dump: `FEATURE_FLOW_DIR=/opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow VISUAL_PYTHON=/opt/workflow-board-visual/bin/python /opt/workflow-board-visual/bin/python scripts/dump_portal_screens.py restaurar-scroll-conversacion-propuesta`; tamaños 960, 320, 390, 429, 431, 960 texto doble y 1440.

## 2026-12-12 — Resolver conflicto tras actualización de base

- Done: EJE-004 conserva el scroll interno y controles accesibles. Se resolvió y preparó en el índice `scripts/test_ui_browser.py`, conservando las pruebas de recorte visible y creación de proyecto local de ambos lados; el generador compartido conserva sus cambios de ambas ramas.
- Pending verification: revisión independiente funcional de los archivos compartidos y visual de los cuatro estados tras la actualización de base. `verify-handoff --actor implementer`: cinco riesgos aprobados, gate estático aprobado y gate estándar con fallo conocido en base `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`. Ambas pruebas del conflicto pasaron; `check-tests` sin problemas. Dump de 28 estados/tamaños y precheck sin hallazgos, huella `5afb298e6071870c12c261a86faef2335651ad7fdbbe3cfd4854574cc8c61149`.
- Decisions or deviations: conservar ambas pruebas completas; el primer gate carecía de `FEATURE_FLOW_DIR` y se repitió con la ruta de la skill. El dump finalizó con éxito y emitió trazas al cerrar fixtures temporales.
- Blockers: ninguno.
- Next step: validar el candidato tras actualización de base. Reproducción: iniciar el tablero según README, Propuestas > +, enviar idea y elegir opción; simular error. Dump: `FEATURE_FLOW_DIR=/opt/project-workflow-skills/plugins/project-workflow/skills/feature-flow VISUAL_PYTHON=/opt/workflow-board-visual/bin/python /opt/workflow-board-visual/bin/python scripts/dump_portal_screens.py restaurar-scroll-conversacion-propuesta`.

- Implementation accepted for automatic close (2026-12-12): `1bfcebb1e2ac58a84ab0705a7030e4e211e7fe69`
