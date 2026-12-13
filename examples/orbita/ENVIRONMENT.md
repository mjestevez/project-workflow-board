# Entorno

## Required

- `python3` >= 3.9 — check: `python3 --version`

## Optional

Ninguna herramienta opcional.

## Setup

- `python3 -m venv .venv` — crea un entorno local para las herramientas de validación.
- `.venv/bin/python -m pip install playwright` — instala Playwright localmente en el entorno virtual.
- `.venv/bin/python -m playwright install chromium` — descarga Chromium para las validaciones visuales y funcionales.

## Services

No hay servicios externos. Para uso manual: `python3 -m http.server 8000 --bind 127.0.0.1` desde la raíz y abrir `http://127.0.0.1:8000/`. Las pruebas crean su propio servidor en un puerto libre y lo cierran al terminar.

## Static checks

`./init.sh` ejecuta la suite persistente; también puede ejecutarse con `.venv/bin/python -m unittest tests.test_temporizador`. La suite necesita el Setup anterior.

## Known Issues

Ninguno conocido.
