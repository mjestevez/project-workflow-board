# Sesión persistente del portal

- Id: `sesion-persistente-portal`

## Resumen

Iniciar sesión en el portal con una única cuenta y volver a abrir el navegador con la sesión iniciada.

## Motivación

El propietario del portal solicitó conservar el acceso entre aperturas del navegador y administrar la única cuenta desde la máquina donde se instala el servicio.

## Alcance acordado

- El portal con autenticación muestra una pantalla propia de inicio de sesión. Si las credenciales son incorrectas, muestra un error y permite volver a intentarlo.
- La sesión se conserva automáticamente al cerrar y volver a abrir el navegador. El menú del portal permite cerrar sesión y volver a la pantalla de acceso.
- El portal admite una única cuenta, configurada en la máquina al instalarlo. Cualquier cambio de credenciales se hace directamente en esa máquina.
- La interfaz carece de registro, recuperación de contraseña y gestión de cuentas.
- El acceso privado por subred queda fuera del alcance.

## Resumen para el cliente

- Abres el portal e inicias sesión con tu cuenta en una pantalla del propio portal. Si te equivocas al escribir las credenciales, puedes volver a intentarlo.
- Puedes cerrar y reabrir el mismo navegador y seguir entrando durante los 30 días posteriores al inicio de sesión.
- Puedes cerrar sesión desde el portal. Si cierras sesión, vence el plazo o cambias las credenciales en la máquina, tendrás que volver a iniciar sesión.
- La única cuenta se configura al instalar el portal y se cambia desde la máquina donde está instalado. La pantalla de acceso solo ofrece iniciar sesión.

## Permisos

- El titular de la cuenta configurada puede entrar en el portal y cerrar la sesión activa de su navegador.
- Quien administra la máquina configura y modifica las credenciales del portal en esa máquina.

## Fuera de alcance

- Alta de usuarios, recuperación de contraseñas y gestión de la cuenta desde el portal.
- Cambios al acceso privado por subred, al arranque local del tablero o a la conexión de ejecutores desde Agentes.

## Delta

### `docs/specs/operacion-local-y-remota.md`

#### Modified

##### OPE-003 — Acceso al portal

> Change: El portal con autenticación usa una pantalla de acceso y una sesión persistente para la cuenta configurada en la máquina.

El portal con autenticación protege el panel, las operaciones y los tableros que sirve. Admite una única cuenta configurada en la máquina al instalarlo, cuyas credenciales se modifican desde esa máquina. La pantalla de acceso solo permite iniciar sesión.

- **Scenario: Acceso al portal**
  - Dada una persona sin sesión válida en el portal con autenticación,
  - cuando abre el panel,
  - entonces el portal muestra su pantalla de inicio de sesión con campos de usuario y contraseña.
- **Scenario: Inicio de sesión válido**
  - Dada la pantalla de acceso del portal,
  - cuando la persona envía las credenciales de la única cuenta configurada,
  - entonces el portal inicia la sesión y abre el panel.
- **Scenario: Credenciales incorrectas**
  - Dada una persona sin sesión válida,
  - cuando envía credenciales incorrectas,
  - entonces el portal muestra un error que no revela qué dato era incorrecto, permite volver a intentarlo y mantiene el acceso protegido.
- **Scenario: Límite de intentos**
  - Dados varios intentos fallidos desde el mismo origen hasta alcanzar el límite vigente,
  - cuando se intenta iniciar sesión durante la espera,
  - entonces el portal indica que hay que esperar antes de volver a probar y no inicia una sesión.
- **Scenario: Reapertura del navegador**
  - Dada una sesión iniciada hace menos de 30 días y todavía válida,
  - cuando la persona cierra y vuelve a abrir el mismo navegador y entra en el portal,
  - entonces accede sin volver a introducir las credenciales.
- **Scenario: Sesión caducada**
  - Dada una sesión cuyo inicio se produjo hace 30 días o más,
  - cuando la persona intenta acceder al panel,
  - entonces el portal pide iniciar sesión de nuevo.
- **Scenario: Cierre de sesión**
  - Dada una sesión activa,
  - cuando la persona usa Cerrar sesión en la navegación del portal,
  - entonces el portal invalida la sesión y vuelve a la pantalla de acceso. Volver a solicitar una página u operación protegida con esa sesión no concede acceso.
- **Scenario: Cambio de credenciales en la máquina**
  - Dada una sesión abierta con las credenciales anteriores,
  - cuando el portal pasa a utilizar las nuevas credenciales configuradas en la máquina,
  - entonces la sesión anterior pierde acceso y las nuevas credenciales permiten volver a entrar.
- **Scenario: Protección de operaciones y tableros**
  - Dada una petición al portal sin sesión válida,
  - cuando solicita una operación protegida o intenta acceder directamente a un tablero servido por el portal,
  - entonces el portal no entrega datos protegidos ni ejecuta operaciones protegidas.

## Acceptance Criteria

- [ ] Pasan los escenarios de OPE-003 y la comprobación de regresión del acceso privado por subred.
- [ ] El portal rechaza los envíos de inicio y cierre de sesión desde un origen ajeno al portal. Las peticiones de escritura existentes conservan la protección de origen.
- [ ] En HTTPS, el navegador conserva un identificador de sesión que solo envía por una conexión segura y que resulta inaccesible a los scripts de la página. Las credenciales de la cuenta no se guardan como datos de sesión del navegador.
- [ ] El formulario y la acción de cierre de sesión tienen etiquetas visibles y permiten operar por teclado con foco visible. Los estados de error se explican con texto.
- [ ] La validación visual revisa los estados indicados y la evidencia de las comprobaciones queda registrada. Se cubren los riesgos con pruebas reproducibles según el plan y pasa la verificación habitual del repositorio.

## Visual states

- `acceso/inicial` — Pantalla de entrada al portal, también visible tras cerrar sesión o al volver con una sesión caducada.
- `acceso/credenciales-incorrectas` — El formulario muestra el error y deja volver a intentarlo.
- `acceso/espera` — La pantalla explica que se ha alcanzado el límite temporal de intentos.
- `portal/instancias-con-sesion` — Navegación del portal con la acción Cerrar sesión en el panel de instancias.
- `portal/agentes-con-sesion` — La misma acción disponible al navegar a Agentes.

## Verification risks

- `autenticacion-portal` — Abrir el panel sin sesión y enviar el formulario con credenciales correctas e incorrectas usando una cuenta de prueba. Verificar el formulario, el error, el acceso con sesión y el límite temporal vigente tras fallos repetidos.
- `persistencia-y-caducidad` — Abrir el panel tras volver a usar el mismo perfil del navegador con una sesión emitida para la cuenta de prueba. Comprobar el acceso antes de 30 días y la vuelta a la pantalla de acceso a partir de ese límite con un tiempo controlado.
- `revocacion` — Después de iniciar sesión, usar Cerrar sesión y volver a solicitar el panel con la sesión anterior. Repetir tras aplicar un cambio de credenciales en la máquina. En ambos casos se exige otra sesión.
- `superficie-protegida` — Solicitar directamente un tablero, sus datos y una operación del portal con y sin una sesión válida. Verificar que la sesión ausente, caducada o revocada no entrega datos ni produce cambios.
- `limites-de-la-sesion` — Revisar en HTTPS los atributos de la sesión entregada al navegador y probar envíos a las acciones de acceso y salida desde un origen ajeno. Confirmar que no se entregan credenciales como datos de sesión y que los envíos ajenos no cambian la sesión.
- `regresion-subred` — Ejercitar el modo de acceso por subred con peticiones desde fuentes admitidas y no admitidas y un origen de escritura ajeno. Verificar que conserva el comportamiento actual.
