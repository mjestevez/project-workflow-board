# Revisión de una guía

1. Usa el título y la ruta de `brief`. Comunica la actividad en el nodo `write` y lanza a `writer` con ambos datos y, si los hay, los comentarios de la revisión.
2. Espera su informe. Ejecuta `brief <id>` y comprueba que `written` sea verdadero. Si falta información, pregunta al usuario y transmite su respuesta al redactor.
3. Devuelve `wait: approval`, `gate: implementation`, un resumen en español y un asunto de commit en inglés con formato `docs: ...`. Si se piden cambios, vuelve al primer paso.
4. El Board registra la aprobación, ejecuta el cierre e integra. No edites el índice ni el registro de progreso.
