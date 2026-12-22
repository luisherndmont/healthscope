import sqlite3
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles


app = FastAPI()

RUTA_DB = Path(__file__).resolve().parent.parent / "data" / "processed" / "healthscope.db"


def leer_bd(sql, parametros=()):
    """Ejecuta una consulta de solo lectura y devuelve todas las filas.

    Si la base no existe o falla, responde 503 con un mensaje claro en lugar de un 500 sin
    explicación. Se abre en modo solo lectura (mode=ro): la API no puede modificar nada.
    """
    try:
        conexion = sqlite3.connect(f"file:{RUTA_DB.as_posix()}?mode=ro", uri=True)
        try:
            return conexion.execute(sql, parametros).fetchall()
        finally:
            conexion.close()
    except sqlite3.Error:
        raise HTTPException(status_code=503, detail="No se pudo leer la base de datos.")

#--------------------------------------------------------------------------------------------------
#Causas (catálogo de las 105 causas de la lista reducida del INE)
#--------------------------------------------------------------------------------------------------

CONSULTA_CAUSAS = """
SELECT
    c.Causa_codigo,
    c.Causa_nombre,
    c.Grupo_codigo,
    c.Grupo_nombre,
    EXISTS (SELECT 1 FROM articulos_causas AS ac WHERE ac.Causa_codigo = c.Causa_codigo) AS tiene_literatura
FROM causas AS c
ORDER BY c.Grupo_codigo, c.Causa_codigo
"""


@app.get("/causas")
def info_causas():
    filas = leer_bd(CONSULTA_CAUSAS)
    return {
        "datos": [
            {
                "codigo": codigo,
                "nombre": nombre,
                "grupo_codigo": grupo_codigo,
                "grupo_nombre": grupo_nombre,
                "tiene_literatura": bool(tiene_literatura),
            }
            for codigo, nombre, grupo_codigo, grupo_nombre, tiene_literatura in filas
        ]
    }

#--------------------------------------------------------------------------------------------------
#Mortalidad
#--------------------------------------------------------------------------------------------------

CONSULTA_MORTALIDAD = """
SELECT Periodo AS anio, Total AS defunciones
FROM historico_defunciones_por_causa
WHERE Causa_codigo = ?
  AND Sexo = ?
  AND Edad = ?
  AND Periodo BETWEEN ? AND ?
ORDER BY Periodo
"""

@app.get("/mortalidad")
def info_mortalidad(
    causa: str = "051",
    sexo: str = "Total",
    edad: str = "Todas las edades",
    desde: int = 1980,
    hasta: int = 2024,
):
    filas = leer_bd(CONSULTA_MORTALIDAD, (causa, sexo, edad, desde, hasta))

    return {
        "causa": causa,
        "sexo": sexo,
        "edad": edad,
        "datos": [{"anio": anio, "defunciones": total} for anio, total in filas],
    }

#--------------------------------------------------------------------------------------------------
#Tasas
#--------------------------------------------------------------------------------------------------

CONSULTA_TASAS = """
WITH tasa_bruta AS(
    SELECT
        Causa_codigo,
        Sexo,
        Periodo,
        Defunciones,
        tasa_por_100000 AS tasa_bruta
    FROM tasas_edad
    WHERE Edad= 'Todas las edades'
)
SELECT
    tb.Periodo,
    tb.Defunciones,
    tb.tasa_bruta AS Tasa_bruta,
    te.tasa_estandarizada_por_100000 AS Tasa_estandarizada
FROM tasa_bruta AS tb
INNER JOIN tasas_estandarizadas AS te ON
    te.Causa_codigo = tb.Causa_codigo AND
    te.Sexo = tb.Sexo AND
    te.Periodo = tb.Periodo
WHERE tb.Causa_codigo = ?
  AND tb.Sexo = ?
  AND tb.Periodo BETWEEN ? AND ?
ORDER BY tb.Periodo
"""

UMBRAL_DEFUNCIONES = 20


@app.get("/tasas")
def info_tasas(
    causa: str = "051",
    sexo: Literal["Total", "Hombres", "Mujeres"] = "Total",
    desde: int = 1981,
    hasta: int = 2024,
):
    # La causa debe estar en el catálogo: una causa desconocida es un error, no «sin datos»
    if not leer_bd("SELECT 1 FROM causas WHERE Causa_codigo = ?", (causa,)):
        raise HTTPException(status_code=404, detail=f"La causa {causa} no existe en el catálogo.")
    filas = leer_bd(CONSULTA_TASAS, (causa, sexo, desde, hasta))

    return {
        "causa": causa,
        "sexo": sexo,
        "unidad": "defunciones por 100.000 habitantes",
        "umbral_defunciones": UMBRAL_DEFUNCIONES,
        "datos": [
            {
                "anio": anio,
                "defunciones": defunciones,
                "tasa_bruta": tasa_bruta,
                "tasa_estandarizada": tasa_estandarizada,
                "pocas_defunciones": defunciones < UMBRAL_DEFUNCIONES,
            }
            for anio, defunciones, tasa_bruta, tasa_estandarizada in filas
        ],
    }



#--------------------------------------------------------------------------------------------------
#Mapa (tasas por comunidad autónoma en un año)
#--------------------------------------------------------------------------------------------------

# Nombre que se muestra, por código INE. Los de la tabla 10803 ("13 Madrid, Comunidad de") son
# poco legibles; el código es el mismo que usa comunidades.geojson.
NOMBRES_COMUNIDADES = {
    "01": "Andalucía", "02": "Aragón", "03": "Asturias", "04": "Illes Balears",
    "05": "Canarias", "06": "Cantabria", "07": "Castilla y León", "08": "Castilla-La Mancha",
    "09": "Cataluña", "10": "Comunitat Valenciana", "11": "Extremadura", "12": "Galicia",
    "13": "Madrid", "14": "Murcia", "15": "Navarra", "16": "País Vasco", "17": "La Rioja",
    "18": "Ceuta", "19": "Melilla",
}

# Las comunidades solo tienen edades simples de 85+ desde 2002, así que los tres últimos tramos de
# la tabla 10803 se unen en «85 y más años» (decisión 23). Los pesos ya vienen agrupados igual.
# Defunciones y población se cruzan por comunidad y tramo; la tasa estandarizada solo se da si
# están los 14 tramos (HAVING), igual que en las vistas de /tasas. Se excluyen Nacional y
# Extranjero (sin población propia).
CONSULTA_MAPA = """
WITH muertes AS (
    SELECT
        Territorio,
        CASE WHEN Edad IN ('De 85 a 89 años', 'De 90 a 94 años', '95 y más años')
             THEN '85 y más años' ELSE Edad END AS Tramo,
        SUM(Total) AS defunciones
    FROM historico_defunciones_por_comunidades
    WHERE Causa_codigo = ? AND Sexo = ? AND Periodo = ?
      AND Edad <> 'Todas las edades'
      AND Territorio NOT IN ('Nacional', 'Extranjero')
    GROUP BY Territorio, Tramo
),
estandarizada AS (
    SELECT
        m.Territorio,
        SUM(e.Peso * m.defunciones * 100000.0 / p.Media) / SUM(e.Peso) AS tasa_estandarizada
    FROM muertes AS m
    INNER JOIN poblacion_estandar_territorios AS e ON e.Edad = m.Tramo
    INNER JOIN poblacion_territorios AS p ON
        p.Territorio = m.Territorio AND p.Edad = m.Tramo AND p.Sexo = ? AND p.Periodo = ?
    WHERE p.Media IS NOT NULL
    GROUP BY m.Territorio
    HAVING SUM(e.Peso) = 100000
)
SELECT
    h.Territorio,
    h.Total AS defunciones,
    h.Total * 100000.0 / p.Media AS tasa_bruta,
    s.tasa_estandarizada
FROM historico_defunciones_por_comunidades AS h
LEFT JOIN poblacion_territorios AS p ON
    p.Territorio = h.Territorio AND p.Edad = 'Todas las edades' AND p.Sexo = h.Sexo AND p.Periodo = h.Periodo
LEFT JOIN estandarizada AS s ON s.Territorio = h.Territorio
WHERE h.Causa_codigo = ? AND h.Sexo = ? AND h.Periodo = ? AND h.Edad = 'Todas las edades'
  AND h.Territorio NOT IN ('Nacional', 'Extranjero')
ORDER BY h.Territorio
"""


@app.get("/mapa")
def info_mapa(
    causa: str = "051",
    sexo: Literal["Total", "Hombres", "Mujeres"] = "Total",
    anio: int = Query(2024, ge=1981),
):
    if not leer_bd("SELECT 1 FROM causas WHERE Causa_codigo = ?", (causa,)):
        raise HTTPException(status_code=404, detail=f"La causa {causa} no existe en el catálogo.")
    filas = leer_bd(CONSULTA_MAPA, (causa, sexo, anio, sexo, anio, causa, sexo, anio))

    datos = []
    for territorio, defunciones, tasa_bruta, tasa_estandarizada in filas:
        codigo = territorio[:2]                        # "13 Madrid, Comunidad de" -> "13"
        datos.append({
            "codigo": codigo,
            "territorio": NOMBRES_COMUNIDADES.get(codigo, territorio),
            "defunciones": defunciones,
            "tasa_bruta": tasa_bruta,
            "tasa_estandarizada": tasa_estandarizada,
            "pocas_defunciones": defunciones < UMBRAL_DEFUNCIONES,
        })

    return {
        "causa": causa,
        "sexo": sexo,
        "anio": anio,
        "unidad": "defunciones por 100.000 habitantes",
        "umbral_defunciones": UMBRAL_DEFUNCIONES,
        "mensaje": None if datos else "No hay datos por comunidad para esta causa y este año.",
        "datos": datos,
    }


#--------------------------------------------------------------------------------------------------
#Literatura (artículos de PubMed ya guardados en la base; la API nunca llama a PubMed)
#--------------------------------------------------------------------------------------------------

CONSULTA_LITERATURA = """
SELECT
    a.PMID,
    a.Titulo,
    a.Revista,
    a.Fecha,
    a.Anio,
    a.Fecha_origen,
    ac.Posicion,
    a.Autores,
    a.Tipo,
    a.MeSH,
    a.Abstract
FROM articulos_causas AS ac
INNER JOIN articulos AS a ON a.PMID = ac.PMID
WHERE ac.Causa_codigo = ?
  AND ac.Origen = ?
-- relevancia: el orden de PubMed; reciente: del año más nuevo al más antiguo
ORDER BY CASE WHEN ac.Origen = 'relevancia' THEN ac.Posicion END, a.Anio DESC, ac.Posicion
"""


@app.get("/literatura")
def info_literatura(
    causa: str = "051",
    origen: Literal["relevancia", "reciente"] = "relevancia",
):
    filas = leer_bd(CONSULTA_LITERATURA, (causa, origen))

    return {
        "causa": causa,
        "origen": origen,
        "mensaje": None if filas else "No hay artículos guardados para esta causa y este criterio.",
        "datos": [
            {
                "pmid": pmid,
                "titulo": titulo,
                "revista": revista,
                "fecha": fecha,
                "anio": anio,
                "fecha_origen": fecha_origen,
                "posicion": posicion,
                "autores": autores,
                "tipo": tipo,
                "mesh": mesh,
                "abstract": abstract,
            }
            for pmid, titulo, revista, fecha, anio, fecha_origen, posicion, autores, tipo, mesh, abstract in filas
        ],
    }


RUTA_WEB = Path(__file__).resolve().parent / "static"
app.mount("/", StaticFiles(directory=RUTA_WEB, html=True), name="web")