# Build brief del Workflow Board

## Problema y usuarios

Las personas que mantienen un repositorio necesitan seguir el trabajo de los agentes, encontrar la evidencia de cada etapa y decidir cuándo un cambio puede avanzar. Cuando trabajan solo desde las sesiones de agente y Git, deben reconstruir el estado entre conversaciones y ramas.

El usuario principal es la persona mantenedora del repositorio. También usan el Board quienes definen flujos reutilizables y quienes administran el servidor personal. Project Workflow es una integración de referencia. El manifiesto permite conectar otros flujos compatibles.

## Flujo principal

1. Abrir un repositorio con un ejecutor autenticado y un manifiesto compatible.
2. Seleccionar o encolar un elemento admitido por el flujo. El Board ejecuta sus etapas en un checkout propio y muestra actividad y evidencia.
3. Revisar la evidencia en la puerta que corresponda. Aprobar o pedir cambios sin abandonar el tablero.
4. Cerrar el elemento conforme al manifiesto y comprobar la entrega en Git según la política configurada.

El flujo se puede operar en local o desde el portal personal. El portal registra repositorios y abre cada proyecto con su rama, ejecutor y workflow. En modo servidor la ejecución tiene lugar en el host del servicio.

## Límites

El flujo decide qué trabajo admite, qué roles intervienen, cómo valida y cuándo se integra. El Board ofrece seguimiento, operación e intervención humana sobre ese proceso. El alcance actual corresponde a repositorios de confianza y un servidor de uso personal. Las prioridades de evolución quedan abiertas.

## Validación

Con un repositorio de prueba y Project Workflow, ejecutar un elemento hasta su cierre con aprobación manual. Verificar que la actividad y los resultados aparecen en su tarjeta, que una solicitud de cambios permite volver a revisar y que el commit integrado coincide con el trabajo aprobado. Confirmar que el push solo se realiza cuando la política lo habilita. Las suites del repositorio simulan las sesiones del agente y ejercitan la integración con Git y el portal.

Consultar el [modelo de dominio](domain-model.md), las [decisiones abiertas](risks-and-open-questions.md) y el [diseño](../DESIGN.md).
