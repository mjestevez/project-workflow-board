# Diseño del Workflow Board

La [captura del README](docs/tablero-demo.png) sirve de referencia visual para el tablero. El comportamiento y los estilos vigentes están en [board.html](plugins/feature-board/skills/feature-board/assets/board.html) y [portal.css](plugins/feature-board/skills/feature-board/assets/portal.css).

- **Tablero.** Mostrar el grafo del manifiesto como recorrido de trabajo. Las tarjetas y avatares muestran dónde está cada elemento y qué rol actúa. La revisión debe acercar actividad, resultados y acciones de puerta a la tarjeta correspondiente.
- **Portal.** La navegación separa tableros y agentes. Mostrar primero las instancias activas y mantener a mano las acciones de abrir, configurar y cerrar.
- **Identidad.** Conservar superficies oscuras y acentos de alto contraste. El portal usa cian `#2ef2ff`, ámbar `#ffc53d`, rojo `#ff7890` y verde `#3dff9e`, con Space Grotesk para la interfaz y JetBrains Mono para datos técnicos.
- **Accesibilidad.** Mantener etiquetas en las acciones y acompañar los colores de estado con texto o iconos. Preservar el foco visible, la navegación por teclado y la preferencia por movimiento reducido al cambiar componentes.
