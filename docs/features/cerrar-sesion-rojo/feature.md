# Cerrar sesión en rojo en la navegación del portal

- Id: `cerrar-sesion-rojo`

## Resumen

Mostrar el botón Cerrar sesión de la navegación del portal en rojo para diferenciarlo de las pestañas.

## Motivación

El propietario del portal pidió el botón de cerrar sesión en rojo para diferenciarlo de las otras pestañas (petición en sesión, 2026-12-12).

## Alcance acordado

- En la navegación del portal, el botón Cerrar sesión muestra el texto y el icono en el rojo del portal (`#ff7890`, el mismo que Borrar proyecto), distinto de las pestañas.
- Al pasar el ratón o con el foco conserva el rojo con un fondo rojo tenue, sin parecerse a la pestaña activa (cian).
- Conserva forma, tamaño y posición actuales, también en el diseño estrecho en que la navegación ocupa varias líneas.
- El texto mantiene un contraste WCAG AA sobre el fondo oscuro.
- Queda fuera cambiar el comportamiento del botón, pedir confirmación al cerrar sesión o modificar el resto de la navegación.

## Impacto en las specs

OPE-003 (escenario Cierre de sesión): solo cambia el aspecto del botón; el comportamiento se mantiene.

## Delta

## Acceptance Criteria
