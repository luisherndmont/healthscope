# Estado actual (22 de diciembre de 2026)

- Aprendido: por qué un mapa necesita tasas y no defunciones, por qué hubo que pasar de 16 a 14 tramos de edad (hay que auditar la fuente antes de diseñar), cómo se contrasta un denominador con las cifras del propio INE (diferencia < 0,1 %) y qué prueba y qué no prueba un test.
- Errores a recordar: ejecutar `pytest` y `uvicorn` desde la raíz y no desde `backend/`; dar por buena una estructura de datos (16 tramos) sin auditarla antes; confundir «la API refleja lo que calcula mi código» con «la tasa estandarizada es correcta» (falta contrastarla con una fuente externa).
- Pendiente: poder explicar con mis palabras el script de población por comunidad y la consulta de `/mapa` antes de presentar el proyecto; prueba completa desde cero siguiendo el README; contraste externo de la tasa estandarizada y verificación del salto de 1999; revisar la página en otros navegadores; commit, `git tag v1.0` y captura en el README.

## Sesión anterior (24 de noviembre de 2026)

- Aprendido: denominadores (pivot_table + merge con año desplazado + mean(skipna=False)), tabla `poblacion` y vista `tasas_edad` con tasa por 100.000, y carga de la población estándar europea 2013 desde la fuente primaria (Eurostat, Anexo F).
- Errores a recordar: fallos silenciosos por nombres (rename que ignora claves, tilde en un nombre de tabla que hace que to_sql cree otra), DELETE de la tabla equivocada al copiar un bloque, uniones por columnas que no existen en ambas tablas, columna sin agregar en un GROUP BY de SQLite y confundir tamaño de población con estructura de edades.
- Pendiente (cerrado desde entonces): tasa estandarizada, nota de auditoría 56940 en el repo, decisiones nuevas en decisiones.md.
