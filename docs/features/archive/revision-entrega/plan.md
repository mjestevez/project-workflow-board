# Plan de revisión de entrega

## Repository Research

Base ccab41a. Rutas de implementación relativas a `plugins/feature-board/skills/feature-board/`. Inspeccionados `scripts/feature-board.py` (delivery_review conserva solo resultado, enfoque y prueba, spent cachea por fichero, artifact y asset filtran por etapa), `assets/board.html` (renderPanel y visor sandbox), ambos plugin.json e índice de skills. Desde la raíz se revisaron README, DESIGN, ENVIRONMENT, init.sh, scripts/test_feature_board.py, test_artifact_browser.py, test_review_browser.py, gate_report.py y dump_portal_screens.py.

## Technical Approach

- Ampliar la proyección de lectura de la entrega en la tarjeta. Conservar el informe completo y tolerar secciones ausentes, formatos anteriores y manifiestos 9 y 10. Consumir los informes reales de Project Workflow 1.1.2 sin alterar el productor, lanzar agentes ni cambiar puertas.
- Usar los intervalos de workflow-timing.json por clase, sin sumar sesiones paralelas al tiempo transcurrido. Reutilizar repair_rounds. Para cada ejecución elegir el desglose acreditado o el total, separar lo no atribuido, usar usage solo como respaldo de tokens y evitar sumar cached a input. Mantener el cero medido y marcar cobertura parcial. Conservar el cálculo de límites del ejecutor.
- Limitar lecturas a la tarea y etapa aplicables. Cachear metadatos y agregados por ruta e identidad, tamaño y modificación del fichero con invalidación. No recorrer almacenes globales ni releer HTML, imágenes o registros completos en cada sondeo.
- Cruzar identificadores explícitos de pantalla y estado con capturas autorizadas por tamaño. Descartar ambigüedades. Cargar solo la pareja elegida, conservar selección y foco tras sondeo y descartar respuestas obsoletas al cambiar de tarea. Reutilizar autenticación y visor aislado sin insertar HTML ajeno en el documento padre, sin allow-same-origin ni rutas libres.

## Expected File Changes

Los anclajes de la fase delimitan los cambios. Sin migraciones, nuevas dependencias ni cambios de esquema.

## Visual Design Impact

Referencia `prototype/prototype.html`, notas Fijo e Indicativo. Reutilizar .panel, .tabs, .notice, .action warning/launch, iconos revise/approve y tokens cian y de superficie. Composición local del tablero.

- revision/resumen conserva resultado antes de revision.pruebas.titulo, revision.visual.titulo y revision.metricas.titulo. Etiquetas cian y resultados alineados, .pill de tiempos y rondas antes del consumo.
- revision/comparacion presenta revision.comparar.pantalla, estado y tamano en .field-grid y debajo revision.comparar.prototipo a la izquierda y revision.comparar.captura a la derecha.
- revision/parcial conserva aviso, revision.metricas.titulo y documentos independientes sin Comparar. En las tres vistas se permiten filas y apilado con poco ancho o texto ampliado.
- Preparar screens.json con tareas de revisión completa y parcial, abrir tarjeta y pulsar Comparar para el segundo marco. Medir los tres con default, stress, desktop y large-text. Contrastar orden, etiquetas, foco y geometría con el prototipo. Comprobar también propuesta, historial y apertura externa.

## Durable Documentation Impact

Actualizar README para la versión y los límites de la revisión. Mantener DESIGN.md y docs/ui.html si solo se reutilizan componentes, actualizar ambos ante una variante compartida. Sin cambios de reglas, arquitectura, restricciones ni entorno que requieran AGENTS.md, ARCHITECTURE.md, CONSTRAINTS.md o ENVIRONMENT.md.

## Implementation Phases

### Phase 1 — Revisar una entrega desde su tarjeta

- [ ] `scripts/feature-board.py` › `delivery_review`, `review_sections` — exponer pruebas y fidelidad con respaldo del informe anterior.
- [ ] `scripts/feature-board.py` › `spent`, `repair_rounds`, `artifact`, `asset` — proyectar métricas y parejas válidas con lecturas acotadas y aislamiento por tarea.
- [ ] `assets/board.html` › `reviewContent`, `renderPanel`, `artifactOf` — implementar revision/resumen, revision/parcial y revision/comparacion con controles etiquetados y visor aislado.
- [ ] Raíz `scripts/test_feature_board.py` › `BoardTest` y `scripts/test_artifact_browser.py` › `ArtifactBrowser` — añadir los métodos de verification-plan.json usando artifact_fixture, servidor real y datos deterministas.
- [ ] Raíz `docs/features/revision-entrega/screens.json` (nuevo) según `scripts/dump_portal_screens.py` › `SIZES` — preparar navegación y medidas de los tres estados.
- [ ] Raíz `plugins/feature-board/{plugin.json,.claude-plugin/plugin.json}` › `version` y `README.md` › `Feature Board 1.0.0` — publicar como 1.1.0 y regenerar al final `plugins/feature-board/skills/index.json` › `skills` con updateOpenCodeCatalog.
- Verifies: EJE-011-evidencia, EJE-011-legado, EJE-012-pareja, EJE-012-incompleta, EJE-012-aislamiento, EJE-013-medidas, EJE-013-parcial, UI, V.
- Done when: la tarjeta renderiza los tres estados y las pruebas persistentes cubren la lectura, el aislamiento, las métricas y la compatibilidad.

## Verification Plan

| Escenario | Comprobación | Resultado |
|---|---|---|
| EJE-011-evidencia | BoardTest con informes actuales y render en ArtifactBrowser | Escenarios, suites, fallos previos, límites, fidelidad, adaptaciones y pendientes distinguibles |
| EJE-011-legado | BoardTest con informe antiguo y manifiesto compatible | Texto, avisos y acciones intactos sin nuevas ejecuciones |
| EJE-012-pareja | ArtifactBrowser con teclado a 390 y 1440 px, actualizar | Coinciden pantalla, estado y tamaño, se conservan selección y foco |
| EJE-012-incompleta | ArtifactBrowser con estados dispares y tamaño ausente | Solo coincidencias ciertas y apertura separada |
| EJE-012-aislamiento | ArtifactBrowser con script y peticiones fuera de carpeta o etapa | Padre inaccesible y recursos rechazados |
| EJE-013-medidas | BoardTest con intervalos y roles conocidos y render en ArtifactBrowser | Trabajo, espera, consumo y rondas exactos |
| EJE-013-parcial | BoardTest con sondeos repetidos y cambio de registro | Sin doble suma, rondas por reenvío ni relectura costosa, se distingue cero de ausencia |
| UI | Al cambiar panel, dump y navegador a 639 y 641 px y texto ampliado | Sin desbordamiento de página ni solapes, botones completos y foco visible |
| V | Comparar manifiestos, catálogo regenerado y README, ejecutar suite | 1.1.0 con contrato 10 y compatibilidad previa |

- Gate estándar `bash init.sh` ejecuta las dos suites y termina sin servicios persistentes.
- E2E `"${VISUAL_PYTHON:-python3}" scripts/test_artifact_browser.py`, también test_review_browser.py y test_board_mobile.py para regresión. Dump según verification-plan.json.

## Evidence To Capture

En progress.md registrar comandos, métodos, recuentos, motores, medidas, comparación de cifras y límites observados.

## Validator Checklist

- [ ] Escenarios y criterios cubiertos con evidencia independiente, sin cambios de alcance ni de puertas.
- [ ] Regresiones y E2E comprobados, documentación y catálogo sincronizados, specs intactas hasta cierre.
