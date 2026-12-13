# Progress — Seguir y operar tareas desde el móvil

## 2026-12-13 — Feature specified

Plan en dos fases con nueve pruebas y once vistas. Sin dudas funcionales pendientes. Siguiente paso, confirmar propuesta y prototipo.

- Client summary approved (2026-12-13): `942c2df03e2083d4a0c6226cf7fd567f93d9dc6db4a3f646992e7b01b8c56add`

## 2026-12-13 — Fase 1 completada, navegación y tarjetas

- Hecho. Fase 1 de EJE-010 en board.html. Tarjetas por etapa hasta 640 px, grafo inicial en escritorio, Controles con actividad, ajustes y cierre. Una vista de tareas montada por vez. Se recupera el foco por tarea y carril. Reutilizados tabs, chip, badge, iconos y acciones del catálogo. La versión queda al pie para no tapar controles.
- Pruebas. Con FEATURE_FLOW_DIR absoluto, VISUAL_PYTHON de Playwright y PORTAL_WEBKIT para el binario local, ejecutar scripts/test_board_mobile.py BoardMobile.test_cards BoardMobile.test_queue. Pasaron en Chromium y WebKit a 390 y 1440 px, servidor temporal /?t=t con tres borradores, cambio de etapa en directo, cola y cancelación del cierre. Pasaron test_graph_browser.py (6), test_ui_browser.py (4), test_proposal_browser.py (lista vacía y flujo accesible) y check-tests. Ajustada la comprobación de versión del tablero en test_ui_browser.py.
- Sin bloqueos ni cambios de alcance. Mapa sin símbolos para HTML, búsqueda por anclas del plan.
- Siguiente paso. Fase 2, detalle, intervención y operador. Completar las siete pruebas restantes, volcado de once vistas y capturas en ambos motores, regresiones y verify-handoff.

## 2026-12-13 — Fase 2 completada, detalle y operador

- Hecho. Fase 2 de EJE-010, paneles con áreas seguras, altura visible, retorno a la tarjeta aunque cambie de etapa, acciones sin duplicados, borradores separados y permisos explícitos. Se reutilizan panel, acciones, historial y catálogo. El selector táctil del portal pasa a ui.css porque WebKit limitaba ambos selectores a 23 px.
- Evidencia. verify-handoff pasó estático, init.sh y los nueve escenarios de test_board_mobile.py en Chromium y WebKit. Pasaron también graph (6), proposal (10), artifact (5), review (1), ui (4) y portal_mobile (6). Corregidos foco, actualización de botones pendientes, desplazamiento al ampliar y simulación de sesión del portal.
- Reproducir con FEATURE_FLOW_DIR, VISUAL_PYTHON y PORTAL_WEBKIT según ENVIRONMENT.md. BOARD_CAPTURES genera 44 capturas a 390 y 1440 px. Teclado, áreas seguras y modo móvil simulados, sin instalación física. El servidor temporal /?t=t usa datos y pasos de screens.json. scripts/dump_portal_screens.py tablero-movil y check-visual precheck, 55 mediciones sin hallazgos (default, stress, desktop, large-text y narrow), huella adf241d6dcd4d37a5a7bb5dc424a448c1025d740e09e126c3e9982c9c367f8af. El volcado distingue recorte de desplazamiento y mide el panel abierto sobre la vista de fondo.
- Sin bloqueos ni cambios de alcance. Siguiente paso, validación independiente funcional y visual.

## 2026-12-13 — Contraste de cola y cierre

- Hecho. VIS-001 y VIS-002 de h-4, solo CSS de board.html. Los bordes translúcidos no destacaban contra ambas superficies. Mezcla opaca de los colores del catálogo con el fondo del panel para ajustes, botones de cola y cierre. Se conservan el foco, los estados y las dimensiones.
- Evidencia. En tablero/controles, Chromium y WebKit a 320, 390 y 1440 px, estilo calculado de cola #2197a3 (4,71:1 sobre #17202c y 5,50:1 sobre #0e0e18), pausa #b78e32 (5,42:1 y 6,33:1) y cierre #db687e (6,02:1 sobre #07070d). verify-handoff pasó estático, init.sh y nueve escenarios. BOARD_CAPTURES regeneró 44 capturas en ambos motores a 390 y 1440 px.
- Volcado completo con scripts/dump_portal_screens.py tablero-movil, incluidos tablero/controles stress y las otras cuatro medidas. check-visual precheck e implementation sin hallazgos en 55 mediciones. Huella c88557a105c8d420492bd05392fa2d8b645f77385486a402ad8f91c300ba97f3.
- Sin bloqueos ni cambios funcionales. Siguiente paso, revisión independiente de los dos hallazgos.
