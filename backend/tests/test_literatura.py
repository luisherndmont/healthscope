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
        "INSERT INTO articulos (PMID, Titulo, Revista, Fecha, Anio, Fecha_origen, Autores, Tipo, MeSH, Abstract) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("1", "Antiguo", "Revista A", "2020 Jan", 2020, "revista", "Perez J", "Journal Article", "Alzheimer Disease", None),
            ("2", "Nuevo", "Revista B", "2025-03-04", 2025, "electronica", None, "Review", "Alzheimer Disease", "Resumen"),
            ("3", "Reciente 1", "Revista C", "2024-05-06", 2024, "electronica", "Gil A", "Journal Article", None, None),
            ("4", "Reciente 2", "Revista D", "2026-01-02", 2026, "electronica", None, "Journal Article", None, None),
            ("5", "Reciente 3", "Revista E", "2026-02-03", 2026, "electronica", None, "Journal Article", None, None),
        ],
    )
    # Relevancia: el 1.º de PubMed es el más antiguo (para comprobar que no se ordena por año).
    # Reciente: se ordena por año descendente y, a igual año, por la posición de PubMed.
    con.executemany(
        "INSERT INTO articulos_causas VALUES (?, ?, ?, ?, 'q', '2026-12-22')",
        [("051", "1", "relevancia", 1), ("051", "2", "relevancia", 2),
         ("051", "3", "reciente", 1), ("051", "4", "reciente", 2), ("051", "5", "reciente", 3)],
    )
    con.commit()
    con.close()
    monkeypatch.setattr(main, "RUTA_DB", ruta)
    return TestClient(main.app)


def test_literatura_por_defecto_respeta_el_orden_de_relevancia_de_pubmed(cliente):
    r = cliente.get("/literatura")
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["origen"] == "relevancia"
    assert cuerpo["mensaje"] is None
    assert [a["pmid"] for a in cuerpo["datos"]] == ["1", "2"]
    assert [a["posicion"] for a in cuerpo["datos"]] == [1, 2]


def test_literatura_reciente_ordena_por_anio_y_luego_por_posicion(cliente):
    datos = cliente.get("/literatura", params={"origen": "reciente"}).json()["datos"]
    assert [a["pmid"] for a in datos] == ["4", "5", "3"]


def test_literatura_indica_de_que_fecha_se_trata(cliente):
    datos = {a["pmid"]: a for a in cliente.get("/literatura").json()["datos"]}
    assert (datos["1"]["fecha"], datos["1"]["fecha_origen"]) == ("2020 Jan", "revista")
    assert (datos["2"]["fecha"], datos["2"]["fecha_origen"]) == ("2025-03-04", "electronica")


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
