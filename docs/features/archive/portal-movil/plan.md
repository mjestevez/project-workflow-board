# Plan de portal-movil

## Repository Research

### Files Inspected

- `AGENTS.md`, `DESIGN.md`, `docs/specs/operacion-local-y-remota.md` y `prototype/prototype.html` fijan proceso, inventario, permisos y vistas.
- Bajo `plugins/feature-board/skills/feature-board/`, `scripts/board-server.py` genera HTML para todas las rutas. `assets/portal.css` adapta columnas y navegación. `assets/ui.css` fija versión y densidad de controles.
- `scripts/test_ui_browser.py` usa HTTPS efímero, comprueba alta y apertura, pero exige versión fija incluso en el portal.
- `scripts/dump_portal_screens.py` mide geometría de elementos identificados. `ENVIRONMENT.md` documenta Playwright y Chromium.

### Existing Patterns To Follow

- Mantener la sesión y formularios de servidor, componentes del catálogo y pruebas aisladas con agentes simulados.

### Current Gaps

- Faltan casos WebKit y datos de portal reproducibles para todas las capturas. La versión fija puede tapar el envío.

## Technical Approach

- Activar cobertura de pantalla completa con márgenes seguros en los cuatro lados y altura dinámica. Mantener el zoom, campos móviles de al menos 16 px y desplazamiento hasta la acción final incluso en diálogo. Si el teclado superpone el diálogo, ajustar su límite al área visible durante el foco.
- Reordenar la navegación del portal sin duplicar controles. Conservar lectura y foco coherentes, sección actual y etiquetas accesibles. Colocar la versión en el flujo del portal.
- Usar rejillas que admitan contracción y salto de línea. Mantener botones, entradas, selectores y etiquetas de casilla de al menos 44 × 44 px en móvil. Preservar columnas de escritorio.
- Mantener rutas, credenciales, reglas de disponibilidad y envíos actuales. Asociar errores al formulario, recuperar el foco tras rechazo o cancelación y evitar que el usuario tenga que buscar el error entre proyectos.
- Reutilizar HTTPS temporal y respuestas simuladas de catálogo y agentes en pruebas y capturas. No ejecutar operaciones reales de agentes ni tocar la VM.

## Expected File Changes

- `scripts/board-server.py` y `assets/portal.css` del plugin para estructura y composición. Solo extender `assets/ui.css` si hay cambios compartidos.
- En la raíz, `scripts/test_ui_browser.py`, nuevo `scripts/test_portal_mobile.py`, `ENVIRONMENT.md`, `docs/features/portal-movil/screens.json` y registro de evidencia. Coordinar con validación visual las ampliaciones genéricas de `scripts/dump_portal_screens.py`.

## Visual Design Impact

- Referencia visual de las nueve vistas en `docs/features/portal-movil/prototype/prototype.html`. Trasladar los 26 identificadores a `data-testid`. Mantener iconos de `icons.svg`, paleta, tipografía, foco y movimiento reducido de DESIGN.md.
- Acceso inicio y error desde / sin sesión y tras clave incorrecta. Marca antes del formulario, título, rechazo si procede, usuario, contraseña y envío.
- Tras acceso válido, marca y cierre de sesión arriba en móvil, debajo Tableros y Agentes con sección activa. Usar .nav-item, .action.danger y .shell.
- Tableros vacío con catálogo y agentes vacíos. Avisos antes de selector y alta remota. Mixto con activo primero, rama, agente, abrir o esperar y cerrar. Después inactivos local y remoto con nombres largos, estado, herramientas y arranque, y al final alta. Actualizar ramas y publicar solo en remoto. Usar .card, .badge, .metadata y .action.launch.
- Error local tras enviar nombre repetido. Selector, .feedback, nombre, ayuda y envío en .form-stack. Borrado desde inactivo con dialog.dialog, advertencia, nombre, cancelar antes de borrar.
- /agents con fichas Codex, Claude y OpenCode. Simular conexión de Codex con código, enlace, entrada, envío, cancelación y actualización. Al actualizar, simular fallo y mostrar resultado antes del reintento.
- En screens.json definir esos pasos para default, stress, narrow, desktop y large-text. El volcado usa Chromium y el E2E conserva capturas de ambos motores por separado.

## Durable Documentation Impact

- `ENVIRONMENT.md` incorpora WebKit y ejecución de la prueba. Mantener DESIGN.md y docs/ui.html si se reutiliza el catálogo sin variantes. Si se amplía, registrar y ejemplificar los cambios.
- Sin cambios de arquitectura, restricciones ni instrucciones de agentes. La especificación se actualiza al cierre.

## Implementation Phases

### Phase 1 — Portal adaptable y cobertura de recorridos

- [ ] `scripts/board-server.py` del plugin › `page`, `login_page` y `assets/portal.css` › `.topbar`, `.shell` — acceso inicio/error, navegación, áreas seguras y versión.
- [ ] `scripts/board-server.py` del plugin › `dashboard` y `assets/portal.css` › `.workspace`, `.card` — tableros vacío, mixto, error local y borrado con teclado.
- [ ] `scripts/board-server.py` del plugin › `agents_page` y `assets/portal.css` › `.card` — agentes disponibles, conexión y error.
- [ ] `scripts/test_ui_browser.py` › `VisualSystem.test_components` — distinguir versión del portal de la fija del tablero y comprobar ambos consumidores.
- [ ] `scripts/test_portal_mobile.py` nuevo junto a `scripts/test_ui_browser.py` › `VisualSystem` — cubrir las seis filas en ambos motores y documentar ejecución en `ENVIRONMENT.md`.
- [ ] `docs/features/portal-movil/screens.json` nuevo según `scripts/dump_portal_screens.py` › `capture`, `run_steps` — definir estados, tamaños y datos simulados reutilizables para revisión.
- Verifies: OPE-005-access, OPE-005-catalog, OPE-005-create, OPE-005-dialog, OPE-005-agents, OPE-005-layout.
- Done when: Las nueve vistas están implementadas y cubiertas en ambos motores, con evidencias y datos para revisión independiente.

## Verification Plan

| Escenario | Método de PortalMobile | Resultado |
|---|---|---|
| OPE-005-access | test_access | Rechazo, reintento, foco, navegación y salida desde ambas secciones. |
| OPE-005-catalog | test_catalog | Orden y acciones correctas, límites de local y bloqueo sin ramas o agente. |
| OPE-005-create | test_create | Cambio de modalidad, alta, rechazo duplicado y corrección persistida. |
| OPE-005-dialog | test_dialog | Con altura reducida se llega a ambas acciones y cancelar conserva proyecto. |
| OPE-005-agents | test_agents | Conexión, campos y recuperación tras error de autorización simulada. |
| OPE-005-layout | test_layout | Al cambiar composición, comprobar las nueve vistas sin desbordes ni controles tapados, blancos táctiles, foco y texto al 200 %. |

- E2E nuevo con unittest y Playwright en Chromium y WebKit, móvil táctil de 390 px y escritorio de 1440 px. Para geometría añadir 320, 429/431, 759/761, 899/901 y altura reducida con foco. Simular márgenes seguros y modo instalado, registrar límites de emulación.
- Ejecutar `"$VISUAL_PYTHON" scripts/test_portal_mobile.py`, `"$VISUAL_PYTHON" scripts/test_ui_browser.py` y regenerar catálogo según DESIGN.md. Configurar FEATURE_FLOW_DIR según ENVIRONMENT.md.
- `bash init.sh` ejecuta las dos suites sin dejar procesos persistentes. Volcado independiente mediante `"$VISUAL_PYTHON" scripts/dump_portal_screens.py portal-movil`.

## Evidence To Capture

En progress.md dejar comandos, resultados, motores, medidas, capturas por tamaño, limitaciones y cualquier desviación.

## Validator Checklist

- [ ] OPE-005 y regresiones OPE-002 a OPE-004 comprobadas, sin cambios de permisos ni del tablero.
- [ ] Cobertura persistente y capturas de ambos motores, revisión del catálogo y acciones accesibles.
- [ ] Índice y registro actualizados, sin tocar especificaciones antes del cierre.
