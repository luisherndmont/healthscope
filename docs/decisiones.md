# Registro de decisiones

Decisiones de método y de diseño de HealthScope, con su motivo. Reglas de este registro:

- Si una decisión cambia, **no se borra**: se añade una entrada nueva que la sustituye y la antigua se marca como *Sustituida*.
- Las entradas 6–14 se redactaron el 2026-12-01 para recoger decisiones que ya estaban aplicadas en el código. La fecha indicada es la del registro, no la de la decisión.

## Índice

| Nº | Decisión | Estado |
|---|---|---|
| 1 | Interfaz provisional servida por FastAPI | Vigente |
| 2 | Las tasas empiezan en 1981 | Vigente |
| 3 | Denominador: enero *t* y enero *t*+1 | **Sustituida por la 6** |
| 4 | Filtrar la causa por código | Vigente |
| 5 | Población estándar: ESP 2013 | Vigente |
| 6 | Denominador: media de enero *t*, julio *t* y enero *t*+1 | Vigente |
| 7 | Qué filas de la tabla 56940 se usan | Vigente |
| 8 | Tasas por 100.000 habitantes | Vigente |
| 9 | Estandarización directa por edad | Vigente |
| 10 | Tasas calculadas en vistas SQL | Vigente |
| 11 | Cargas repetibles | Vigente |
| 12 | Validación de parámetros con `Literal` | Vigente |
| 13 | Umbral de aviso por pocas defunciones: 20 | Vigente |
| 14 | Se cargan las 105 causas individuales, con su capítulo | Vigente |
| 15 | Tabla territorial independiente, con sus propios tramos de edad | Vigente |
| 16 | Se cargan los 21 territorios, incluido `Extranjero` | Vigente |
| 17 | Catálogo de causas aparte y tabla sin `id` (`WITHOUT ROWID`) | Vigente |
| 18 | Qué se comprueba en el script y qué en el notebook | Vigente |
| 19 | Artículos de PubMed: MeSH, 20 + 20 y copia en SQLite | Vigente |
| 20 | Varias tablas en una transacción, sin `to_sql` | Vigente |
| 21 | Fecha de publicación electrónica y posición en la lista de PubMed | Vigente |
| 22 | Artículos de PubMed para todas las causas: un CSV de consultas MeSH | Vigente |
| 23 | Mapa por comunidades: 14 tramos de edad y geometría de Eurostat | Vigente |
| 24 | Rango inicial de los filtros: 2002–2024 | Vigente |

---

## 1. Interfaz provisional servida por FastAPI

**Decisión.** Mientras no exista el frontend en React, la interfaz es un HTML estático en `backend/app/static/`, servido por FastAPI en `/`.

**Motivo.** Permite enseñar la serie de punta a punta sin montar todavía el frontend.

**Consecuencia.** Cuando se construya el frontend vivirá en `frontend/` y `backend/app/static/` se retirará.

## 2. Las tasas empiezan en 1981

**Decisión.** Las tasas específicas por edad se calculan solo desde 1981. Las defunciones (tabla 7947) empiezan en 1980, pero ese año queda sin tasa.

**Motivo.** En la tabla 56940 (población residente), la población nacional por edad simple tiene huecos antes de 1981: 48 valores vacíos en cada 1 de enero y 1 de julio de 1971 a 1980. Desde el 1 de enero de 1981 está completa. La tasa de 1980 necesitaría la población del 1 de enero de 1980, que está incompleta.

**Consecuencia.** Las series de tasas van de 1981 a 2024. La serie de defunciones absolutas sigue empezando en 1980.

## 3. Denominador: enero *t* y enero *t*+1

**Estado: sustituida por la decisión 6.**

**Decisión original.** El denominador de la tasa del año *t* es la media de la población a 1 de enero de *t* y a 1 de enero de *t*+1, del mismo sexo y grupo de edad.

**Por qué se sustituye.** Al implementarlo se decidió usar también el 1 de julio, que aproxima mejor la población expuesta a mitad de año. Ver decisión 6.

**Lo que se mantiene.** El motivo general: las defunciones se acumulan durante todo el año, así que el denominador debe aproximar la población media expuesta durante ese año, no la de un único día.

## 4. Filtrar la causa por código

**Decisión.** La causa se identifica por su **código** de la lista reducida del INE (por ejemplo `051`), no por el texto. Tras filtrar se comprueba que el nombre contiene «Alzheimer» y que el filtro devuelve una sola causa.

**Motivo.** El texto de la causa no es estable entre tablas: en la 7947 aparece `051  Enfermedad de Alzheimer`, con dos espacios, y en la 80185 con espacios distintos. El código es más robusto. La comprobación del nombre detecta el caso contrario: un código que no corresponde a lo que creemos.

**Consecuencia.** En SQLite la causa se guarda separada en `Causa_codigo` y `Causa_nombre`; la API y las consultas filtran por `Causa_codigo`. `Procesado_causas.py` separa código y nombre y trabaja con los códigos; ya no filtra solo `051` (decisión 14). La comprobación de que el código `051` sigue siendo Alzheimer ya no está en el script: queda pendiente como test.

## 5. Población estándar: ESP 2013

**Decisión.** Para estandarizar por edad se usa la Población Estándar Europea 2013 (ESP 2013) en sus 21 grupos de edad, que coinciden con los tramos de la tabla 7947 sin agrupar ni dividir ninguno.

**Fuente.** Eurostat, *Revision of the European Standard Population: Report of Eurostat's Taskforce*, 2013, Anexo F (población estándar EU-27 + EFTA propuesta). [Documento](https://ec.europa.eu/eurostat/documents/3859598/5926869/KS-RA-13-028-EN.PDF/e713fa79-1add-44e8-b23d-5e8fa09b3f8f).

| Grupo de edad | Peso | Grupo de edad | Peso |
|---|---|---|---|
| Menos de 1 año | 1.000 | 50 a 54 | 7.000 |
| 1 a 4 | 4.000 | 55 a 59 | 6.500 |
| 5 a 9 | 5.500 | 60 a 64 | 6.000 |
| 10 a 14 | 5.500 | 65 a 69 | 5.500 |
| 15 a 19 | 5.500 | 70 a 74 | 5.000 |
| 20 a 24 | 6.000 | 75 a 79 | 4.000 |
| 25 a 29 | 6.000 | 80 a 84 | 2.500 |
| 30 a 34 | 6.500 | 85 a 89 | 1.500 |
| 35 a 39 | 7.000 | 90 a 94 | 800 |
| 40 a 44 | 7.000 | 95 y más | 200 |
| 45 a 49 | 7.000 | **Total** | **100.000** |

**Alternativa descartada.** Versiones condensadas de la ESP 2013 (por ejemplo la de 19 grupos de algunos paquetes de R): obligarían a agrupar tramos de la 7947 y no son la fuente primaria.

**Consecuencia.** Los pesos se versionan en `backend/data/reference/esp2013.csv` (`Edad;Peso`) y se cargan con `Carga_tabla_referencia.py`, que comprueba 21 filas y suma 100.000.

## 6. Denominador: media de enero *t*, julio *t* y enero *t*+1

**Sustituye a la decisión 3.**

**Decisión.** El denominador de la tasa del año *t* es la media de la población a 1 de enero de *t*, 1 de julio de *t* y 1 de enero de *t*+1, del mismo sexo y tramo de edad (tabla 56940). Se calcula en `Procesado_población.py` y se guarda en `poblacion.Media`.

**Motivo.** Con tres puntos del año se aproxima mejor la población media expuesta que con dos fechas. Las defunciones de *t* ocurren entre el 1 de enero de *t* y el 1 de enero de *t*+1.

**Consecuencias.**

- Para 2025 no existe el 1 de enero de 2026, así que su media queda vacía (NaN; 66 filas) y no hay tasas de 2025. El script comprueba que los NaN son solo de 2025 y que son exactamente 66.
- La 56940 viene por edad simple y se agrega a los tramos de la 7947, incluido `95 y más años`, antes de promediar.

## 7. Qué filas de la tabla 56940 se usan

**Decisión.** Solo se usan las fechas de 1 de enero y 1 de julio, el ámbito `Total Nacional` y los años desde 1981. Se excluye la fila agregada `85 y más años` de la edad simple.

**Motivo.**

- Enero y julio son las fechas completas en toda la serie.
- El agregado `85 y más años` se solapa con las edades simples de 85 en adelante; usarlo junto con ellas contaría dos veces a esas personas.
- Los años desde 1981 siguen la decisión 2.

**Comprobaciones en el script.** Sin valores nulos; la suma de edades simples coincide con `Todas las edades` con una diferencia menor de 35 personas; Hombres + Mujeres coincide con Total con una diferencia menor de 2; por fecha, la suma de tramos difiere del total oficial en 51 personas como máximo (margen por redondeo de la fuente: 0,5 × 101 cifras individuales + 0,5 del total). Detalle en [auditorías](auditorias/56940_poblacion.md).

## 8. Tasas por 100.000 habitantes

**Decisión.** Las tasas se expresan como defunciones por 100.000 habitantes. `tasa = defunciones / población × 100.000`.

**Motivo.** Es la convención en epidemiología y evita cifras con muchos decimales.

**Consecuencia.** La API devuelve `unidad: "defunciones por 100.000 habitantes"` junto a las series.

## 9. Estandarización directa por edad

**Decisión.** La tasa estandarizada de cada causa, sexo y año es la media de las tasas por tramo de edad ponderada con los pesos ESP 2013:

`tasa_estandarizada = Σ (peso × tasa_edad) / Σ peso`

**Reglas.**

- Se agrupa por causa, sexo y año, **no por edad**: la estandarización colapsa los tramos en un solo número.
- Los pesos de los 21 tramos deben sumar 100.000. Si falta un tramo, la fila se descarta (`HAVING SUM(Peso) = 100000`) en vez de devolver una cifra sesgada.
- Si hay que unir tramos, se suman numeradores y denominadores antes de dividir; no se promedian tasas.

**Motivo.** La tasa bruta mezcla el riesgo con la estructura de edad de la población (España envejece). La estandarizada permite comparar años y sexos con la misma estructura. La diferencia entre ambas viene de la estructura de edad, no del tamaño de la población.

**Comprobación.** 2024, Total: tasa bruta 26,72 y estandarizada 21,84 por 100.000 con 13.055 defunciones (test `test_tasas.py`).

## 10. Tasas calculadas en vistas SQL

**Decisión.** Las tasas se calculan en dos vistas definidas en `backend/scripts/schema.sql`: `tasas_edad` (tasa por tramo) y `tasas_estandarizadas`.

**Motivo.** Una vista guarda la consulta, no los datos: siempre es coherente con las tablas de origen y no hay tablas derivadas que se queden desactualizadas.

**Consecuencia.** `SQLite` no actualiza una vista con `CREATE VIEW IF NOT EXISTS`, así que `schema.sql` empieza cada vista con `DROP VIEW IF EXISTS <nombre>;`.

## 11. Cargas repetibles

**Decisión.** Cada script de carga vacía **solo su propia tabla** (`DELETE FROM <tabla>`) y la vuelve a llenar con `append`, todo en una transacción (`backend/scripts/bd.py`).

**Motivo.** Poder ejecutar un script varias veces con el mismo resultado, sin duplicados ni errores de `UNIQUE`, y sin borrar el fichero `.db`.

**Alternativas descartadas.**

- `if_exists='replace'`: elimina la tabla y con ella las restricciones `UNIQUE` de `schema.sql`.
- Borrar el `.db` entero: obligaría a volver a ejecutar todos los scripts por cambiar uno.

## 12. Validación de parámetros con `Literal`

**Decisión.** En `/tasas`, los parámetros `causa` y `sexo` se declaran con `Literal`, de modo que un valor no permitido devuelve un error 422 en vez de una respuesta vacía.

**Motivo.** Un valor erróneo debe notificarse, no confundirse con «no hay datos».

**Pendiente.** `/mortalidad` sigue aceptando texto libre y devuelve `datos: []` si la combinación no existe.

**Actualización (2026-12-22).** `causa` en `/tasas` ya no es un `Literal` de un solo valor: se comprueba contra la tabla `causas` (las 105 causas) y una causa desconocida devuelve 404. `sexo` sigue con `Literal`. Las vistas de tasas ya valían para todas las causas; lo que limitaba era la validación.

## 13. Umbral de aviso por pocas defunciones: 20

*Registrada el 2026-11-24.*

**Decisión.** Las series de tasas (bruta y estandarizada) se marcan como poco fiables cuando el número de defunciones de ese año, causa y sexo es **menor de 20**. Las filas no se eliminan: la API las devuelve con un indicador (`pocas_defunciones`) y la web avisará.

**Motivo.** Con *n* defunciones, el error relativo típico de una tasa es aproximadamente 1/√*n* (distribución de Poisson). Con *n* = 20 es cercano al 22 %. Además, 20 defunciones es un umbral que usan algunos organismos de estadística sanitaria como criterio de poca fiabilidad [verificar la fuente exacta antes de citarla].

**Alcance.** Se aplica a las defunciones totales de cada año y sexo, no a las de cada tramo de edad. Las tasas por tramo, con cifras más pequeñas, necesitarán su propio criterio si se muestran.

**Alternativas descartadas.**

- Ocultar las tasas por debajo del umbral: se pierde información y la decisión de usarla corresponde a quien lee.
- Reutilizar la tolerancia de 51 personas de la auditoría de población: es un margen por redondeo de otra tabla, no tiene relación con la fiabilidad de una tasa.

**Nota de honestidad.** El umbral se fijó después de ver la serie nacional (`Total`), cuyo mínimo es 21 defunciones, por lo que en esa serie ningún año queda marcado. Se justifica por el error relativo, no por los años que marca. Se revisará su efecto en las series por sexo.

## 14. Se cargan las 105 causas individuales, con su capítulo

*Registrada el 2026-12-01.*

**Decisión.** La tabla `historico_defunciones_por_causa` guarda las 105 causas individuales de la lista reducida de la 7947 (`001`–`102` más `00A`, `00B` y `00C`, COVID). Se descartan el total general (`001-102`) y los 14 totales de capítulo con guion. Cada causa lleva su capítulo en `Grupo_codigo` y `Grupo_nombre`.

**Motivo.** La lista mezcla causas y totales que las contienen (la `051`, su capítulo `050-052` y el total `001-102`). Cargarlo todo y sumar contaría varias veces las mismas defunciones. Con solo las causas individuales, la suma de causas es el total sin solapamientos.

**Consecuencias.**

- El capítulo se asigna por el orden de las filas del CSV (cada causa hereda el último encabezado anterior). Vale para el fichero descargado; ante una actualización hay que revisarlo.
- Tres capítulos tienen una sola causa (`073`, `081`, `082`): su fila es a la vez causa y encabezado, y se conserva como causa.
- Los códigos `00A`–`00C` no tienen un rango numérico que los ligue a un capítulo; su capítulo es el que les corresponde por posición (`001-008`). Verificado el 2026-12-03: la 10803 descuadra en `001-008` solo si no se cuentan, y el total `001-102` los incluye (ver [auditoría de la 10803](auditorias/10803_mortalidad_territorios.md)).
- Se pierden los totales de capítulo como filas, pero se pueden recalcular agrupando por `Grupo_codigo`.
- La base antigua no se actualiza con `CREATE TABLE IF NOT EXISTS`: hay que borrarla o eliminar la tabla antes de cargar.

**Pendiente.** Incorporar a `Procesado_causas.py` las comprobaciones que ya hace `Procesado_territorios.py`: la suma de las 105 causas coincide con el total `001-102` y la de cada capítulo con su fila. Sobre la 10803 (que contiene los mismos datos nacionales) ya se han comprobado.

## 15. Tabla territorial independiente, con sus propios tramos de edad

*Registrada el 2026-12-03.*

**Decisión.** Las defunciones por comunidad se guardan en una tabla propia, `historico_defunciones_por_comunidades`, y no se mezclan con `historico_defunciones_por_causa` (tabla 7947).

**Motivo.** La 10803 tiene 17 edades (tramos de 1 a 14, 15 a 29 y 30 a 39 años) y la 7947, 22. Una sola tabla mezclaría tramos incompatibles bajo la misma columna `Edad`, y los tramos más finos de la 7947 no se pueden obtener de la 10803.

**Consecuencias.**

- La estandarización territorial ~~usará 16 tramos~~ usa 14 tramos (decisión 23): los pesos ESP 2013 se suman por tramo (las fronteras encajan, ver auditoría) y la población de la 56940 se agrupa con los mismos cortes.
- Las series nacionales de la 7947 siguen usando los 21 tramos. Para comparar ambas hay que agrupar la 7947.

## 16. Se cargan los 21 territorios, incluido `Extranjero`

*Registrada el 2026-12-03.*

**Decisión.** La tabla territorial conserva `Nacional`, las 17 comunidades, Ceuta, Melilla y `Extranjero`.

**Motivo.** `Extranjero` forma parte de `Nacional`: sin él, la suma de territorios descuadra con el total nacional en 80.079 grupos; con él, solo en 8 (un único caso, ver auditoría). Dejarlo fuera haría que `Nacional` y la suma de territorios dejaran de coincidir, y es una pérdida irreversible dentro de la base. Excluirlo de las consultas es trivial.

**Consecuencias.**

- `Extranjero` no tiene población de referencia: las vistas de tasas por territorio deben excluirlo.
- Una suma de comunidades no da el total nacional salvo que se añada `Extranjero`.
- En SQL hay que filtrar siempre `Territorio` (y `Sexo`, `Edad`): `Nacional`, `Sexo = Total` y `Edad = Todas las edades` son sumas de otras filas.

**Alternativa descartada.** Excluir `Extranjero` al cargar: es defendible, pero se pierde información y rompe la suma.

## 17. Catálogo de causas aparte y tabla sin `id` (`WITHOUT ROWID`)

*Registrada el 2026-12-03.*

**Decisión.** Los nombres de causa y capítulo viven en una tabla `causas` (105 filas). La tabla territorial guarda solo `Causa_codigo` y tiene como clave primaria (`Causa_codigo`, `Territorio`, `Sexo`, `Edad`, `Periodo`), sin columna `id` y declarada `WITHOUT ROWID`.

**Motivo.** Con unos 5 millones de filas, repetir los nombres y mantener un `id` más un índice `UNIQUE` aparte ocupa mucho espacio. Medido con datos sintéticos de la misma forma: unos 1.000 MB con el diseño de la tabla 7947 (nombres repetidos, `id` y `UNIQUE`) frente a unos 310 MB con este. La clave primaria ordena la tabla y sirve de índice para las consultas por causa, territorio y sexo.

**Consecuencias.**

- Para ver nombres hay que unir con `causas` (`JOIN causas USING (Causa_codigo)`).
- La tabla `causas` la carga `Procesado_territorios.py`. La 7947 sigue con su diseño original; unificarlas queda como mejora posible.
- La carga inserta ordenado por clave y por lotes (`chunksize`), y tarda segundos.

## 18. Qué se comprueba en el script y qué en el notebook

*Registrada el 2026-12-03.*

**Decisión.** El notebook de auditoría certifica **un fichero concreto** (con su hash SHA-256). El script de carga comprueba la **estructura y la coherencia**, no el hash.

**Qué comprueba el script.** Columnas, categorías esperadas (sexos, edades, territorios, 120 causas), años consecutivos desde 1980 sin fijar el último, cuadrícula completa sin duplicados, total = suma de las 105 causas, y cada capítulo = suma de sus causas.

**Motivo.** Una descarga nueva con un año más es válida y no debe rechazarse; un cambio de nombres, tramos o jerarquía sí debe detener la carga. El capítulo de cada causa se deduce del orden de las 120 causas únicas (no de 5,8 millones de filas) y las sumas comprueban que es correcto.

## 19. Artículos de PubMed: MeSH, 20 + 20 y copia en SQLite

*Registrada el 2026-12-03.*

**Decisión.** `Procesado_pubmed.py` descarga de PubMed (E-utilities de NCBI) los artículos de cada causa y los guarda en `articulos` y `articulos_causas`. Cada causa tiene una consulta con su término MeSH y dos búsquedas: los 20 primeros por relevancia (`Origen = 'relevancia'`) y los 20 primeros por fecha de publicación (`Origen = 'reciente'`). La API nunca llama a este script ni a PubMed: solo leerá SQLite.

**Motivo.**

- **MeSH.** Es el vocabulario controlado con el que se indexan los artículos en MEDLINE: recoge los que tratan el tema aunque usen otras palabras y evita los que solo lo mencionan.
- **20 + 20.** La relevancia y la novedad responden a preguntas distintas. Son pocos artículos, suficientes para mostrarlos y para probar el futuro RAG. La cifra es una elección práctica, no un umbral con base estadística.
- **Copia en SQLite.** La web no depende de que NCBI responda ni de su límite de 3 peticiones por segundo, y todos los usuarios ven los mismos datos, con su `Consulta` y su `Fecha_carga`.
- **Script aparte.** Una visita a la web no debe provocar descargas ni escrituras en la base.

**Consecuencias.**

- Los datos son una foto del día de la carga: para actualizarlos hay que repetir el script, que sustituye los anteriores.
- Los artículos muy nuevos o no indexados en MEDLINE no tienen MeSH y no aparecen.
- `reciente` ordena por la fecha del número de la revista, que puede ser futura. El 2026-12-03 los 20 «recientes» de Alzheimer tenían fecha de 2027. *(La fecha que se guarda y se muestra se corrigió en la decisión 21; el conjunto de 20 lo sigue eligiendo PubMed.)*
- La consulta de cada causa vive ahora en `causas_mesh.csv` (decisión 22), no en el código.
- `relevancia` no significa «artículos clásicos»: ese mismo día, 19 de los 20 eran de 2026 y el otro de 2027.
- Un artículo puede llegar por las dos búsquedas: una fila en `articulos` y dos en `articulos_causas`.
- Los capítulos de libro (`PubmedBookArticle`) se omiten con un aviso, porque tienen otra estructura y no tienen revista. En ese caso quedan menos de 20.
- De cada término MeSH se guarda el descriptor, no los calificadores (`/genetics`, `/therapy`).
- Se descarga y comprueba todo antes de escribir. Después, las dos tablas se cargan en una sola transacción (decisión 20): si falla la segunda, la primera conserva sus datos anteriores.

**Alternativas descartadas.**

- Consultar PubMed en vivo desde la API: más lento, dependiente de un servicio externo y con resultados que cambian entre visitas.
- Buscar por texto libre (`alzheimer`): incluye artículos que solo mencionan la enfermedad.
- Usar ESummary: EFetch ya devuelve todos los campos, y ESummary no trae el abstract.

## 20. Varias tablas en una transacción, sin `to_sql`

*Registrada el 2026-12-03.*

**Decisión.** `bd.recargar_tablas({tabla: DataFrame, ...})` vacía y rellena varias tablas en **una sola transacción**: o se cargan todas o ninguna. Las filas se insertan con `executemany` (función `insertar`), no con `DataFrame.to_sql`. `recargar_tabla` (una tabla) se mantiene como atajo.

**Motivo.** `articulos_causas` apunta a los PMIDs de `articulos`. Si se cargan en transacciones distintas y falla la segunda, quedan vínculos que apuntan a artículos que ya no existen. Se comprobó con una prueba que fuerza el fallo: con `to_sql` la primera tabla ya estaba confirmada. `to_sql` hace su propio `commit()` al terminar, y eso confirma también el `DELETE` anterior, aunque el código llame a `commit()` solo al final.

**Consecuencias.**

- `insertar` guarda los vacíos de pandas (NaN, NA) como `NULL` y comprueba que las columnas del DataFrame existen en la tabla.
- La carga de la tabla de 5 millones de filas tarda unos 30 segundos en pruebas con datos sintéticos.
- El mensaje «filas cargadas» se imprime después del `commit`.
- `tests/test_bd.py` fuerza el fallo de la segunda tabla y comprueba que la primera conserva sus datos.

**Alternativa descartada.** Dejar `to_sql` y cargar cada tabla por separado: simple, pero deja una ventana en la que los datos son incoherentes.


## 21. Fecha de publicación electrónica y posición en la lista de PubMed

*Registrada el 2026-12-22.*

**Decisión.** `Procesado_pubmed.py` guarda como `Fecha` la **fecha de publicación electrónica** del artículo (`<ArticleDate DateType="Electronic">`, formato `AAAA-MM-DD`). Solo si no existe usa la del número de la revista (`<PubDate>`), tal como viene. La columna nueva `Fecha_origen` (`electronica` o `revista`) dice de cuál de las dos se trata, y `Anio` sale de esa misma fecha. En `articulos_causas` se añade `Posicion` (1 a 20): el lugar que ocupa el artículo en la lista que devuelve PubMed para esa búsqueda.

**Motivo.**

- Los números de revista pueden llevar una fecha futura. En el XML real de la fixture, un artículo con fecha de número `2027 Feb 10` se publicó online el `2026-10-18`. Mostrar 2027 en diciembre de 2026 confunde.
- PubMed ya devuelve los PMIDs ordenados por relevancia, pero al guardarlos como conjunto se perdía ese orden. Con `Posicion`, «los más relevantes» pasa a significar «los primeros que PubMed pone», sin inventar un criterio propio.

**Consecuencias.**

- `/literatura` ordena `relevancia` por `Posicion`, y `reciente` por año descendente y, dentro del mismo año, por `Posicion`. Devuelve también `fecha_origen` y `posicion`.
- Los artículos antiguos o de revistas sin fecha electrónica siguen con la fecha del número, que puede ser parcial (`2026 Oct`) o texto libre. Por eso `Fecha` no siempre es una fecha completa y se guarda como texto.
- `Posicion` puede tener huecos si se omite un capítulo de libro; no puede repetirse ni salir de 1..20 (lo comprueba `validar`).
- El conjunto de 20 «recientes» lo sigue eligiendo PubMed (`sort=pub_date`); lo que cambia es la fecha que se muestra y cómo se ordena.
- **Límite medido tras la carga completa (2026-12-22):** de 2.746 artículos, 2.264 (82 %) tienen fecha electrónica y 482 (18 %) solo la del número de la revista; **115 llevan un año posterior a 2026** (`2027 Jan`, `2027 Feb`…), porque `sort=pub_date` ordena por la fecha del número y esos artículos ya están en línea. Son artículos reales y recientes, así que no se excluyen ni se corrigen; la página debe indicar de qué fecha se trata (`fecha_origen`: «Publicado en línea» o «Número de la revista»). Filtrar por fecha en la búsqueda cambiaría qué artículos se eligen y se descartó para no ajustar la selección al resultado.
- Como las dos tablas ya existían, `CREATE TABLE IF NOT EXISTS` no añade las columnas nuevas. Hay que borrar `articulos_causas` y `articulos` una vez y repetir la carga (ver README).

**Alternativas descartadas.**

- Guardar las dos fechas en columnas separadas: más información, pero la página solo necesita una y `Fecha_origen` conserva la trazabilidad.
- Usar la fecha de «entrada en PubMed» (`PubStatus="pubmed"` del historial): existe siempre, pero no es cuándo se publicó el artículo.


## 22. Artículos de PubMed para todas las causas: un CSV de consultas MeSH

*Registrada el 2026-12-22.*

**Decisión.** La consulta de cada causa ya no está escrita en el código (`CONSULTAS`), sino en `backend/data/reference/causas_mesh.csv`, con una fila por cada una de las 105 causas: `Causa_codigo;Consulta;Nota`. `Procesado_pubmed.py` descarga 20 + 20 artículos (decisión 19) de cada causa que tenga consulta. Las que la tienen vacía (30 de 105) no tienen un término MeSH específico y la web indica que no hay artículos cargados. El modo `--comprobar` cuenta los resultados de cada consulta sin descargar ni escribir nada.

**Motivo.**

- Poner 105 consultas en un diccionario del código mezcla datos con lógica; en un CSV se revisan, se versionan y se corrigen sin tocar el script.
- Muchas categorías del INE son residuales («Resto de enfermedades…», «Otras…») o mezclan temas, y no se corresponden con un descriptor MeSH. Inventar una consulta daría artículos que no tratan lo que dice la causa; es preferible no mostrar nada.
- Una consulta sin resultados no detiene la carga: se avisa y se sigue, porque con 75 consultas un solo nombre mal escrito no debe bloquearlo todo. Lo que sí detiene la carga es que ninguna consulta devuelva artículos.

**Consecuencias.**

- Los nombres MeSH del CSV se escribieron sin poder consultar PubMed en ese momento. Antes de la primera carga completa hay que ejecutar `--comprobar` y revisar los recuentos: un 0 suele ser un nombre mal escrito, y un número de millones, una consulta demasiado amplia.
- Las filas con la nota `aproximado` mapean una categoría del INE a un descriptor que cubre un tema parecido pero no idéntico (por ejemplo, `046` = demencias salvo Alzheimer). Los artículos de esas causas ilustran el tema, no definen la causa.
- Los términos no se ajustan en función de los resultados que den: si una consulta es mala por su definición, se corrige o se deja vacía, no se afina hasta que «salgan buenos artículos».
- La carga completa hace unas 150 peticiones de búsqueda y unas 20–25 de descarga; con la pausa de 0,4 s tarda unos minutos.
- `/causas` marca `tiene_literatura` solo para las causas que tengan artículos cargados.

**Alternativas descartadas.**

- Buscar por el nombre de la causa en texto libre: incluye artículos que solo la mencionan (decisión 19).
- Rellenar con un término MeSH aproximado todas las categorías residuales: cubriría las 105, pero muchas con artículos que no corresponden.

## 23. Mapa por comunidades: 14 tramos de edad y geometría de Eurostat

*Registrada el 2026-12-22.*

**Decisión.** El mapa compara las 17 comunidades más Ceuta y Melilla con tasas, no con defunciones absolutas, mediante `GET /mapa?causa=&sexo=&anio=`. Para eso:

1. **Población por comunidad** (`Procesado_poblacion_territorios.py`, tabla 56940): mismo denominador que a nivel nacional (decisión 6), pero con **14 tramos de edad + `Todas las edades`** en la tabla `poblacion_territorios`.
2. **Estandarización** con la ESP 2013 agrupada en esos mismos 14 tramos (`poblacion_estandar_territorios`, suma 100.000). La consulta une en `/mapa` los tramos 85-89, 90-94 y 95+ de las defunciones (tabla 10803) en «85 y más años».
3. **Geometría**: Eurostat/GISCO, NUTS 2021 nivel 2 (escala 1:3M) a través de Nuts2json, generada por `Generar_geometria.py` en `backend/app/static/data/comunidades.geojson`. En España, el nivel NUTS 2 coincide con las 17 comunidades más Ceuta y Melilla. Canarias se traslada junto a la península con un recuadro (solo cartográfico).

**Motivo.**

- Madrid siempre tendrá más defunciones que La Rioja por tener más población; solo las tasas permiten comparar territorios (brief, CA-04).
- La decisión 15 preveía 16 tramos. La auditoría de la 56940 lo impide: **en las comunidades el INE solo publica edades simples de 85 años en adelante desde 2002**; de 1981 a 2001 están vacías y solo existe el agregado «85 y más años» (a nivel nacional sí están completas). Usar 16 tramos solo desde 2002 daría una serie con dos métodos; imputar las edades 85+ sería inventar datos. Con 14 tramos el método es el mismo en todos los años (1981–2024).
- El mapa no puede ser por provincias: ni la 10803 ni la 56940 traen provincias.

**Consecuencias.**

- **La tasa estandarizada del mapa no coincide exactamente con la de `/tasas`**, que usa 21 tramos. Se ha medido a nivel nacional con los mismos datos: Alzheimer, entre −2,5 % y +1,1 % (2024: 21,84 frente a 22,07); enfermedades hipertensivas (054), entre −5,4 % y +3,2 %; suicidio (098), menos de 0,3 %. La diferencia crece en las causas muy concentradas en edades avanzadas. Sirve para ordenar comunidades, no para sustituir el valor nacional.
- Para 2025 no hay media de población (falta enero de 2026): `/mapa` devuelve defunciones y tasas vacías (`null`).
- Si en un territorio falta algún tramo, la tasa estandarizada es `null`; no se rellena con ceros. La bruta sí se puede calcular.
- Ceuta y Melilla tienen pocas defunciones en casi todas las causas: la tasa es muy inestable y la API marca `pocas_defunciones` (umbral 20, decisión 13). En el mapa se dibujan con un círculo porque no se ven a esa escala.
- La auditoría del script comprueba, con datos reales, que las comunidades suman el total nacional (diferencia máxima medida: 4 personas), que los tramos suman «Todas las edades» (16) y hombres + mujeres = total (1), y que desde 2002 las edades simples de 85+ suman el agregado (4).
- **Licencia de la geometría.** Los límites administrativos son © EuroGeographics y se publican con la condición de citar la fuente («Límites administrativos: © EuroGeographics. Fuente: Comisión Europea – Eurostat/GISCO»); el uso comercial requiere contactar con EuroGeographics. La página muestra la atribución; es adecuado para un portfolio, no para un producto de pago. Las condiciones exactas deben revisarse en la web de GISCO antes de cualquier uso distinto.
- Cada comunidad se compara con las demás con una sola tasa; una diferencia entre comunidades no implica una diferencia de riesgo, porque puede deberse a cómo se registran las causas de muerte (texto de la página).

**Alternativas descartadas.**

- **16 tramos solo desde 2002**: serie con dos métodos y sin mapa antes de 2002.
- **Imputar las edades simples de 85+ antes de 2002** repartiendo el agregado: sería inventar datos.
- **Mapa de casos absolutos**: engañoso; Madrid o Cataluña saldrían siempre en el extremo.
- **Mapa de provincias**: no hay datos cargados de ese nivel.

## 24. Rango inicial de los filtros: 2002–2024

*Registrada el 2026-12-22.*

**Decisión.** Al abrir la página, el rango de años es **2002–2024**, no 1981–2024. El deslizador sigue permitiendo cualquier rango entre 1981 y 2024, y la URL conserva el que se elija (`desde` y `hasta`). El mapa sigue al último año del rango.

**Motivo.**

- Con 1981 como inicio, el Alzheimer muestra una variación de **+26.062,7 %** porque la tasa pasa de 0,083 a 21,84. Es correcta, pero es lo primero que ve quien abre la página y parece un error.
- El rango 1981–2024 cruza el cambio de clasificación de 1999 (CIE-9 → CIE-10), cuya comparabilidad no está verificada (preguntas abiertas). Empezar en 2002 evita que la primera vista dependa de ese salto.
- 2002 es también el primer año en el que las comunidades tienen edades simples de 85+ (decisión 23), pero no es ese el motivo de la decisión: el mapa funciona con todos los años.

**Consecuencias.**

- La tarjeta de variación y el aviso de 1999 solo aparecen si la persona amplía el rango.
- No se ha cambiado la API ni los datos: `/tasas` y `/mapa` siguen devolviendo 1981–2024 si se piden.
- Es una decisión de presentación. Elegir 2002 no oculta nada, pero hay que decirlo: los datos anteriores están a un movimiento del deslizador.

**Alternativas descartadas.**

- Mantener 1981 y mostrar la variación en puntos o ratios: cambia una cifra correcta por otra menos clara.
- Empezar en 1999 o 2000: queda pegado al salto de clasificación.

---

## Preguntas abiertas

- **Salto de 1999.** En 1999 el INE pasó de la CIE-9 a la CIE-10. Las defunciones por Alzheimer suben de 3.264 a 5.086 y la tasa estandarizada total pasa de 11,03 (1998) a 17,03 (1999). Además hay saltos en 1997–1998 en algunas series. No está verificado qué parte se debe al cambio de clasificación y qué parte a un cambio real. Hasta comprobarlo en la metodología del INE, la serie no debe leerse como continua a través de 1999.
- **Tasas por comunidad.** Resuelto con la decisión 23 (14 tramos). La tasa bruta y el denominador se han contrastado con el INE (ver `docs/auditorias/comprobacion_ine_2025.md`); la tasa estandarizada sigue sin contraste externo.
- **PubMed: «destacado».** Con la decisión 21 el orden de relevancia es el de PubMed (`Posicion`), pero sigue sin haber un criterio propio de calidad (revisiones, metaanálisis, ensayos). Si hace falta, se puede filtrar por la columna `Tipo`.
- **2025.** No tiene tasa (ver decisión 6). Cuando exista la población a 1 de enero de 2026, se podrá calcular.
