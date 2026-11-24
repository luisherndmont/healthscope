import sqlite3
from pathlib import Path
from typing import Literal
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles


app = FastAPI()

RUTA_DB = Path(__file__).resolve().parent.parent / "data" / "processed" / "healthscope.db"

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
    conexion = sqlite3.connect(f"file:{RUTA_DB.as_posix()}?mode=ro", uri=True)
    try:
        cursor = conexion.execute(CONSULTA_MORTALIDAD, (causa, sexo, edad, desde, hasta))
        filas = cursor.fetchall()
    finally:
        conexion.close()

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
    causa: Literal["051"] = "051",
    sexo: Literal["Total", "Hombres", "Mujeres"] = "Total",
    desde: int = 1981,
    hasta: int = 2024,
):
    conexion = sqlite3.connect(f"file:{RUTA_DB.as_posix()}?mode=ro", uri=True)
    try:
        filas = conexion.execute(CONSULTA_TASAS, (causa, sexo, desde, hasta)).fetchall()
    finally:
        conexion.close()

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



RUTA_WEB = Path(__file__).resolve().parent / "static"
app.mount("/", StaticFiles(directory=RUTA_WEB, html=True), name="web")