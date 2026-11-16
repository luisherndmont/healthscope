CREATE TABLE IF NOT EXISTS historico_defunciones_por_causa (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    Causa_codigo TEXT NOT NULL,
    Causa_nombre TEXT NOT NULL,
    Sexo TEXT NOT NULL,
    Edad TEXT NOT NULL,
    Periodo INTEGER NOT NULL,
    Total INTEGER,
    
    -- Impide que se duplique la combinación de estos 4 campos
    UNIQUE (Causa_codigo, Sexo, Edad, Periodo)
);
