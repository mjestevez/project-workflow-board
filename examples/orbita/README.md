# Órbita

Temporizador de concentración de 25 minutos creado en la [demo de Workflow Board](../../README.md#demo-de-workflow-board). La aplicación funciona en el navegador con HTML, CSS y JavaScript, sin instalar dependencias.

![Órbita lista para iniciar una sesión](docs/features/archive/temporizador-25-minutos/screenshots/01-temporizador-listo-desktop.png)

## Probar la aplicación

Abre [index.html](index.html) desde tu copia local o ejecuta este comando desde la carpeta `examples/orbita` y visita [localhost:8000](http://127.0.0.1:8000/).

```bash
python3 -m http.server 8000 --bind 127.0.0.1
```

Pulsa **Iniciar**, espera unos segundos y pulsa **Pausar**. El tiempo debe quedar fijo. **Continuar** reanuda la cuenta y **Reiniciar** vuelve a 25:00. Al llegar a cero aparece «Sesión completada».

## Recorrer el trabajo del tablero

1. El [brief](docs/build-brief.md) recoge el objetivo y el alcance de la primera versión.
2. La [propuesta](docs/features/archive/temporizador-25-minutos/feature.md), el [prototipo interactivo](docs/features/archive/temporizador-25-minutos/prototype/prototype.html) y el [plan](docs/features/archive/temporizador-25-minutos/plan.md) muestran qué se aprobó antes de implementar.
3. La [validación funcional](docs/features/archive/temporizador-25-minutos/validation.md) y la [revisión visual](docs/features/archive/temporizador-25-minutos/visual-review.md) documentan el resultado. Abre la [galería de capturas](docs/features/archive/temporizador-25-minutos/screenshots/captures.html) en local para comparar los cuatro estados en distintos tamaños.
4. La [especificación](docs/specs/temporizador.md) recoge el comportamiento final. La tarea ya figura como `done` en el [índice](docs/features/feature_list.json).

Para continuar el proyecto en tu propio tablero, copia el contenido de esta carpeta, incluidos los archivos ocultos, a la raíz de un repositorio Git independiente. Registra el proyecto con el flujo `feature-flow` y crea una propuesta nueva. Los identificadores de commits en los informes corresponden al repositorio original de la demo.

## Ejecutar las pruebas

Desde esta carpeta, con Python 3.9 o posterior y Bash, ejecuta los siguientes comandos. Las seis pruebas de Chromium controlan el reloj para comprobar el final de la sesión sin esperar 25 minutos.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install playwright
.venv/bin/python -m playwright install chromium
./init.sh
```
