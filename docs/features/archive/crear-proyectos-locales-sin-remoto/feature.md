# Crear proyectos locales sin remoto

- Id: `crear-proyectos-locales-sin-remoto`

<!-- project-workflow:archive-v1 -->
## Resumen del cierre

**Cerrada** · 2026-12-12

- Validación funcional — Aprobada
- Revisión visual — Aprobada
- Escenarios con éxito automático sobre el total — 7 de 7
- Escenarios manuales — 0
- Hallazgos abiertos — 0
- Aplazados — 0
- Decisiones — 3

[Alcance](#alcance-acordado) · [Plan](plan.md) · [Decisiones](decisions.jsonl) · [Validación](validation.md) · [Revisión visual](visual-review.md) · [Escenarios](verification-plan.json) · [Resultados](verification-validator.json) · [Hallazgos](handoff-ledger.json) · [Progreso](progress.md)

<!-- project-workflow:metrics-v1 -->
### Métricas

- Validación funcional aprobada con limitaciones
- Suites complementarias — Sin datos estructurados. Consultar el informe de validación.
- Entregas — 2 · Reparaciones funcionales — 0 · Visuales — 1 · Hallazgos recurrentes — 0
- Verificaciones — 8 · Reintentos sobre el mismo candidato — 2
- Tiempos de fase — Sin datos

### Limitaciones

- Fallos conocidos — `__main__.BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan`
- [Consultar informe de validación](validation.md)

## Resumen

Permitir crear desde el portal un proyecto nuevo en una carpeta local, inicializarlo como repositorio Git sin remoto y prepararlo para abrirlo en el tablero.

## Motivación

Poder empezar proyectos desde el portal aunque no exista un repositorio remoto, manteniendo el aislamiento y control de cambios Git que usa el tablero.

## Alcance acordado

- Desde el portal, la persona crea un proyecto nuevo e indica su nombre.
- El portal crea la carpeta del proyecto en el almacenamiento configurado, inicializa un repositorio Git local y crea un commit inicial con un archivo mínimo.
- El proyecto se muestra en el catálogo sin URL de remoto ni acciones que requieran uno.
- La persona puede abrir el proyecto con el flujo habitual de selección de rama, ejecutor y workflow, usando la rama local inicial.
- Los cambios de trabajo siguen usando el aislamiento y el control Git del tablero; no se configura ni se presupone un remoto.

## Client Summary

- Puedes crear un proyecto desde el portal indicando su nombre, sin necesitar una dirección de repositorio.
- El proyecto aparece en el catálogo preparado para elegir su rama inicial, ejecutor y workflow y abrir su tablero.
- El trabajo conserva su aislamiento y control de cambios; no se ofrecen acciones que necesiten un remoto.
- Si el nombre no se puede usar o falla la preparación, el portal informa del problema sin presentar el proyecto como creado.
- De momento no se configura ni se publica en un remoto para estos proyectos.

## Job Story

Cuando quiero empezar un proyecto sin repositorio remoto, quiero crearlo desde el portal para trabajar en él con el aislamiento del tablero.

## Users And Permissions

- Persona con acceso al portal: puede crear y abrir proyectos locales con las mismas protecciones que las demás operaciones del portal.

## Non-Goals

- Crear o configurar un remoto, publicar cambios o convertir un proyecto local en remoto.
- Cambiar el registro y apertura de proyectos con remoto o la política Git de sus tableros.

## Delta

### `docs/specs/operacion-local-y-remota.md`

#### Added

##### OPE-004 — Creación de proyectos locales

El portal permite crear por nombre un proyecto en el almacenamiento configurado, con un repositorio Git local sin remoto, un archivo mínimo y un commit inicial. El catálogo distingue estos proyectos sin mostrar una URL ni ofrecer acciones que requieren remoto.

- **Scenario: Crear un proyecto local**
  - Dado el portal disponible y un nombre de proyecto válido y no registrado,
  - cuando la persona solicita crear un proyecto local con ese nombre,
  - entonces el portal crea su carpeta en el almacenamiento configurado, inicializa Git sin remoto, guarda un archivo mínimo en un commit inicial y muestra el proyecto en el catálogo.
- **Scenario: Nombre no válido o repetido**
  - Dado el formulario de creación local,
  - cuando se solicita un nombre vacío, no válido o ya registrado sin distinguir mayúsculas de minúsculas,
  - entonces el portal explica el error, conserva los proyectos y archivos existentes y no registra otro proyecto.
- **Scenario: Fallo de preparación**
  - Dado un nombre válido para un proyecto nuevo,
  - cuando falla la creación de la carpeta, la inicialización de Git o el commit inicial,
  - entonces el portal informa del fallo, no presenta el proyecto como creado y permite reintentar sin sobrescribir datos existentes.
- **Scenario: Catálogo sin remoto**
  - Dado un proyecto local creado,
  - cuando la persona consulta su ficha y opciones de apertura,
  - entonces no ve una URL de remoto ni acciones de actualización o publicación que requieran uno; sí puede elegir su rama local, ejecutor y workflow.

#### Modified

##### OPE-002 — Apertura desde el portal

> Change: admitir la apertura de proyectos locales sin consultar ni configurar un remoto.

El portal prepara una instancia por proyecto con la configuración seleccionada, tanto para proyectos con remoto como para proyectos locales sin remoto.

- **Scenario: Apertura de proyecto local**
  - Dado un proyecto local sin tablero activo y con su commit inicial,
  - cuando la persona elige su rama local inicial, ejecutor y workflow y lo levanta,
  - entonces el portal prepara o reutiliza el checkout de esa rama y arranca la instancia sin consultar ni configurar un remoto.
- Unchanged scenarios: Apertura desde el portal

### `docs/specs/aislamiento-y-entrega.md`

#### Modified

##### GIT-001 — Checkout por elemento

> Change: garantizar el mismo aislamiento para un proyecto sin remoto.

- **Scenario: Checkout en proyecto local**
  - Dado un proyecto local sin remoto abierto en su rama base y un elemento admitido sin ejecución previa,
  - cuando se registra su ejecución,
  - entonces el Board crea una rama y un checkout propios a partir de esa base sin necesitar un remoto.
- Unchanged scenarios: Checkout por elemento

##### GIT-003 — Integración del cierre

> Change: asegurar la integración local sin depender de un remoto.

- **Scenario: Integración en proyecto local**
  - Dado un candidato de un proyecto sin remoto listo para cerrar y una política de integración local,
  - cuando el Board integra el candidato,
  - entonces actualiza la rama base local conforme a la política sin configurar ni consultar un remoto ni intentar publicar.
- Unchanged scenarios: Integración del cierre

## Acceptance Criteria

- [ ] Pasan todos los escenarios del delta y los proyectos con remoto conservan su comportamiento.
- [ ] El formulario y la ficha cumplen `DESIGN.md`: etiquetas, foco visible y uso por teclado, también en pantalla estrecha y con texto ampliado.
- [ ] Existe cobertura E2E persistente de creación, apertura y ausencia de acciones de remoto, o el plan justifica su ausencia.
- [ ] La evidencia queda registrada en `progress.md` y `init.sh` sigue funcionando.

## Verification risks

- `LOCAL-CREATE` — Entrada de creación del portal con nombre nuevo; el catálogo y Git muestran carpeta, archivo, commit y ausencia de remoto.
- `LOCAL-INVALID` — Entrada de creación con nombre vacío, inválido o duplicado; error visible y datos existentes intactos.
- `LOCAL-FAIL` — Entrada de creación con fallo inducido en carpeta, Git o commit; error, ausencia del catálogo y reintento seguro.
- `LOCAL-OPEN` — Selección de la rama inicial, ejecutor y workflow de un proyecto local; arranca el tablero sin acceso a remoto.
- `LOCAL-GIT` — Registro y cierre de un elemento en proyecto local sin remoto; checkout aislado e integración en la rama base local sin publicación.
- `REMOTE-REGRESSION` — Registro y apertura de un proyecto con remoto existente; conserva sus acciones y flujo.

## Visual states

- `portal/create-local` — formulario de creación local listo para introducir nombre.
- `portal/create-local-error` — error de nombre o preparación con posibilidad de reintento.
- `portal/local-project` — ficha local y opciones de apertura con rama inicial, ejecutor y workflow.

## Open Questions

- Ninguna funcional pendiente. El nombre exacto del archivo inicial y el nombre de la rama inicial se decidirán en el plan respetando la configuración Git del entorno.
