---
name: Órbita
description: Temporizador de concentración de 25 minutos con una identidad nocturna y una luna orbital.
designAssets:
  sourceOfTruth: [styles.css, index.html]
  generatedConcepts: []
colors:
  primary: '#65ddd0'
  background: '#0b172b'
  text: '#f2f7f8'
  muted: '#a9bdc9'
typography:
  body: system-ui, sans-serif
components:
  timer-ring: SVG circular turquesa con luna orbital
  session-controls: botones HTML nativos
---

# Dirección de diseño

Interfaz serena en español, con fondo azul noche, aro turquesa y una pequeña luna orbital. La página principal es el ejemplo vivo: `python3 -m http.server 8000` y abrir `/`.

## Inventario visual

| Propósito | Implementación y tokens | Variantes y estados | Uso y ejemplo |
|---|---|---|---|
| Comunicar el tiempo restante | `index.html` `.timer` y SVG `.orbit`; `styles.css` `--turquoise`, `--track`; texto HTML superpuesto | Listo, en marcha, pausado y completado; arco y luna reflejan el resto | Vista `/`, `temporizador.sesion.aro` y `temporizador.sesion.tiempo` |
| Controlar la sesión | `index.html` botones nativos `.primary` y `.secondary`; estilos y foco en `styles.css` | Iniciar, Pausar, Continuar; Reiniciar siempre disponible | Vista `/`; teclado y táctil, botones apilados en móvil estrecho |
| Comunicar el estado | `index.html` `#status`, actualizado por `app.js`; texto `--muted` o `--turquoise` | Listo, en marcha, pausado, completado; región anunciada | Vista `/`; «Sesión completada» hasta reiniciar |

## Diseño adaptable y accesibilidad

La columna central se adapta a móvil y escritorio; los botones crecen con el texto y tienen una altura mínima de 52 px. El tiempo es texto accesible, el SVG es decorativo y el foco de teclado tiene un contorno visible. El contenido puede crecer verticalmente con texto ampliado. Los valores canónicos de color, espacio y tipografía viven en `styles.css`.
