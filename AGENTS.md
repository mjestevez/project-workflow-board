# Workflow Board

Workflow Board ejecuta flujos de agentes declarados en un manifiesto, muestra su actividad en un tablero web y gestiona el aislamiento y la entrega en Git.

- Consulta el [build brief](docs/build-brief.md), el [glosario](CONTEXT.md) y el [diseño](DESIGN.md) para entender las decisiones del producto.
- Las especificaciones vigentes están en [docs/specs](docs/specs/). El [índice de features](docs/features/feature_list.json) guarda sus estados. Cada carpeta `docs/features/<id>/` contiene el contrato, el plan y el registro de la feature.
- En cambios de interfaz, reutiliza y mantén el [catálogo visual de DESIGN.md](DESIGN.md#catálogo-visual).
- Instala y ejecuta el Board según el [README](README.md). Consulta [ENVIRONMENT.md](ENVIRONMENT.md) para preparar el ejecutor y ejecuta `bash init.sh` para verificar el checkout.
- Usa `feature-propose` para registrar trabajo y `feature-flow` para seleccionar o reanudar una feature del índice. Sigue el plan y registra la evidencia en `progress.md`.
- Tras la validación independiente y las aprobaciones aplicables, cierra con `feature-flow` para actualizar las especificaciones, archivar la carpeta y reflejar el cierre en el índice.
- Aplica Project Standards. Para trabajo fuera del tablero usa `develop` y publica en `origin/develop` tras verificarlo. Integra en `main` cuando se solicite expresamente.
