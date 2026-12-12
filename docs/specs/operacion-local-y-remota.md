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

El portal prepara una instancia por proyecto con la configuración seleccionada.

- **Scenario: Apertura desde el portal**
  - Dado un proyecto registrado sin tablero activo,
  - cuando la persona elige su rama, ejecutor y workflow y lo levanta,
  - entonces el portal prepara o reutiliza el clon de la rama y arranca la instancia.
- Evidence: [board-server.py](../../plugins/feature-board/skills/feature-board/scripts/board-server.py) — `Catalog.start`.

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
