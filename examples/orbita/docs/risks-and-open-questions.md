# Riesgos y preguntas abiertas

## Bloqueantes para la siguiente fase

Ninguno identificado: el alcance y las reglas esenciales del temporizador están acordados.

## Preguntas para la implementación

- Definir cómo responden los controles cuando se pulsan repetidamente o no corresponden al estado actual, manteniendo las reglas acordadas.
- Elegir detalles de presentación y accesibilidad que no alteren los requisitos de interfaz ni el alcance.

## Posterior / fuera del MVP

No se ha acordado ampliar el producto con otras duraciones, cuentas, sonido, persistencia ni otras funciones.

## Supuestos

- La sesión dura siempre 25 minutos y la interfaz está en español.
- Reiniciar permite empezar una nueva sesión tras completar; el estado completado conserva 00:00 hasta reiniciar.
- El diseño adaptable cubre móvil y escritorio; no se especificaron tamaños ni navegadores concretos.
- No se proporcionaron referencias visuales existentes. Los requisitos visuales acordados son fondo azul noche, aro turquesa y una pequeña luna orbital.
- No se especificaron necesidades de accesibilidad concretas; deben respetarse prácticas accesibles durante la implementación sin convertirlas aquí en requisitos adicionales no acordados.

## Riesgos

- Si la actualización de la cuenta atrás depende de intervalos de ejecución imprecisos, el tiempo mostrado podría desviarse; validar el comportamiento real al implementar.
- La legibilidad del contraste y de los controles puede variar entre pantallas; revisar en móvil y escritorio.

## Tareas de investigación

Ninguna necesaria para cerrar este brief. La validación funcional y adaptable queda para la fase de implementación.
