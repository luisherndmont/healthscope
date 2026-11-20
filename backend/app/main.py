import sqlite3
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

app = FastAPI()

RUTA_DB = Path(__file__).resolve().parent.parent / "data" / "processed" / "healthscope.db"

CONSULTA = """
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
        cursor = conexion.execute(CONSULTA, (causa, sexo, edad, desde, hasta))
        filas = cursor.fetchall()
    finally:
        conexion.close()

    return {
        "causa": causa,
        "sexo": sexo,
        "edad": edad,
        "datos": [{"anio": anio, "defunciones": total} for anio, total in filas],
    }



RUTA_WEB = Path(__file__).resolve().parent / "static"
app.mount("/", StaticFiles(directory=RUTA_WEB, html=True), name="web")