"""Descarga de PubMed (API E-utilities de NCBI) los artículos de cada causa y los carga en SQLite.

Entrada:  internet (ESearch y EFetch) y la tabla `causas` (la carga Procesado_territorios.py)
Salida:   tablas `articulos` (un artículo por fila) y `articulos_causas` (a qué causa
          pertenece cada uno y por qué búsqueda llegó)
Repetible: puede ejecutarse varias veces. PubMed se actualiza a diario, así que cada
          ejecución puede traer artículos distintos; sustituye a los anteriores.

Orden de trabajo: primero se descarga y se comprueba TODO; solo después se toca la base de
datos. Si la red falla, las tablas conservan sus datos anteriores.

Variables de entorno:
- NCBI_EMAIL (obligatoria): NCBI pide un contacto. Nunca se escribe en el código.
- NCBI_API_KEY (opcional): se envía solo si existe.

Ver la decisión 19 de docs/decisiones.md.
"""

import os
import re
import sqlite3
import time
import xml.etree.ElementTree as ET
from datetime import date

import httpx
import pandas as pd

import bd       # se usa bd.RUTA_BD (y no una copia) para que los tests puedan cambiarla

# ---- Qué se busca. Para añadir una causa basta con añadir una línea ----
CONSULTAS = {
    "051": '"Alzheimer Disease"[MeSH Terms]',
}
ARTICULOS_POR_BUSQUEDA = 20
ORDENES = {"relevancia": "relevance", "reciente": "pub_date"}   # Origen -> parámetro `sort`

# ---- Cómo se pide ----
URL_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
TOOL = "healthscope"
PAUSA = 0.4             # segundos antes de cada petición (NCBI permite 3 por segundo)
TIMEOUT = 30            # segundos
INTENTOS = 4            # 1 intento + 3 reintentos
ESPERA_INICIAL = 2      # segundos; se duplica en cada reintento: 2, 4, 8
TAMANO_LOTE = 200       # máximo de PMIDs por petición a EFetch

SEPARADOR = "; "        # une autores, tipos y MeSH (algunos MeSH llevan comas)
COLUMNAS_ARTICULOS = ["PMID", "Titulo", "Revista", "Fecha", "Anio", "Autores", "Tipo", "MeSH", "Abstract"]


# ---------------------------------------------------------------------------
# Comprobaciones previas
# ---------------------------------------------------------------------------

def leer_credenciales():
    """Devuelve los parámetros que identifican al programa ante NCBI."""
    email = os.environ.get("NCBI_EMAIL", "").strip()
    if not email:
        raise SystemExit("Falta la variable de entorno NCBI_EMAIL (NCBI pide un email de contacto). "
                         'En PowerShell: $env:NCBI_EMAIL = "tu_email"')
    credenciales = {"tool": TOOL, "email": email}

    api_key = os.environ.get("NCBI_API_KEY", "").strip()
    if api_key:
        credenciales["api_key"] = api_key
    return credenciales


def comprobar_causas():
    """Todos los códigos de CONSULTAS deben existir en la tabla `causas`."""
    assert bd.RUTA_BD.exists(), "No existe la base de datos: ejecuta antes Procesado_territorios.py"
    # mode=ro abre en solo lectura: esta función no puede modificar nada
    conexion = sqlite3.connect(f"{bd.RUTA_BD.as_uri()}?mode=ro", uri=True)
    try:
        existentes = {fila[0] for fila in conexion.execute("SELECT Causa_codigo FROM causas")}
    finally:
        conexion.close()
    desconocidas = set(CONSULTAS) - existentes
    assert not desconocidas, f"Códigos que no están en la tabla causas: {sorted(desconocidas)}"


# ---------------------------------------------------------------------------
# Peticiones a NCBI
# ---------------------------------------------------------------------------

def pedir(servicio, parametros):
    """Hace una petición GET y devuelve la respuesta; reintenta si el fallo es pasajero.

    Se reintentan los errores de red, el 429 (demasiadas peticiones) y los 5xx (fallo del
    servidor). Otro código (por ejemplo 400) es un error nuestro: repetir no lo arregla.
    No se usa raise_for_status() porque su mensaje incluye la URL, con el email y la api_key.
    """
    for intento in range(1, INTENTOS + 1):
        time.sleep(PAUSA)
        try:
            respuesta = httpx.get(URL_BASE + servicio, params=parametros, timeout=TIMEOUT)
        except httpx.TransportError as error:       # sin conexión, timeout...
            problema = type(error).__name__
        else:
            if respuesta.status_code == 200:
                return respuesta
            problema = f"código HTTP {respuesta.status_code}"
            if respuesta.status_code != 429 and respuesta.status_code < 500:
                raise RuntimeError(f"{servicio}: {problema}. No se ha tocado la base de datos.")

        if intento < INTENTOS:
            espera = ESPERA_INICIAL * 2 ** (intento - 1)
            print(f"{servicio}: {problema}; reintento en {espera} s")
            time.sleep(espera)

    raise RuntimeError(f"{servicio}: {problema} tras {INTENTOS} intentos. No se ha tocado la base de datos.")


def buscar_pmids(consulta, orden, credenciales):
    """ESearch: devuelve la lista de PMIDs de una consulta (solo identificadores)."""
    respuesta = pedir("esearch.fcgi", {
        "db": "pubmed",
        "term": consulta,
        "retmode": "json",
        "retmax": ARTICULOS_POR_BUSQUEDA,
        "sort": orden,
        **credenciales,
    })
    resultado = respuesta.json().get("esearchresult", {})
    # ESearch puede responder 200 y traer el error dentro del JSON
    if "ERROR" in resultado or "idlist" not in resultado:
        raise RuntimeError(f"ESearch devolvió un error: {resultado.get('ERROR', 'respuesta sin idlist')}")
    assert resultado["idlist"], f"La consulta no devuelve artículos, revisa el término MeSH: {consulta}"
    return resultado["idlist"]


def descargar_articulos(pmids, credenciales):
    """EFetch: descarga y extrae los artículos, en lotes. Devuelve (artículos, PMIDs de libros)."""
    articulos, libros = [], []
    for inicio in range(0, len(pmids), TAMANO_LOTE):
        lote = pmids[inicio:inicio + TAMANO_LOTE]
        respuesta = pedir("efetch.fcgi", {
            "db": "pubmed",
            "id": ",".join(lote),
            "retmode": "xml",
            "rettype": "abstract",
            **credenciales,
        })
        articulos_lote, libros_lote = extraer_articulos(respuesta.content)
        articulos += articulos_lote
        libros += libros_lote

    faltan = set(pmids) - {a["PMID"] for a in articulos} - set(libros)
    assert not faltan, f"EFetch no ha devuelto estos PMIDs: {sorted(faltan)}"
    return articulos, libros


# ---------------------------------------------------------------------------
# Lectura del XML
# ---------------------------------------------------------------------------

def texto(elemento):
    """Texto completo de un elemento, o None si no existe o está vacío.

    Títulos y abstracts llevan etiquetas dentro (<i>, <sup>, <sub>): `.text` se cortaría en
    la primera; itertext() recorre todo. split + join deja un solo espacio entre palabras.
    """
    if elemento is None:
        return None
    return " ".join("".join(elemento.itertext()).split()) or None


def unir(textos, separador=SEPARADOR):
    """Une los textos que no están vacíos; None si no queda ninguno."""
    return separador.join(t for t in textos if t) or None


def extraer_fecha(articulo):
    """Fecha de publicación del número de la revista, tal como viene, y su año.

    <PubDate> puede traer Year, Month y Day, solo algunos, Season, o un único MedlineDate
    con texto libre ('2003 Dec 29-2004 Jan 5'). Se unen las partes que haya.
    """
    partes = articulo.findall("MedlineCitation/Article/Journal/JournalIssue/PubDate/*")
    fecha = unir([texto(parte) for parte in partes], " ")
    anio = re.search(r"\b\d{4}\b", fecha or "")     # el primer número de cuatro cifras
    return fecha, int(anio.group()) if anio else None


def extraer_autores(articulo):
    """'Apellido Iniciales' de cada autor; los grupos de trabajo traen CollectiveName."""
    nombres = []
    for autor in articulo.findall("MedlineCitation/Article/AuthorList/Author"):
        persona = unir([texto(autor.find("LastName")), texto(autor.find("Initials"))], " ")
        nombres.append(persona or texto(autor.find("CollectiveName")))
    return unir(nombres)


def extraer_abstract(articulo):
    """Une las partes del abstract, una por línea, con su etiqueta ('METHODS: ...')."""
    partes = []
    for parte in articulo.findall("MedlineCitation/Article/Abstract/AbstractText"):
        contenido = texto(parte)
        etiqueta = parte.get("Label")
        if contenido and etiqueta:
            contenido = f"{etiqueta}: {contenido}"
        partes.append(contenido)
    return unir(partes, "\n")


def extraer_articulo(articulo):
    """Convierte un <PubmedArticle> en un diccionario con las columnas de `articulos`."""
    cita = articulo.find("MedlineCitation")
    fecha, anio = extraer_fecha(articulo)
    return {
        "PMID": texto(cita.find("PMID")),
        "Titulo": texto(cita.find("Article/ArticleTitle")),
        "Revista": texto(cita.find("Article/Journal/Title")),
        "Fecha": fecha,
        "Anio": anio,
        "Autores": extraer_autores(articulo),
        "Tipo": unir([texto(t) for t in cita.findall("Article/PublicationTypeList/PublicationType")]),
        "MeSH": unir([texto(m) for m in cita.findall("MeshHeadingList/MeshHeading/DescriptorName")]),
        "Abstract": extraer_abstract(articulo),
    }


def extraer_articulos(xml):
    """Lee la respuesta de EFetch. Devuelve (artículos, PMIDs de libros).

    PubMed también contiene capítulos de libro (<PubmedBookArticle>), con otra estructura y
    sin revista: no se cargan, pero se devuelven sus PMIDs para poder avisar.
    """
    raiz = ET.fromstring(xml)
    articulos = [extraer_articulo(a) for a in raiz.findall("PubmedArticle")]
    libros = [texto(libro.find("BookDocument/PMID")) for libro in raiz.findall("PubmedBookArticle")]
    return articulos, libros


# ---------------------------------------------------------------------------
# Preparar, comprobar y cargar
# ---------------------------------------------------------------------------

def descargar_todo(credenciales):
    """Hace todas las peticiones y devuelve los DataFrames de `articulos` y `articulos_causas`."""
    hoy = date.today().isoformat()
    filas = []
    for causa, consulta in CONSULTAS.items():
        for origen, orden in ORDENES.items():
            for pmid in buscar_pmids(consulta, orden, credenciales):
                filas.append({"Causa_codigo": causa, "PMID": pmid, "Origen": origen,
                              "Consulta": consulta, "Fecha_carga": hoy})
    relaciones = pd.DataFrame(filas)

    # Un PMID puede salir en varias búsquedas: se descarga una sola vez
    pmids = relaciones["PMID"].unique().tolist()
    lista, libros = descargar_articulos(pmids, credenciales)
    if libros:
        print(f"Aviso: se omiten {len(libros)} capítulos de libro: {', '.join(libros)}")
        relaciones = relaciones[~relaciones["PMID"].isin(libros)]

    articulos = pd.DataFrame(lista, columns=COLUMNAS_ARTICULOS)
    articulos["Anio"] = articulos["Anio"].astype("Int64")      # entero que admite vacíos
    return articulos, relaciones


def validar(articulos, relaciones):
    """Comprueba los datos descargados. Si algo falla, no se llega a cargar nada."""
    assert len(articulos) > 0, "No hay artículos que cargar"
    assert articulos["PMID"].is_unique, "Hay PMIDs repetidos en articulos"
    assert articulos["Titulo"].fillna("").str.strip().ne("").all(), "Hay artículos sin título"

    assert relaciones["PMID"].isin(articulos["PMID"]).all(), "Hay PMIDs en articulos_causas que no están en articulos"
    clave = ["Causa_codigo", "PMID", "Origen"]
    assert not relaciones.duplicated(subset=clave).any(), "Hay filas duplicadas en articulos_causas"
    maximo = relaciones.groupby(["Causa_codigo", "Origen"]).size().max()
    assert maximo <= ARTICULOS_POR_BUSQUEDA, f"Hay {maximo} artículos en una misma causa y origen"


def main():
    credenciales = leer_credenciales()
    comprobar_causas()

    articulos, relaciones = descargar_todo(credenciales)
    validar(articulos, relaciones)

    # A partir de aquí ya no hay peticiones a internet
    bd.recargar_tabla(articulos, "articulos")
    bd.recargar_tabla(relaciones, "articulos_causas")


if __name__ == "__main__":
    main()
