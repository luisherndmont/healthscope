-- Consulta 1: Muertes de mujeres >= 85 años desde 2018
SELECT 
    Periodo as Año,
    SUM(Total) as Muertes_mujeres
FROM historico_defunciones_por_causa
WHERE Causa_codigo = '051' AND
    Sexo = 'Mujeres' AND 
    (Edad = 'De 85 a 89 años' OR
     Edad = 'De 90 a 94 años' OR 
     Edad = '95 y más años') AND
     Periodo >= 2018
GROUP BY Periodo
ORDER BY Periodo DESC;


-- Consulta 2: Comparativa total entre hombres y mujeres en 2024
SELECT 
    Sexo,
    SUM(Total) AS Total_2024
FROM historico_defunciones_por_causa
WHERE Causa_codigo = '051'
  AND Periodo = 2024
  AND Edad = 'Todas las edades'
GROUP BY Sexo;


--Consulta 3: Necesito que identifiques en qué años y en qué grupo de edad concreto 
--(excluyendo el total general de 'Todas las edades') se superaron las 4.000 defunciones 
--en un mismo año sumando ambos sexos, y que para cada uno de esos casos me muestres también 
--qué porcentaje representaron las mujeres respecto a ese total.
--Ordénalo de mayor a menor número total de fallecimientos.

WITH mas_de_4000_por_anio AS (
    SELECT 
        Periodo AS Año,
        Edad AS Rango_edad,
        SUM(Total) AS Total_defunciones
    FROM historico_defunciones_por_causa
    WHERE Causa_codigo = '051' AND
        Edad != 'Todas las edades' AND
        Sexo = 'Total'
    GROUP BY Periodo, Edad
    HAVING SUM(Total) > 4000 
)
SELECT
    m.Año,
    m.Rango_edad,
    m.Total_defunciones,
    ROUND((100.0*SUM(h.Total)) / m.Total_defunciones , 2)
    AS Porcentaje_mujeres
FROM mas_de_4000_por_anio AS m
JOIN historico_defunciones_por_causa AS h
    ON h.Periodo = m.Año
    AND h.Edad = m.Rango_edad 
WHERE h.Causa_codigo = '051' AND h.Sexo = 'Mujeres'
GROUP BY m.Año, m.Rango_edad, m.Total_defunciones
ORDER BY m.Total_defunciones DESC;


--Consulta 4 (Calculo de tasas)

SELECT 
    h.Periodo,
    h.Sexo,
    h.Edad,
    h.Total AS defunciones,
    p.Media AS poblacion,
    ROUND((h.Total / p.Media )* 100000.0, 2) AS tasa_por_100000
FROM historico_defunciones_por_causa AS h
INNER JOIN poblacion AS p ON 
    h.Sexo = p.Sexo AND
    h.Edad = p.Edad AND
    h.Periodo = p.Periodo
WHERE h.Causa_codigo = '051' AND h.Periodo = 2024 AND h.Sexo = 'Total'
ORDER BY h.Sexo, h.Edad, h.Periodo;


--Consulta 5 (Porcentaje de población mayor de 85)

SELECT
    Periodo,
    SUM(CASE WHEN Edad IN ('De 85 a 89 años', 'De 90 a 94 años', '95 y más años') THEN Media END) AS Poblacion,
    SUM(CASE WHEN Edad = 'Todas las edades' THEN Media END) AS total_poblacion,
    SUM(CASE WHEN Edad IN ('De 85 a 89 años', 'De 90 a 94 años', '95 y más años') THEN Media END) / SUM(CASE WHEN Edad = 'Todas las edades' THEN Media END)* 100.0 AS pct_poblacion_mayor
FROM poblacion
WHERE Sexo = 'Total'
GROUP BY Periodo;


--Consulta 6 (Tasa estandarizada)
SELECT
    t.Causa_codigo,
    t.Sexo,
    t.Periodo,
    SUM(pe.Peso*t.tasa_por_100000)/SUM(pe.Peso) AS tasa_estandarizada_por_100000
FROM poblacion_estandar AS pe
INNER JOIN tasas_edad AS t ON
    pe.Edad = t.Edad
GROUP BY t.Causa_codigo, t.Sexo, t.Periodo
HAVING SUM(pe.Peso) = 100000;


--Consulta 7 (Control: filas de tasas_edad sin tasa; se espera solo 2025)
SELECT *
FROM tasas_edad
WHERE tasa_por_100000 IS NULL;

--Consulta 8
SELECT Periodo, Total
FROM historico_defunciones_por_comunidades
WHERE Causa_codigo = '051' AND Territorio = 'Nacional'
  AND Sexo = 'Total' AND Edad = 'Todas las edades'
ORDER BY Periodo;

--Consulta 9
SELECT ac.Origen, MIN(a.Anio), MAX(a.Anio), COUNT(*) 
FROM articulos_causas AS ac JOIN articulos AS a USING (PMID)
GROUP BY ac.Origen;