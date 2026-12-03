"""Tests de Procesado_pubmed.py. Nunca llaman a internet ni tocan healthscope.db.

Las respuestas de NCBI se leen de `fixtures/` (descargadas de verdad el 2026-12-03):
- esearch_relevancia.json y esearch_reciente.json: respuestas completas de ESearch.
- efetch_ejemplo.xml: cinco artículos y un capítulo de libro, elegidos por sus casos raros.
  Se han quitado las referencias y las afiliaciones, que el script no usa.
"""

import json
import sqlite3
import sys
from pathlib import Path

import httpx
import pandas as pd
import pytest

CARPETA = Path(__file__).resolve().parent
FIXTURES = CARPETA / "fixtures"
sys.path.insert(0, str(CARPETA.parent / "scripts"))     # para poder importar los scripts

import bd
import Procesado_pubmed as pubmed

# Artículos de efetch_ejemplo.xml
VARIAS_PARTES = "42893747"      # además, está en las dos listas reales de ESearch
FECHA_ANIO_MES = "42928414"
SIN_AUTORES = "15344236"        # tampoco tiene abstract
FECHA_TEXTO_LIBRE = "10036535"  # usa MedlineDate
SIN_MESH = "35094975"
LIBRO = "34460185"

CREDENCIALES = {"tool": "healthscope", "email": "prueba@example.org"}


# ---------------------------------------------------------------------------
# Preparación
# ---------------------------------------------------------------------------

class NcbiFalso:
    """Sustituye a httpx.get: responde con las fixtures y anota las peticiones recibidas."""

    def __init__(self):
        self.peticiones = []
        # PMIDs que devolverá ESearch según el parámetro `sort`
        self.listas = {
            "relevance": [VARIAS_PARTES, SIN_AUTORES, SIN_MESH],
            "pub_date": [VARIAS_PARTES, FECHA_ANIO_MES, FECHA_TEXTO_LIBRE, LIBRO],
        }
        self.fallo_efetch = None        # función que sustituye a la respuesta de EFetch

    def get(self, url, params, timeout):
        self.peticiones.append((url, params))
        if "esearch" in url:
            # Estructura real de ESearch, cambiando solo la lista de PMIDs
            cuerpo = json.loads((FIXTURES / "esearch_relevancia.json").read_text(encoding="utf-8"))
            cuerpo["esearchresult"]["idlist"] = self.listas[params["sort"]]
            return httpx.Response(200, json=cuerpo)
        if self.fallo_efetch:
            return self.fallo_efetch()
        return httpx.Response(200, content=(FIXTURES / "efetch_ejemplo.xml").read_bytes())


@pytest.fixture
def esperas(monkeypatch):
    """Anota las pausas en lugar de esperar de verdad."""
    lista = []
    monkeypatch.setattr(pubmed.time, "sleep", lista.append)
    return lista


@pytest.fixture(autouse=True)
def ncbi(monkeypatch, esperas):
    """Se aplica a todos los tests (autouse): ninguno puede salir a internet."""
    falso = NcbiFalso()
    monkeypatch.setattr(pubmed.httpx, "get", falso.get)
    monkeypatch.setenv("NCBI_EMAIL", CREDENCIALES["email"])
    monkeypatch.delenv("NCBI_API_KEY", raising=False)
    return falso


@pytest.fixture(autouse=True)
def base_temporal(monkeypatch, tmp_path):
    """Base SQLite vacía en una carpeta temporal, con la causa 051 en el catálogo."""
    ruta = tmp_path / "prueba.db"
    monkeypatch.setattr(bd, "RUTA_BD", ruta)
    bd.recargar_tabla(pd.DataFrame([{
        "Causa_codigo": "051", "Causa_nombre": "Enfermedad de Alzheimer",
        "Grupo_codigo": "050-052", "Grupo_nombre": "Sistema nervioso",
    }]), "causas")
    return ruta


def consultar(ruta, sql):
    conexion = sqlite3.connect(ruta)
    try:
        return conexion.execute(sql).fetchall()
    finally:
        conexion.close()


@pytest.fixture
def articulos():
    """Artículos de la fixture, en un diccionario PMID -> datos."""
    lista, _ = pubmed.extraer_articulos((FIXTURES / "efetch_ejemplo.xml").read_bytes())
    return {a["PMID"]: a for a in lista}


# ---------------------------------------------------------------------------
# Lectura del XML
# ---------------------------------------------------------------------------

def test_abstract_en_varias_partes(articulos):
    articulo = articulos[VARIAS_PARTES]
    etiquetas = [linea.split(":")[0] for linea in articulo["Abstract"].split("\n")]
    assert etiquetas == ["ETHNOPHARMACOLOGICAL RELEVANCE", "AIM OF THE STUDY",
                         "MATERIALS AND METHODS", "RESULTS", "CONCLUSION"]
    assert articulo["Titulo"].startswith("Ginsenoside compound K")
    assert articulo["Revista"] == "Journal of ethnopharmacology"
    assert (articulo["Fecha"], articulo["Anio"]) == ("2027 Feb 10", 2027)
    assert articulo["Autores"].startswith("Zhao X; Liu J")
    assert articulo["Tipo"] == "Journal Article"
    assert "Alzheimer Disease" in articulo["MeSH"].split("; ")


def test_texto_conserva_lo_que_hay_dentro_de_etiquetas():
    elemento = pubmed.ET.fromstring("<AbstractText>El péptido A<sub>42</sub> en <i>Mus</i> sp.</AbstractText>")
    assert pubmed.texto(elemento) == "El péptido A42 en Mus sp."


def test_sin_abstract_ni_autores(articulos):
    articulo = articulos[SIN_AUTORES]
    assert articulo["Abstract"] is None, "Sin abstract debe ser None, no cadena vacía"
    assert articulo["Autores"] is None
    assert articulo["Titulo"] == "Inheriting dementia."


def test_sin_mesh(articulos):
    assert articulos[SIN_MESH]["MeSH"] is None


def test_autor_colectivo(articulos):
    assert articulos[FECHA_ANIO_MES]["Autores"].endswith("; Alzheimer's Disease Neuroimaging Initiative")


def test_fechas_parciales(articulos):
    assert (articulos[FECHA_ANIO_MES]["Fecha"], articulos[FECHA_ANIO_MES]["Anio"]) == ("2026 Oct", 2026)
    libre = articulos[FECHA_TEXTO_LIBRE]
    assert (libre["Fecha"], libre["Anio"]) == ("1998 Dec 9-15", 1998)


def test_sin_fecha():
    vacio = pubmed.ET.fromstring("<PubmedArticle><MedlineCitation/></PubmedArticle>")
    assert pubmed.extraer_fecha(vacio) == (None, None)


# ---------------------------------------------------------------------------
# Peticiones
# ---------------------------------------------------------------------------

def test_esearch_real(monkeypatch):
    """Con las dos respuestas reales: 20 PMIDs cada una y uno en común."""
    def responder(url, params, timeout):
        nombre = {"relevance": "relevancia", "pub_date": "reciente"}[params["sort"]]
        return httpx.Response(200, content=(FIXTURES / f"esearch_{nombre}.json").read_bytes())

    monkeypatch.setattr(pubmed.httpx, "get", responder)
    relevancia = pubmed.buscar_pmids("x", "relevance", CREDENCIALES)
    reciente = pubmed.buscar_pmids("x", "pub_date", CREDENCIALES)
    assert len(relevancia) == len(reciente) == 20
    assert set(relevancia) & set(reciente) == {VARIAS_PARTES}


def test_esearch_con_error_dentro_de_un_200(monkeypatch):
    cuerpo = {"esearchresult": {"ERROR": "Empty term and query_key - nothing todo"}}
    monkeypatch.setattr(pubmed.httpx, "get", lambda *a, **k: httpx.Response(200, json=cuerpo))
    with pytest.raises(RuntimeError, match="Empty term"):
        pubmed.buscar_pmids("", "relevance", CREDENCIALES)


def test_reintenta_con_espera_creciente(monkeypatch, esperas):
    respuestas = iter([httpx.Response(429), httpx.Response(503), httpx.Response(200, text="ok")])
    monkeypatch.setattr(pubmed.httpx, "get", lambda *a, **k: next(respuestas))
    assert pubmed.pedir("esearch.fcgi", {}).text == "ok"
    assert esperas == [0.4, 2, 0.4, 4, 0.4], "Pausa antes de cada petición y espera creciente entre intentos"


def test_un_error_400_no_se_reintenta(monkeypatch, esperas):
    monkeypatch.setattr(pubmed.httpx, "get", lambda *a, **k: httpx.Response(400))
    with pytest.raises(RuntimeError, match="400"):
        pubmed.pedir("efetch.fcgi", {})
    assert len(esperas) == 1


def test_efetch_por_lotes(monkeypatch, ncbi):
    """Con lotes de 4, los 6 PMIDs de la fixture se piden en dos peticiones."""
    monkeypatch.setattr(pubmed, "TAMANO_LOTE", 4)
    pmids = [VARIAS_PARTES, FECHA_ANIO_MES, SIN_AUTORES, FECHA_TEXTO_LIBRE, SIN_MESH, LIBRO]
    pubmed.descargar_articulos(pmids, CREDENCIALES)
    assert [len(params["id"].split(",")) for _, params in ncbi.peticiones] == [4, 2]


def test_api_key_solo_si_existe(monkeypatch):
    assert pubmed.leer_credenciales() == CREDENCIALES
    monkeypatch.setenv("NCBI_API_KEY", "clave")
    assert pubmed.leer_credenciales() == {**CREDENCIALES, "api_key": "clave"}


def test_sin_email_se_detiene(monkeypatch, ncbi):
    monkeypatch.delenv("NCBI_EMAIL")
    with pytest.raises(SystemExit, match="NCBI_EMAIL"):
        pubmed.main()
    assert ncbi.peticiones == []


def test_causa_desconocida_se_detiene(monkeypatch, ncbi):
    monkeypatch.setattr(pubmed, "CONSULTAS", {"999": "x"})
    with pytest.raises(AssertionError, match="999"):
        pubmed.main()
    assert ncbi.peticiones == []


# ---------------------------------------------------------------------------
# Proceso completo, sobre la base temporal
# ---------------------------------------------------------------------------

def test_carga_completa_y_pmid_repetido(base_temporal, ncbi):
    pubmed.main()
    pubmed.main()       # repetirlo no duplica nada

    # 5 artículos: el PMID repetido cuenta una vez y el capítulo de libro se omite
    assert consultar(base_temporal, "SELECT COUNT(*), COUNT(DISTINCT PMID) FROM articulos") == [(5, 5)]
    origenes = consultar(base_temporal, f"SELECT Origen FROM articulos_causas WHERE PMID = '{VARIAS_PARTES}'")
    assert sorted(origenes) == [("reciente",), ("relevancia",)]
    assert consultar(base_temporal, "SELECT COUNT(*) FROM articulos_causas") == [(6,)]

    # Los vacíos son NULL de verdad y el año es un entero
    nulos = consultar(base_temporal, f"""SELECT Abstract IS NULL, Autores IS NULL, typeof(Anio)
                                         FROM articulos WHERE PMID = '{SIN_AUTORES}'""")
    assert nulos == [(1, 1, "integer")]

    consulta, fecha = consultar(base_temporal, "SELECT DISTINCT Consulta, Fecha_carga FROM articulos_causas")[0]
    assert consulta == '"Alzheimer Disease"[MeSH Terms]'
    assert fecha == pubmed.date.today().isoformat()

    # EFetch pide una sola vez el PMID repetido
    ids = ncbi.peticiones[2][1]["id"].split(",")
    assert len(ids) == len(set(ids)) == 6


def sin_conexion():
    raise httpx.ConnectTimeout("sin conexión")


@pytest.mark.parametrize("fallo", [sin_conexion, lambda: httpx.Response(503)])
def test_si_falla_la_red_no_se_toca_la_base(base_temporal, ncbi, fallo):
    pubmed.main()
    antes = base_temporal.read_bytes()

    ncbi.fallo_efetch = fallo       # ESearch funciona, EFetch falla siempre
    with pytest.raises(RuntimeError, match="No se ha tocado"):
        pubmed.main()
    assert base_temporal.read_bytes() == antes, "La base de datos ha cambiado"


def test_si_falta_un_articulo_no_se_carga(base_temporal, ncbi):
    ncbi.listas["relevance"] = ["999999999"]        # EFetch no lo devuelve
    with pytest.raises(AssertionError, match="999999999"):
        pubmed.main()
    assert consultar(base_temporal, "SELECT COUNT(*) FROM articulos") == [(0,)]


# ---------------------------------------------------------------------------
# Comprobaciones previas a la carga
# ---------------------------------------------------------------------------

def test_validar_detecta_errores():
    articulos = pd.DataFrame({"PMID": ["1", "2"], "Titulo": ["a", "b"]})
    relaciones = pd.DataFrame({"Causa_codigo": "051", "PMID": ["1", "2"], "Origen": "reciente"})
    pubmed.validar(articulos, relaciones)       # correcto: no lanza nada

    with pytest.raises(AssertionError, match="repetidos"):
        pubmed.validar(articulos.assign(PMID="1"), relaciones)
    with pytest.raises(AssertionError, match="sin título"):
        pubmed.validar(articulos.assign(Titulo=["a", None]), relaciones)
    with pytest.raises(AssertionError, match="no están en articulos"):
        pubmed.validar(articulos, relaciones.assign(PMID=["1", "3"]))

    muchos = [str(n) for n in range(21)]
    with pytest.raises(AssertionError, match="21 artículos"):
        pubmed.validar(pd.DataFrame({"PMID": muchos, "Titulo": "t"}),
                       pd.DataFrame({"Causa_codigo": "051", "PMID": muchos, "Origen": "reciente"}))
