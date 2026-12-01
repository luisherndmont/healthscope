# Auditoría de la tabla INE 56940 — Población residente por fecha, sexo y edad

## 1. Identificación
- **Fuente:** INE, tabla 56940, "Población residente por fecha, sexo y edad (desde 1971)".
- **Fichero local (no versionado):** `backend/data/raw/population/56940_Población_residente_por_fecha_sexo_edad_desde_1971.csv`
- **Uso en el proyecto:** denominador de las tasas de mortalidad.

## 2. Fechas
- **Fecha de descarga:** 2026-11-09
- **Fecha de la auditoría:** 2026-11-23

## 3. Estructura
- **Columnas:** `Edad simple`, `Comunidades y ciudades autónomas`, `Sexo`, `Periodo`, `Total`.
- **Edad:** 103 categorías, incluyendo `Todas las edades` y el agregado `85 y más años`.
- **Territorios:** 20 (Total Nacional, 17 comunidades, Ceuta y Melilla).
- **Sexo:** Total, Hombres, Mujeres.
- **Periodo:** texto con la fecha (por ejemplo `1 de julio de 2020`), no una fecha estándar. Fechas disponibles: enero y julio en toda la serie; abril y octubre solo desde 2020.
- **Total:** número de personas, con punto como separador de miles.
- **Separador del CSV:** `;`, codificación `utf-8-sig`.

## 4. Hallazgos
1. **Categoría agregada que duplica la suma.** Junto a las edades simples aparece `85 y más años`, que ya incluye a las edades de 85 en adelante. Sumar todas las categorías cuenta dos veces a esas personas.
2. **Valores nulos.** La tabla completa tiene 675.504. En el total nacional se concentran en las edades de 85 años en adelante entre 1971 y 1980. En los territorios también aparecen nulos en edades en torno a 95-96 años. La causa no está verificada; se documenta el patrón observado.
3. **Redondeo de la fuente.** La suma de las edades simples no coincide exactamente con `Todas las edades`: la diferencia global observada fue de 34 personas. Se atribuye al redondeo de la fuente.
4. **Fecha en texto.** `Periodo` contiene día, mes y año como cadena y hay que separarlos.

## 5. Decisiones
| Decisión | Motivo |
|---|---|
| Excluir `85 y más años` | Evitar contar dos veces a esas personas. |
| Usar solo enero y julio | Son las fechas completas en toda la serie. |
| Empezar la serie en 1981 | Antes de 1981 faltan las edades de 85 años en adelante; no se estiman datos. |
| Usar solo `Total Nacional` | El análisis inicial es nacional; las regiones quedan para un bloque posterior. |
| Agrupar en los tramos de la tabla de mortalidad | Para que numerador y denominador coincidan en edad. |
| Denominador = media de enero Y, julio Y y enero Y+1 | Aproxima los años-persona del año Y. |
| `skipna=False` en la media | Un año sin los tres valores queda vacío en lugar de calcularse con menos datos. |
| 2025 sin denominador | Falta julio de 2025 y enero de 2026; además la mortalidad llega hasta 2024. |
| No redondear la media | No se pierde precisión; se redondea solo al mostrar. |

## 6. Validaciones
- No quedan nulos en los datos filtrados.
- Suma de edades simples frente a `Todas las edades`, global (umbral 35) y por fecha (umbral 51).
- **Diferencia máxima observada por fecha:** 16 personas.
- Hombres + Mujeres frente a Total (diferencia menor de 2).
- Los 21 tramos más `Todas las edades` suman 22 categorías, sin tramos sin asignar.
- Tabla final: 2970 filas (3 sexos × 22 categorías × 45 años) y 66 con `Media` vacía, todas de 2025.
- Los valores de `Sexo` y `Edad` coinciden con los de la tabla de defunciones, comprobado en las dos direcciones.
- Comprobación manual de un caso: 2010, `Total`, `95 y más años`.

**Sobre los umbrales:** el de 51 personas se fijó por el redondeo de la fuente (0,5 por cada una de las 101 cifras individuales más 0,5 del total), no por el resultado observado.

## 7. Limitaciones
- Solo cubre el total nacional; las regiones no están cargadas.
- La media de tres fechas es una aproximación a los años-persona, no un cálculo exacto.
- El tramo `95 y más años` es abierto.
- La comprobación global de sumas puede ocultar compensaciones entre grupos; la comprobación por fecha reduce ese riesgo pero no lo elimina.
- No se usan abril ni octubre, aunque existan desde 2020.
- No se han comprobado posibles revisiones de la serie por el INE.

## 8. Resultado
- **Tabla SQLite:** `poblacion` (`Sexo`, `Edad`, `Periodo`, `Territorio`, `Media`), clave única (`Sexo`, `Edad`, `Periodo`, `Territorio`).
- **Generada por:** `backend/scripts/Procesado_población.py`, que es repetible (vacía la tabla antes de cargar).
- **Uso:** denominador de las tasas, cruzada con `historico_defunciones_por_causa` por `Sexo`, `Edad` y `Periodo`.