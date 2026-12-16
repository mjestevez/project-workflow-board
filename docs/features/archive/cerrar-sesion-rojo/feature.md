# Cerrar sesión en rojo en la navegación del portal

- Id: `cerrar-sesion-rojo`

<!-- project-workflow:archive-v1 -->
## Resumen del cierre

**Cerrada** · 2026-12-12

- Validación funcional — Aprobada
- Revisión visual — Aprobada
- Escenarios con éxito automático sobre el total — 5 de 7
- Escenarios manuales — 2
- Hallazgos abiertos — 0
- Aplazados — 0
- Decisiones — 6

[Alcance](#alcance-acordado) · [Plan](plan.md) · [Decisiones](decisions.jsonl) · [Validación](validation.md) · [Revisión visual](visual-review.md) · [Escenarios](verification-plan.json) · [Resultados](verification-validator.json) · [Hallazgos](handoff-ledger.json) · [Progreso](progress.md)

<!-- project-workflow:metrics-v1 -->
### Métricas

- Validación funcional aprobada con limitaciones
- Suites complementarias — Sin datos estructurados. Consultar el informe de validación.
- Entregas — 2 · Reparaciones funcionales — 0 · Visuales — 1 · Hallazgos recurrentes — 0
- Verificaciones — 9 · Reintentos sobre el mismo candidato — 1
- Tiempos de fase — Sin datos

### Limitaciones

- Comprobación manual — `estados-visuales`, `aspecto-real`
- Fallos conocidos — `__main__.BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`
- [Consultar informe de validación](validation.md)

## Resumen

Mostrar el botón Cerrar sesión de la navegación del portal en rojo, con el mismo estilo que el botón Cerrar tablero del tablero, para diferenciarlo de las pestañas.

## Motivación

El propietario del portal pidió el botón de cerrar sesión en rojo para diferenciarlo de las otras pestañas (petición en sesión, 2026-12-12). En la revisión del diseño pidió que sea igual que el botón Cerrar tablero del tablero.

## Alcance acordado

- En la navegación del portal, el botón Cerrar sesión tiene el mismo estilo que el botón Cerrar tablero del tablero: texto (y el icono que ya muestre) en rojo, con un contorno rojo tenue, distinto de las pestañas. Se usa el rojo del portal (`#ff7890`, el mismo que Borrar proyecto).
- Al pasar el ratón o con el foco, igual que Cerrar tablero: el contorno pasa a rojo pleno con un resplandor rojo suave, sin parecerse a la pestaña activa (cian).
- Conserva tamaño y posición actuales (el contorno no lo agranda), también en el diseño estrecho en que la navegación ocupa varias líneas.
- El texto mantiene un contraste WCAG AA sobre el fondo oscuro.
- Queda fuera cambiar el comportamiento del botón, pedir confirmación al cerrar sesión o modificar el resto de la navegación.

## Client Summary

- Ahora el botón Cerrar sesión de la navegación del portal se ve igual que el botón Cerrar tablero del tablero: letras rojas con un contorno rojo tenue, y se distingue de las pestañas.
- Al pasar el ratón o al llegar a él con el teclado sigue en rojo y el contorno se enciende con un resplandor suave, como en Cerrar tablero; no se confunde con la pestaña activa, que es cian.
- El botón mantiene su tamaño y posición, también en pantallas estrechas donde la navegación ocupa varias líneas.
- El texto sigue leyéndose bien sobre el fondo oscuro.
- Cerrar sesión funciona exactamente igual que antes: de momento no pide confirmación ni cambia el resto de la navegación.

## Job Story

Cuando tengo el portal abierto con la sesión iniciada,
quiero reconocer de un vistazo el botón Cerrar sesión entre las pestañas,
para no pulsarlo por error ni buscarlo cuando quiero salir.

## Users And Permissions

- Persona con sesión iniciada en el portal: ve el botón Cerrar sesión en rojo; sus permisos no cambian.

## Non-Goals

- Cambiar el comportamiento del botón (invalidar la sesión y volver al acceso).
- Pedir confirmación al cerrar sesión.
- Modificar el resto de la navegación (pestañas, pestaña activa).
- Cambiar la pantalla de acceso.

## Delta

### `docs/specs/operacion-local-y-remota.md`

#### Modified

##### OPE-003 — Acceso al portal

> Change: el botón Cerrar sesión de la navegación se distingue de las pestañas con el rojo del portal; el comportamiento no cambia.

- **Scenario: Aspecto del botón Cerrar sesión**
  - Dada una sesión activa en el portal,
  - cuando la persona ve la navegación del portal,
  - entonces el botón Cerrar sesión se ve con el estilo del botón Cerrar tablero del tablero (texto e icono en el rojo del portal `#ff7890`, contorno rojo tenue), con un contraste de texto WCAG AA sobre el fondo oscuro, distinto de las pestañas.
- **Scenario: Cerrar sesión con ratón o foco**
  - Dada una sesión activa en el portal,
  - cuando la persona pasa el ratón por el botón Cerrar sesión o este recibe el foco,
  - entonces conserva el texto rojo y su contorno pasa a rojo pleno con un resplandor rojo suave, como Cerrar tablero, y no se parece a la pestaña activa (cian).
- **Scenario: Cerrar sesión en diseño estrecho**
  - Dada una sesión activa y una pantalla estrecha en la que la navegación ocupa varias líneas,
  - cuando la persona ve la navegación,
  - entonces el botón Cerrar sesión conserva su tamaño y posición, con el estilo de Cerrar tablero.
- Unchanged scenarios: Acceso al portal; Inicio de sesión válido; Credenciales incorrectas; Límite de intentos; Reapertura del navegador; Sesión caducada; Cierre de sesión; Cambio de credenciales en la máquina; Protección de operaciones y tableros

## Visual states

- `navegacion-portal/reposo`: botón Cerrar sesión con el estilo de Cerrar tablero (texto rojo, contorno rojo tenue) junto a las pestañas, con una pestaña activa en cian.
- `navegacion-portal/hover-foco`: botón Cerrar sesión con ratón encima o con foco, texto rojo, contorno rojo pleno y resplandor rojo suave, como Cerrar tablero.
- `navegacion-portal/estrecho`: navegación en varias líneas en pantalla estrecha, con el botón al estilo de Cerrar tablero y con su tamaño y posición actuales.

## Acceptance Criteria

- [ ] Every scenario in the delta passes.
- [ ] El contraste del texto del botón sobre el fondo oscuro cumple WCAG AA, también en hover y foco.
- [ ] Fidelidad al prototipo aprobado en los tres estados visuales, incluida la navegación estrecha.
- [ ] El comportamiento de Cerrar sesión no cambia (escenario Cierre de sesión sigue pasando).
- [ ] Evidence recorded in `progress.md`.
- [ ] The repo still starts from `./init.sh`.

## Open Questions

- Ninguna. Se toma como referencia el botón Cerrar tablero (`.power` del tablero: texto rojo, contorno rojo al 50 %, resplandor al pasar el ratón); se mantiene el rojo del portal en lugar del rojo del tablero. Se asume que "el icono" del alcance es el que el botón muestre, si lo muestra; el color se aplica a lo que ya se ve en él.
