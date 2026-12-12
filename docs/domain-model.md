# Modelo de dominio

| Concepto | Relaciones y reglas |
| --- | --- |
| Proyecto | Repositorio y rama base sobre los que se ejecuta un flujo. El portal guarda un clon por rama y admite un tablero activo por proyecto. |
| Manifiesto | Declara cómo leer el índice del proyecto y las relaciones entre nodos, roles y puertas. Define las condiciones de inicio, cierre y entrega. |
| Elemento | Entrada del índice con identificador estable y posibles dependencias. El estado de la entrada y el estado operativo de la ejecución cumplen funciones distintas. |
| Ejecución | Asocia un elemento con su worktree, la sesión del orquestador, el modo de autonomía y la actividad de sus roles. |
| Cola | Ordena los elementos pendientes y respeta dependencias y plazas disponibles. Una puerta de aprobación o un bloqueo puede liberar una plaza mientras se espera. |
| Puerta | Puede avanzar tras una aprobación, volver a trabajo tras una corrección o resolverse automáticamente si el modo lo permite. |
| Cierre | Aplica el contrato de cierre del flujo. La integración y la publicación dependen de la política configurada. |

El ciclo operativo empieza al admitir el elemento, pasa por ejecución y las puertas del manifiesto, y termina en cierre. Una pausa o un bloqueo puede interrumpir una ejecución y dejarla pendiente de reanudación. Los estados de negocio del elemento los define el workflow.
