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

### EJE-004 — Conversación para proponer una feature

El tablero permite iniciar una conversación nueva con el operador para definir una propuesta mediante `feature-propose` en el contexto del proyecto abierto.

- **Scenario: Entrada con propuestas existentes**
  - Dada la lista de Propuestas de un proyecto con elementos,
  - cuando la persona la consulta,
  - entonces ve un botón `+` al final de la lista para iniciar una propuesta.
- **Scenario: Entrada con lista vacía**
  - Dada la lista de Propuestas de un proyecto sin elementos,
  - cuando la persona la consulta,
  - entonces también ve el botón `+` para iniciar una propuesta.
- **Scenario: Inicio de la conversación**
  - Dado el tablero de un proyecto abierto,
  - cuando la persona pulsa `+`,
  - entonces se abre una conversación nueva con el operador, se invoca `feature-propose` para ese proyecto y se pide describir la idea.
- **Scenario: Respuesta a una decisión**
  - Dada una decisión solicitada por el operador durante la propuesta,
  - cuando la persona consulta la conversación,
  - entonces ve las opciones como botones y puede elegir una o enviar una respuesta de texto libre; la respuesta se entrega al operador para continuar la misma conversación.
- **Scenario: Revisión antes del registro**
  - Dada una idea cuyo alcance ha quedado acordado en la conversación,
  - cuando el operador termina de concretarla,
  - entonces presenta ese alcance y pide confirmación antes de registrar el borrador, ofreciendo cancelar.
- **Scenario: Error de conversación**
  - Dada una conversación de propuesta,
  - cuando no se puede iniciar o continuar el operador,
  - entonces el tablero informa del error y no presenta la propuesta como registrada.

## Related Areas

- [contrato-y-admision](./contrato-y-admision.md)
- [operacion-local-y-remota](./operacion-local-y-remota.md)

## History

| Fecha | Origen | Cambio |
| --- | --- | --- |
| 2026-12-12 | spec-baseline | Línea base del comportamiento existente |
| 2026-12-12 | proponer-features-desde-tablero | +EJE-004 |
