# Comprobación de las tasas con las tablas de 2025 del INE

*Realizada el 2026-12-22. Responde en parte al criterio CA-02 del product brief.*

## Qué se quería saber

Si el cálculo de la tasa (defunciones ÷ población × 100.000) y el denominador que usa HealthScope (media de la población a 1 de enero de *t*, 1 de julio de *t* y 1 de enero de *t*+1, decisión 6) coinciden con lo que hace el INE.

## Datos usados

Dos tablas del INE ya descargadas en `backend/data/raw/mortality/annual/`:

- **80185** (defunciones por causa, sexo y edad, 2025).
- **80189** (tasas de mortalidad por 100.000 habitantes, mismas causas, sexos y edades, 2025).
- **56940** (población residente), ya usada por el proyecto.

## Método

1. Para cada fila, la población que implica el INE es `defunciones × 100.000 ÷ tasa`.
2. Se compara con la población de la 56940 (1 de enero de 2025, la única fecha de 2025 disponible).
3. Para comprobar el denominador propio, se compara, entre 2015 y 2024, la media de tres fechas que usa HealthScope con la población a 1 de julio.

## Resultados

| Causa y sexo | Defunciones 2025 | Tasa INE | Población implícita |
|---|---|---|---|
| Alzheimer, ambos sexos | 13.242 | 26,830 | 49.355.199 |
| Alzheimer, hombres | 3.861 | 15,944 | 24.216.006 |
| Alzheimer, mujeres | 9.381 | 37,316 | 25.139.350 |
| Todas las causas, ambos sexos | 441.270 | 894,067 | ≈ 49.355.360 |

- La población implícita es **la misma en las distintas causas** (diferencias del orden de 0,002 %, por el redondeo de las tasas a tres decimales), así que el INE usa un único denominador para todas.
- Es un **0,46 % mayor** que la población a 1 de enero de 2025 (49.128.297; +0,52 % hombres, +0,41 % mujeres). Es lo esperable de una población de **mitad de año** en un país que crece, no de la de 1 de enero.
- La media de tres fechas de HealthScope difiere de la población a 1 de julio en **+0,055 % (2015), +0,043 % (2019), +0,007 % (2022) y +0,071 % (2024)**.
- Por tramos de edad, la población implícita difiere de la de 1 de enero entre −1,8 % y +4,3 %, con el signo que corresponde a las cohortes que envejecen durante el año (por ejemplo, +4,3 % en 95 y más y −1,8 % en 5 a 9 años). No se ha investigado más.

## Qué se concluye

- La definición de la **tasa bruta** coincide con la del INE: con sus propias cifras, 13.242 ÷ 49.355.199 × 100.000 = 26,83.
- El denominador de HealthScope es equivalente al del INE (población de mitad de año) con una diferencia inferior al 0,1 %, así que cambia las tasas en menos de eso.

## Qué no se ha comprobado

- **La tasa estandarizada.** Las tablas 80185 y 80189 no la incluyen. Su reproducción con los scripts del proyecto (21,84 para Alzheimer en 2024) solo comprueba que la API refleja lo que calcula el código, no que el método sea correcto. Falta contrastarla con una fuente externa que publique tasas estandarizadas con la misma población estándar (por ejemplo, Eurostat); no se ha buscado todavía.
- **El año 2024.** El INE da tasas de 2025 en estos ficheros; los valores de 2024 que muestra la web no tienen una cifra oficial con la que compararlos aquí.
- **El salto de 1999.**
