"""Tests de /literatura con una base temporal (no tocan healthscope.db ni internet)."""
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main

SCHEMA = Path(__file__).resolve().parent.parent / "scripts" / "schema.sql"


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    ruta = tmp_path / "prueba.db"
    con = sqlite3.connect(ruta)
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    con.execute("INSERT INTO causas VALUES ('051', 'Enfermedad de Alzheimer', 'V', 'Trastornos mentales')")
    con.executemany(
        "INSERT INTO articulos (PMID, Titulo, Revista, Fecha, Anio, Autores, Tipo, MeSH, Abstract) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("1", "Antiguo", "Revista A", "2020 Jan", 2020, "Perez J", "Journal Article", "Alzheimer Disease", None),
            ("2", "Nuevo", "Revista B", "2025 Mar", 2025, None, "Review", "Alzheimer Disease", "Resumen"),
            ("3", "Solo reciente", "Revista C", "2024", 2024, "Gil A", "Journal Article", None, None),
        ],
    )
    con.executemany(
        "INSERT INTO articulos_causas VALUES (?, ?, ?, 'q', '2026-12-22')",
        [("051", "1", "relevancia"), ("051", "2", "relevancia"), ("051", "3", "reciente")],
    )
    con.commit()
    con.close()
    monkeypatch.setattr(main, "RUTA_DB", ruta)
    return TestClient(main.app)


def test_literatura_por_defecto_ordena_por_anio_descendente(cliente):
    r = cliente.get("/literatura")
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["origen"] == "relevancia"
    assert cuerpo["mensaje"] is None
    assert [a["pmid"] for a in cuerpo["datos"]] == ["2", "1"]


def test_literatura_filtra_por_origen(cliente):
    datos = cliente.get("/literatura", params={"origen": "reciente"}).json()["datos"]
    assert [a["pmid"] for a in datos] == ["3"]


def test_literatura_conserva_los_vacios_como_null(cliente):
    datos = cliente.get("/literatura").json()["datos"]
    nuevo = next(a for a in datos if a["pmid"] == "2")
    assert nuevo["autores"] is None and nuevo["abstract"] == "Resumen"


def test_literatura_sin_resultados_da_mensaje(cliente):
    r = cliente.get("/literatura", params={"causa": "999"})
    assert r.status_code == 200
    assert r.json()["datos"] == []
    assert "No hay artículos" in r.json()["mensaje"]


def test_literatura_origen_invalido_da_422(cliente):
    assert cliente.get("/literatura", params={"origen": "cualquiera"}).status_code == 422


def test_literatura_base_inaccesible_da_503(cliente, monkeypatch, tmp_path):
    monkeypatch.setattr(main, "RUTA_DB", tmp_path / "no_existe.db")
    r = cliente.get("/literatura")
    assert r.status_code == 503
    assert "base de datos" in r.json()["detail"]
