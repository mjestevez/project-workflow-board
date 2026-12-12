# Validation

- Verdict: accept

- Criterion: PROP-SCROLL-START | pass — extremos y controles disponibles alcanzables tras actualizar la base.
- Criterion: PROP-SCROLL-DECISION | pass — historial y opción operables, con controles de respuesta accesibles.
- Criterion: PROP-SCROLL-CONFIRM | pass — contenido y acciones de confirmación alcanzables.
- Criterion: PROP-SCROLL-ERROR | pass — error y controles disponibles alcanzables.
- Criterion: PROP-SCROLL-ACCESS | pass — teclado, anchos de 320 y 390 píxeles y texto ampliado; geometría visual pendiente de revisión independiente.

# Validation — Restaurar el scroll interno de la conversación de propuesta

- Date: 2026-12-12

## Client Summary

- Puedes recorrer conversaciones largas dentro de su panel y consultar ambos extremos.
- La caja de respuesta y sus acciones disponibles permanecen accesibles durante el recorrido.
- Puedes elegir opciones, confirmar o cancelar y manejar errores según el paso.
- Los controles siguen funcionando con teclado y en pantallas estrechas con texto ampliado.
- Sin diferencias funcionales respecto al resumen confirmado.

## Scenarios


## Earlier Rounds

Round 1 — accept: cinco criterios funcionales.
Round 2 — accept: reparación de medición de recorte.

## Regressions

- Revisión focalizada del conflicto de scripts/test_ui_browser.py y del cambio compartido en scripts/dump_portal_screens.py: se conservan las pruebas de recorte y creación local. La configuración de FEATURE_FLOW_DIR pasa al fixture del portal; no altera el flujo de propuesta.
- Los cambios de portal.css y board-server.py se orientan al catálogo y creación de proyectos. Cinco escenarios de propuesta pasan en el árbol actualizado; no se detectaron regresiones funcionales.

## Checks Rerun

- verify-handoff --actor validator: cinco escenarios aprobados en dee66b4c80200645eaf0cc346b1eebaba7a25d26; gate estático y estándar reutilizados.
- Gate estándar con resultado baseline: BoardTest.test_TECH_the_planner_launched_again_shows_on_the_plan también falla en la base.
- check-delta: revisión 4ea306586a79a1b8ca25b87ffe513205e66d6e481f7f9f9fa53e9d3a99763e46. check-tests: 12 pruebas nombradas, sin problemas.

## Notes

- La revisión visual de los estados afectados queda para el validador visual. No se inspeccionaron imágenes.
- La actualización de base introduce código de creación local y controles de acceso en el portal; el cambio compartido de esta reparación añade configuración al fixture y cobertura de navegador, sin nueva superficie de seguridad para la conversación. Los cambios de docs/specs provienen de develop, no de la implementación de esta feature. No hay verificaciones manuales declaradas.
