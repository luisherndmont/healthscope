"""Comprobaciones de la tabla de defunciones por comunidad ya cargada en SQLite.

Necesitan haber ejecutado antes `Procesado_territorios.py` (y `Procesado_causas.py`).
Se lanzan desde `backend/` con `python -m pytest`.
"""

import sqlite3
from pathlib import Path

import pytest

RUTA_BD = Path(__file__).resolve().parents[1] / "data" / "processed" / "healthscope.db"


@pytest.fixture(scope="module")
def conexion():
    if not RUTA_BD.exists():
        pytest.skip("No existe la base de datos: ejecuta los scripts de carga")
    con = sqlite3.connect(f"file:{RUTA_BD.as_posix()}?mode=ro", uri=True)
    try:
        hay = con.execute("SELECT COUNT(*) FROM historico_defunciones_por_comunidades").fetchone()[0]
    except sqlite3.OperationalError:
        con.close()
        pytest.skip("La tabla de comunidades no existe: ejecuta Procesado_territorios.py")
    if hay == 0:
        con.close()
        pytest.skip("La tabla de comunidades está vacía: ejecuta Procesado_territorios.py")
    yield con
    con.close()


def test_cuadricula_completa(conexion):
    """105 causas x 3 sexos x 17 edades x 21 territorios x todos los años de la serie."""
    anios = conexion.execute(
        "SELECT COUNT(DISTINCT Periodo) FROM historico_defunciones_por_comunidades").fetchone()[0]
    filas = conexion.execute("SELECT COUNT(*) FROM historico_defunciones_por_comunidades").fetchone()[0]
    assert filas == 105 * 3 * 17 * 21 * anios, f"Filas inesperadas: {filas:,} con {anios} años"


def test_causas_y_capitulos(conexion):
    assert conexion.execute("SELECT COUNT(*) FROM causas").fetchone()[0] == 105
    # El COVID cuelga del capítulo de enfermedades infecciosas (verificado en la auditoría de la 10803)
    capitulo = conexion.execute(
        "SELECT Grupo_codigo FROM causas WHERE Causa_codigo = '00A'").fetchone()[0]
    assert capitulo == "001-008", f"Capítulo del COVID: {capitulo}"
    assert "Alzheimer" in conexion.execute(
        "SELECT Causa_nombre FROM causas WHERE Causa_codigo = '051'").fetchone()[0]


def test_todas_las_causas_tienen_catalogo(conexion):
    huerfanas = conexion.execute("""
        SELECT COUNT(DISTINCT h.Causa_codigo)
        FROM historico_defunciones_por_comunidades AS h
        LEFT JOIN causas AS c USING (Causa_codigo)
        WHERE c.Causa_codigo IS NULL""").fetchone()[0]
    assert huerfanas == 0, "Hay causas sin fila en el catálogo"


def test_nacional_coincide_con_la_tabla_7947(conexion):
    """La serie nacional de la 10803 debe ser la misma que la de la 7947 (Alzheimer)."""
    diferencias = conexion.execute("""
        SELECT COUNT(*)
        FROM historico_defunciones_por_comunidades AS c
        JOIN historico_defunciones_por_causa AS n
          ON n.Causa_codigo = c.Causa_codigo AND n.Sexo = c.Sexo
         AND n.Edad = c.Edad AND n.Periodo = c.Periodo
        WHERE c.Causa_codigo = '051' AND c.Territorio = 'Nacional' AND c.Total <> n.Total""").fetchone()[0]
    comparadas = conexion.execute("""
        SELECT COUNT(*) FROM historico_defunciones_por_comunidades AS c
        JOIN historico_defunciones_por_causa AS n
          ON n.Causa_codigo = c.Causa_codigo AND n.Sexo = c.Sexo
         AND n.Edad = c.Edad AND n.Periodo = c.Periodo
        WHERE c.Causa_codigo = '051' AND c.Territorio = 'Nacional'""").fetchone()[0]
    assert comparadas > 0, "No hay filas que comparar: falta cargar la 7947"
    assert diferencias == 0, f"{diferencias} filas de la serie nacional difieren de la 7947"


def test_nacional_es_la_suma_de_territorios(conexion):
    """Nacional = 19 territorios + Extranjero (el Extranjero forma parte del total nacional)."""
    nacional, suma = conexion.execute("""
        SELECT
            SUM(CASE WHEN Territorio = 'Nacional' THEN Total END),
            SUM(CASE WHEN Territorio <> 'Nacional' THEN Total END)
        FROM historico_defunciones_por_comunidades
        WHERE Causa_codigo = '051' AND Sexo = 'Total' AND Edad = 'Todas las edades'
          AND Periodo = 2024""").fetchone()
    assert nacional == suma, f"Nacional {nacional} frente a la suma de territorios {suma}"
