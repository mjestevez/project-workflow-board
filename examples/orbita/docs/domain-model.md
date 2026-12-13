# Modelo de dominio

## Conceptos principales

- **Sesión:** periodo de concentración fijo de 25 minutos.
- **Temporizador:** cuenta atrás circular que mide una sesión y expone el tiempo restante.
- **Estado del temporizador:** condición actual que determina qué ocurre al usar sus controles.

## Relaciones

Una sesión se mide con un temporizador. El temporizador mantiene el tiempo restante y su estado durante el ciclo de vida de esa sesión.

## Estados y ciclo de vida

- **Listo:** muestra 25:00 antes de comenzar o después de reiniciar.
- **En marcha:** cuenta atrás activa. Iniciar pasa de Listo a En marcha.
- **Pausado:** conserva el tiempo restante sin descontarlo. Pausar pasa de En marcha a Pausado; Continuar lo devuelve a En marcha.
- **Completado:** al llegar a cero, la cuenta se detiene y se muestra «Sesión completada». Reiniciar devuelve el temporizador a Listo (25:00).

Reiniciar desde cualquier estado devuelve el temporizador a Listo. No se definió otro comportamiento para los controles que no sean aplicables al estado actual.

## Escenarios importantes

1. Listo → Iniciar → En marcha.
2. En marcha → Pausar → Pausado → Continuar → En marcha.
3. En marcha → cero → Completado.
4. Cualquier estado → Reiniciar → Listo (25:00).

## Casos límite

- El temporizador debe detenerse al llegar a cero y no contar hacia valores negativos.
- La duración es fija en 25 minutos; cambiarla no forma parte del MVP.
- La respuesta a controles repetidos o no aplicables no se acordó y se deja como supuesto para implementación.
