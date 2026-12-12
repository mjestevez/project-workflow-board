# Progreso — Sesión persistente del portal

## 2026-12-12 — Feature especificada

- El plan queda listo para revisar el contrato de acceso, los 30 dÃ­as de sesiÃ³n y el prototipo. La revisiÃ³n visual propone Playwright y Chromium como herramientas locales. Siguiente paso: confirmar la propuesta y su revisiÃ³n.

- Client summary approved (2026-12-12): `d889d0a49d89fe366e3ee0669ae8583939a6e8e306788ba66316cc33dcef501f`

## 2026-12-12 — Acceso del portal implementado

- Done: OPE-003. Formulario, cuenta de la máquina, cookie HTTPS, sesiones persistentes con caducidad y revocación, cierre desde Tableros y Agentes. Pruebas HTTP y guía actualizadas.
- Pending verification: validación independiente de las seis filas del plan y revisión de los cinco estados. Ejecutar python scripts/dump_portal_screens.py sesion-persistente-portal con Playwright y Chromium según ENVIRONMENT.md. Comprobé la captura focal de credenciales incorrectas a 960 px, 320 px y texto al 200 %, con cinco controles y cero recortes.
- Decisions or deviations: captura HTTPS con certificado efímero de OpenSSL. El gate comparó los 15 fallos del Board con el baseline mediante un adaptador de formato de unittest que conserva códigos de salida. La suite del portal pasó 12 pruebas, con una omisión por plataforma.
- Blockers: ninguno.
- Next step: validador funcional, seguido del validador visual.

## 2026-12-12 — Prueba de estado del portal estabilizada

- Done: OPE-002 y OPE-003. La prueba HTTP valida el evento SSE y el estado GET. Compara los datos estables y comprueba por separado el formato del identificador de conversación sin guardar, que depende del reloj.
- Pending verification: validación funcional independiente del hallazgo portal-http-state-clock y validación visual. Ejecutar python scripts/dump_portal_screens.py sesion-persistente-portal con Playwright y Chromium según ENVIRONMENT.md.
- Decisions or deviations: solo cambia la prueba. Pasaron la prueba focal, check-tests y verify-handoff con los seis escenarios y los 15 fallos del Board cotejados con el baseline b44bd79.
- Blockers: ninguno.
- Next step: validador funcional, seguido del validador visual.

## 2026-12-12 — Ajustes de contraste y navegación

- Hecho. OPE-003. La cabecera autenticada permite distribuir la navegación en filas. El borde de los campos de acceso tiene contraste mínimo de 3,34:1 y sigue usando el foco existente.
- Verificación. Gate de implementador y seis escenarios pasaron con 14 fallos preexistentes contra b44bd79. Las capturas focales con Chrome registraron el borde derecho de Cerrar sesión en x 788,75 de 960 px al 200 %, sin recorte en Tableros ni Agentes.
- Reproducción. Ejecutar python scripts/dump_portal_screens.py sesion-persistente-portal con el entorno Playwright de ENVIRONMENT.md. Las capturas focales usaron --frame con ambos estados autenticados a --size large-text y los tres estados de acceso a --size default.
- Decisiones y bloqueos. Cambios solo en CSS, sin desviaciones del plan ni del contrato.
- Siguiente paso. Repetir de forma independiente la validación visual de portal-salida-texto-ampliado y acceso-borde-campos.
