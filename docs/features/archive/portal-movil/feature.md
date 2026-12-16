# Gestionar proyectos y agentes desde el móvil

- Id: `portal-movil`

<!-- project-workflow:archive-v1 -->
## Resumen del cierre

**Cerrada** · 2026-12-13

- Validación funcional — Aprobada
- Revisión visual — Aprobada
- Escenarios con éxito automático sobre el total — 6 de 6
- Escenarios manuales — 0
- Hallazgos abiertos — 0
- Aplazados — 0
- Decisiones — 1

[Alcance](#agreed-scope) · [Plan](plan.md) · [Decisiones](decisions.jsonl) · [Validación](validation.md) · [Revisión visual](visual-review.md) · [Escenarios](verification-plan.json) · [Resultados](verification-validator.json) · [Hallazgos](handoff-ledger.json) · [Progreso](progress.md)

<!-- project-workflow:metrics-v1 -->
### Métricas

- Suites complementarias — Sin datos estructurados. Consultar el informe de validación.
- Entregas — 2 · Reparaciones funcionales — 0 · Visuales — 1 · Hallazgos recurrentes — 0
- Verificaciones — 7 · Reintentos sobre el mismo candidato — 1
- Tiempos de fase — Sin datos

### Limitaciones

- [Consultar informe de validación](validation.md#notes)

## Summary

Gestionar proyectos y agentes desde el móvil desde la webapp instalada y el navegador.

## Motivation

Solicitud del usuario del 13 de diciembre de 2026 para mejorar la legibilidad y aprovechar el espacio móvil.

## Agreed Scope

- Navegar entre acceso, tableros y agentes con controles táctiles y áreas seguras.
- Ver primero proyectos activos y abrir, configurar, añadir y cerrar sin solapamientos.
- Mantener visibles errores y acciones con teclado abierto y sin proyectos.
- Conservar funciones, identidad y escritorio. Verificar en Chromium y WebKit sin intervenir en la VM.

## Client Summary

- Desde el móvil puedes entrar, pasar de Tableros a Agentes y cerrar sesión sin que los bordes de la pantalla oculten controles.
- Ves primero los proyectos activos y puedes abrirlos o pedir su cierre. Los demás muestran sus opciones de arranque.
- Puedes añadir un proyecto local o remoto, corregir errores y conectar agentes con el teclado abierto.
- Se mantienen las opciones de escritorio. Los cambios dentro de cada tablero corresponden a otra tarea.

## Job Story

Cuando gestiono proyectos desde el teléfono, quiero identificar el tablero activo y actuar sobre él sin ampliar la página ni confundir sus controles con los de otro proyecto.

## Users And Permissions

- La persona con acceso al portal conserva las operaciones permitidas por la sesión, el proyecto y la disponibilidad de agentes. El acceso protegido sigue exigiendo identificación.

## Non-Goals

- Cambiar la autenticación, las operaciones del servidor, la instalación de agentes o la política de publicación.
- Rediseñar el interior del tablero, incluido en `tablero-movil`.

## Delta

### `docs/specs/operacion-local-y-remota.md`

#### Added

##### OPE-005 — Uso del portal en pantallas pequeñas

El portal permite operar en el navegador y como aplicación instalada. La navegación, los formularios y las acciones caben en el ancho disponible y respetan las áreas seguras. Con el teclado abierto se puede ver el campo enfocado y alcanzar los mensajes y botones mediante desplazamiento vertical. La versión y los elementos fijos no tapan controles.

- **Scenario: Acceso y navegación**
  - Dada una pantalla estrecha con autenticación habilitada,
  - cuando la persona falla al identificarse, corrige sus datos y entra,
  - entonces puede leer el error y reintentar, distinguir la sección actual, alternar entre Tableros y Agentes y cerrar sesión desde ambas.
- **Scenario: Proyectos activos e inactivos**
  - Dados proyectos locales y remotos con distintos estados y nombres largos,
  - cuando se consulta el catálogo,
  - entonces se identifican primero los activos con rama, ejecutor y acciones de abrir o esperar y cerrar. En los inactivos se puede configurar el arranque, con las opciones de remoto solo cuando proceden y con el arranque deshabilitado si faltan ramas o agentes.
- **Scenario: Alta y corrección**
  - Dado un catálogo vacío o con proyectos,
  - cuando se alterna entre alta remota y local y se intenta crear un proyecto local con nombre repetido,
  - entonces se accede a los campos de cada modalidad y, tras el rechazo, se encuentra el error junto al formulario local y se puede corregir y enviar el nombre.
- **Scenario: Confirmación de borrado**
  - Dado un proyecto inactivo,
  - cuando se abre la confirmación y se enfoca el campo de nombre,
  - entonces la advertencia y las acciones de cancelar y borrar siguen accesibles y cancelar conserva el proyecto.
- **Scenario: Gestión de agentes**
  - Dado el portal con agentes en distintos estados,
  - cuando se consulta su disponibilidad o se sigue una conexión en curso,
  - entonces cada estado y sus opciones permitidas se distinguen en su ficha, con acceso al código, enlace o campo solicitado, cancelación, actualización y mensajes de resultado según corresponda.

## Acceptance Criteria

- [ ] Se cumplen los escenarios de OPE-005 y se conservan los recorridos de OPE-002 a OPE-004 en escritorio.
- [ ] Sin desplazamiento horizontal de página ni solapamientos a partir de 320 px, también con texto ampliado y altura reducida. En móvil, las superficies táctiles de botones y campos miden al menos 44 × 44 px, contando la etiqueta interactiva de las casillas.
- [ ] Se respeta DESIGN.md, con foco visible, teclado, nombres accesibles, estados legibles sin depender del color y movimiento reducido.
- [ ] Cobertura persistente y capturas en Chromium y WebKit con móvil y escritorio. Evidencia en `progress.md` y comprobación con `bash init.sh` en entorno aislado.

## Verification risks

- `OPE-005-access` — Entrar por el portal protegido con credenciales erróneas y luego válidas, navegar por ambas secciones y salir. Verificar error, foco, sección y retorno al acceso.
- `OPE-005-catalog` — Abrir el catálogo mixto con nombres largos y comprobar orden, acciones de apertura y cierre, configuración, límites de proyectos locales y bloqueo sin agentes o ramas.
- `OPE-005-create` — Abrir el catálogo vacío, cambiar modalidad, registrar un nombre local, repetirlo y corregirlo. Comprobar mensaje y altas resultantes.
- `OPE-005-dialog` — En un proyecto inactivo abrir el diálogo con altura reducida, enfocar el nombre y cancelar. Verificar acciones alcanzables y proyecto intacto.
- `OPE-005-agents` — Abrir /agents con conexión simulada y posterior fallo. Comprobar controles, campos y recuperación sin contactar proveedores.
- `OPE-005-layout` — Recorrer las pantallas con anchos móvil y escritorio, texto ampliado y altura reducida en Chromium y WebKit. Medir zonas táctiles, desbordamiento y cobertura por elementos fijos.

## Visual states

- `acceso/inicio` — Formulario de inicio de sesión.
- `acceso/error` — Credenciales incorrectas y reintento.
- `tableros/vacio` — Sin proyectos, alta remota y aviso sin agentes.
- `tableros/mixto` — Activo e inactivos local y remoto con nombres largos.
- `tableros/error-local` — Alta local con nombre repetido.
- `tableros/borrado` — Confirmación con campo de nombre.
- `agentes/disponibles` — Instalación, conexión y configuración según disponibilidad.
- `agentes/conexion` — Autorización en curso y controles permitidos.
- `agentes/error` — Fallo y reintento.

## Open Questions

- Ninguna funcional pendiente.
