-- Consulta 1: Muertes de mujeres >= 85 años desde 2018
SELECT 
    Periodo as Año,
    SUM(Total) as Muertes_mujeres
FROM historico_defunciones_por_causa
WHERE Sexo = 'Mujeres' AND 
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
WHERE Periodo = 2024
  AND Edad = 'Todas las edades'
GROUP BY Sexo;


--Consulta 3: Necesito que identifiques en qué años y en qué grupo de edad concreto 
--(excluyendo el total general de 'Todas las edades') se superaron las 4.000 defunciones 
--en un mismo año sumando ambos sexos, y que para cada uno de esos casos me muestres también 
--qué porcentaje representaron las mujeres respecto a ese total.
--Ordénalo de mayor a menor número total de fallecimientos.

WITH mas_de_4000_por_año AS (
    SELECT 
        Periodo AS Año,
        Edad AS Rango_edad,
        SUM(Total) AS Total_defunciones
    FROM historico_defunciones_por_causa
    WHERE Edad != 'Todas las edades' AND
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
FROM mas_de_400_por_año AS m
JOIN historico_defunciones_por_causa AS h
    ON h.Periodo = m.Año
    AND h.Edad = m.Rango_edad 
WHERE h.Sexo = 'Mujeres'
GROUP BY m.Año, m.Rango_edad, m.Total_defunciones
ORDER BY m.Total_defunciones DESC;


