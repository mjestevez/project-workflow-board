# Animar las conexiones del grafo cuando no haya agentes trabajando

- Id: `animacion-grafo-en-reposo`

## Resumen

Animar lentamente todas las líneas que conectan los nodos del grafo mientras el tablero esté abierto y ningún agente trabaje.

## Motivación

La persona que consulta el tablero cuando no hay agentes trabajando quiere que el grafo mantenga una animación sutil, para que el estado de reposo se perciba visualmente. Idea propuesta por la persona usuaria.

## Alcance acordado

- Cuando el tablero esté abierto y ningún agente esté trabajando, animar todas las líneas que conectan los nodos del grafo a un ritmo más lento que la animación normal.
- Mantener la animación mientras no haya agentes trabajando, incluso si hay tareas pausadas o en cola.
- Detener la animación de reposo cuando un agente empiece a trabajar.
- Respetar la preferencia del sistema por movimiento reducido y el diseño existente del tablero.
- Aplicar el cambio al grafo del tablero; no modificar el funcionamiento de las tareas ni las conexiones del portal.

## Impacto

Nuevos requisitos en ejecución-y-revisión para el estado visual de reposo del grafo.
