# Plan — Cerrar sesión en rojo en la navegación del portal

## Repository Research

### Files Inspected

- `plugins/feature-board/skills/feature-board/assets/portal.css` — `--red: #ff7890` en `:root`; `.nav-item` (gris, borde transparente de 1 px, relleno 8px 13px), `.nav-item:hover` (texto claro, fondo panel) y `.nav-item[aria-current]` (cian); bloque `.nav-logout` (solo fondo, cursor, fuente y alineación); reglas `:has(.nav-logout)` y `@media (max-width: 430px)` que ocultan `.nav-item .icon`.
- `plugins/feature-board/skills/feature-board/scripts/board-server.py` — `page` genera el formulario POST `/logout` con `<button class="nav-item nav-logout" data-testid="portal.navegacion.cerrar-sesion">` y el icono `power`. El HTML ya es el del prototipo: no cambia.
- `scripts/test_board_server.py` — `RemoteBoardTest`; `test_OPE_003_logout_and_credential_change_revoke_sessions` ya prueba el comportamiento de salida.
- `scripts/dump_portal_screens.py` — dump con Playwright para `sesion-persistente-portal`: `FEATURE`, `FRAMES`, `SIZES`, `serve`, `open_frame`, `capture`.
- `init.sh`, `docs/features/archive/sesion-persistente-portal/{plan.md,verification-plan.json}` — gate (suites de Board y portal) y modelo de verificación y dump.
- `docs/features/cerrar-sesion-rojo/prototype/prototype.html` — tres estados aprobados y sus notas.

### Existing Patterns To Follow

- Estilo solo en `portal.css` con tokens (`--red`) y `color-mix`/alfa hexadecimal como en `.nav-item[aria-current]`.
- Pruebas `unittest` de la suite del gate, sin navegador. El dump con navegador queda fuera del gate.

### Current Gaps

- No hay prueba del CSS del portal: se añade una que lee `portal.css` y calcula el contraste.
- El dump solo admite la feature anterior y los marcos del acceso.

## Technical Approach

- Solo CSS. Referencia de estilo: el botón Cerrar tablero, `.power` y `.power:hover` en `plugins/feature-board/skills/feature-board/assets/board.html` (texto `var(--red)`, borde `rgba(255,77,109,.5)`, hover con borde `var(--red)` y `box-shadow: 0 0 12px rgba(255,77,109,.35)`, sin fondo). Se copia el esquema, no el valor del rojo: en el portal se usa `--red: #ff7890` (el de Borrar proyecto), no `#ff4d6d`.
- Valores fijados por el prototipo, que el implementador no cambia: `.nav-logout { color: var(--red); border-color: #ff789080; }` (contorno al 50 %); `.nav-logout:hover` y `.nav-logout:focus-visible { color: var(--red); background: transparent; border-color: var(--red); box-shadow: 0 0 12px #ff789059; }` (resplandor al 35 %). El icono hereda el color (`stroke="currentColor"`). Hover y foco no heredan el gris claro ni el fondo panel de `.nav-item:hover`, ni el cian de la pestaña activa.
- El borde de 1 px transparente de `.nav-item` ya existe, así que el contorno no agranda el botón; el resplandor es `box-shadow` y no ocupa espacio. No se tocan `padding`, `border-radius`, `gap`, `display` ni las reglas de 760 y 430 px. El anillo de foco cian global se conserva.
- Contraste: `#ff7890` sobre `#07070d` es ≈ 8:1 (AA ≥ 4,5:1) en reposo, hover y foco, porque ninguno añade fondo.
- La prueba del gate lee `portal.css` y comprueba: color rojo de `.nav-logout` en reposo, hover y foco; borde de reposo rojo al 50 % y de hover/foco `var(--red)` con `box-shadow` rojo; que hover y foco no usan cian, `--panel` ni fondo relleno; el contraste AA del texto sobre el fondo oscuro; y que las reglas de `.nav-logout` no declaran dimensiones, relleno ni posición. La prueba de salida existente cubre que el comportamiento no cambia.
- El dump se extiende con la feature `cerrar-sesion-rojo`, los marcos `navegacion-portal/reposo`, `hover-foco` y `estrecho` y el tamaño `desktop` (1440). Reposo y hover-foco usan Tableros con sesión; hover-foco pasa el ratón sobre el botón y, por separado, le da foco; estrecho usa 390 px. No se retira la feature anterior.

## Expected File Changes

- `plugins/feature-board/skills/feature-board/assets/portal.css` — modify; color, contorno y estados hover/foco de `.nav-logout`.
- `scripts/test_board_server.py` — modify; prueba `test_OPE_003_logout_button_matches_close_board_style_with_aa_contrast_and_same_shape` en `RemoteBoardTest`.
- `scripts/dump_portal_screens.py` — modify; feature, marcos y tamaño nuevos.

## Visual Design Impact

- UI involved: yes.
- Design source: `DESIGN.md` y `docs/features/cerrar-sesion-rojo/prototype/prototype.html`, el diseño aprobado con este plan. Sus `data-id` son los `data-testid` ya existentes (`portal.navegacion`, `portal.navegacion.tableros`, `.agentes`, `.cerrar-sesion`).
- Decisiones a conservar (el prototipo se borra al cerrar): estilo de `.power` de Cerrar tablero con `#ff7890`; texto e icono `#ff7890`; reposo con contorno `#ff789080` y sin fondo; hover y foco con contorno `#ff7890`, `box-shadow: 0 0 12px #ff789059` y sin fondo; sin cian ni gris; forma, relleno (8px 13px) y posición tras Agentes sin cambios; a 430 px o menos el icono sigue oculto y solo se ve el texto rojo con el mismo contorno; sin confirmación.
- Estados: `navegacion-portal/reposo` (Tableros activa en cian), `navegacion-portal/hover-foco`, `navegacion-portal/estrecho` (390 px, navegación en su propia línea).
- Visual review: portal autenticado, página Tableros. Reposo: abrir `/` con sesión. Hover-foco: ratón sobre `portal.navegacion.cerrar-sesion` y, por separado, foco por teclado. Estrecho: viewport de 390 px. Lo lanza el validador visual con el comando de dump; no es tarea ni escenario del gate.

## Durable Documentation Impact

- `AGENTS.md`, `ARCHITECTURE.md`, `CONSTRAINTS.md`: not needed — sin cambios de flujo, capas ni reglas.
- `ENVIRONMENT.md`: not needed — el dump ya documenta Playwright y Chromium.
- `README.md`: not needed — sin cambios de operación.

## Implementation Phases

### Phase 1 — Botón Cerrar sesión en rojo

- [ ] `plugins/feature-board/skills/feature-board/assets/portal.css` › `.nav-logout` (junto a `.nav-item:hover` y `.nav-item[aria-current]`) — añadir `color` y `border-color` de reposo y las reglas `:hover`/`:focus-visible` con borde y resplandor descritos; reposo del prototipo `navegacion-portal/reposo`.
- [ ] `scripts/test_board_server.py` › `RemoteBoardTest` (junto a `test_OPE_003_logout_and_credential_change_revoke_sessions`) — prueba del CSS: rojo, contorno de reposo, hover/foco con borde y resplandor, contraste AA y ausencia de reglas de forma o posición en `.nav-logout`.
- [ ] `scripts/dump_portal_screens.py` › `FEATURE`, `FRAMES`, `SIZES`, `open_frame`, `capture`, `main` — admitir `cerrar-sesion-rojo`, los tres marcos (hover con `page.hover`, foco con `focus`), tamaños `desktop` 1440 y estrecho 390, y el selector `portal.navegacion`.
- Verifies: rojo-reposo, hover-foco, diseno-estrecho, comportamiento-salida, contraste-aa, estados-visuales, aspecto-real.
- Done when: el gate incluye la prueba nueva, el botón se ve en rojo con los estados del prototipo y el dump reproduce los tres marcos.

## Verification Plan

| Escenario o criterio | Cómo se verifica | Resultado esperado |
|---|---|---|
| OPE-003 — Aspecto del botón Cerrar sesión | rojo-reposo y contraste-aa (gate) | Color `#ff7890`, contorno rojo tenue, contraste AA, distinto de pestañas |
| OPE-003 — Cerrar sesión con ratón o foco | hover-foco (gate) | Texto rojo, contorno rojo pleno y resplandor; ni cian, ni gris, ni fondo |
| OPE-003 — Cerrar sesión en diseño estrecho | diseno-estrecho (gate) y dump `estrecho` | Forma y posición sin cambios, en rojo |
| OPE-003 — Cierre de sesión (sin cambios) | comportamiento-salida (gate) | La prueba existente sigue pasando |
| Fidelidad al prototipo, tres estados | estados-visuales (dump, validador visual) | Capturas y geometría coinciden con el prototipo; el disparador es el diseño de la navegación y los colores del botón |
| Aspecto en navegador y móvil reales | aspecto-real (manual) | Rojo reconocible y legible, sin parecerse a la pestaña activa |

- Standard gate: `./init.sh`.
- E2E: no se añade; el proyecto no tiene E2E de navegador persistente y el dump cubre lo visual.

## Evidence To Capture

Record in `progress.md`:

- Resultado de `./init.sh` y nombre de la prueba nueva.
- Ruta de las capturas del dump y su veredicto visual.
- Resultado de la comprobación manual, o su aplazamiento aprobado.

## Validator Checklist

- [ ] Implementación dentro del delta y de los no-objetivos (solo color y estados del botón).
- [ ] Cada escenario del delta pasa, con evidencia.
- [ ] Criterios de aceptación de `feature.md` cumplidos.
- [ ] `docs/specs/` intacto hasta el cierre; `progress.md` y `feature_list.json` actualizados.
- [ ] Sin comportamiento ni cambios ajenos añadidos.
