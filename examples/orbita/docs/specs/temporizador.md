# Temporizador

- Prefix: `TMP`
- Status: active

## Purpose

Describe el ciclo de una sesión de concentración de 25 minutos y la información y controles que Órbita presenta a los estudiantes.

## Domain Concepts

- **Sesión** — periodo fijo de concentración de 25 minutos; véase `docs/domain-model.md`.
- **Temporizador** — cuenta atrás circular que mide el tiempo restante de la sesión.
- **Estado del temporizador** — condición que determina la cuenta atrás, los controles y el mensaje visible.

## Business Rules

- La duración de la sesión es fija: 25 minutos.
- Iniciar comienza en 25:00; pausar conserva el tiempo; continuar reanuda la cuenta.
- Reiniciar vuelve a 25:00.
- Al llegar a cero, la cuenta se detiene y se muestra «Sesión completada».
- La interfaz es en español y debe adaptarse a móvil y escritorio.

## Requirements

### TMP-001 — Sesión lista e inicio

La vista principal presenta una sesión fija de 25 minutos mediante una cuenta atrás circular en español y permite iniciarla.

- **Scenario: Sesión lista**
  - Given que se abre la vista principal
  - When la sesión está lista
  - Then se muestra 25:00 y está disponible Iniciar.
- **Scenario: Iniciar sesión**
  - Given una sesión lista en 25:00
  - When se pulsa Iniciar
  - Then la sesión pasa a estar en marcha, la cuenta atrás disminuye y está disponible Pausar.

### TMP-002 — Pausar y continuar

Una sesión en marcha puede pausarse y reanudarse conservando el tiempo restante.

- **Scenario: Pausar sesión**
  - Given una sesión en marcha con tiempo restante
  - When se pulsa Pausar
  - Then la cuenta queda congelada y está disponible Continuar.
- **Scenario: Continuar sesión**
  - Given una sesión pausada
  - When se pulsa Continuar
  - Then la cuenta continúa desde el tiempo restante conservado y está disponible Pausar.

### TMP-003 — Reiniciar sesión

Reiniciar devuelve la sesión al estado listo en 25:00 desde cualquier estado.

- **Scenario: Reiniciar desde cualquier estado**
  - Given una sesión lista, en marcha, pausada o completada
  - When se pulsa Reiniciar
  - Then la cuenta se detiene en 25:00, vuelve al estado listo, desaparece el mensaje de finalización y está disponible Iniciar.

### TMP-004 — Finalizar sesión

Al agotarse el tiempo, la cuenta se detiene en cero y comunica la finalización hasta reiniciar.

- **Scenario: Llegar a cero**
  - Given una sesión en marcha
  - When se agotan los 25 minutos de tiempo activo
  - Then se muestra 00:00 y «Sesión completada», la cuenta queda detenida y no muestra valores negativos.
- **Scenario: Empezar otra sesión**
  - Given una sesión completada en 00:00
  - When se pulsa Reiniciar y después Iniciar
  - Then comienza una nueva cuenta atrás desde 25:00.

### TMP-005 — Presentación adaptable

La vista del temporizador se presenta en español, con fondo azul noche, aro turquesa y una pequeña luna orbital; el tiempo y los controles se pueden usar en móvil y escritorio.

- **Scenario: Vista móvil y de escritorio**
  - Given la vista principal en un tamaño de móvil o de escritorio
  - When se muestra cualquiera de los estados de la sesión
  - Then el tiempo, los controles aplicables y el mensaje de finalización cuando corresponda son legibles y utilizables, y se ven el fondo azul noche, el aro turquesa y la pequeña luna orbital.

## Related Areas

Ninguna; el temporizador es la única área funcional inicial.

## History

| Date | Source | Change |
|---|---|---|
| 2026-12-13 | spec-baseline | Esqueleto inicial basado en los documentos de descubrimiento; la aplicación aún no existe. |
| 2026-12-13 | temporizador-25-minutos | +TMP-001, +TMP-002, +TMP-003, +TMP-004, +TMP-005 |
