# Resumen de construcción

## Problema

Estudiantes que quieren concentrarse durante un periodo breve necesitan una forma clara de medir una sesión de 25 minutos.

## Solución actual / sistema existente

No se describió una solución actual. Órbita se define como una web nueva y el repositorio no contiene referencias de producto existentes.

## Usuarios objetivo

Estudiantes que desean concentrarse durante una sesión de 25 minutos. No se acordaron perfiles adicionales.

## Objetivos

- Permitir iniciar, pausar, continuar y reiniciar una cuenta atrás de 25 minutos.
- Comunicar el tiempo restante y mostrar «Sesión completada» al llegar a cero.
- Ofrecer una interfaz adaptable a móvil y escritorio.

## Fuera de alcance

Cuentas, sonido, persistencia, duraciones configurables y cualquier funcionalidad distinta del temporizador acordado.

## Alcance del MVP

Una web en español con un temporizador circular y los controles **Iniciar**, **Pausar**, **Continuar** y **Reiniciar**. Iniciar comienza en 25:00; Pausar congela la cuenta atrás; Continuar la reanuda; Reiniciar vuelve a 25:00. Al llegar a cero, el temporizador se detiene y muestra «Sesión completada»; para repetir la sesión se usa Reiniciar.

La implementación prevista usa HTML, CSS y JavaScript sin dependencias. Requisitos de interfaz: fondo azul noche, aro turquesa y una pequeña luna orbital; diseño adaptable a móvil y escritorio. No hay referencias visuales existentes en el repositorio. Se registran únicamente estos requisitos y referencias existentes, sin producir conceptos visuales ni inventario visual.

## Plan de validación

Comprobar manualmente los controles y las transiciones descritas, incluido el comportamiento al llegar a cero, y revisar la presentación en móvil y escritorio. Esta es una guía de validación futura, no una prueba ejecutada en este paso.

## Criterios de éxito

- La cuenta atrás inicia en 25:00, se pausa sin avanzar y continúa desde el tiempo restante.
- Reiniciar devuelve el temporizador a 25:00.
- Al llegar a cero, la cuenta se detiene y aparece «Sesión completada».
- Los controles y el tiempo se pueden usar en móvil y escritorio.

## Notas

El proyecto y estos documentos están en español. Los detalles no acordados se mantienen como supuestos explícitos en `docs/risks-and-open-questions.md`.
