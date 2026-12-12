# Crear proyectos locales sin remoto

- Id: `crear-proyectos-locales-sin-remoto`

## Resumen

Permitir crear desde el portal un proyecto nuevo en una carpeta local, inicializarlo como repositorio Git sin remoto y prepararlo para abrirlo en el tablero.

## Motivación

Poder empezar proyectos desde el portal aunque no exista un repositorio remoto, manteniendo el aislamiento y control de cambios Git que usa el tablero.

## Alcance acordado

- Desde el portal, la persona crea un proyecto nuevo e indica su nombre.
- El portal crea la carpeta del proyecto en el almacenamiento configurado, inicializa un repositorio Git local y crea un commit inicial con un archivo mínimo.
- El proyecto se muestra en el catálogo sin URL de remoto ni acciones que requieran uno.
- La persona puede abrir el proyecto con el flujo habitual de selección de rama, ejecutor y workflow, usando la rama local inicial.
- Los cambios de trabajo siguen usando el aislamiento y el control Git del tablero; no se configura ni se presupone un remoto.

## Impacto

Modificar OPE-002 para admitir proyectos locales sin remoto; añadir requisito para crear y mostrar proyectos locales en el portal.
