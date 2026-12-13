# Temporizador de concentración de 25 minutos

- Id: `temporizador-25-minutos`

## Resumen

Permite realizar una sesión fija de concentración con una cuenta atrás circular y sus controles esenciales.

## Motivación

Estudiantes necesitan medir una sesión breve de concentración. Fuente: docs/build-brief.md.

## Alcance acordado

- La vista principal muestra una cuenta atrás circular que comienza en 25:00.
- Iniciar comienza la sesión; Pausar congela el tiempo restante y Continuar reanuda la cuenta.
- Reiniciar devuelve el temporizador a 25:00 desde cualquier estado.
- Al llegar a cero, el temporizador se detiene en 00:00 y muestra «Sesión completada».
- La interfaz en español se adapta a móvil y escritorio, con fondo azul noche, aro turquesa y una pequeña luna orbital.
- Quedan fuera las cuentas, el sonido, la persistencia, las duraciones configurables y cualquier funcionalidad ajena al temporizador.

## Client Summary

- Puedes comenzar una sesión de concentración de 25 minutos y ver cuánto tiempo queda en una cuenta atrás circular.
- Puedes pausar la sesión y continuarla después desde el tiempo restante.
- Puedes reiniciar la sesión en cualquier momento para volver a 25:00.
- Al terminar, la cuenta se queda en 00:00 y aparece «Sesión completada»; reiniciar permite empezar otra sesión.
- La pantalla está en español y se adapta a móvil y escritorio. De momento no hay cuentas, sonido, sesiones guardadas ni cambios de duración.

## Job Story

Cuando necesito concentrarme durante un periodo breve, quiero medir una sesión de 25 minutos para saber cuánto tiempo me queda y cuándo termina.

## Users And Permissions

- Estudiante: puede usar los controles de la sesión sin cuenta.

## Non-Goals

- Cuentas, sonido, persistencia, duraciones configurables y cualquier funcionalidad ajena al temporizador.

## Delta

### `docs/specs/temporizador.md`

#### Added

##### TMP-001 — Sesión lista e inicio

La vista principal presenta una sesión fija de 25 minutos mediante una cuenta atrás circular en español y permite iniciarla.

- **Scenario: Sesión lista**
  - Given que se abre la vista principal
  - When la sesión está lista
  - Then se muestra 25:00 y está disponible Iniciar.
- **Scenario: Iniciar sesión**
  - Given una sesión lista en 25:00
  - When se pulsa Iniciar
  - Then la sesión pasa a estar en marcha, la cuenta atrás disminuye y está disponible Pausar.

##### TMP-002 — Pausar y continuar

Una sesión en marcha puede pausarse y reanudarse conservando el tiempo restante.

- **Scenario: Pausar sesión**
  - Given una sesión en marcha con tiempo restante
  - When se pulsa Pausar
  - Then la cuenta queda congelada y está disponible Continuar.
- **Scenario: Continuar sesión**
  - Given una sesión pausada
  - When se pulsa Continuar
  - Then la cuenta continúa desde el tiempo restante conservado y está disponible Pausar.

##### TMP-003 — Reiniciar sesión

Reiniciar devuelve la sesión al estado listo en 25:00 desde cualquier estado.

- **Scenario: Reiniciar desde cualquier estado**
  - Given una sesión lista, en marcha, pausada o completada
  - When se pulsa Reiniciar
  - Then la cuenta se detiene en 25:00, vuelve al estado listo, desaparece el mensaje de finalización y está disponible Iniciar.

##### TMP-004 — Finalizar sesión

Al agotarse el tiempo, la cuenta se detiene en cero y comunica la finalización hasta reiniciar.

- **Scenario: Llegar a cero**
  - Given una sesión en marcha
  - When se agotan los 25 minutos de tiempo activo
  - Then se muestra 00:00 y «Sesión completada», la cuenta queda detenida y no muestra valores negativos.
- **Scenario: Empezar otra sesión**
  - Given una sesión completada en 00:00
  - When se pulsa Reiniciar y después Iniciar
  - Then comienza una nueva cuenta atrás desde 25:00.

##### TMP-005 — Presentación adaptable

La vista del temporizador se presenta en español, con fondo azul noche, aro turquesa y una pequeña luna orbital; el tiempo y los controles se pueden usar en móvil y escritorio.

- **Scenario: Vista móvil y de escritorio**
  - Given la vista principal en un tamaño de móvil o de escritorio
  - When se muestra cualquiera de los estados de la sesión
  - Then el tiempo, los controles aplicables y el mensaje de finalización cuando corresponda son legibles y utilizables, y se ven el fondo azul noche, el aro turquesa y la pequeña luna orbital.

## Criterios de aceptación

- [ ] Se cumplen todos los escenarios del delta.
- [ ] Los controles tienen nombres comprensibles y se pueden utilizar con teclado y mediante interacción táctil; el tiempo y la finalización están disponibles como texto accesible.
- [ ] La presentación mantiene legibilidad y contraste en móvil y escritorio.
- [ ] Se añade cobertura E2E persistente de los controles y transiciones, o se justifica en el plan por qué no corresponde.
- [ ] Se registra evidencia en `progress.md` y `./init.sh` sigue funcionando.

## Verification risks

- `RISK-START` — Vista principal, sesión lista de 25:00; Iniciar activa la cuenta y muestra un tiempo inferior tras transcurrir tiempo activo.
- `RISK-PAUSE-RESUME` — Vista principal, sesión en marcha; Pausar conserva el tiempo durante una espera y Continuar vuelve a descontarlo desde ese valor.
- `RISK-RESET` — Vista principal en listo, en marcha, pausado y completado; Reiniciar devuelve cada estado a listo con 25:00 y sin mensaje de finalización.
- `RISK-COMPLETE` — Vista principal con tiempo activo agotado; se muestran 00:00 y «Sesión completada» y la cuenta permanece en cero; Reiniciar e Iniciar permiten otra sesión.
- `RISK-RESPONSIVE` — Vista principal en móvil y escritorio, estados listo, en marcha, pausado y completado; tiempo, controles y mensaje aplicable permanecen legibles y utilizables.

## Visual states

- `temporizador/listo` — 25:00 con Iniciar y Reiniciar.
- `temporizador/en-marcha` — tiempo restante con Pausar y Reiniciar.
- `temporizador/pausado` — tiempo congelado con Continuar y Reiniciar.
- `temporizador/completado` — 00:00, «Sesión completada» y Reiniciar.

## Open Questions

- La respuesta a pulsaciones repetidas o controles no aplicables queda para la implementación, sin alterar las transiciones acordadas.
- Los valores concretos de color, tipografía, disposición y tamaños se determinarán en el diseño, respetando la dirección visual acordada.
