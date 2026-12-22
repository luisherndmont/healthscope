"""Tests de /mapa (tasas por comunidad), sobre una base temporal con datos inventados.

Cada comunidad tiene 1.000 personas por tramo de edad y 10 defunciones por tramo de la 10803
(16 tramos). Al unir 85-89, 90-94 y 95+ en «85 y más años» quedan 30 defunciones en ese tramo,
así que la tasa de cada tramo es 1.000 por 100.000, salvo la del último, que es 3.000.
Tasa estandarizada esperada = (97.500 · 1.000 + 2.500 · 3.000) / 100.000 = 1.050.
Tasa bruta esperada = 160 defunciones / 14.000 personas · 100.000 = 1.142,857...
"""
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main

BACKEND = Path(__file__).resolve().parent.parent
SCHEMA = BACKEND / "scripts" / "schema.sql"

TRAMOS_MUERTES = [
    "Menos de 1 año", "De 1 a 14 años", "De 15 a 29 años", "De 30 a 39 años", "De 40 a 44 años",
    "De 45 a 49 años", "De 50 a 54 años", "De 55 a 59 años", "De 60 a 64 años", "De 65 a 69 años",
    "De 70 a 74 años", "De 75 a 79 años", "De 80 a 84 años", "De 85 a 89 años",
    "De 90 a 94 años", "95 y más años",
]
TRAMOS_POBLACION = [t for t in TRAMOS_MUERTES if t not in ("De 85 a 89 años", "De 90 a 94 años", "95 y más años")] \
    + ["85 y más años"]
PESOS = {
    "Menos de 1 año": 1000, "De 1 a 14 años": 15000, "De 15 a 29 años": 17500,
    "De 30 a 39 años": 13500, "De 40 a 44 años": 7000, "De 45 a 49 años": 7000,
    "De 50 a 54 años": 7000, "De 55 a 59 años": 6500, "De 60 a 64 años": 6000,
    "De 65 a 69 años": 5500, "De 70 a 74 años": 5000, "De 75 a 79 años": 4000,
    "De 80 a 84 años": 2500, "85 y más años": 2500,
}
MADRID, RIOJA, CEUTA = "13 Madrid, Comunidad de", "17 Rioja, La", "18 Ceuta"
SEXOS = ["Total", "Hombres", "Mujeres"]


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    ruta = tmp_path / "prueba.db"
    con = sqlite3.connect(ruta)
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    assert sum(PESOS.values()) == 100_000
    con.executemany("INSERT INTO poblacion_estandar_territorios VALUES (?, ?)", PESOS.items())
    con.execute("INSERT INTO causas VALUES ('051', 'Alzheimer', '050-052', 'Sistema nervioso')")
    con.execute("INSERT INTO causas VALUES ('053', 'Sin datos', '053', 'Capítulo aparte')")

    poblacion, muertes = [], []
    for territorio in (MADRID, RIOJA, CEUTA, "Nacional", "Extranjero"):
        for sexo in SEXOS:
            for tramo in TRAMOS_POBLACION + ["Todas las edades"]:
                habitantes = 14000 if tramo == "Todas las edades" else 1000
                poblacion.append((territorio, sexo, tramo, 2000, habitantes))
            for tramo in TRAMOS_MUERTES + ["Todas las edades"]:
                total = 160 if tramo == "Todas las edades" else 10
                muertes.append(("051", territorio, sexo, tramo, 2000, total))
    # Rioja con muy pocas defunciones en total (el resto de tramos se queda como está)
    muertes = [m if not (m[1] == RIOJA and m[3] == "Todas las edades") else m[:5] + (5,) for m in muertes]
    # Ceuta sin población en el último tramo: no se puede estandarizar
    poblacion = [p for p in poblacion if not (p[0] == CEUTA and p[2] == "85 y más años")]
    # Madrid, año 2001: población sin media (como el último año real) y defunciones
    poblacion += [(MADRID, "Total", t, 2001, None) for t in TRAMOS_POBLACION + ["Todas las edades"]]
    muertes += [("051", MADRID, "Total", t, 2001, 160 if t == "Todas las edades" else 10)
                for t in TRAMOS_MUERTES + ["Todas las edades"]]

    con.executemany("INSERT INTO poblacion_territorios VALUES (?, ?, ?, ?, ?)", poblacion)
    con.executemany("INSERT INTO historico_defunciones_por_comunidades VALUES (?, ?, ?, ?, ?, ?)", muertes)
    con.commit()
    con.close()

    monkeypatch.setattr(main, "RUTA_DB", ruta)
    return TestClient(main.app)


def por_codigo(respuesta):
    return {fila["codigo"]: fila for fila in respuesta.json()["datos"]}


def test_devuelve_una_fila_por_comunidad_sin_nacional_ni_extranjero(cliente):
    respuesta = cliente.get("/mapa?causa=051&sexo=Total&anio=2000")
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert (cuerpo["causa"], cuerpo["sexo"], cuerpo["anio"]) == ("051", "Total", 2000)
    assert cuerpo["unidad"] == "defunciones por 100.000 habitantes"
    assert cuerpo["umbral_defunciones"] == 20
    assert cuerpo["mensaje"] is None
    assert [f["codigo"] for f in cuerpo["datos"]] == ["13", "17", "18"]
    assert [f["territorio"] for f in cuerpo["datos"]] == ["Madrid", "La Rioja", "Ceuta"]


def test_tasas_con_el_tramo_85_unido(cliente):
    madrid = por_codigo(cliente.get("/mapa?causa=051&anio=2000"))["13"]
    assert madrid["defunciones"] == 160
    assert madrid["tasa_bruta"] == pytest.approx(160 / 14000 * 100000)
    assert madrid["tasa_estandarizada"] == pytest.approx(1050.0)
    assert madrid["pocas_defunciones"] is False


def test_pocas_defunciones_usa_el_umbral(cliente):
    rioja = por_codigo(cliente.get("/mapa?causa=051&anio=2000"))["17"]
    assert rioja["defunciones"] == 5
    assert rioja["pocas_defunciones"] is True


def test_sin_poblacion_en_un_tramo_no_se_inventa_la_tasa_estandarizada(cliente):
    ceuta = por_codigo(cliente.get("/mapa?causa=051&anio=2000"))["18"]
    assert ceuta["tasa_estandarizada"] is None            # faltan los 2.500 de peso del tramo 85+
    assert ceuta["tasa_bruta"] == pytest.approx(160 / 14000 * 100000)   # la bruta sí se puede


def test_sin_media_de_poblacion_no_hay_tasas_pero_si_defunciones(cliente):
    madrid = por_codigo(cliente.get("/mapa?causa=051&anio=2001"))["13"]
    assert madrid["defunciones"] == 160
    assert madrid["tasa_bruta"] is None
    assert madrid["tasa_estandarizada"] is None


def test_hombres_y_mujeres_funcionan(cliente):
    for sexo in ("Hombres", "Mujeres"):
        madrid = por_codigo(cliente.get(f"/mapa?causa=051&sexo={sexo}&anio=2000"))["13"]
        assert madrid["tasa_estandarizada"] == pytest.approx(1050.0)


def test_anio_sin_datos_da_mensaje_y_lista_vacia(cliente):
    cuerpo = cliente.get("/mapa?causa=051&anio=1999").json()
    assert cuerpo["datos"] == []
    assert cuerpo["mensaje"]


def test_causa_valida_sin_datos_da_mensaje_y_lista_vacia(cliente):
    respuesta = cliente.get("/mapa?causa=053&anio=2000")
    assert respuesta.status_code == 200
    assert respuesta.json()["datos"] == []


def test_causa_desconocida_da_404(cliente):
    respuesta = cliente.get("/mapa?causa=999&anio=2000")
    assert respuesta.status_code == 404
    assert "999" in respuesta.json()["detail"]


@pytest.mark.parametrize("consulta", ["sexo=Otro", "anio=1980", "anio=abc"])
def test_parametros_invalidos_dan_422(cliente, consulta):
    assert cliente.get(f"/mapa?causa=051&{consulta}").status_code == 422


def test_base_inexistente_da_503(cliente, monkeypatch, tmp_path):
    monkeypatch.setattr(main, "RUTA_DB", tmp_path / "no_existe.db")
    respuesta = cliente.get("/mapa?causa=051&anio=2000")
    assert respuesta.status_code == 503
    assert "base de datos" in respuesta.json()["detail"]
