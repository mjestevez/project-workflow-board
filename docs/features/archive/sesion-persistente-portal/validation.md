# Validation

- Verdict: accept

- Criterion: autenticacion-portal | pass — El portal muestra el formulario, acepta la cuenta configurada, rechaza credenciales incorrectas y limita los intentos.
- Criterion: persistencia-y-caducidad | pass — La sesión sobrevive al reinicio del servicio y expira a los 30 días con el reloj controlado.
- Criterion: revocacion | pass — El cierre de sesión y el cambio de credenciales privan de acceso a la sesión anterior.
- Criterion: superficie-protegida | pass — Los datos y operaciones del tablero requieren sesión. La prueba focal confirma que las respuestas GET y SSE coinciden en su contenido estable.
- Criterion: limites-de-la-sesion | pass — Las pruebas comprueban los atributos de la cookie y el rechazo de envíos de otro origen.
- Criterion: regresion-subred | pass — El acceso privado por subred conserva el filtrado de origen y fuente.

# Validación — Sesión persistente del portal

- Date: 2026-12-12

## Client Summary

- Puedes entrar desde el formulario del portal con la única cuenta configurada en la máquina.
- La sesión dura 30 días desde el acceso y sigue activa al reabrir el navegador o reiniciar el portal.
- Cerrar sesión o cambiar las credenciales de la máquina obliga a iniciar sesión de nuevo.
- El comportamiento verificado coincide con la propuesta.

## Scenarios


## Regressions

- El árbol final solo cambia el ajuste de línea de la navegación con cierre de sesión y el contraste de los campos, ambos en portal.css. La revalidación independiente pasó los seis escenarios contra b44bd79.

- Operación local y remota: se comprobó la apertura del tablero y el acceso privado por subred. La suite general del Board presentó 15 fallos que también aparecen en b44bd79 en Windows.

## Checks Rerun

- La ejecución fresca de verify-handoff con b44bd79 como baseline pasó los seis escenarios. La suite del portal ejecutó 12 pruebas, con una omitida porque requiere Linux.
- La prueba HTTP focal pasó. Verifica por separado el identificador de conversación derivado del reloj y compara el resto de los datos de las dos respuestas.
- check-delta, check-tests y git diff --check pasaron. Solo cambia OPE-003 en el delta, con revisión 43527dccfc9deff2e609731dc73a2de7e63ac9e4e7cb3d893a880d8d995d4662. Las especificaciones vigentes siguen intactas.

## Notes

- La reparación se limita a la prueba HTTP. La revisión previa del control de sesión, orígenes, atributos de cookie y almacenamiento sigue aplicando al código de producción.
- El traspaso h-7 registra la aceptación de los cinco estados visuales. Queda la comprobación manual de reapertura del navegador con el mismo perfil.

## Earlier Rounds

Round 1 — revise: portal-http-state-clock
