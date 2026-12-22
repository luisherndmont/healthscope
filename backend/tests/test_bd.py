"""Pruebas de la carga en SQLite (bd.py): atomicidad y tipos. No usan healthscope.db."""

import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))     # para importar bd

import bd


@pytest.fixture
def base(monkeypatch, tmp_path):
    """Base temporal con el esquema y una causa; no toca la base real."""
    monkeypatch.setattr(bd, "RUTA_BD", tmp_path / "prueba.db")
    bd.recargar_tabla(pd.DataFrame([{"Causa_codigo": "051", "Causa_nombre": "Alzheimer",
                                     "Grupo_codigo": "050-052", "Grupo_nombre": "VI-VIII.Nervioso"}]), "causas")
    return bd.RUTA_BD


def articulos(*pmids):
    return pd.DataFrame({"PMID": list(pmids), "Titulo": [f"titulo {p}" for p in pmids]})


def vinculos(*pmids, origen="relevancia"):
    return pd.DataFrame({"Causa_codigo": "051", "PMID": list(pmids), "Origen": origen,
                         "Posicion": range(1, len(pmids) + 1), "Consulta": "q", "Fecha_carga": "2026-12-03"})


def contar(ruta, tabla):
    con = sqlite3.connect(ruta)
    try:
        return con.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0]
    finally:
        con.close()


def test_si_falla_la_segunda_tabla_la_primera_conserva_sus_datos(base):
    bd.recargar_tablas({"articulos": articulos("1", "2"), "articulos_causas": vinculos("1", "2")})

    with pytest.raises(sqlite3.IntegrityError):
        # El origen no es válido: la segunda tabla falla
        bd.recargar_tablas({"articulos": articulos("9"), "articulos_causas": vinculos("9", origen="otro")})

    con = sqlite3.connect(base)
    assert {f[0] for f in con.execute("SELECT PMID FROM articulos")} == {"1", "2"}
    assert contar(base, "articulos_causas") == 2
    con.close()


def test_recargar_dos_veces_no_duplica(base):
    for _ in range(2):
        bd.recargar_tablas({"articulos": articulos("1"), "articulos_causas": vinculos("1")})
    assert contar(base, "articulos") == 1


def test_los_vacios_se_guardan_como_null(base):
    df = pd.DataFrame({"PMID": ["1"], "Titulo": ["t"], "Anio": pd.array([pd.NA], dtype="Int64"),
                       "Abstract": [None]})
    bd.recargar_tabla(df, "articulos")
    con = sqlite3.connect(base)
    assert con.execute("SELECT Anio, Abstract FROM articulos").fetchone() == (None, None)
    con.close()


def test_los_enteros_y_los_decimales_se_guardan_bien(base):
    df = pd.DataFrame({"Sexo": ["Total", "Total"], "Edad": ["a", "b"], "Periodo": [2024, 2025],
                       "Territorio": ["Nacional"] * 2, "Media": [1.5, float("nan")]})
    bd.recargar_tabla(df, "poblacion")
    con = sqlite3.connect(base)
    assert con.execute("SELECT Periodo, Media FROM poblacion ORDER BY Periodo").fetchall() == [(2024, 1.5), (2025, None)]
    con.close()


def test_tabla_no_permitida(base):
    with pytest.raises(ValueError):
        bd.recargar_tabla(articulos("1"), "sqlite_master")


def test_columna_que_no_existe(base):
    df = articulos("1").assign(Inventada=1)
    with pytest.raises(AssertionError):
        bd.recargar_tabla(df, "articulos")
