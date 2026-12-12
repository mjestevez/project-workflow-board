# Contrato y admisión

- Prefix: `CON`
- Status: active

## Purpose

Define qué describe el workflow y cuándo el Board puede iniciar un elemento.

## Domain Concepts

Manifiesto, índice y elemento de trabajo.

## Business Rules

El flujo declara qué estados habilitan el inicio y cuáles completan una dependencia.

## Requirements

### CON-001 — Compatibilidad del manifiesto

El Board comprueba la versión y la coherencia del manifiesto al cargarlo.

- **Scenario: Compatibilidad del manifiesto**
  - Dado un manifiesto con contrato 9 o 10 que cumple sus reglas,
  - cuando se abre el Board con ese flujo,
  - entonces puede cargarlo y, si el contrato queda fuera de las versiones admitidas, informa del error.
- Evidence: `plugins/feature-board/skills/feature-board/scripts/feature-board.py:1056`

### CON-002 — Admisión desde la rama base

El elemento tiene que figurar en el índice en un estado que el flujo considere listo.

- **Scenario: Admisión desde la rama base**
  - Dado un identificador ausente del índice o en un estado que no permite arrancar,
  - cuando la persona intenta iniciar el elemento,
  - entonces el tablero rechaza el inicio e indica los estados admitidos.
- Evidence: `plugins/feature-board/skills/feature-board/scripts/feature-board.py:3195`

### CON-003 — Dependencias de la cola

Los elementos encolados esperan a que se cierren sus dependencias.

- **Scenario: Dependencias de la cola**
  - Dado un elemento en cola que depende de otro abierto,
  - cuando se buscan elementos listos para iniciar,
  - entonces el elemento dependiente se excluye hasta que el índice marque cerradas todas sus dependencias.
- Evidence: `plugins/feature-board/skills/feature-board/scripts/feature-board.py:3184`

## Related Areas

- [ejecucion-y-revision](./ejecucion-y-revision.md)
- [aislamiento-y-entrega](./aislamiento-y-entrega.md)

## History

| Fecha | Origen | Cambio |
| --- | --- | --- |
| 2026-12-12 | spec-baseline | Línea base del comportamiento existente |
