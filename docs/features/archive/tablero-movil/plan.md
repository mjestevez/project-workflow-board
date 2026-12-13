# Plan de tablero-movil

## Repository Research

### Files Inspected

- AGENTS.md, DESIGN.md, docs/specs/ejecucion-y-revision.md y prototype/prototype.html delimitan recorridos, identidad y permisos.
- En plugins/feature-board/skills/feature-board/assets/, board.html reúne marcado, CSS y JS. ui.css define las piezas compartidas.
- scripts/test_graph_browser.py, test_proposal_browser.py, test_artifact_browser.py, test_review_browser.py y test_ui_browser.py cubren grafo, propuestas, evidencia y portal.
- scripts/test_portal_mobile.py, dump_portal_screens.py y ENVIRONMENT.md aportan motores, servidor aislado y mediciones.

### Existing Patterns To Follow

- update distribuye el mismo estado en directo. renderBoard vuelve a crear las tarjetas e identifica sus carriles por tarea. Conservar la conexión, las capacidades y las rutas de cada flujo.
- Usar HttpBoard y BoardCase de test_feature_board.py con ejecutores simulados. Sin servicios externos ni cambios en la VM.

### Current Gaps

- La cabecera desplaza las primeras tareas y el grafo supera el ancho móvil. El redibujado puede perder foco. board_fixture admite estados, artefactos y respuestas, pero requiere datos adicionales para permisos y envíos rechazados.

## Technical Approach

Una fuente de datos para ambas vistas. Elegir Tarjetas al entrar hasta 640 px y Grafo en escritorio. Mantener la elección explícita durante los eventos y cambios de tamaño. El selector permite acceder también a Controles. Conservar los accesos del escritorio y la preparación del proyecto.
Agrupar por nodos del manifiesto con sus nombres reales, conservar carriles paralelos y evitar duplicar identificadores, escuchas o animaciones. Calcular conexiones tras mostrar o redimensionar el grafo. Reponer foco por tarea y carril, vista y desplazamiento aunque cambie el DOM.
Usar viewport-fit=cover, márgenes seguros y altura dinámica. Adaptar los paneles al área visible cuando el teclado la reduzca, desplazando el conjunto si el pie y la cabecera dejan poco sitio. Mantener accesibles cierre, acciones y edición. Limitar el desplazamiento horizontal al grafo y elementos anchos dentro del contenido.
Conservar los borradores por tarea y solicitud durante actualizaciones y fallos. Separar permisos de tarea y operador. Solo los botones explícitos autorizan. Mantener estados pendientes y prevenir envíos dobles. Sin cambios de API, política, almacenamiento ni permisos.

## Expected File Changes

- assets/board.html para las vistas, foco, acciones y paneles. ui.css y docs/ui.html solo si se extiende un componente reutilizable.
- scripts/test_board_mobile.py nuevo, pruebas de navegador existentes afectadas, scripts/dump_portal_screens.py para datos simulados y docs/features/tablero-movil/screens.json.

## Visual Design Impact

- Interfaz según DESIGN.md y docs/features/tablero-movil/prototype/prototype.html. Llevar sus 22 data-id a data-testid en los elementos reales. Reutilizar workflow.svg, icons.svg, cuadrícula, tipografías, tamaños y colores de ui.css.
- Marca, proyecto y Operador azul arriba, conexión y cola debajo, después Tarjetas, Grafo y Controles con .tabs y .tab. Etapas con .chip y .badge, título, estado y rol. Preservar avatares, iconos y movimiento reducido.
- Nueva propuesta también tras «No hay tareas.» si el flujo lo permite. Tableros solo en portal. Controles ordena proyecto, actividad, cola y Cerrar tablero.
- Detalle en .panel con título, estado, cierre, pestañas y contenido. Comentario y error editable junto a Pedir cambios y Aprobar. Orden legible, Responder sin permitir y Permitir una vez separados.
- Operador muestra permisos, hilo, solicitud puntual con No y Permitir esta vez, y respuesta al pie. Propuesta distingue opciones, respuesta y Cancelar propuesta. Reutilizar .actions y .action primary, operator, secondary, warning y danger.
- Preparar screens.json para default, stress, desktop, large-text y móvil de 390 px. En escritorio elegir la vista de cada ejemplo. Usar el tablero temporal con token y los siguientes pasos.
- tablero/tarjetas, grafo, controles y vacio mediante tareas variadas, selector y un índice vacío.
- detalle/revision, historial, permiso y error mediante puerta con evidencias, pestaña Actividad, pregunta con orden larga y rechazo de Pedir cambios.
- operador/conversacion, permiso y propuesta mediante Operador con mensajes, respuesta que solicita acceso y Nueva propuesta con opciones.
- Ejecutar el dump de verification-plan.json aparte del gate. Capturar además los recorridos en ambos motores a 390 y 1440 px.

## Durable Documentation Impact

- DESIGN.md y docs/ui.html solo si hay variantes compartidas nuevas. Verificar el catálogo y el portal. AGENTS.md, ARCHITECTURE.md y CONSTRAINTS.md no requieren cambios. ENVIRONMENT.md ya describe Playwright y WebKit. Documentar allí cualquier nueva opción de volcado.

## Implementation Phases

### Phase 1 — Navegación y tarjetas

- [ ] assets/board.html › renderTitle, renderSettings y #feed — cabecera, selector, actividad y cola de tablero/controles, preservando openClose y renderSetup.
- [ ] assets/board.html › renderBoard, chip, drawWires y update — tablero/tarjetas, grafo y vacio con eventos y entrada a propuesta.
- [ ] assets/board.html › openPanel, #p-close y .track-wrap — conservar posición y foco de origen y acotar el grafo.
- [ ] scripts/test_board_mobile.py nuevo junto a test_graph_browser.py › GraphBrowser — cubrir selección, estado en vivo y controles en ambos motores.
- Verifies: EJE-010-cards, EJE-010-queue.
- Done when: ambas vistas abren la tarea correcta y pasan los dos casos y test_graph_browser.py.

### Phase 2 — Detalle, intervención y operador

- [ ] assets/board.html › renderPanel, renderBody y .panel — detalle/revision e historial, pestañas, evidencias, teclado y regreso.
- [ ] assets/board.html › renderFoot y act — detalle/permiso y error con decisiones explícitas y recuperación del texto.
- [ ] assets/board.html › openBot, renderBot, botPost y cancelInterview — operador/conversacion, permiso y propuesta, sin perder desplazamiento ni nivel.
- [ ] scripts/test_board_mobile.py › BoardMobile — completar escenarios, simulaciones de altura y áreas seguras y capturas. Adaptar selectores afectados de las suites existentes manteniendo cobertura.
- [ ] scripts/dump_portal_screens.py › board_fixture y capture — ampliar datos declarativos aislados y preparar screens.json para las once vistas.
- Verifies: EJE-010-detail, EJE-010-actions, EJE-010-review, EJE-010-permission, EJE-010-operator, EJE-010-proposal, EJE-010-layout.
- Done when: pasan los nueve casos, regresiones y mediciones, con evidencia de ambos motores.

## Verification Plan

Cada fila corresponde a BoardMobile.test_<sufijo> en scripts/test_board_mobile.py. Ejecutar mediante VISUAL_PYTHON según verification-plan.json con FEATURE_FLOW_DIR absoluto.

| Escenario | Comprobación | Resultado |
|---|---|---|
| EJE-010-cards | Alternar vistas y cambiar etapa en directo | Identidad, estado, rol y etapa coinciden |
| EJE-010-queue | Ajustar cola, pausar y cancelar cierre | Estado actualizado y sesión abierta |
| EJE-010-detail | Desplazar lista y grafo, abrir pestañas y cerrar | Evidencias legibles y regreso al origen |
| EJE-010-actions | Probar cada transición permitida de forma aislada | Acción y estado correctos, sin duplicados |
| EJE-010-review | Envío vacío, fallo, reintento y aprobación separada | Error visible, texto recuperable y decisión correcta |
| EJE-010-permission | Opciones, texto, Intro y orden extensa | Autorización solo al elegirla |
| EJE-010-operator | Enviar, detener, fallar, negar y permitir | Acceso habitual intacto |
| EJE-010-proposal | Proponer con y sin tareas | Solo se registra al confirmar |
| EJE-010-layout | Cambios de composición en las once vistas a 320, 390 × 844, 639, 640, 641, 1440 px, horizontal, altura corta y texto al 200 % | Primera tarjeta completa a 390, controles táctiles de 44 × 44, foco, fechas y acciones visibles sin solaparse. Si cambian colores comprobar contraste |

- bash init.sh comprueba las suites sin dejar servidores persistentes. Ejecutar además scripts/test_{graph,proposal,artifact,review,ui}_browser.py por separado y scripts/test_portal_mobile.py si cambia UI compartida. Revisar catálogo con scripts/render_ui_catalog.py según DESIGN.md.

## Evidence To Capture

Anotar en progress.md comandos, resultados, motores, tamaños, capturas, huella y límites de simulación de teclado, áreas seguras y modo instalado.

## Validator Checklist

- [ ] EJE-010 completo con pruebas persistentes y revisión visual, sin regresiones en escritorio ni cambios de autorización.
- [ ] Índice y registro actualizados. Especificaciones intactas hasta el cierre.
