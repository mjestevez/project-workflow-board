# Plan — Temporizador de concentración de 25 minutos

## Investigación del repositorio

### Archivos inspeccionados

- `docs/features/temporizador-25-minutos/feature.md` — delta TMP-001 a TMP-005, riesgos y estados.
- `docs/features/temporizador-25-minutos/prototype/prototype.html` — cuatro estados y elementos identificados; notas de decisiones fijas e indicativas.
- `docs/specs/temporizador.md`, `CONTEXT.md`, `docs/domain-model.md`, `docs/build-brief.md` y `docs/risks-and-open-questions.md` — reglas y límites del producto.
- `DESIGN.md` — familias previstas, sin componentes implementados.
- `ENVIRONMENT.md` e `init.sh` — Python, Playwright y Chromium previstos; init solo comprueba herramientas y termina.

### Patrones y huecos

- No hay aplicación, pruebas, servidor de integración ni comando de capturas; las rutas nuevas son provisionales. Python sirve archivos estáticos y la aplicación usa HTML, CSS y JavaScript nativos, sin dependencias de aplicación.
- No existe suite persistente ni runner con informes `PROJECT_WORKFLOW_GATE_REPORT`; se prevén comandos focales de unittest que fallen si falta el caso.

## Enfoque técnico

- Crear una única página con controles nativos, texto de tiempo accesible y SVG decorativo. Un modelo explícito de listo, en marcha, pausado y completado gobierna los controles visibles; ignorar acciones no aplicables y evitar intervalos duplicados mantiene las transiciones acordadas.
- Calcular el tiempo restante a partir de una referencia monotónica y el tiempo activo acumulado, no contar ticks: al pausar se conserva el resto; al continuar se establece una nueva referencia; al reiniciar se cancela cualquier actualización. Limitar a cero y renderizar el mensaje una sola vez.
- Playwright en Chromium ejercita la página real y sus controles, con reloj controlado para el transcurso y la finalización. Los casos verifican texto, estados y ausencia de avance al pausar. No añadir parámetros de duración de producto ni persistencia para facilitar las pruebas.
- `init.sh` ejecutará las comprobaciones y la suite persistente con `.venv/bin/python`, terminará con error si fallan y no mantendrá un servidor largo; las pruebas iniciarán y cerrarán un servidor local propio en puerto libre. Usar los comandos de Setup ya listados en `ENVIRONMENT.md` si faltan herramientas.

## Cambios previstos

- `index.html`, `styles.css`, `app.js` (nuevos, rutas provisionales) — estructura, estilo y ciclo de sesión.
- `tests/test_temporizador.py` (nuevo) — casos Playwright con servidor local y reloj controlado.
- `init.sh` — ejecutar la suite y conservar comprobaciones no bloqueantes de arranque.
- `DESIGN.md`, `ENVIRONMENT.md` — inventario real y comandos de pruebas/capturas.
- `docs/features/temporizador-25-minutos/screens.json` (nuevo) — datos de estados y tamaños para el volcado visual; el validador visual crea y mantiene el comando compartido.

## Impacto visual

- Fuente: `DESIGN.md` y `docs/features/temporizador-25-minutos/prototype/prototype.html`. El inventario describe familias previstas: implementar el aro SVG con luna, los controles nativos y el mensaje; actualizar rutas, tokens, variantes y ejemplos reales en `DESIGN.md`. Solo existe esta vista, sin otros consumidores.
- Mantener la estructura fijada del prototipo: marca y encabezado, aro con luna y tiempo, mensaje de estado y controles debajo; en completado solo aparece Reiniciar y el texto «Sesión completada». Los colores exactos, tipografía, espaciado, movimiento y adaptación de escritorio son indicativos. Aplicar los `data-id` del prototipo como `data-testid` a los elementos correspondientes.
- Vista `/`: listo al cargar; en marcha con Iniciar; pausado con Pausar; completado al avanzar el reloj de pruebas hasta el fin. El volcado tendrá cada estado a 390×844 (`default`), 320×844 (`stress`) y 1440×900 (`desktop`), y una comprobación adicional con texto al 200 % para evitar recortes o controles inaccesibles. El comando de volcado se mantiene fuera de `init.sh` y de los escenarios funcionales.

## Documentación duradera

- `DESIGN.md`: actualizar las familias y tokens al implementarlos. `ENVIRONMENT.md`: actualizar comandos reales de suite y de volcado, sin cambiar las herramientas previstas.
- `AGENTS.md`, `ARCHITECTURE.md` y `CONSTRAINTS.md`: sin cambios; no se introducen límites adicionales ni un nuevo sistema de capas.
- Las specs se actualizan al cierre a partir del delta.

## Fases de implementación

### Fase 1 — Temporizador y cobertura completa

- [ ] `index.html` (nuevo, sigue `prototype/prototype.html` › `temporizador/listo` a `temporizador/completado`) — semántica, identificadores y estructura de los cuatro estados.
- [ ] `styles.css` (nuevo, sigue `DESIGN.md` › Inventario visual) — paleta nocturna, aro, luna, controles, foco y disposición adaptable.
- [ ] `app.js` (nuevo, sigue `docs/domain-model.md` › Estados y ciclo de vida) — reloj, transiciones, renderizado y cancelación de actualizaciones.
- [ ] `tests/test_temporizador.py` (nuevo, sigue `feature.md` › Verification risks) — pruebas Chromium por riesgo y cobertura de teclado y estados; servidor efímero y reloj controlado.
- [ ] `init.sh` › comprobaciones del harness y `ENVIRONMENT.md` › Static checks — ejecutar la suite, documentar su comando y dejar el volcado para el validador visual.
- [ ] `DESIGN.md` › Inventario visual y `screens.json` (nuevo, sigue los estados del prototipo) — registrar implementación y datos necesarios para capturas.
- Verifica: RISK-START, RISK-PAUSE-RESUME, RISK-RESET, RISK-COMPLETE, RISK-RESPONSIVE y criterios de accesibilidad y diseño.
- Termina cuando todos los estados y transiciones funcionan, la suite persistente pasa y el inventario refleja la implementación.

## Plan de verificación

| Escenario / criterio | Comprobación | Resultado esperado |
|---|---|---|
| TMP-001 / RISK-START | `test_TMP_001_start` en Chromium con reloj controlado | 25:00 inicial, Iniciar activa cuenta y muestra Pausar. |
| TMP-002 / RISK-PAUSE-RESUME | `test_TMP_002_pause_resume` | Tiempo congelado al pausar y decreciente al continuar desde el valor guardado. |
| TMP-003 / RISK-RESET | `test_TMP_003_reset_all_states` | Reiniciar desde cada estado devuelve 25:00 y listo sin mensaje. |
| TMP-004 / RISK-COMPLETE | `test_TMP_004_complete_and_restart` | Cero estable sin negativos, mensaje y nueva sesión tras reiniciar. |
| TMP-005 / RISK-RESPONSIVE | `test_TMP_005_responsive` | Cuatro estados utilizables y visibles en móvil y escritorio. |
| Accesibilidad | `test_TMP_005_keyboard_accessibility` | Nombres, foco y operación por teclado; tiempo y finalización como texto. |
| Diseño: cambio de disposición | Volcado visual 320, 390 y 1440 px, texto al 200 %, cuatro estados | Sin solapamientos, recortes ni controles fuera de vista; tiempo legible. |
| Diseño: introducción de paleta y tokens | Revisión visual y contraste de texto y controles sobre sus fondos | Contraste legible y dirección azul noche/turquesa; aro y luna presentes. |

- Gate estándar: `./init.sh`; E2E focal: `.venv/bin/python -m unittest tests.test_temporizador`. La suite debe devolver fallo si falta un caso y cerrar su servidor.
- Volcado previsto: `.venv/bin/python scripts/screen_dump.py temporizador-25-minutos`; el validador visual lo crea o adapta y documenta su filtro en `ENVIRONMENT.md`.

## Evidencia a capturar

En `progress.md`: comandos, nombres de pruebas, resultados y recuentos, tamaños y estados inspeccionados, contraste y limitaciones. El implementador registra la evidencia del gate al entregar; el validador independiente comprueba los resultados.

## Lista del validador

- [ ] Cada escenario del delta y criterio de aceptación tiene evidencia; sin funcionalidad fuera de alcance.
- [ ] La cobertura E2E es persistente y `init.sh` termina sin servidores residentes.
- [ ] Las capturas corresponden al árbol candidato y la revisión cubre estados y tamaños.
- [ ] `docs/specs/` no se modifica hasta el cierre; progreso y estado se registran mediante el flujo.
