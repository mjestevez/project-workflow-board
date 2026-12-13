# Diseño del Workflow Board

La [captura del README](docs/tablero-demo.png) sirve de referencia visual para el tablero. El portal, el tablero y el catálogo usan [ui.css](plugins/feature-board/skills/feature-board/assets/ui.css) e [icons.svg](plugins/feature-board/skills/feature-board/assets/icons.svg). Los servidores los incluyen en el HTML, también en el tablero independiente.

- **Tablero.** Mostrar el grafo del manifiesto como recorrido de trabajo. Las tarjetas y avatares muestran dónde está cada elemento y qué rol actúa. La revisión debe acercar actividad, resultados y acciones de puerta a la tarjeta correspondiente.
- **Portal.** La navegación separa tableros y agentes. Mostrar primero las instancias activas y mantener a mano las acciones de abrir, configurar y cerrar.
- **Identidad.** Conserva el fondo oscuro, la cuadrícula y las superficies originales. Concentra el neón en iconos, textos, bordes y conexiones, con el interior de los nodos oscuro. Reserva los tonos apagados para controles inactivos. Usa cian para las acciones disponibles, azul para el operador y violeta para acciones secundarias. El portal usa cian `#2ef2ff`, ámbar `#ffc53d`, rojo `#ff7890` y verde `#3dff9e`, con Space Grotesk para la interfaz y JetBrains Mono para datos técnicos.
- **Accesibilidad.** Mantener etiquetas en las acciones y acompañar los colores de estado con texto o iconos. Preservar el foco visible, la navegación por teclado y la preferencia por movimiento reducido al cambiar componentes.

## Catálogo visual

Desde la raíz, genera el catálogo con el siguiente comando y abre el HTML resultante en el navegador. Funciona sin servidor y usa datos ficticios.

```sh
python3 -B scripts/render_ui_catalog.py > /tmp/workflow-board-ui.html
```

Prueba los botones con el teclado, cambia el estado de una tarea, abre su detalle y alterna entre resumen e historial. El cierre es una simulación. La paleta, las medidas y la lista de iconos se leen de los recursos reales.

| Familia | Piezas compartidas |
|---|---|
| Identidad y navegación | Marca, versión, título, enlaces, `.nav-item`, `.tabs`, `.tab` |
| Distribución | `.shell`, rejillas, `.form-stack`, `.field-grid`, `.actions` |
| Superficies | `.card` para proyectos y agentes, `.chip` para tareas, `.panel` para detalle y operador, `dialog.dialog` para confirmar |
| Acciones | `.action` en cian o con `primary`, `secondary`, `launch`, `operator`, `connect`, `warning` o `danger`. Usar `compact` para la densidad e `.icon` para los símbolos |
| Campos | Etiqueta, entrada, selector, casilla, número y texto multilínea. Los selectores simples usan una flecha CSS en pantallas estrechas o táctiles para que WebKit respete la altura del control |
| Estado y datos | `.badge` para el estado, `.pill` para pares de dato y valor, `.metadata` para información técnica |
| Mensajes | `.feedback`, `.notice`, `.empty` y estados de error |
| Historial y revisión | `.trail`, `.md`, código, imágenes y contenido desplegable |

Antes de crear una variante, comprueba si el catálogo ya cubre la función. Añade los ejemplos nuevos a [docs/ui.html](docs/ui.html) y los estilos reutilizables a `ui.css`. Reserva [portal.css](plugins/feature-board/skills/feature-board/assets/portal.css) para la composición del portal y [board.html](plugins/feature-board/skills/feature-board/assets/board.html) para el grafo, las animaciones de agentes, la cola, el visor de cambios y las demás composiciones del tablero.

Con Playwright y Chromium disponibles, ejecuta `python3 -B scripts/test_ui_browser.py` para comprobar los componentes en móvil y escritorio. Usa la misma carpeta `FEATURE_FLOW_DIR` que `init.sh`.
