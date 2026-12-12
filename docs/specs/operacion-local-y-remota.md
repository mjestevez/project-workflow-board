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
- Evidence: `plugins/feature-board/skills/feature-board/scripts/feature-board.py:4796`

### OPE-002 — Apertura desde el portal

El portal prepara una instancia por proyecto con la configuración seleccionada.

- **Scenario: Apertura desde el portal**
  - Dado un proyecto registrado sin tablero activo,
  - cuando la persona elige su rama, ejecutor y workflow y lo levanta,
  - entonces el portal prepara o reutiliza el clon de la rama y arranca la instancia.
- Evidence: `plugins/feature-board/skills/feature-board/scripts/board-server.py:163`

### OPE-003 — Acceso al portal

El portal valida las credenciales de las peticiones.

- **Scenario: Acceso al portal**
  - Dado una petición al portal sin credenciales válidas,
  - cuando se solicita el panel,
  - entonces el servidor exige autenticación.
- Evidence: `plugins/feature-board/skills/feature-board/scripts/board-server.py:406`

## Related Areas

- [ejecucion-y-revision](./ejecucion-y-revision.md)
- [aislamiento-y-entrega](./aislamiento-y-entrega.md)

## History

| Fecha | Origen | Cambio |
| --- | --- | --- |
| 2026-12-12 | spec-baseline | Línea base del comportamiento existente |
