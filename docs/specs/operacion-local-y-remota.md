# Operación local y remota

- Prefix: `OPE`
- Status: active

## Purpose

Describe cómo la persona abre el Board y opera el portal personal.

## Domain Concepts

Proyecto, portal y ejecutor.

## Business Rules

El modo servidor aloja la ejecución en la máquina del servicio.

## Requirements

### OPE-001 — Arranque local

El comando del Board publica la interfaz en loopback.

- **Scenario: Arranque local**
  - Dado un checkout y un manifiesto compatible,
  - cuando se inicia el Board en modo local,
  - entonces abre un servidor HTTP en 127.0.0.1 y protege las operaciones con un token.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `serve`, `handler`.

### OPE-002 — Apertura desde el portal

El portal prepara una instancia por proyecto con la configuración seleccionada, tanto para proyectos con remoto como para proyectos locales sin remoto.

- **Scenario: Apertura desde el portal**
  - Dado un proyecto registrado sin tablero activo,
  - cuando la persona elige su rama, ejecutor y workflow y lo levanta,
  - entonces el portal prepara o reutiliza el clon de la rama y arranca la instancia.
- Evidence: [board-server.py](../../plugins/feature-board/skills/feature-board/scripts/board-server.py) — `Catalog.start`.
- **Scenario: Apertura de proyecto local**
  - Dado un proyecto local sin tablero activo y con su commit inicial,
  - cuando la persona elige su rama local inicial, ejecutor y workflow y lo levanta,
  - entonces el portal prepara o reutiliza el checkout de esa rama y arranca la instancia sin consultar ni configurar un remoto.
- **Scenario: Preparación de proyectos con Project Workflow**
  - Dado un proyecto local o clonado de un remoto abierto desde el portal con `feature-flow`,
  - cuando falta `docs/build-brief.md` en la rama base, el tablero bloquea el trabajo y ofrece crear el brief con el operador,
  - una vez guardado el brief, si falta `AGENTS.md`, `ENVIRONMENT.md`, `init.sh` o el índice del manifiesto, el tablero ofrece preparar el harness,
  - en ambos pasos el operador pregunta una decisión cada vez, ofrece opciones y acepta texto libre en modo de solo lectura,
  - la persona puede cerrar y retomar la conversación, cancelar o pedir cambios en el resumen. Solo confirmar el resumen vigente permite al operador escribir y guardar ese paso en Git,
  - en proyectos nuevos, el plan del brief incluye también `CONTEXT.md`, `docs/domain-model.md` y `docs/risks-and-open-questions.md`. Si ya existe un brief aprobado, el harness propone completar solo los documentos que falten sin repetir el descubrimiento y los escribe tras la confirmación,
  - el brief recoge requisitos y referencias existentes. En proyectos con interfaz, el harness prepara `DESIGN.md` y el inventario visual. Solo se generan conceptos si se han aprobado en la entrevista del harness y hay un generador disponible,
  - tras confirmar cada paso, el operador aplica lo acordado sin nuevas preguntas y comunica cualquier impedimento,
  - al guardar todos los archivos en Git, el tablero comprueba si queda una migración pendiente.
- **Scenario: Migración pendiente**
  - Si el workflow informa de migraciones pendientes, el tablero bloquea el trabajo y muestra la versión del proyecto, la instalada y la acción «Migrar proyecto».
  - La persona puede continuar la conversación con el operador. El tablero se desbloquea sin recargar la página cuando el workflow confirma que ya no hay migraciones pendientes.

### OPE-003 — Acceso al portal

El portal con autenticación protege el panel, las operaciones y los tableros que sirve. Admite una única cuenta configurada en la máquina al instalarlo, cuyas credenciales se modifican desde esa máquina. La pantalla de acceso solo permite iniciar sesión.

- **Scenario: Acceso al portal**
  - Dada una persona sin sesión válida en el portal con autenticación,
  - cuando abre el panel,
  - entonces el portal muestra su pantalla de inicio de sesión con campos de usuario y contraseña.
- Evidence: [board-server.py](../../plugins/feature-board/skills/feature-board/scripts/board-server.py) — `SessionStore`, `handler`.
- **Scenario: Inicio de sesión válido**
  - Dada la pantalla de acceso del portal,
  - cuando la persona envía las credenciales de la única cuenta configurada,
  - entonces el portal inicia la sesión y abre el panel.
- **Scenario: Credenciales incorrectas**
  - Dada una persona sin sesión válida,
  - cuando envía credenciales incorrectas,
  - entonces el portal muestra un error que no revela qué dato era incorrecto, permite volver a intentarlo y mantiene el acceso protegido.
- **Scenario: Límite de intentos**
  - Dados varios intentos fallidos desde el mismo origen hasta alcanzar el límite vigente,
  - cuando se intenta iniciar sesión durante la espera,
  - entonces el portal indica que hay que esperar antes de volver a probar y no inicia una sesión.
- **Scenario: Reapertura del navegador**
  - Dada una sesión iniciada hace menos de 30 días y todavía válida,
  - cuando la persona cierra y vuelve a abrir el mismo navegador y entra en el portal,
  - entonces accede sin volver a introducir las credenciales.
- **Scenario: Sesión caducada**
  - Dada una sesión cuyo inicio se produjo hace 30 días o más,
  - cuando la persona intenta acceder al panel,
  - entonces el portal pide iniciar sesión de nuevo.
- **Scenario: Cierre de sesión**
  - Dada una sesión activa,
  - cuando la persona usa Cerrar sesión en la navegación del portal,
  - entonces el portal invalida la sesión y vuelve a la pantalla de acceso. Volver a solicitar una página u operación protegida con esa sesión no concede acceso.
- **Scenario: Cambio de credenciales en la máquina**
  - Dada una sesión abierta con las credenciales anteriores,
  - cuando el portal pasa a utilizar las nuevas credenciales configuradas en la máquina,
  - entonces la sesión anterior pierde acceso y las nuevas credenciales permiten volver a entrar.
- **Scenario: Protección de operaciones y tableros**
  - Dada una petición al portal sin sesión válida,
  - cuando solicita una operación protegida o intenta acceder directamente a un tablero servido por el portal,
  - entonces el portal no entrega datos protegidos ni ejecuta operaciones protegidas.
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

### OPE-004 — Creación de proyectos locales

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

### OPE-005 — Uso del portal en pantallas pequeñas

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

## Related Areas

- [ejecucion-y-revision](./ejecucion-y-revision.md)
- [aislamiento-y-entrega](./aislamiento-y-entrega.md)

## History

| Fecha | Origen | Cambio |
| --- | --- | --- |
| 2026-12-12 | spec-baseline | Línea base del comportamiento existente |
| 2026-12-12 | sesion-persistente-portal | ~OPE-003 |
| 2026-12-12 | cerrar-sesion-rojo | ~OPE-003 |
| 2026-12-12 | Revisión de referencias | OPE-001 a OPE-003 · Referencias por símbolo, sin cambio de comportamiento |
| 2026-12-12 | crear-proyectos-locales-sin-remoto | +OPE-004, ~OPE-002 |
| 2026-12-13 | portal-movil | +OPE-005 |
