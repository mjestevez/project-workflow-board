# Restaurar el scroll interno de la conversación de propuesta

- Id: `restaurar-scroll-conversacion-propuesta`

## Resumen

Corregir la regresión para que el historial de la conversación se desplace dentro de su propia área y la caja de chat y sus botones permanezcan abajo, fuera del scroll.

## Motivación

La conversación de propuesta debe permitir consultar su contenido sin que la caja de chat ni sus botones se desplacen junto con el historial. Ese comportamiento ya está definido en EJE-004 y en la feature archivada, pero actualmente no funciona.

## Alcance acordado

- Hacer que el historial de la conversación de propuesta se desplace dentro de un área propia cuando su contenido exceda el espacio disponible.
- Mantener la caja de chat y sus botones en la parte inferior del panel, visibles y fuera del área desplazable.
- Conservar este comportamiento en los estados de inicio, decisión, confirmación y error de la conversación.
- Mantener utilizables el historial y los controles en pantallas estrechas y con texto ampliado.
- No cambiar el flujo, los mensajes ni las acciones de la propuesta.

## Impacto

Corregir la implementación para que cumpla EJE-004, sin modificar el requisito funcional existente.
