# Visual review

- Verdict: accept

- Verified: VIS-1 | Candidato dc76fe8. Tras regenerar los dumps (12 dumps JSON, 16 capturas) y ejecutar verify-handoff --actor visual, `check-visual cerrar-sesion-rojo --stage implementation` devuelve findings [] (antes informaba «missing portal.navegacion, portal.navegacion.tableros, portal.navegacion.agentes»). Cada dump de reposo, hover-foco y estrecho (960, 320, 1440, 390) lista, en orden, portal.navegacion, portal.navegacion.tableros, portal.navegacion.agentes y portal.navegacion.cerrar-sesion, todos con truncated false. La pestaña activa conserva aria-current (board-server.py page(): aria-current sigue tras data-testid) y se ve resaltada en cian en las capturas.

# Revisión visual — cerrar-sesion-rojo

Candidato dc76fe8152258ddd6fcd1e81caeb6cf58f750532. Dumps y capturas en docs/features/cerrar-sesion-rojo/screenshots/ (12 dumps JSON: reposo, hover-foco y estrecho en default 960, stress 320, desktop 1440 y narrow 390; hover-foco además con capturas -foco).

## Checks

1. Estructura: pasa. `check-visual --stage implementation` sin hallazgos. Los cuatro data-id (portal.navegacion, .tableros, .agentes, .cerrar-sesion) están en todos los dumps y en ese orden; copy «Tableros», «Agentes», «Cerrar sesión» igual que el prototipo, con Cerrar sesión al final de la navegación.
2. Integridad: pasa. Sin solapes, recortes ni elementos fuera de pantalla; truncated false en todos. El botón mide 152,9x40,5 en 960 y 1440 y 115,6x38,5 en 390 y 320, idéntico al review anterior: ni forma ni posición cambian (a continuación de Agentes; en estrecho, en la línea de la navegación).
3. Legibilidad: pasa. En las capturas (reposo, hover-foco, hover-foco-foco a 960; reposo y hover-foco-foco a 320) el texto e icono rojo #ff7890 sobre fondo oscuro tienen contraste muy superior a 4,5:1; el contorno rojo tenue es visible y distinto de la pestaña Tableros en cian; hover muestra contorno rojo pleno con resplandor suave; el foco de teclado conserva el anillo cian global.
4. Coverage: pasa. Los tres frames existen y se alcanzan con dump default y stress, más desktop y narrow.
5. Diseño aprobado: sin cambios visuales respecto a la versión aprobada. La reparación h-5 solo añadió data-testid; el botón sigue rojo como Cerrar tablero, con la misma forma y posición.

## Hallazgos bloqueantes

Ninguno. VIS-1 queda cerrado: el check ya no informa data-id ausentes.

## Sugerencias

- En 430 px o menos el botón Cerrar sesión se ve con letra más grande (16 px) que las pestañas (12 px): `.nav-logout { font: inherit }` posterior a la media query anula `.nav-item { font-size: 12px }`. Es anterior a esta feature y el diseño aprobado conserva tamaño y forma, así que no bloquea.
- `check-visual` avisa de 16 capturas frente al máximo de 8 para revisión; solo se miraron 5 distintas (las capturas de estrecho coinciden byte a byte con las de reposo).

## Entorno

Playwright no está en /usr/bin/python3: se usan las wheels descomprimidas en /tmp/visual-pw-cerrar/site (PYTHONPATH) y el Chromium ya instalado vía PORTAL_CHROMIUM, como ya registrado con decide --kind install. Sin nuevas instalaciones ni desviaciones.

## Earlier Rounds

Round 1 — polish: VIS-1 (faltaban data-id portal.navegacion, portal.navegacion.tableros y portal.navegacion.agentes en los dumps).
