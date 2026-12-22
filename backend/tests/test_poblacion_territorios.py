"""Tests de Procesado_poblacion_territorios.py con un CSV inventado, en el formato real del INE.

No usan el CSV real ni healthscope.db. Cada comunidad tiene 10 personas (5 hombres, 5 mujeres)
por edad simple de 0 a 84, 50 en el agregado «85 y más años» y 900 en «Todas las edades».
Las edades simples de 85+ van vacías antes de 2002, como en los datos reales (desde 2002
suman 50, el agregado: 15 edades de 3 personas y la de «100 y más» con 5).
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))     # para importar los scripts

import bd
import Procesado_poblacion_territorios as pt

PERIODOS = [("1 de enero de", 2001), ("1 de julio de", 2001),
            ("1 de enero de", 2002), ("1 de julio de", 2002),
            ("1 de enero de", 2003), ("1 de julio de", 2003)]
PESO_SEXO = {"Total": 1, "Hombres": 0.5, "Mujeres": 0.5}


def escribir_csv(ruta, territorios=None, desviar_nacional=0):
    """CSV con la estructura de la 56940 (separador «;», miles con punto, periodo en texto)."""
    territorios = territorios or pt.TERRITORIOS
    filas = []
    for territorio in territorios + [pt.NACIONAL]:
        n = 1 if territorio != pt.NACIONAL else len(pt.TERRITORIOS)
        for sexo, peso in PESO_SEXO.items():
            for texto, anio in PERIODOS:
                periodo = f"{texto} {anio}"
                filas.append(("Todas las edades", territorio, sexo, periodo, 900 * peso * n))
                filas.append(("85 y más años", territorio, sexo, periodo, 50 * peso * n))
                for edad in range(85):
                    nombre = "0 años" if edad == 0 else "1 año" if edad == 1 else f"{edad} años"
                    filas.append((nombre, territorio, sexo, periodo, 10 * peso * n))
                for edad in range(85, 101):    # edades simples de 85+: vacías antes de 2002
                    nombre = "100 y más años" if edad == 100 else f"{edad} años"
                    valor = None if anio < 2002 else (5 if edad == 100 else 3) * peso * n
                    filas.append((nombre, territorio, sexo, periodo, valor))
    df = pd.DataFrame(filas, columns=["Edad simple", "Comunidades y ciudades autónomas",
                                      "Sexo", "Periodo", "Total"])
    if desviar_nacional:
        df.loc[(df["Comunidades y ciudades autónomas"] == pt.NACIONAL)
               & (df["Edad simple"] == "Todas las edades"), "Total"] += desviar_nacional
    df["Total"] = df["Total"].map(lambda v: None if pd.isna(v) else f"{int(v):,}".replace(",", "."))
    df.to_csv(ruta, sep=";", index=False, encoding="utf-8-sig")


@pytest.fixture
def csv_falso(tmp_path, monkeypatch):
    ruta = tmp_path / "56940.csv"
    escribir_csv(ruta)
    monkeypatch.setattr(pt, "RUTA_ENTRADA", ruta)
    monkeypatch.setattr(bd, "RUTA_BD", tmp_path / "prueba.db")
    return ruta


def test_el_proceso_completo_carga_las_dos_tablas(csv_falso):
    pt.main()
    con = sqlite3.connect(bd.RUTA_BD)
    try:
        # 19 territorios x 3 sexos x 15 filas de edad (14 tramos + total) x 3 años (2001-2003)
        assert con.execute("SELECT COUNT(*) FROM poblacion_territorios").fetchone()[0] == 19 * 3 * 15 * 3
        assert con.execute("SELECT COUNT(DISTINCT Territorio) FROM poblacion_territorios").fetchone()[0] == 19
        assert con.execute("SELECT COUNT(*) FROM poblacion_territorios WHERE Territorio = 'Total Nacional'"
                           ).fetchone()[0] == 0
        assert con.execute("SELECT SUM(Peso), COUNT(*) FROM poblacion_estandar_territorios").fetchone() == (100000, 14)
    finally:
        con.close()


def media(con, edad, periodo, sexo="Total", territorio="13 Madrid, Comunidad de"):
    return con.execute("SELECT Media FROM poblacion_territorios WHERE Territorio = ? AND Sexo = ? "
                       "AND Edad = ? AND Periodo = ?", (territorio, sexo, edad, periodo)).fetchone()[0]


def test_los_tramos_suman_las_edades_simples_y_la_media_es_la_de_las_tres_fechas(csv_falso):
    pt.main()
    con = sqlite3.connect(bd.RUTA_BD)
    try:
        assert media(con, "Menos de 1 año", 2001) == 10
        assert media(con, "De 1 a 14 años", 2001) == 140
        assert media(con, "De 15 a 29 años", 2002) == 150
        assert media(con, "De 30 a 39 años", 2002) == 100
        assert media(con, "De 80 a 84 años", 2002) == 50
        assert media(con, "85 y más años", 2002) == 50
        assert media(con, "Todas las edades", 2002) == 900
        assert media(con, "De 1 a 14 años", 2002, sexo="Hombres") == 70
    finally:
        con.close()


def test_el_ultimo_anio_no_tiene_media_porque_falta_el_enero_siguiente(csv_falso):
    pt.main()
    con = sqlite3.connect(bd.RUTA_BD)
    try:
        assert media(con, "Todas las edades", 2003) is None
        filas_vacias = con.execute("SELECT DISTINCT Periodo FROM poblacion_territorios WHERE Media IS NULL").fetchall()
        assert filas_vacias == [(2003,)]
    finally:
        con.close()


def test_recargar_es_repetible(csv_falso):
    pt.main()
    pt.main()
    con = sqlite3.connect(bd.RUTA_BD)
    try:
        assert con.execute("SELECT COUNT(*) FROM poblacion_territorios").fetchone()[0] == 19 * 3 * 15 * 3
    finally:
        con.close()


def test_se_detiene_si_las_comunidades_no_suman_el_total_nacional(tmp_path, monkeypatch):
    ruta = tmp_path / "56940.csv"
    escribir_csv(ruta, desviar_nacional=1000)
    monkeypatch.setattr(pt, "RUTA_ENTRADA", ruta)
    monkeypatch.setattr(bd, "RUTA_BD", tmp_path / "prueba.db")
    with pytest.raises(AssertionError, match="total nacional|tramos no suman"):
        pt.main()
    assert not (tmp_path / "prueba.db").exists()        # no se carga nada


def test_se_detiene_si_falta_una_comunidad(tmp_path, monkeypatch):
    ruta = tmp_path / "56940.csv"
    escribir_csv(ruta, territorios=pt.TERRITORIOS[:-1])
    monkeypatch.setattr(pt, "RUTA_ENTRADA", ruta)
    with pytest.raises(AssertionError, match="Territorios"):
        pt.leer_y_filtrar()


def test_los_pesos_agrupados_suman_100000_y_tienen_los_14_tramos():
    pesos = pt.calcular_pesos().set_index("Edad")["Peso"]
    assert pesos.sum() == 100_000
    assert list(pesos.index.sort_values()) == sorted(pt.ETIQUETAS)
    assert pesos["De 1 a 14 años"] == 15000          # 4.000 + 5.500 + 5.500
    assert pesos["85 y más años"] == 2500            # 1.500 + 800 + 200


def test_las_etiquetas_coinciden_con_las_de_la_tabla_10803():
    """Los 13 primeros tramos deben llamarse igual que en las defunciones, o el JOIN no une nada."""
    scripts = Path(__file__).resolve().parent.parent / "scripts" / "Procesado_territorios.py"
    import re
    texto = scripts.read_text(encoding="utf-8")
    for etiqueta in pt.ETIQUETAS[:-1]:
        assert f'"{etiqueta}"' in texto, f"{etiqueta} no aparece en Procesado_territorios.py"
