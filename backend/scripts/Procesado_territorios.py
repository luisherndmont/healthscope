"""Procesa la tabla 10803 del INE (defunciones por causa, sexo, edad, territorio y año)
y la carga en SQLite.

Entrada:  backend/data/raw/mortality/historical/10803_Historico_Defunciones_por_comunidades.csv
Salida:   tablas `causas` (105 causas con su capítulo) y
          `historico_defunciones_por_comunidades` (defunciones de las 105 causas)
Repetible: puede ejecutarse varias veces; cada vez deja las tablas con los mismos datos.

Qué se carga y qué no (decisiones 15-17 de docs/decisiones.md):
- Se cargan las 105 causas individuales; se descartan el total `001-102` y los 14
  totales de capítulo (código con guion), que se pueden recalcular.
- Se cargan los 21 territorios: `Nacional`, las 17 comunidades, Ceuta, Melilla y
  `Extranjero` (defunciones de residentes ocurridas fuera de España, incluidas en `Nacional`).
- Se conservan `Sexo = Total` y `Edad = Todas las edades`, como en la tabla de la 7947.

Auditoría de la tabla: docs/auditorias/10803_mortalidad_territorios.md.
"""

import re

import pandas as pd

from bd import RAIZ, recargar_tabla

RUTA_ENTRADA = (RAIZ / "backend" / "data" / "raw" / "mortality" / "historical"
                / "10803_Historico_Defunciones_por_comunidades.csv")

# ---- Estructura esperada de la tabla. Si el INE la cambia, el script debe fallar ----
COLUMNAS = ["Causa de muerte", "Sexo", "Edad", "Comunidades y Ciudades Autónomas", "Periodo", "Total"]
SEXOS = {"Total", "Hombres", "Mujeres"}
EDADES = {
    "Todas las edades", "Menos de 1 año", "De 1 a 14 años", "De 15 a 29 años",
    "De 30 a 39 años", "De 40 a 44 años", "De 45 a 49 años", "De 50 a 54 años",
    "De 55 a 59 años", "De 60 a 64 años", "De 65 a 69 años", "De 70 a 74 años",
    "De 75 a 79 años", "De 80 a 84 años", "De 85 a 89 años", "De 90 a 94 años",
    "95 y más años",
}
TERRITORIOS = {
    "Nacional", "01 Andalucía", "02 Aragón", "03 Asturias, Principado de",
    "04 Balears, Illes", "05 Canarias", "06 Cantabria", "07 Castilla y León",
    "08 Castilla - La Mancha", "09 Cataluña", "10 Comunitat Valenciana", "11 Extremadura",
    "12 Galicia", "13 Madrid, Comunidad de", "14 Murcia, Región de",
    "15 Navarra, Comunidad Foral de", "16 País Vasco", "17 Rioja, La", "18 Ceuta",
    "19 Melilla", "Extranjero",
}
CODIGO_TOTAL = "001-102"
N_CAUSAS = 120              # 1 total + 14 capítulos con guion + 105 causas individuales
N_CAPITULOS_GUION = 14
N_INDIVIDUALES = 105        # 001-102 más 00A, 00B y 00C (COVID)
UNA_CAUSA = {"073", "081", "082"}   # capítulos formados por una sola causa
PRIMER_ANIO = 1980

RE_ROMANO = r"^[IVX]+(-[IVX]+)?\."          # prefijo de capítulo: 'I.', 'VI-VIII.', 'XII.'
CLAVE = ["Territorio", "Sexo", "Edad", "Periodo"]


def leer_y_limpiar():
    df = pd.read_csv(RUTA_ENTRADA, sep=";", encoding="utf-8-sig", dtype=str)
    assert list(df.columns) == COLUMNAS, f"Columnas distintas de las esperadas: {list(df.columns)}"
    df = df.rename(columns={"Comunidades y Ciudades Autónomas": "Territorio"})

    # El INE usa el punto como separador de miles (436.118). Solo se quita el punto: un
    # valor con otro formato no se convierte y el assert lo detecta.
    total = pd.to_numeric(df["Total"].str.replace(".", "", regex=False), errors="coerce")
    assert total.notna().all(), "Hay valores de Total que no se pueden convertir a número"
    df["Total"] = total.astype("int64")
    df["Periodo"] = pd.to_numeric(df["Periodo"], errors="raise").astype("int64")

    assert df["Total"].min() >= 0, "Hay defunciones negativas"
    return df


def validar_estructura(df):
    """Comprueba categorías, años y que la cuadrícula está completa y sin duplicados."""
    assert set(df["Sexo"].unique()) == SEXOS, "Sexos distintos de los esperados"
    assert set(df["Edad"].unique()) == EDADES, "Edades distintas de las esperadas"
    assert set(df["Territorio"].unique()) == TERRITORIOS, "Territorios distintos de los esperados"
    assert df["Causa de muerte"].nunique() == N_CAUSAS, "Número de causas distinto del esperado"

    # Los años pueden aumentar en futuras descargas, pero deben empezar en 1980 y no tener huecos.
    anios = df["Periodo"].unique()
    assert anios.min() == PRIMER_ANIO, f"La serie no empieza en {PRIMER_ANIO}"
    assert len(anios) == anios.max() - anios.min() + 1, "Faltan años en la serie"

    esperado = N_CAUSAS * len(SEXOS) * len(EDADES) * len(TERRITORIOS) * len(anios)
    assert len(df) == esperado, f"Filas: {len(df):,} frente a {esperado:,} esperadas"
    assert not df.duplicated(subset=["Causa de muerte"] + CLAVE).any(), "Hay filas duplicadas por clave"


def construir_mapa_causas(textos):
    """Devuelve una fila por causa individual con su capítulo.

    `textos` son las 120 causas únicas, en el orden en que aparecen en el CSV. Cada causa
    pertenece al último encabezado de capítulo anterior. Esto depende del orden, pero solo
    de 120 elementos, no de 5,8 millones de filas; y `verificar_sumas` comprueba después con
    los datos que cada capítulo es la suma de sus causas.
    """
    filas = []
    grupo_codigo = grupo_nombre = None
    for texto in textos:
        codigo, nombre = texto.split(None, 1)      # el INE separa con dos espacios
        if codigo == CODIGO_TOTAL:
            continue
        es_capitulo = "-" in codigo or re.match(RE_ROMANO, nombre) is not None
        if es_capitulo:
            grupo_codigo, grupo_nombre = codigo, nombre
        if "-" in codigo:
            continue                                # total de capítulo: no es una causa
        assert grupo_codigo is not None, f"La causa {codigo} aparece antes de cualquier capítulo"
        filas.append({
            "Causa_codigo": codigo,
            "Causa_nombre": re.sub(RE_ROMANO, "", nombre).strip(),
            "Grupo_codigo": grupo_codigo,
            "Grupo_nombre": grupo_nombre,
        })

    causas = pd.DataFrame(filas)
    assert len(causas) == N_INDIVIDUALES, f"Causas individuales: {len(causas)}"
    assert causas["Causa_codigo"].is_unique, "Hay códigos de causa repetidos"
    assert causas["Grupo_codigo"].nunique() == N_CAPITULOS_GUION + len(UNA_CAUSA), "Número de capítulos inesperado"
    sin_guion = causas.loc[~causas["Grupo_codigo"].str.contains("-"), "Grupo_codigo"]
    assert set(sin_guion) == UNA_CAUSA, "Capítulos de una sola causa distintos de los esperados"
    return causas


def verificar_sumas(df, causas):
    """La suma de las 105 causas debe ser el total, y la de cada capítulo su fila."""
    codigo_de = {texto: texto.split(None, 1)[0] for texto in df["Causa de muerte"].unique()}
    df["Causa_codigo"] = df["Causa de muerte"].map(codigo_de)

    individuales = df[df["Causa_codigo"].isin(causas["Causa_codigo"])]
    grupo_de = causas.set_index("Causa_codigo")["Grupo_codigo"]

    # 1. Las 105 causas suman el total general (en cada territorio, sexo, edad y año)
    oficial = df[df["Causa_codigo"] == CODIGO_TOTAL].set_index(CLAVE)["Total"]
    calculado = individuales.groupby(CLAVE)["Total"].sum()
    comparar(oficial, calculado, "total general frente a las 105 causas")

    # 2. Cada capítulo con guion es la suma de las causas que se le han asignado
    capitulos = sorted(c for c in causas["Grupo_codigo"].unique() if "-" in c)
    oficial = (df[df["Causa_codigo"].isin(capitulos)]
               .rename(columns={"Causa_codigo": "Grupo_codigo"})
               .set_index(["Grupo_codigo"] + CLAVE)["Total"])
    asignadas = individuales[individuales["Causa_codigo"].map(grupo_de).isin(capitulos)]
    calculado = (asignadas.assign(Grupo_codigo=asignadas["Causa_codigo"].map(grupo_de))
                 .groupby(["Grupo_codigo"] + CLAVE)["Total"].sum())
    comparar(oficial, calculado, "capítulos frente a sus causas")

    df.drop(columns="Causa_codigo", inplace=True)


def comparar(oficial, calculado, nombre):
    comparacion = pd.concat([oficial, calculado], axis=1, keys=["oficial", "calculado"])
    assert comparacion.notna().all().all(), f"{nombre}: hay grupos que faltan en un lado"
    descuadres = (comparacion["oficial"] != comparacion["calculado"]).sum()
    assert descuadres == 0, f"{nombre}: {descuadres:,} descuadres"
    print(f"Comprobado: {nombre} ({len(comparacion):,} grupos, 0 descuadres)")


def preparar_defunciones(df, causas):
    """Deja solo las causas individuales, con el código en vez del texto, ordenadas por clave."""
    codigo_de = {texto: texto.split(None, 1)[0] for texto in df["Causa de muerte"].unique()}
    df["Causa_codigo"] = df["Causa de muerte"].map(codigo_de)
    datos = df[df["Causa_codigo"].isin(causas["Causa_codigo"])]
    datos = datos[["Causa_codigo", "Territorio", "Sexo", "Edad", "Periodo", "Total"]]
    # Insertar en el orden de la clave primaria es mucho más rápido en una tabla WITHOUT ROWID
    datos = datos.sort_values(["Causa_codigo", "Territorio", "Sexo", "Edad", "Periodo"], ignore_index=True)

    esperado = N_INDIVIDUALES * len(SEXOS) * len(EDADES) * len(TERRITORIOS) * df["Periodo"].nunique()
    assert len(datos) == esperado, f"Filas a cargar: {len(datos):,} frente a {esperado:,} esperadas"
    return datos


def main():
    df = leer_y_limpiar()
    validar_estructura(df)

    causas = construir_mapa_causas(df["Causa de muerte"].drop_duplicates())
    verificar_sumas(df, causas)
    datos = preparar_defunciones(df, causas)

    recargar_tabla(causas, "causas")
    recargar_tabla(datos, "historico_defunciones_por_comunidades")


if __name__ == "__main__":
    main()
