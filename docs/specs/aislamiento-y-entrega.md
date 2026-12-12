# Aislamiento y entrega Git

- Prefix: `GIT`
- Status: active

## Purpose

Describe cómo el trabajo de cada elemento se aísla y cómo el Board entrega los cambios.

## Domain Concepts

Rama base, worktree y cierre.

## Business Rules

El Board controla las mutaciones de Git asociadas a la ejecución de cada elemento.

## Requirements

### GIT-001 — Checkout por elemento

El Board crea una rama y un worktree a partir de la base.

- **Scenario: Checkout por elemento**
  - Dado un elemento admitido sin ejecución previa,
  - cuando se registra su ejecución,
  - entonces sus etapas disponen de una rama y un checkout propios.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `Board.register`.
- **Scenario: Checkout en proyecto local**
  - Dado un proyecto local sin remoto abierto en su rama base y un elemento admitido sin ejecución previa,
  - cuando se registra su ejecución,
  - entonces el Board crea una rama y un checkout propios a partir de esa base sin necesitar un remoto.

### GIT-002 — Control de los cambios antes del checkpoint

El Board controla el estado Git y el alcance de los cambios antes de incorporarlos al checkpoint.

- **Scenario: Control de los cambios antes del checkpoint**
  - Dado un turno que ha dejado cambios,
  - cuando se intenta guardar su resultado,
  - entonces el Board comprueba los cambios antes de crear el checkpoint.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `Board.checkpoint`.

### GIT-003 — Integración del cierre

El Board integra el resultado conforme a la política Git del manifiesto.

- **Scenario: Integración del cierre**
  - Dado un candidato cerrado y una política de integración con squash,
  - cuando el Board integra el candidato,
  - entonces agrupa los cambios en un commit y comprueba que el árbol integrado corresponde al verificado.
- Evidence: [feature-board.py](../../plugins/feature-board/skills/feature-board/scripts/feature-board.py) — `Board.integrate`.
- **Scenario: Integración en proyecto local**
  - Dado un candidato de un proyecto sin remoto listo para cerrar y una política de integración local,
  - cuando el Board integra el candidato,
  - entonces actualiza la rama base local conforme a la política sin configurar ni consultar un remoto ni intentar publicar.

## Related Areas

- [contrato-y-admision](./contrato-y-admision.md)
- [ejecucion-y-revision](./ejecucion-y-revision.md)

## History

| Fecha | Origen | Cambio |
| --- | --- | --- |
| 2026-12-12 | spec-baseline | Línea base del comportamiento existente |
| 2026-12-12 | Revisión de referencias | GIT-001 a GIT-003 · Referencias por símbolo, sin cambio de comportamiento |
| 2026-12-12 | crear-proyectos-locales-sin-remoto | ~GIT-001, ~GIT-003 |
