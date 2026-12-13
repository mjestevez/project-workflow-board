# Instrucciones del proyecto

Órbita: temporizador web en español de 25 minutos, implementado con HTML, CSS y JavaScript nativos. Python 3 sirve la web y Playwright valida los controles, transiciones y presentación adaptable. Sin dependencias de aplicación.

## Referencias

- `CONTEXT.md`
- `docs/build-brief.md`
- `docs/domain-model.md`
- `docs/specs/`
- `DESIGN.md` contiene la dirección visual y el inventario; reutilízalo y mantenlo actualizado al cambiar la interfaz.

## Flujo de trabajo

- Usa `docs/features/feature_list.json` como índice y fuente de estados. Los contratos, planes y registros viven en `docs/features/<id>/`.
- Trabaja en una feature a la vez en cada checkout; el tablero de features las ejecuta en paralelo, cada una en su propio worktree. Usa `feature-flow` para seleccionar o reanudar una feature y registrar el progreso. Usa `feature-propose` para añadir trabajo al backlog.
- `ENVIRONMENT.md` lista las herramientas obligatorias y opcionales y los problemas de entorno conocidos. Ejecuta `./init.sh` para las comprobaciones habituales. Sigue el plan y registra evidencias en `progress.md`.
- Tras la validación independiente y las aprobaciones aplicables, `feature-flow` actualiza las specs y archiva la feature.
