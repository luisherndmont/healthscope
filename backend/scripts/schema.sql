-- Catálogo de las 105 causas individuales de la lista reducida del INE, con su capítulo.
-- Lo carga Procesado_territorios.py; las tablas de defunciones por comunidad guardan
-- solo el código de la causa y se unen a esta tabla para obtener los nombres.
CREATE TABLE IF NOT EXISTS causas (
    Causa_codigo TEXT NOT NULL PRIMARY KEY,
    Causa_nombre TEXT NOT NULL,
    Grupo_codigo TEXT NOT NULL,
    Grupo_nombre TEXT NOT NULL
);



CREATE TABLE IF NOT EXISTS articulos (
    PMID TEXT NOT NULL PRIMARY KEY,
    Titulo TEXT NOT NULL,
    Revista TEXT,
    Fecha TEXT,        -- tal como la da PubMed (a veces solo año y mes)
    Anio INTEGER,      -- para ordenar y filtrar
    Autores TEXT,
    Tipo TEXT,
    MeSH TEXT,
    Abstract TEXT      -- vacío si el artículo no tiene; preparado para el RAG
);

CREATE TABLE IF NOT EXISTS articulos_causas (
    Causa_codigo TEXT NOT NULL REFERENCES causas (Causa_codigo),
    PMID TEXT NOT NULL REFERENCES articulos (PMID),
    Origen TEXT NOT NULL CHECK (Origen IN ('relevancia', 'reciente')),
    Consulta TEXT NOT NULL,
    Fecha_carga TEXT NOT NULL,
    PRIMARY KEY (Causa_codigo, PMID, Origen)
) WITHOUT ROWID;





-- Defunciones por causa, sexo, edad, territorio y año (tabla 10803 del INE).
-- Sin columna id y WITHOUT ROWID: la propia clave primaria ordena la tabla, así que no
-- hace falta un índice aparte (con ~5 millones de filas duplicaría el espacio).
-- El orden de la clave sirve a las consultas por causa, territorio y sexo.
-- Sexo = 'Total' y Edad = 'Todas las edades' son sumas de otras filas: filtrar siempre
-- por un valor concreto de ambos, o se cuentan las defunciones dos veces.
CREATE TABLE IF NOT EXISTS historico_defunciones_por_comunidades (
    Causa_codigo TEXT NOT NULL REFERENCES causas (Causa_codigo),
    Territorio TEXT NOT NULL,
    Sexo TEXT NOT NULL,
    Edad TEXT NOT NULL,
    Periodo INTEGER NOT NULL,
    Total INTEGER NOT NULL CHECK (Total >= 0),
    PRIMARY KEY (Causa_codigo, Territorio, Sexo, Edad, Periodo)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS historico_defunciones_por_causa(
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