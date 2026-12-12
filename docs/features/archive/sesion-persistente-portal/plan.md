# Plan — Sesión persistente del portal

## Repository Research

### Files Inspected

- `plugins/feature-board/skills/feature-board/scripts/board-server.py` — `main` configura un origen HTTPS por alias, la contraseña, la red privada y los proxies. `handler` aplica acceso y origen antes de despachar el panel, Agentes y los tableros servidos. `Throttle` usa reloj monotónico y dirección del cliente.
- `plugins/feature-board/skills/feature-board/assets/portal.css` — navegación, formularios, foco y reglas adaptativas a 760 y 430 px.
- `scripts/test_board_server.py` — `RemoteBoardTest` levanta el servidor real en loopback, prueba el proxy de tableros, las operaciones de Agentes, el límite de intentos y la red privada.
- `init.sh`, `ENVIRONMENT.md` — el gate ejecuta las suites de Board y portal. Las pruebas usan datos temporales y Git en local.
- `README.md`, `DESIGN.md`, `prototype/prototype.html` — instalación con datos de servicio y entorno privado, identidad visual y cinco estados a reproducir.

### Existing Patterns To Follow

- Python estándar y HTML de servidor. Reutilizar `page`, `reply`, el límite de cuerpo, la comparación de credenciales en tiempo constante y los controles de Host, Origin y proxy.
- Usar las pruebas HTTP persistentes existentes para cubrir los puntos de entrada y sus respuestas observables.

### Current Gaps

- La autenticación Basic emite un reto del navegador por cada acceso sin credenciales. El portal carece de formulario y almacenamiento de sesiones.
- El proyecto carece de un comando de capturas con navegador. Playwright no está instalado en el entorno inspeccionado.

## Technical Approach

- Mantener `WORKFLOW_BOARD_PASSWORD` y la política actual de instalación. Leer opcionalmente `WORKFLOW_BOARD_USER` desde el mismo entorno, con `board` por defecto. Retirar ambos valores del entorno antes de lanzar procesos de trabajo. Cambiar credenciales aplicando la configuración del servicio y reiniciándolo.
- Crear el almacén de sesiones de SQLite de la biblioteca estándar bajo el directorio de datos, con acceso limitado a la cuenta del servicio. Guardar solo la huella de cada identificador aleatorio y su vencimiento absoluto. Abrir conexiones por operación, usar transacciones y retirar sesiones vencidas. Mantener el estado entre reinicios ordinarios.
- Asociar el almacén a la credencial activa con un verificador derivado con sal usando `hashlib.scrypt` al arrancar. Si cambia, actualizar el verificador y borrar las sesiones en la misma transacción, de modo que restaurar una contraseña anterior no reactive sesiones. La revocación por salida elimina solo la sesión presentada. Inyectar un reloj en las pruebas para reproducir el límite exacto.
- Usar una cookie opaca de host, con prefijo `__Host-`, `Path=/`, `Secure`, `HttpOnly`, `SameSite=Lax` y `Max-Age=2592000`. La caducidad en el servidor manda aunque el cliente reenvíe una cookie vieja. Emitir una nueva tras un acceso válido y retirarla en la salida. No interpolar ni registrar credenciales ni identificadores.
- En `dispatch`, validar Host y el Origin exacto de POST antes de efectos. En modo autenticado, exponer únicamente el formulario y su envío sin sesión. La navegación a una página protegida lleva al acceso y las operaciones o peticiones de API sin sesión reciben una denegación sin invocar el catálogo ni el backend. Usar destinos internos fijos. Retirar el reto Basic.
- Aplicar el límite de intentos al envío de credenciales. Conservar dirección de cliente, espera y `Retry-After`. Hacer la contabilización de intentos segura ante peticiones simultáneas. Emitir el mismo error para usuario o contraseña incorrectos y renderizarlo sin reflejar el contenido del formulario.
- Mantener la rama de red privada anterior, su validación por IP directa y su control de Origin. No habilitar en esa rama ni el almacén ni los controles del formulario o de salida. Preservar el aislamiento del proxy y el uso de su propio token hacia los tableros.

## Expected File Changes

- `plugins/feature-board/skills/feature-board/scripts/board-server.py` y `plugins/feature-board/skills/feature-board/assets/portal.css` — acceso, revocación, protección HTTP e interfaz.
- `scripts/test_board_server.py` — adaptar los clientes de prueba a la sesión y ampliar las comprobaciones de extremo a extremo HTTP.
- `scripts/dump_portal_screens.py` (nuevo) — capturas y geometría de los estados del portal mediante un navegador, contra un servicio temporal local.
- `README.md`, `ENVIRONMENT.md` — operación de la cuenta y reproducción de las capturas.

## Visual Design Impact

- UI involved: yes.
- Design source: `DESIGN.md` y `docs/features/sesion-persistente-portal/prototype/prototype.html`.
- Acceso inicial, credenciales incorrectas y espera. Orden fijo de título, aviso cuando corresponda, Usuario, Contraseña e Iniciar sesión. Copiar textos e IDs del prototipo a `data-testid`, asociar las etiquetas a los campos, conservar el foco visible y anunciar los errores mediante texto.
- Tableros y Agentes con sesión. Conservar enlaces y jerarquía existentes. Añadir Cerrar sesión tras esos enlaces, con el ID del prototipo, como botón de formulario POST.
- Screen dump: `"${PYTHON:-python}" scripts/dump_portal_screens.py sesion-persistente-portal`. El comando usa una cuenta efímera y datos temporales. Llega al acceso inicial por GET, al error con un envío inválido, a la espera con el límite vigente y a Tableros y Agentes con sesión. Documentar un filtro por estado. Generar PNG y JSON con tamaños de 960 px (default) y 320 px (stress), y comprobar navegación alrededor de 430 y 760 px y con texto al 200 %. Limitar las pruebas de confianza TLS al contexto del navegador del fixture. El dump usa Playwright y Chromium como herramientas de revisión, previa aprobación, fuera del gate y del servicio.

## Durable Documentation Impact

- `AGENTS.md` y `CONSTRAINTS.md`: sin cambios de flujo ni reglas generales.
- `ARCHITECTURE.md`: el estado de sesión es interno al portal en el mismo proceso y directorio de datos, sin cambios de capas.
- `ENVIRONMENT.md`: comandos y requisitos del screen dump, fuera de `init.sh`.
- `README.md`: cuenta predeterminada, variables de la máquina y efecto de cambiar credenciales, sesión, espera y salida.

## Implementation Phases

### Phase 1 — Acceso del portal

- [ ] `plugins/feature-board/skills/feature-board/scripts/board-server.py` › `Throttle`, `handler`, `main` — agregar el almacén junto a Throttle, cargar la única cuenta y enrutar sesión, origen, caducidad, rotación y revocación.
- [ ] `plugins/feature-board/skills/feature-board/scripts/board-server.py` › `page`, `dashboard`, `agents_page` y `plugins/feature-board/skills/feature-board/assets/portal.css` › `.navigation`, `.panel`, `.feedback` — implementar los tres estados de acceso y la salida en Tableros y Agentes.
- [ ] `scripts/test_board_server.py` › `RemoteBoardTest` — adaptar el cliente autenticado, cubrir las filas funcionales y conservar la prueba de red privada.
- [ ] `scripts/dump_portal_screens.py` (nuevo junto a `scripts/test_board_server.py`) y `ENVIRONMENT.md` › Verificación — añadir, documentar y probar el comando de capturas de los cinco estados.
- [ ] `README.md` › Modo servidor para uso personal — actualizar configuración y experiencia de entrada y salida.
- Verifies: autenticacion-portal, persistencia-y-caducidad, revocacion, superficie-protegida, limites-de-la-sesion, regresion-subred y controles visuales.
- Done when: el portal completa el acceso y la salida, los recursos protegidos conservan sus límites, y el gate y el comando de capturas pueden reproducir las comprobaciones.

## Verification Plan

| Escenario o criterio | Cómo se verifica | Resultado esperado |
|---|---|---|
| OPE-003 — Acceso al portal | autenticacion-portal, GET / | Formulario sin reto Basic |
| OPE-003 — Inicio de sesión válido | autenticacion-portal, POST y GET | Abre Tableros con sesión |
| OPE-003 — Credenciales incorrectas | autenticacion-portal, respuesta del formulario | Error genérico, mantiene el acceso protegido y admite reintento |
| OPE-003 — Límite de intentos | autenticacion-portal, intentos y reloj controlado | Espera con 429 y liberación al vencer |
| OPE-003 — Reapertura del navegador | persistencia-y-caducidad, reutilización de cookie persistente en nuevo cliente | Abre el panel antes del plazo |
| OPE-003 — Sesión caducada | persistencia-y-caducidad, reloj al límite | Pide acceso al cumplirse 30 días |
| OPE-003 — Cierre de sesión | revocacion, salida y reenvío del identificador | La cookie se retira y el identificador anterior queda revocado |
| OPE-003 — Cambio de credenciales en la máquina | revocacion, reinicio de la instancia de prueba con el mismo directorio | Se revocan las sesiones previas, aun restaurando la clave anterior |
| OPE-003 — Protección de operaciones y tableros | superficie-protegida, portal, Agentes, tablero y API | Solo una sesión válida da acceso a datos y operaciones |
| Protección de origen y datos de sesión | limites-de-la-sesion, POST ajeno y análisis de Set-Cookie | Rechazo sin efectos. Cookie opaca con atributos previstos y sin credenciales |
| Acceso de red privada | regresion-subred, fuentes aceptada y denegada | Se conservan IP, Origin y navegación sin salida |
| Teclado, textos y geometría | Cambio de formulario y navegación: cinco capturas, foco en orden, anchos próximos a 430/760 px y texto al 200 % | Etiquetas y avisos visibles. Las acciones completas caben y se pueden utilizar, sin superposición ni recorte |
| Contraste | Solo si cambian colores o tokens aplicados: medir los avisos de error y espera y sus fondos | Texto normal con al menos 4.5:1 |

- Gate estándar y E2E HTTP: `bash init.sh`, con `FEATURE_FLOW_DIR` si procede. Ejecuta las suites existentes, incluidas las ampliaciones de `RemoteBoardTest`. Termina sin levantar servicios duraderos.

## Evidence To Capture

- Registrar comandos, resultados de las pruebas HTTP, condición del gate y tamaños de las capturas. No guardar datos de sesión, credenciales ni el estado de navegador del fixture.

## Validator Checklist

- [ ] Se comprobaron los escenarios de OPE-003, los criterios de aceptación y la regresión de red privada.
- [ ] La verificación visual cubre los cinco estados y sus acciones con teclado.
- [ ] La evidencia figura en progreso y las specs se reservan al cierre.
