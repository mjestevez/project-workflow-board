# Ejecución y revisión

- Prefix: `EJE`
- Status: active

## Purpose

Describe el trabajo de los agentes y las intervenciones humanas durante el flujo.

## Domain Concepts

Orquestador, rol, puerta y ejecución.

## Business Rules

Las puertas y su comportamiento dependen del manifiesto y del modo de autonomía del elemento.

## Requirements

### EJE-001 — Turnos del orquestador

El Board entrega los eventos al orquestador del elemento y conserva la sesión para continuar la conversación.

- **Scenario: Turnos del orquestador**
  - Dado un elemento con sesión iniciada,
  - cuando la persona envía un evento que requiere al orquestador,
  - entonces el Board usa la sesión de ese elemento para tramitar el siguiente turno.
- Evidence: `plugins/feature-board/skills/feature-board/scripts/feature-board.py:3404`

### EJE-002 — Decisión en una puerta

Una aprobación ejecuta la acción declarada para la puerta.

- **Scenario: Decisión en una puerta**
  - Dado un elemento detenido en una puerta con una acción configurada,
  - cuando se aprueba esa puerta,
  - entonces el Board tramita la acción del manifiesto, incluida la actualización de base o el cierre si corresponde.
- Evidence: `plugins/feature-board/skills/feature-board/scripts/feature-board.py:3674`

### EJE-003 — Pausa y reanudación

El Board conserva el estado necesario para reanudar trabajo pausado.

- **Scenario: Pausa y reanudación**
  - Dado una ejecución activa,
  - cuando la persona pausa el elemento y después solicita reanudarlo,
  - entonces el Board conserva su estado y tramita el regreso al flujo.
- Evidence: `plugins/feature-board/skills/feature-board/scripts/feature-board.py:3941`

## Related Areas

- [contrato-y-admision](./contrato-y-admision.md)
- [operacion-local-y-remota](./operacion-local-y-remota.md)

## History

| Fecha | Origen | Cambio |
| --- | --- | --- |
| 2026-12-12 | spec-baseline | Línea base del comportamiento existente |
