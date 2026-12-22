"""Tests de /causas y de /tasas con varias causas, sobre una base temporal.

No tocan healthscope.db: crean las tablas con schema.sql, cargan datos inventados muy simples
y comprueban que las vistas de tasas valen para cualquier causa del catálogo.
"""
import sqlite3
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import main

BACKEND = Path(__file__).resolve().parent.parent
SCHEMA = BACKEND / "scripts" / "schema.sql"
ESP = BACKEND / "data" / "reference" / "esp2013.csv"

SEXOS = ["Total", "Hombres", "Mujeres"]
POBLACION = 1000        # personas por grupo de edad
# causa -> defunciones por grupo de edad. Con 1000 personas por grupo, la tasa por 100.000
# es defunciones * 100: 1.000 para la causa A y 2.000 para la B.
CAUSAS = {"051": ("Enfermedad de Alzheimer", 10), "052": ("Otra causa", 20)}


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    ruta = tmp_path / "prueba.db"
    con = sqlite3.connect(ruta)
    con.executescript(SCHEMA.read_text(encoding="utf-8"))

    esp = pd.read_csv(ESP, sep=";", encoding="utf-8")
    con.executemany("INSERT INTO poblacion_estandar VALUES (?, ?)", esp.itertuples(index=False, name=None))
    edades = esp["Edad"].tolist() + ["Todas las edades"]

    con.executemany(
        "INSERT INTO poblacion (Sexo, Edad, Periodo, Territorio, Media) VALUES (?, ?, 2000, 'Total Nacional', ?)",
        [(sexo, edad, POBLACION) for sexo in SEXOS for edad in edades],
    )
    for codigo, (nombre, defunciones) in CAUSAS.items():
        con.execute("INSERT INTO causas VALUES (?, ?, '050-052', 'Sistema nervioso')", (codigo, nombre))
        con.executemany(
            "INSERT INTO historico_defunciones_por_causa "
            "(Grupo_codigo, Grupo_nombre, Causa_codigo, Causa_nombre, Sexo, Edad, Periodo, Total) "
            "VALUES ('050-052', 'Sistema nervioso', ?, ?, ?, ?, 2000, ?)",
            [(codigo, nombre, sexo, edad, defunciones) for sexo in SEXOS for edad in edades],
        )
    # Una causa del catálogo sin ningún dato de defunciones
    con.execute("INSERT INTO causas VALUES ('053', 'Sin datos', '053', 'Capítulo aparte')")
    # Solo la 051 tiene artículos
    con.execute("INSERT INTO articulos (PMID, Titulo) VALUES ('1', 'Un artículo')")
    con.execute("INSERT INTO articulos_causas VALUES ('051', '1', 'relevancia', 1, 'q', '2026-12-22')")
    con.commit()
    con.close()

    monkeypatch.setattr(main, "RUTA_DB", ruta)
    return TestClient(main.app)


def test_causas_devuelve_el_catalogo_con_su_capitulo_y_si_hay_literatura(cliente):
    r = cliente.get("/causas")
    assert r.status_code == 200
    causas = {c["codigo"]: c for c in r.json()["datos"]}
    assert set(causas) == {"051", "052", "053"}
    assert causas["051"] == {"codigo": "051", "nombre": "Enfermedad de Alzheimer",
                             "grupo_codigo": "050-052", "grupo_nombre": "Sistema nervioso",
                             "tiene_literatura": True}
    assert causas["052"]["tiene_literatura"] is False


def test_tasas_vale_para_cualquier_causa_del_catalogo(cliente):
    """Con 1.000 personas por grupo, la tasa es defunciones × 100, bruta y estandarizada."""
    for codigo, (_, defunciones) in CAUSAS.items():
        r = cliente.get("/tasas", params={"causa": codigo, "desde": 2000, "hasta": 2000})
        assert r.status_code == 200
        fila = r.json()["datos"][0]
        assert r.json()["causa"] == codigo
        assert fila["tasa_estandarizada"] == pytest.approx(defunciones * 100)
        assert fila["tasa_bruta"] == pytest.approx(defunciones * 100)


def test_tasas_de_una_causa_sin_datos_no_es_un_error(cliente):
    r = cliente.get("/tasas", params={"causa": "053"})
    assert r.status_code == 200
    assert r.json()["datos"] == []


def test_tasas_con_causa_desconocida_da_404(cliente):
    r = cliente.get("/tasas", params={"causa": "999"})
    assert r.status_code == 404
    assert "999" in r.json()["detail"]


def test_tasas_con_sexo_invalido_sigue_dando_422(cliente):
    assert cliente.get("/tasas", params={"sexo": "Pepe"}).status_code == 422


@pytest.mark.parametrize("ruta", ["/causas", "/tasas", "/mortalidad", "/literatura"])
def test_con_la_base_inaccesible_todos_dan_503(cliente, monkeypatch, tmp_path, ruta):
    monkeypatch.setattr(main, "RUTA_DB", tmp_path / "no_existe.db")
    r = cliente.get(ruta)
    assert r.status_code == 503
    assert "base de datos" in r.json()["detail"]
