CREATE TABLE IF NOT EXISTS historico_defunciones_por_causa (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    Grupo_codigo TEXT NOT NULL,
    Grupo_nombre TEXT NOT NULL,
    Causa_codigo TEXT NOT NULL,
    Causa_nombre TEXT NOT NULL,
    Sexo TEXT NOT NULL,
    Edad TEXT NOT NULL,
    Periodo INTEGER NOT NULL,
    Total INTEGER,
    
    -- Impide que se duplique la combinación de estos 4 campos
    UNIQUE (Causa_codigo, Sexo, Edad, Periodo)
);

CREATE TABLE IF NOT EXISTS poblacion (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    Sexo TEXT NOT NULL,
    Edad TEXT NOT NULL,
    Periodo INTEGER NOT NULL,
    Territorio TEXT NOT NULL,
    Media REAL, 

    UNIQUE (Sexo, Edad, Periodo, Territorio)
);


DROP VIEW IF EXISTS tasas_edad;
CREATE VIEW IF NOT EXISTS tasas_edad AS
SELECT 
    h.Causa_codigo,
    h.Causa_nombre,
    h.Periodo,
    h.Sexo,
    h.Edad,
    h.Total AS defunciones,
    p.Media AS poblacion,
    (h.Total / p.Media )* 100000.0 AS tasa_por_100000
FROM historico_defunciones_por_causa AS h
INNER JOIN poblacion AS p ON 
    h.Sexo = p.Sexo AND
    h.Edad = p.Edad AND
    h.Periodo = p.Periodo;


CREATE TABLE IF NOT EXISTS poblacion_estandar(
    Edad TEXT NOT NULL PRIMARY KEY,
    Peso INTEGER NOT NULL
);

DROP VIEW IF EXISTS tasas_estandarizadas;
CREATE VIEW IF NOT EXISTS tasas_estandarizadas AS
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