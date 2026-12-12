# Riesgos y preguntas abiertas

- **Durante la implementación. Compatibilidad.** Al cambiar el Board o un workflow, comprobar juntos el contrato del manifiesto, la CLI y el adaptador del ejecutor. Un cambio incompatible puede impedir abrir el tablero o avanzar una etapa.
- **Durante la implementación. Entrega y recuperación.** Validar cambios que afecten a Git con ramas base que avanzan, elementos concurrentes y reanudaciones. En el portal, borrar un proyecto elimina también el trabajo local pendiente de publicar.
- **Durante la implementación. Operación.** Las sesiones corren con permisos de la cuenta que aloja el Board. Mantener el despliegue personal en repositorios de confianza y reservar a esa cuenta el acceso que necesite. El portal expone el estado de los tableros y ejecutores. Los problemas de cada elemento se investigan desde su actividad y sus logs.
- **Más adelante. Prioridad de producto.** Queda por decidir qué parte del flujo actual será la siguiente en evolucionar. Esta decisión se toma al proponer la primera feature que cambie el producto.
