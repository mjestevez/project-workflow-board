# Progress — Gestionar proyectos y agentes desde el móvil

## 2026-12-13 — Feature specified

Plan de una fase con nueve vistas y seis pruebas de navegador para OPE-005. Sin dudas pendientes. Siguiente paso, confirmar propuesta y prototipo antes de implementar.

- Client summary approved (2026-12-13): `4ecf6c93c6aefb646817df182e5ba5dcd45f7eb2269d8c62098e140ee165f54f`

## 2026-12-13 — Portal adaptable y comprobaciones de OPE-005

- Hecho. Fase 1 de OPE-005 completa. Portal adaptable con componentes de DESIGN.md sin variantes nuevas. Acceso y error en /, selector y alta en /#alta y /?tipo=local#alta, confirmación desde ficha inactiva, conexión en /agents. Datos y pasos exactos en screens.json.
- Evidencia. verify-handoff portal-movil --actor implementer pasó estático, bash init.sh y los seis escenarios Chromium y WebKit. check-tests limpio. Catálogo regenerado y test_ui_browser.py pasó 4 casos. ENVIRONMENT.md explica VISUAL_PYTHON, PORTAL_WEBKIT y PORTAL_CAPTURES. 36 capturas en /tmp/wb-mobile-portal a 390 y 1440. Áreas seguras y altura de teclado simuladas, sin instalación física.
- Geometría. scripts/dump_portal_screens.py portal-movil y check-visual --stage precheck, 45 vistas sin hallazgos a 320, 390, 960, 1440 y 960 al 200 %. Huella 71eede4d7c052b0e39e0d1bb11b056f4ac33247a51e7898f843249968f825918.
- Ajustes. Se actualizó test_board_server.py por el orden de foco y el ID de iconos. Corregidos selectores de 23 px en WebKit y aserciones sobre opciones y títulos ocultos. En modal se mide el primer plano, comprobando aparte que el fondo es inerte.
- Sin bloqueos. Siguiente paso, validación independiente funcional y visual.

## 2026-12-13 — Contraste de campos del portal

- Hecho. VIS-001 de h-3 corregido solo en portal.css. Se unifica el borde #8585a5 de campos habilitados y selectores. Sin cambios de lógica ni del catálogo compartido.
- Evidencia. Chromium y WebKit a 320 px con los datos de test_portal_mobile.py. Estilo calculado #8585a5 en acceso, alta, selectores, borrado, OpenCode y conexión, con foco cian de 2 px. Contraste 5,23:1 sobre #10121d, 5,11:1 sobre #171323 y 5,56:1 sobre #090912. verify-handoff pasó estático, init.sh y los seis escenarios.
- Regeneradas las nueve vistas en cinco tamaños. check-visual precheck e implementation sin hallazgos de geometría, huella 1a40c9e0c5ee541711810f91eef83247353256d8c01a5c6da74a9294e9f1487e.
- Sin bloqueos ni desviaciones. Siguiente paso, revisión visual independiente de VIS-001.
