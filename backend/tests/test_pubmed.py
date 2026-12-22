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

LEER_CONSULTAS_REAL = pubmed.leer_consultas     # los tests de abajo sustituyen la función; esta es la original
CONSULTA_ALZHEIMER = '"Alzheimer Disease"[MeSH Terms]'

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
        self.vacias = set()             # consultas para las que ESearch no encuentra nada

    def get(self, url, params, timeout):
        self.peticiones.append((url, params))
        if "esearch" in url:
            # Estructura real de ESearch, cambiando solo la lista de PMIDs
            cuerpo = json.loads((FIXTURES / "esearch_relevancia.json").read_text(encoding="utf-8"))
            if params.get("retmax") == 0:                   # solo contar: sin lista de PMIDs
                cuerpo["esearchresult"]["idlist"] = []
            elif params["term"] in self.vacias:
                cuerpo["esearchresult"]["idlist"] = []
            else:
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
def consultas(monkeypatch):
    """Por defecto, una sola causa; así los tests no dependen del contenido de causas_mesh.csv."""
    monkeypatch.setattr(pubmed, "leer_consultas", lambda: {"051": CONSULTA_ALZHEIMER})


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
    # Número de la revista: 2027 Feb 10. Publicación electrónica: 2026-10-18 (la que se guarda)
    assert (articulo["Fecha"], articulo["Anio"], articulo["Fecha_origen"]) == ("2026-10-18", 2026, "electronica")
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


def test_prefiere_la_fecha_electronica_a_la_del_numero(articulos):
    """VARIAS_PARTES está en un número de 2027 pero se publicó online en 2026."""
    articulo = articulos[SIN_MESH]
    assert (articulo["Fecha"], articulo["Anio"], articulo["Fecha_origen"]) == ("2022-01-27", 2022, "electronica")


def test_sin_fecha_electronica_usa_la_del_numero(articulos):
    """Sin <ArticleDate>, se guarda la fecha del número tal como viene, aunque sea parcial."""
    parcial = articulos[FECHA_ANIO_MES]
    assert (parcial["Fecha"], parcial["Anio"], parcial["Fecha_origen"]) == ("2026 Oct", 2026, "revista")
    libre = articulos[FECHA_TEXTO_LIBRE]
    assert (libre["Fecha"], libre["Anio"], libre["Fecha_origen"]) == ("1998 Dec 9-15", 1998, "revista")


def test_fecha_electronica_incompleta():
    """Si falta el día, se guarda solo lo que hay y con ceros a la izquierda."""
    xml = ("<PubmedArticle><MedlineCitation><Article><ArticleDate DateType='Electronic'>"
           "<Year>2026</Year><Month>3</Month></ArticleDate></Article></MedlineCitation></PubmedArticle>")
    assert pubmed.extraer_fecha(pubmed.ET.fromstring(xml)) == ("2026-03", 2026, "electronica")


def test_sin_fecha():
    vacio = pubmed.ET.fromstring("<PubmedArticle><MedlineCitation/></PubmedArticle>")
    assert pubmed.extraer_fecha(vacio) == (None, None, None)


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
    monkeypatch.setattr(pubmed, "leer_consultas", lambda: {"999": "x"})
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

    # Posicion: lugar en la lista de PubMed. En `reciente` el libro (4.º) se omite y no deja hueco antes
    posiciones = consultar(base_temporal, """SELECT Origen, PMID, Posicion FROM articulos_causas
                                             ORDER BY Origen, Posicion""")
    assert posiciones == [
        ("reciente", VARIAS_PARTES, 1), ("reciente", FECHA_ANIO_MES, 2), ("reciente", FECHA_TEXTO_LIBRE, 3),
        ("relevancia", VARIAS_PARTES, 1), ("relevancia", SIN_AUTORES, 2), ("relevancia", SIN_MESH, 3),
    ]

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


def test_varias_causas_y_una_sin_resultados(base_temporal, ncbi, capsys, monkeypatch):
    """Una consulta sin resultados avisa y se salta; las demás se cargan."""
    bd.recargar_tabla(pd.DataFrame([
        {"Causa_codigo": "051", "Causa_nombre": "Alzheimer", "Grupo_codigo": "g", "Grupo_nombre": "G"},
        {"Causa_codigo": "052", "Causa_nombre": "Otra", "Grupo_codigo": "g", "Grupo_nombre": "G"},
    ]), "causas")
    monkeypatch.setattr(pubmed, "leer_consultas",
                        lambda: {"051": CONSULTA_ALZHEIMER, "052": "termino_raro"})
    ncbi.vacias = {"termino_raro"}

    pubmed.main()

    assert consultar(base_temporal, "SELECT DISTINCT Causa_codigo FROM articulos_causas") == [("051",)]
    salida = capsys.readouterr().out
    assert "052: 0 artículos" in salida and "sin resultados" in salida


def test_si_ninguna_consulta_devuelve_nada_no_se_carga(base_temporal, ncbi):
    ncbi.vacias = {CONSULTA_ALZHEIMER}
    with pytest.raises(AssertionError, match="Ninguna consulta"):
        pubmed.main()
    assert consultar(base_temporal, "SELECT COUNT(*) FROM articulos") == [(0,)]


def test_comprobar_cuenta_resultados_y_no_toca_la_base(base_temporal, ncbi, capsys):
    pubmed.main(["--comprobar"])
    assert base_temporal.exists()
    antes = base_temporal.read_bytes()
    pubmed.main(["--comprobar"])
    assert base_temporal.read_bytes() == antes
    assert "146,117" in capsys.readouterr().out         # el recuento real de la fixture
    # Solo se pidió contar: nada de EFetch y retmax=0 en todas las búsquedas
    assert all("esearch" in url and params["retmax"] == 0 for url, params in ncbi.peticiones)


# ---------------------------------------------------------------------------
# causas_mesh.csv
# ---------------------------------------------------------------------------

def test_causas_mesh_real_es_coherente(monkeypatch):
    """El CSV versionado tiene las 105 causas, sin repetidas, y consultas con formato MeSH."""
    tabla = pd.read_csv(pubmed.RUTA_CONSULTAS, sep=";", encoding="utf-8", dtype=str,
                        keep_default_na=False, quoting=3)
    assert len(tabla) == 105 and tabla["Causa_codigo"].is_unique
    consultas = LEER_CONSULTAS_REAL()
    assert 0 < len(consultas) < 105
    assert consultas["051"] == CONSULTA_ALZHEIMER, "La consulta del Alzheimer no debe cambiar"
    for codigo, consulta in consultas.items():
        assert "[MeSH Terms]" in consulta, f"{codigo}: la consulta no usa términos MeSH"
        assert consulta.count('"') % 2 == 0, f"{codigo}: comillas sin cerrar"
        assert consulta.count("(") == consulta.count(")"), f"{codigo}: paréntesis sin cerrar"
    # Sin consulta = sin término MeSH específico: debe constar el motivo
    sin = tabla[tabla["Consulta"].str.strip() == ""]
    assert (sin["Nota"].str.strip() != "").all()


def test_leer_consultas_salta_las_causas_sin_consulta(monkeypatch, tmp_path):
    csv = tmp_path / "causas_mesh.csv"
    csv.write_text('Causa_codigo;Consulta;Nota\n001;"Tuberculosis"[MeSH Terms];\n002;;sin término\n',
                   encoding="utf-8")
    monkeypatch.setattr(pubmed, "RUTA_CONSULTAS", csv)
    assert LEER_CONSULTAS_REAL() == {"001": '"Tuberculosis"[MeSH Terms]'}


def test_leer_consultas_rechaza_codigos_repetidos(monkeypatch, tmp_path):
    csv = tmp_path / "causas_mesh.csv"
    csv.write_text("Causa_codigo;Consulta;Nota\n001;a;\n001;b;\n", encoding="utf-8")
    monkeypatch.setattr(pubmed, "RUTA_CONSULTAS", csv)
    with pytest.raises(AssertionError, match="repetidos"):
        LEER_CONSULTAS_REAL()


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
    relaciones = pd.DataFrame({"Causa_codigo": "051", "PMID": ["1", "2"], "Origen": "reciente",
                               "Posicion": [1, 2]})
    pubmed.validar(articulos, relaciones)       # correcto: no lanza nada

    with pytest.raises(AssertionError, match="repetidos"):
        pubmed.validar(articulos.assign(PMID="1"), relaciones)
    with pytest.raises(AssertionError, match="sin título"):
        pubmed.validar(articulos.assign(Titulo=["a", None]), relaciones)
    with pytest.raises(AssertionError, match="no están en articulos"):
        pubmed.validar(articulos, relaciones.assign(PMID=["1", "3"]))

    with pytest.raises(AssertionError, match="Posicion repetida"):
        pubmed.validar(articulos, relaciones.assign(Posicion=[1, 1]))
    with pytest.raises(AssertionError, match="fuera de 1..20"):
        pubmed.validar(articulos, relaciones.assign(Posicion=[0, 2]))

    muchos = [str(n) for n in range(21)]
    with pytest.raises(AssertionError, match="21 artículos"):
        pubmed.validar(pd.DataFrame({"PMID": muchos, "Titulo": "t"}),
                       pd.DataFrame({"Causa_codigo": "051", "PMID": muchos, "Origen": "reciente",
                                     "Posicion": range(1, 22)}))
