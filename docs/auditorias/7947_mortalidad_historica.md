# Auditoría de la tabla INE 7947 — Defunciones por causa, sexo y edad

## 1. Identificación
- **Fuente:** INE, tabla 7947, defunciones según causa de muerte (lista reducida), sexo y grupo de edad, serie histórica.
- **Fichero local (no versionado):** `backend/data/raw/mortality/historical/7947_Historico_Defunciones_causa_sexo_edad_año.csv`
- **Uso en el proyecto:** numerador de las tasas de mortalidad (defunciones por causa, sexo, edad y año).

## 2. Fechas
- **Fecha de descarga:** 2026-11-09
- **Fecha de la auditoría:** 2026-11-11, en el notebook `01_auditoria_mortalidad_tabla_7947.ipynb`.

## 3. Estructura
- **Columnas:** `Causa de muerte`, `Sexo`, `Edad`, `Periodo`, `Total`.
- **Filas:** 356.400. Cuadra con 120 causas × 3 sexos × 22 categorías de edad × 45 años (1980–2024).
- **Causa de muerte:** texto con el código y el nombre separados por dos espacios (por ejemplo `051  Enfermedad de Alzheimer`).
- **Jerarquía de causas:** los 120 códigos son 1 total general (`001-102`), 14 totales de capítulo con guion (por ejemplo `050-052`, nombre con número romano: `VI-VIII.Enfermedades del sistema nervioso…`) y 105 causas individuales de código simple (`001`–`102` más `00A`, `00B` y `00C`, COVID). Hay 17 capítulos en total: los 14 con guion y 3 de una sola causa (`073`, `081`, `082`), cuyo nombre también lleva el prefijo romano. 120 = 1 + 14 + 105 cuadra con el recuento de filas.
- **Sexo:** Total, Hombres, Mujeres.
- **Edad:** 21 grupos (`Menos de 1 año`, `De 1 a 4 años`, …, `95 y más años`) más `Todas las edades`.
- **Periodo:** año como número.
- **Separador del CSV:** `;`, codificación `utf-8-sig`. `Total` se limpia de separadores de miles antes de convertirlo a número.

## 4. Hallazgos
1. **Sin nulos ni duplicados.** 0 valores vacíos y 0 filas duplicadas.
2. **Hombres + Mujeres = Total.** Coincide en las comprobaciones realizadas.
3. **Cambio de CIE-9 a CIE-10 en 1999.** El INE indica que:
   - la comparabilidad temporal de las causas básicas está garantizada cuando se usa la misma versión de la CIE;
   - existen equivalencias entre las versiones 9 y 10 para determinadas listas reducidas, que permiten construir series comparables desde 1980 a ese nivel;
   - esto no significa que todas las categorías detalladas tengan equivalencia perfecta.
4. **Totales superpuestos.** Cargar todas las filas contaría varias veces las mismas defunciones (la causa `051`, su capítulo `050-052` y el total `001-102`).
5. **Salto en la serie de Alzheimer alrededor de 1999 (observación, no explicada).** Las defunciones totales pasan de 3.264 a 5.086 (+56 %), y la tasa estandarizada total de 11,03 (1998) a 17,03 (1999). En otras causas también se ven saltos en 1997–1998. No está verificado qué parte se debe al cambio de clasificación y qué parte a un cambio real.

## 5. Decisiones
| Decisión | Motivo |
|---|---|
| Identificar la causa por su código | El texto cambia de espaciado entre tablas (decisión 4 de `docs/decisiones.md`). |
| Separar `Causa_codigo` y `Causa_nombre` al cargar | Filtrar por código y no depender del texto. |
| Cargar las 105 causas individuales | Son las que no se solapan entre sí (decisión 14). |
| Descartar el total `001-102` y los totales de capítulo (código con guion) | Evitar contar dos veces las mismas defunciones. |
| Guardar el capítulo de cada causa (`Grupo_codigo`, `Grupo_nombre`) | Permite análisis por capítulo sin cargar los totales. |
| Quitar el prefijo romano del nombre de las causas que son capítulo de una sola causa | Nombres uniformes. |
| No corregir ni suavizar el salto de 1999 | No se modifican los datos originales; se documenta y se avisa en la web. |

## 6. Validaciones (en `Procesado_causas.py`)
- 356.400 filas de partida y sin valores vacíos en `Total`.
- Ninguna causa queda sin capítulo asignado.
- Resultado tras filtrar: 311.850 filas (105 causas × 3 sexos × 22 edades × 45 años). Confirmado al ejecutar el script (2026-12-03).

## 7. Limitaciones
- Las comprobaciones son de consistencia interna: no aseguran que la fuente, aunque oficial, sea correcta.
- La comparabilidad CIE-9/CIE-10 de la causa `051` no está verificada (hallazgo 5).
- La asignación de capítulo se hace por el orden de las filas del CSV (cada causa hereda el último encabezado de capítulo anterior). Es válida para el fichero descargado; con una actualización habría que revisarla.
- Los códigos `00A`–`00C` (COVID) no tienen rango numérico que los ligue a un capítulo; se les asigna el que les corresponde por posición en el fichero (`001-008`). La auditoría de la 10803 lo respalda: el total `001-102` los incluye y `001-008` solo cuadra si se cuentan.
- No se han comprobado posibles revisiones de la serie por el INE.

## 8. Resultado
- **Tabla SQLite:** `historico_defunciones_por_causa` (`Grupo_codigo`, `Grupo_nombre`, `Causa_codigo`, `Causa_nombre`, `Sexo`, `Edad`, `Periodo`, `Total`; clave única `Causa_codigo`, `Sexo`, `Edad`, `Periodo`).
- **Generada por:** `backend/scripts/Procesado_causas.py`, que es repetible (vacía la tabla antes de cargar). Genera además `backend/data/processed/causas.csv`.
- **Uso:** numerador de las tasas, cruzada con `poblacion` por `Sexo`, `Edad` y `Periodo`.

## 9. Pendiente
- Añadir a `Procesado_causas.py` las dos comprobaciones de suma (105 causas = total `001-102`; causas de cada capítulo = su fila), como ya hace `Procesado_territorios.py`. Sobre los datos nacionales ya se han comprobado a través de la tabla 10803, cuyas filas `Nacional` coinciden con esta tabla ([auditoría de la 10803](10803_mortalidad_territorios.md)).
- Consultar la metodología del INE sobre la lista reducida y las equivalencias CIE-9/CIE-10 para el código `051`.
