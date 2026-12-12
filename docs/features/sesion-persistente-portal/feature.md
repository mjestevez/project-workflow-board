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

## Impacto en las especificaciones

Actualiza OPE-003 (Acceso al portal), en Operación local y remota.

## Delta

## Acceptance Criteria
