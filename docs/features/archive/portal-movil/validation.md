# Validation

- Verdict: accept

- Criterion: OPE-005-access | pass — Acceso, foco, navegación y salida.
- Criterion: OPE-005-catalog | pass — Configuración de activos e inactivos y arranque restringido.
- Criterion: OPE-005-create | pass — Alta, error de nombre repetido y corrección.
- Criterion: OPE-005-dialog | pass — Foco y cancelación del borrado con altura reducida.
- Criterion: OPE-005-agents | pass — Conexión simulada y recuperación del error.
- Criterion: OPE-005-layout | pass — Geometría automática de las nueve vistas. Contraste pendiente de revisión visual.

# Validation — Gestionar proyectos y agentes desde el móvil

- Date: 2026-12-13

## Client Summary

- Puedes entrar, cambiar de sección y salir desde el móvil.
- Encuentras primero los proyectos activos y puedes abrirlos o solicitar su cierre.
- Puedes corregir el alta de un proyecto y gestionar conexiones de agentes. Los campos habilitados tienen un borde más marcado.
- Se mantienen las opciones de escritorio. Sin diferencias funcionales respecto al resumen aprobado.

## Scenarios


## Regressions

- operacion-local-y-remota.md, OPE-002 a OPE-004. Sin regresiones en el recorrido del portal. Solo cambió el color del borde de los campos habilitados en portal.css desde h-2. El contorno de foco compartido sigue disponible.

## Checks Rerun

- gate portal-movil --status y verify-handoff portal-movil --actor validator. Gate y estático reutilizados para el mismo candidato, seis escenarios superados en Chromium y WebKit tras indicar el ejecutable instalado con PORTAL_WEBKIT.
- check-tests sin incidencias y check-delta correcto. OPE-005 integrable, revisión 165e861d46a7a7b721043432f816f33e080fcbc674932ecbb68b333ef32d7b43.

## Notes

- La reparación no añade superficie de seguridad ni altera permisos. Teclado y áreas seguras simulados. La revisión de contraste queda en manos de validación visual independiente.

## Earlier Rounds

Round 1 — accept: h-2 sin hallazgos funcionales. La revisión visual h-3 pidió corregir VIS-001.
