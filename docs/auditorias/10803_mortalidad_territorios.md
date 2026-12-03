# Auditoría de la tabla INE 10803 — Defunciones por causa, sexo, edad y territorio

## 1. Identificación
- **Fuente:** INE, tabla 10803, defunciones según causa de muerte (lista reducida), sexo, grupo de edad y comunidad o ciudad autónoma, serie histórica ([tabla](https://ine.es/jaxiT3/Tabla.htm?t=10803)).
- **Fichero local (no versionado):** `backend/data/raw/mortality/historical/10803_Historico_Defunciones_por_comunidades.csv` (565.948.590 bytes).
- **SHA-256:** `0f3184cc98a5d117f8a031130830d117ec165db9fe66de3f012f5f1eda17e874`.
- **Uso en el proyecto:** numerador de futuras tasas por territorio.

## 2. Fechas
- **Fecha de descarga:** 2026-11-09.
- **Fecha de la auditoría:** 2026-12-03, en el notebook `05_auditoria_mortalidad_territorios_tabla_10803.ipynb`.

## 3. Estructura
- **Columnas:** `Causa de muerte`, `Sexo`, `Edad`, `Comunidades y Ciudades Autónomas`, `Periodo`, `Total`. Separador `;`, codificación `utf-8-sig`.
- **Filas:** 5.783.400 = 120 causas × 3 sexos × 17 edades × 21 territorios × 45 años (1980–2024). La cuadrícula está completa: están todas las combinaciones.
- **Causas:** las mismas 120 de la tabla 7947 (1 total `001-102`, 14 totales de capítulo con guion y 105 causas individuales). Hay 17 capítulos: los 14 con guion y 3 de una sola causa (`073`, `081`, `082`). Ver la [auditoría de la 7947](7947_mortalidad_historica.md).
- **Sexo:** Total, Hombres, Mujeres.
- **Edad (17 valores):** `Todas las edades`, `Menos de 1 año`, `De 1 a 14 años`, `De 15 a 29 años`, `De 30 a 39 años`, luego tramos de 5 años desde `De 40 a 44 años` hasta `De 90 a 94 años`, y `95 y más años`. **No coincide con los 22 valores de la 7947**: los tramos son más anchos hasta los 39 años.
- **Territorio (21 valores):** `Nacional`, las 17 comunidades (`01 Andalucía` … `17 Rioja, La`), `18 Ceuta`, `19 Melilla` y `Extranjero`.
- **Total:** texto con el punto como separador de miles (`436.118`).

## 4. Hallazgos
1. **Sin nulos ni duplicados.** 0 valores vacíos y 0 filas repetidas por (causa, sexo, edad, territorio, año). Mínimo 0 defunciones, máximo 493.776.
2. **El separador de miles importa.** Si el punto no se quita antes de convertir, `436.118` se lee como el decimal 436,118 y se trunca a 436. Es un error silencioso: el script quita el punto y comprueba que no queda ningún valor sin convertir.
3. **Edades y sexos cuadran.** La suma de los 16 tramos es `Todas las edades` (340.200 grupos, 0 descuadres) y Hombres + Mujeres es Total (1.927.800 grupos, 0 descuadres).
4. **Causas.**
   - El total `001-102` es la suma de los 17 capítulos (48.195 grupos, 0 descuadres) y también de las 105 causas individuales (48.195 grupos, 0 descuadres). **El total incluye los códigos `00A`–`00C` (COVID).**
   - Cada capítulo con guion es la suma de las causas de su rango numérico, con una excepción: `001-008` descuadra en 4.048 grupos, porque `00A`–`00C` no tienen número y no entran en el rango. Los otros 13 capítulos cuadran. Al asignar esas tres causas a `001-008` (la posición que ocupan en el fichero) el capítulo cuadra: la comprobación está incorporada al script (§6).
5. **`Extranjero` forma parte de `Nacional`.** Nacional frente a la suma de territorios con `Extranjero`: 8 descuadres de 275.400 grupos. Sin `Extranjero`: 80.079. La suma de las 17 comunidades y las dos ciudades **no** da el total nacional.
6. **Los 8 descuadres son un único caso.** Año 1982, mujeres, menos de 1 año (y la suma `Todas las edades`), causas `042` (enfermedades de la sangre) y `043` (afecciones perinatales): sumando los territorios, `042` tiene 1 defunción más y `043` 1 menos que en `Nacional` (4 filas en cada causa: `Mujeres` y `Total`, `Menos de 1 año` y `Todas las edades`). El total de defunciones no cambia. Se desconoce el motivo (clasificación distinta entre tablas, corrección del INE…). No se corrige: es un dato de la fuente y su efecto en cualquier tasa es despreciable.
7. **Coincide con la 7947.** Agrupando los tramos de la 7947 (`1 a 4`, `5 a 9` y `10 a 14` → `1 a 14`, etc.), las filas `Nacional` coinciden en 275.400 grupos, 0 descuadres.
8. **Compatible con la población estándar ESP 2013.** Los 16 tramos de la 10803 agrupan exactamente los 21 de la ESP (no parte ninguno), con pesos: `Menos de 1 año` 1.000, `1 a 14` 15.000, `15 a 29` 17.500, `30 a 39` 13.500, 7.000 en cada tramo de 40 a 54, 6.500, 6.000, 5.500, 5.000, 4.000, 2.500, 1.500, 800 y 200. Suman 100.000.

## 5. Decisiones
| Decisión | Motivo |
|---|---|
| Tabla propia, independiente de la de la 7947 | Los tramos de edad son distintos (decisión 15). |
| Cargar los 21 territorios, incluido `Extranjero` | Con él `Nacional` cuadra como suma; excluirlo en las consultas es reversible y quitarlo al cargar no (decisión 16). |
| Cargar las 105 causas individuales | Igual que la 7947 (decisión 14). |
| Guardar solo `Causa_codigo` y un catálogo `causas` aparte | Evita repetir los nombres en 5 millones de filas (decisión 17). |
| No fijar el hash en el script, sí la estructura | El hash certifica este fichero; una descarga con un año nuevo sería válida (decisión 18). |
| No corregir el caso de 1982 | No se modifican los datos originales. |

## 6. Validaciones (en `Procesado_territorios.py`)
- Columnas exactas y todos los `Total` convertibles a número, sin negativos.
- Sexos, edades y territorios iguales a los esperados; 120 causas.
- Años consecutivos desde 1980 (el último año puede crecer con futuras descargas).
- Cuadrícula completa (filas = producto de categorías) y sin duplicados por clave.
- Mapa causa → capítulo construido con las 120 causas únicas: 105 causas, 17 capítulos (3 de una sola causa: `073`, `081`, `082`).
- La suma de las 105 causas es el total `001-102` y la suma de las causas de cada capítulo con guion es su fila, en cada territorio, sexo, edad y año.
- Filas cargadas: 105 × 3 × 17 × 21 × número de años (5.060.475 con 45 años).

## 7. Limitaciones
- Las comprobaciones son de consistencia interna y con la 7947: no aseguran que la fuente sea correcta.
- La asignación de capítulo depende del orden en que aparecen las 120 causas en el CSV. Las comprobaciones de suma del script lo verifican; con una actualización del INE, si cambia el orden, el script se detiene.
- No hay población por comunidad cargada (la tabla `poblacion` es solo de ámbito nacional), así que todavía no se pueden calcular tasas por territorio. `Extranjero` no tendrá nunca población de referencia.
- Los tramos de edad de la 10803 son más anchos que los de la 7947: las tasas estandarizadas territoriales usarán 16 tramos y no son estrictamente comparables con las nacionales de 21 tramos.
- El salto de 1999 (CIE-9 a CIE-10) afecta también a esta tabla y sigue sin verificarse.
- No se han comprobado posibles revisiones de la serie por el INE.

## 8. Resultado
- **Tablas SQLite:** `causas` (105 filas) e `historico_defunciones_por_comunidades` (`Causa_codigo`, `Territorio`, `Sexo`, `Edad`, `Periodo`, `Total`; clave primaria en ese orden; sin `id`).
- **Generadas por:** `backend/scripts/Procesado_territorios.py`, repetible (vacía y rellena sus dos tablas).
- **Uso:** base de las consultas por comunidad y, con la población territorial, de las tasas por comunidad.

## 9. Pendiente
- Ejecutar `Procesado_territorios.py` con el fichero real y confirmar que las dos comprobaciones de suma pasan y que se cargan 5.060.475 filas.
- Cargar la población por comunidad (tabla 56940, ya descargada) y adaptar la estandarización a los 16 tramos.
- Consultar la metodología del INE sobre el caso de 1982 y sobre la equivalencia CIE-9/CIE-10.
