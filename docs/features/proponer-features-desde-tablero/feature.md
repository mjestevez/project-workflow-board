# Proponer features desde el tablero

- Id: `proponer-features-desde-tablero`

## Resumen

Iniciar y completar una propuesta de feature desde el tablero de un proyecto mediante una conversación con el operador.

## Motivación

La persona mantenedora quiere registrar nuevas ideas desde el mismo tablero donde consulta y gestiona las propuestas. La propuesta fue acordada con el usuario.

## Alcance acordado

- Mostrar un botón `+` al final de Propuestas, también cuando la lista esté vacía.
- Al pulsarlo, abrir una conversación nueva con el operador, invocar `feature-propose` para el proyecto abierto y pedir que la persona describa su idea.
- Cuando el operador pida una decisión, mostrar las opciones como botones al igual que en las tarjetas de features y permitir también una respuesta de texto libre.
- Presentar el alcance acordado y pedir confirmación. Tras confirmarlo, registrar la feature como borrador y mostrarla en Propuestas. Si la persona cancela, descartar la propuesta sin crear el borrador.

## Impacto

Nuevos requisitos en Contrato y admisión y Ejecución y revisión. Cambian la lista de Propuestas del proyecto y la conversación del operador.

## Delta

## Acceptance Criteria
