# Entorno de verificación

## Required

- `git` — check: `git --version`
- `python3` >= 3.9 — check: `python3 --version` — platform: linux
- `python3` >= 3.9 — check: `python3 --version` — platform: macos
- `python` >= 3.9 — check: `python --version` — platform: windows
- `bash` — check: `bash --version`

## Optional

- `codex` — check: `codex --version` — Comprobación manual con Codex.
- `claude` — check: `claude --version` — Comprobación manual con Claude Code.
- `opencode` — check: `opencode --version` — Comprobación manual con OpenCode.
- `docker` — check: `docker --version` — Comprobación manual de la gestión de contenedores.

Las suites simulan las sesiones del agente y no necesitan el daemon de Docker.

## Setup

El Board usa la biblioteca estándar de Python. Para las suites, configura `FEATURE_FLOW_DIR` con la ruta absoluta de la skill `feature-flow` compatible. Por defecto `init.sh` busca un checkout hermano de `project-workflow-skills`. Si Python se llama `python` en la shell, ejecuta `PYTHON=python bash init.sh`.

Para la revisión visual del portal, instala Playwright y Chromium en un entorno dedicado. Por ejemplo, en Bash:

```bash
visual_env="$(mktemp -d)"
python -m venv "$visual_env"
source "$visual_env/bin/activate"  # Git Bash en Windows: "$visual_env/Scripts/activate"
export PLAYWRIGHT_BROWSERS_PATH="$visual_env/chromium"
python -m pip install playwright
python -m playwright install chromium
```

La suite móvil requiere además WebKit compatible con Playwright. Ejecuta `"${VISUAL_PYTHON:-python}" scripts/test_portal_mobile.py` para comprobar los recorridos del portal en ambos motores. Con `PORTAL_CAPTURES` apuntando a un directorio temporal se guardan las nueve vistas por motor a 390 y 1440 px. Para usar navegadores compatibles ya instalados, indica sus ejecutables con `PORTAL_WEBKIT` y `PORTAL_CHROMIUM`. Las pruebas simulan las áreas seguras y la reducción de altura con teclado. La emulación sin interfaz de navegador no reproduce el teclado ni la instalación física del sistema.

El **screen dump** se ejecuta con `"${VISUAL_PYTHON:-python}" scripts/dump_portal_screens.py <feature>`. El script es el mismo para todas las features: lo que captura (marcos, pasos para llegar a cada uno y tamaños) está en `docs/features/<feature>/screens.json`, que prepara el implementador para medir la geometría y revisa el validador visual (formato en la cabecera del script). Usa `--frame pantalla/estado --size default` para generar solo una captura. Las capturas y su geometría se guardan en la carpeta `screenshots` de la feature. El comando usa un servicio HTTPS temporal y OpenSSL para su certificado efímero. Puedes indicar el ejecutable con `OPENSSL` y reutilizar un Chromium instalado con `PORTAL_CHROMIUM`. En la VM del tablero el entorno visual ya está instalado en `/opt/workflow-board-visual`, y el servicio exporta `VISUAL_PYTHON` y `PLAYWRIGHT_BROWSERS_PATH`. Para el tablero, `screens.json` puede definir `fixtures` con respuestas simuladas del operador y pasos `fill` y `wait`; el dump arranca un proyecto y servidor aislados mediante los fixtures del tablero. Estas herramientas solo se usan para la revisión visual.

## Services

Las suites utilizan repositorios temporales y levantan el servidor HTTP de prueba en loopback. Para una prueba manual en navegador, usa los comandos del [README](README.md).

## Static checks

- `bash -n init.sh`

## Known Issues

- En Windows, el checkout necesita soporte para enlaces simbólicos para abrir `CLAUDE.md` como enlace. Git puede materializarlo como un archivo con la ruta de destino si `core.symlinks` está desactivado.
- En un sandbox de Windows, Git Bash puede fallar en `NtCreateDirectoryObject` con `0xC0000022`. Ejecuta la verificación en una terminal que permita iniciar Git Bash. Si Bash elimina valores vacíos de la configuración Git inyectada y Git informa de un `GIT_CONFIG_VALUE_0` ausente, ejecuta las suites locales con `GIT_CONFIG_COUNT=0` solo en ese proceso.
- Las suites crean repositorios y usan procesos y sockets locales. Ejecútalas en un entorno que permita estas operaciones. La prueba de pseudoterminal de la suite del portal solo se ejecuta en Linux.

## Evidencia por prueba

Cuando el flujo proporciona `PROJECT_WORKFLOW_GATE_REPORT`, las dos suites de `init.sh` añaden los resultados de unittest al informe JSONL. En los escenarios `mode: gate` usa el nombre completo del método y `environment: python`. Las pruebas de navegador externas al gate requieren su propio comando.

En el tablero, las pruebas de navegación y detalle se ejecutan con `"${VISUAL_PYTHON:-python}" scripts/test_board_mobile.py` y los mismos navegadores que el portal. Para guardar los once estados en ambos motores a 390 y 1440 px, indica una carpeta temporal con `BOARD_CAPTURES`. Los datos de prueba de `screens.json` pueden especificar `features` por identificador y `bot` para el estado inicial de conversación. Cada marco admite `reject` con el nombre de una acción de tarea para simular una respuesta HTTP 409 y pasos `fill_selector` con `value` para rellenar campos por selector.
