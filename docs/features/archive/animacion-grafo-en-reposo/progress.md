# Progreso — Animar las conexiones del grafo cuando no haya agentes trabajando

## 2026-12-12 — Feature specified

Plan y escenarios de verificación preparados con prototipo de tres estados. No hay preguntas funcionales abiertas; la duración de 3,2 s es indicativa y debe ser más lenta y sutil que la de trabajo. Siguiente paso: revisión y confirmación de la propuesta.

- Contract confirmed automatically [automatic] (2026-12-12): `3c64bc0381688ea7baef198909a22a57ea20915f8f363333e451dde9939b824f`

## 2026-12-12 — Implementación de conexiones en reposo

- Done: EJE-009 anima todos los trazos en reposo a 3,2 s y usa la preferencia del sistema; conserva trabajo a 0,8 s y la continuidad de las líneas. Cuatro pruebas Chromium cubren variantes, cola, transiciones y preferencia en vivo.
- Pending verification: revisión funcional y visual independientes. Dump: `VISUAL_PYTHON=/opt/workflow-board-visual/bin/python scripts/dump_portal_screens.py animacion-grafo-en-reposo`; 12 marcos (960, 320, 1440 y 960 con zoom 2), precheck limpio, fingerprint `49f5a1dea62a35b76a688ef67ff0c13152cd7d8e8cf0dc77ecf8c50cb4e77d5e`. SVG visible: 912×664 (normal), 288×664 (estrecho), 1392×649 (escritorio), 864×1302 (texto grande), con variación de altura en trabajo. Las capturas usan servidor aislado con estados simulados.
- Decisions or deviations: los nombres de prueba incluyen EJE-009 para cumplir la convención del proyecto; se actualizaron el plan y sus comandos. La primera espera de un path horizontal se corrigió a presencia porque su caja tiene altura cero.
- Blockers: ninguno.
- Next step: validación independiente funcional y visual; abrir el tablero y observar el grafo sin agentes, con agentes y al cambiar la preferencia de movimiento.

## 2026-12-12 — Evidencia de entrega

- Done: `verify-handoff --actor implementer` pasó los cuatro riesgos EJE-009 y el gate estático; `check-tests` pasa con 4 pruebas nombradas. El gate estándar identifica como anterior a la feature el fallo `BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan` al reproducirlo en la base.
- Pending verification: validación funcional y visual independientes.
- Decisions or deviations: el gate usa el resultado de base para ese fallo previo; no se modificó el comportamiento de planificación.
- Blockers: ninguno.
- Next step: validación funcional y visual independientes del candidato.

- Implementation accepted for automatic close (2026-12-12): `27c8bf014e24dbabdedc235d25b99c690289610b`
