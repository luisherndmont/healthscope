"""Procesado de la tabla 56940 del INE (población residente) por comunidad autónoma.

Entrada:  backend/data/raw/population/56940_...csv   (la misma que usa Procesado_población.py)
Salida:   tablas SQLite `poblacion_territorios` (denominadores por comunidad, sexo, tramo de
          edad y año) y `poblacion_estandar_territorios` (pesos ESP 2013 en esos tramos).
Repetible: puede ejecutarse varias veces; cada vez deja las tablas con los mismos datos.

Para qué sirve: las defunciones por comunidad (tabla 10803) no se pueden comparar entre
comunidades sin dividir por su población. Este script prepara esos denominadores con las
reglas de las decisiones 6 y 23 de docs/decisiones.md:

- Territorios: las 17 comunidades más Ceuta y Melilla (los 19 de la 10803). `Total Nacional`
  solo se usa para auditar que las comunidades suman el total; no se carga.
- Tramos de edad: los 14 que se pueden formar para TODOS los años. La 10803 tiene 16 tramos,
  pero el INE solo da edades simples por encima de 84 años desde 2002 en las comunidades;
  de 1981 a 2001 solo existe el agregado «85 y más años». Por eso 85-89, 90-94 y 95+ se
  unen en «85 y más años», también para las defunciones (se hace en la consulta de /mapa).
- Denominador: media de la población a 1 de enero de t, 1 de julio de t y 1 de enero de t+1.
  Para 2025 no existe enero de 2026, así que su media queda vacía (NULL).
- Nada se imputa: si faltara un dato, el script se detiene.
"""

import pandas as pd

from bd import RAIZ, recargar_tablas

RUTA_ENTRADA = (RAIZ / "backend" / "data" / "raw" / "population"
                / "56940_Población_residente_por_fecha_sexo_edad_desde_1971.csv")
RUTA_ESP = RAIZ / "backend" / "data" / "reference" / "esp2013.csv"

TODAS = "Todas las edades"
AGREGADO_85 = "85 y más años"
NACIONAL = "Total Nacional"
PRIMER_ANIO = 1981
CLAVES = ["Territorio", "Sexo", "Año", "Mes_numero"]

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}

# Los 19 territorios, escritos como en la 10803 (también como en la 56940).
TERRITORIOS = [
    "01 Andalucía", "02 Aragón", "03 Asturias, Principado de", "04 Balears, Illes",
    "05 Canarias", "06 Cantabria", "07 Castilla y León", "08 Castilla - La Mancha",
    "09 Cataluña", "10 Comunitat Valenciana", "11 Extremadura", "12 Galicia",
    "13 Madrid, Comunidad de", "14 Murcia, Región de", "15 Navarra, Comunidad Foral de",
    "16 País Vasco", "17 Rioja, La", "18 Ceuta", "19 Melilla",
]

# Los tramos formados con edades simples: (etiqueta, edad mínima, edad máxima).
# El tramo 14, «85 y más años», es el agregado que da el INE.
TRAMOS = [
    ("Menos de 1 año", 0, 0), ("De 1 a 14 años", 1, 14), ("De 15 a 29 años", 15, 29),
    ("De 30 a 39 años", 30, 39), ("De 40 a 44 años", 40, 44), ("De 45 a 49 años", 45, 49),
    ("De 50 a 54 años", 50, 54), ("De 55 a 59 años", 55, 59), ("De 60 a 64 años", 60, 64),
    ("De 65 a 69 años", 65, 69), ("De 70 a 74 años", 70, 74), ("De 75 a 79 años", 75, 79),
    ("De 80 a 84 años", 80, 84),
]
ETIQUETAS = [t[0] for t in TRAMOS] + [AGREGADO_85]
ORDEN = [TODAS] + ETIQUETAS

# Grupo de la ESP 2013 (21 grupos) -> tramo de este script. Sirve para agrupar los pesos.
TRAMO_DE_ESP = {
    "Menos de 1 año": "Menos de 1 año",
    "De 1 a 4 años": "De 1 a 14 años", "De 5 a 9 años": "De 1 a 14 años",
    "De 10 a 14 años": "De 1 a 14 años",
    "De 15 a 19 años": "De 15 a 29 años", "De 20 a 24 años": "De 15 a 29 años",
    "De 25 a 29 años": "De 15 a 29 años",
    "De 30 a 34 años": "De 30 a 39 años", "De 35 a 39 años": "De 30 a 39 años",
    "De 40 a 44 años": "De 40 a 44 años", "De 45 a 49 años": "De 45 a 49 años",
    "De 50 a 54 años": "De 50 a 54 años", "De 55 a 59 años": "De 55 a 59 años",
    "De 60 a 64 años": "De 60 a 64 años", "De 65 a 69 años": "De 65 a 69 años",
    "De 70 a 74 años": "De 70 a 74 años", "De 75 a 79 años": "De 75 a 79 años",
    "De 80 a 84 años": "De 80 a 84 años",
    "De 85 a 89 años": AGREGADO_85, "De 90 a 94 años": AGREGADO_85, "95 y más años": AGREGADO_85,
}

# Márgenes por el redondeo de la fuente. Se midieron sobre los datos reales (máximos de 16, 1,
# 4 y 4 personas respectivamente) y se dejan holgados.
TOLERANCIA_TRAMOS = 51          # suma de tramos frente a «Todas las edades»
TOLERANCIA_SEXOS = 2            # hombres + mujeres frente al total
TOLERANCIA_NACIONAL = 10        # suma de comunidades frente al total nacional
TOLERANCIA_85 = 20              # edades simples de 85 a 100+ frente al agregado «85 y más»


def leer_y_filtrar():
    """Lee el CSV y devuelve (filas usadas, edades simples de 85+ solo para auditar)."""
    df = pd.read_csv(RUTA_ENTRADA, sep=";", encoding="utf-8-sig", dtype=str)
    df = df.rename(columns={"Comunidades y ciudades autónomas": "Territorio"})

    # Separador de miles de España ("49.128.297"): se quita y se pasa a número
    df["Total"] = pd.to_numeric(df["Total"].str.replace(".", "", regex=False), errors="coerce")

    # Periodo: "1 de enero de 1981" -> mes (posición 2) y año (posición 4)
    df["Mes_numero"] = df["Periodo"].str.split().str[2].str.lower().map(MESES)
    df["Año"] = df["Periodo"].str.split().str[4].astype(int)

    # Solo enero y julio (completos en toda la serie) desde 1981
    df = df[df["Mes_numero"].isin([1, 7]) & (df["Año"] >= PRIMER_ANIO)].copy()
    assert set(df["Territorio"]) == set(TERRITORIOS) | {NACIONAL}, "Territorios distintos de los esperados"

    # Edad simple: '0 años', '1 año'... Los agregados no llevan número delante.
    df["Edad_num"] = pd.to_numeric(df["Edad simple"].str.extract(r"^(\d+) año")[0], errors="coerce")

    # Se usan las edades simples 0-84, el agregado 85+ y el total. Las edades simples de
    # 85 a 100+ solo sirven para auditar (en las comunidades no existen antes de 2002).
    usadas = df[(df["Edad_num"] <= 84) | df["Edad simple"].isin([AGREGADO_85, TODAS])]
    assert usadas["Total"].notna().all(), "Hay valores vacíos en las edades que se usan"
    solo_auditoria = df[(df["Edad_num"] >= 85) | (df["Edad simple"] == "100 y más años")]
    return usadas.reset_index(drop=True), solo_auditoria.reset_index(drop=True)


def auditar(usadas, solo_auditoria):
    """Comprueba que la tabla es coherente consigo misma. Si algo falla, no se carga nada."""
    # 1. La suma de los tramos coincide con «Todas las edades»
    suma = usadas[usadas["Edad simple"] != TODAS].groupby(CLAVES)["Total"].sum()
    oficial = usadas[usadas["Edad simple"] == TODAS].set_index(CLAVES)["Total"]
    assert (suma - oficial).abs().max() <= TOLERANCIA_TRAMOS, "Los tramos no suman el total"

    # 2. Hombres + mujeres = total (para «Todas las edades»)
    totales = usadas[usadas["Edad simple"] == TODAS]
    por_sexo = totales.pivot_table(index=["Territorio", "Año", "Mes_numero"], columns="Sexo", values="Total")
    diferencia = (por_sexo["Hombres"] + por_sexo["Mujeres"] - por_sexo["Total"]).abs().max()
    assert diferencia <= TOLERANCIA_SEXOS, "Hombres + mujeres no suman el total"

    # 3. Las comunidades suman el total nacional, por sexo, fecha y edad
    claves = ["Sexo", "Año", "Mes_numero", "Edad simple"]
    comunidades = usadas[usadas["Territorio"] != NACIONAL].groupby(claves)["Total"].sum()
    nacional = usadas[usadas["Territorio"] == NACIONAL].set_index(claves)["Total"]
    assert (comunidades - nacional).abs().max() <= TOLERANCIA_NACIONAL, \
        "Las comunidades no suman el total nacional"

    # 4. Desde 2002, las edades simples de 85 a 100+ suman el agregado «85 y más años»
    simples = solo_auditoria[solo_auditoria["Año"] >= 2002].groupby(CLAVES)["Total"].sum()
    agregado = usadas[(usadas["Edad simple"] == AGREGADO_85) & (usadas["Año"] >= 2002)] \
        .set_index(CLAVES)["Total"]
    assert len(simples) == len(agregado) and simples.notna().all(), "Faltan edades simples de 85+"
    assert (simples - agregado).abs().max() <= TOLERANCIA_85, "El agregado 85+ no coincide con las edades simples"

    # 5. Antes de 2002 esas edades simples están vacías en las comunidades (es lo esperado)
    antes = solo_auditoria[(solo_auditoria["Año"] < 2002) & (solo_auditoria["Territorio"] != NACIONAL)]
    assert antes["Total"].isna().all(), "El INE ya publica edades de 85+ antes de 2002: revisar la decisión 23"


def agrupar_en_tramos(usadas):
    """Agrupa las edades simples 0-84 en 13 tramos y añade el agregado 85+ y el total."""
    simples = usadas[usadas["Edad_num"].notna()].copy()
    etiqueta = pd.Series(pd.NA, index=simples.index, dtype="object")
    for nombre, minimo, maximo in TRAMOS:
        etiqueta[simples["Edad_num"].between(minimo, maximo)] = nombre
    assert etiqueta.notna().all(), "Hay edades sin tramo asignado"
    simples["Edad"] = etiqueta

    por_tramo = simples.groupby(CLAVES + ["Edad"], as_index=False)["Total"].sum()

    agregados = usadas[usadas["Edad simple"].isin([AGREGADO_85, TODAS])]
    agregados = agregados.rename(columns={"Edad simple": "Edad"})[CLAVES + ["Edad", "Total"]]

    df = pd.concat([agregados, por_tramo], ignore_index=True)
    df["Edad"] = pd.Categorical(df["Edad"], categories=ORDEN, ordered=True)
    assert df["Edad"].notna().all() and df["Edad"].nunique() == 15, "Debe haber 14 tramos + total"
    return df.sort_values(CLAVES + ["Edad"]).reset_index(drop=True)


def calcular_denominadores(df):
    """Media de enero t, julio t y enero t+1 por territorio, sexo y tramo."""
    claves = ["Territorio", "Sexo", "Edad", "Año"]
    siguiente = df[df["Mes_numero"] == 1].copy()
    siguiente["Año"] = siguiente["Año"] - 1                      # el enero de t+1 pasa a la fila de t
    siguiente = siguiente.rename(columns={"Total": "Enero_siguiente"})[claves + ["Enero_siguiente"]]

    meses = df.pivot_table(index=claves, columns="Mes_numero", values="Total", observed=True).reset_index()
    meses = meses.rename(columns={1: "Enero", 7: "Julio"})
    den = meses.merge(siguiente, on=claves, how="left")
    den["Media"] = den[["Enero", "Julio", "Enero_siguiente"]].mean(axis=1, skipna=False)

    # Solo puede faltar la media del último año (no hay enero del siguiente)
    nulas = den[den["Media"].isna()]
    assert (nulas["Año"] == den["Año"].max()).all(), "Hay medias vacías en años distintos del último"
    return den


def preparar_tabla_sql(den):
    tabla = den[["Territorio", "Sexo", "Edad", "Año", "Media"]].rename(columns={"Año": "Periodo"})
    tabla["Edad"] = tabla["Edad"].astype(str)
    return tabla.reset_index(drop=True)


def calcular_pesos():
    """Agrupa los pesos de la ESP 2013 (21 grupos) en los 14 tramos. Deben seguir sumando 100.000."""
    esp = pd.read_csv(RUTA_ESP, sep=";", encoding="utf-8")
    assert set(esp["Edad"]) == set(TRAMO_DE_ESP), "La ESP 2013 tiene grupos distintos de los esperados"
    esp["Edad"] = esp["Edad"].map(TRAMO_DE_ESP)
    pesos = esp.groupby("Edad", as_index=False)["Peso"].sum()
    assert len(pesos) == 14 and set(pesos["Edad"]) == set(ETIQUETAS), "Debe haber 14 tramos"
    assert pesos["Peso"].sum() == 100_000, "Los pesos deben sumar 100.000"
    return pesos


def main():
    usadas, solo_auditoria = leer_y_filtrar()
    auditar(usadas, solo_auditoria)
    df = agrupar_en_tramos(usadas[usadas["Territorio"] != NACIONAL])
    den = calcular_denominadores(df)
    recargar_tablas({
        "poblacion_territorios": preparar_tabla_sql(den),
        "poblacion_estandar_territorios": calcular_pesos(),
    })


if __name__ == "__main__":
    main()
