"""Auditoría y procesado de la tabla 56940 del INE (población residente) y carga
en la tabla `poblacion`, que sirve de denominador para las tasas.

Entrada:  backend/data/raw/population/56940_...csv
Salida:   tabla SQLite `poblacion` (Sexo, Edad, Periodo, Territorio, Media)
Repetible: puede ejecutarse varias veces; cada vez deja la tabla con los mismos datos.

Regla del denominador (decisión 6 de docs/decisiones.md): media de la población a
1 de enero de t, 1 de julio de t y 1 de enero de t+1. Para 2025 no existe enero de
2026, así que su media queda vacía (NaN).
"""

import pandas as pd

from bd import RAIZ, recargar_tabla

RUTA_ENTRADA = (RAIZ / "backend" / "data" / "raw" / "population"
                / "56940_Población_residente_por_fecha_sexo_edad_desde_1971.csv")

TODAS = "Todas las edades"
CLAVES = ["Año", "Mes_numero", "Sexo"]

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}

# Tramos de la tabla de mortalidad (7947) a los que se agrupan las edades simples
CORTES = [-1, 0, 4, 9, 14, 19, 24, 29, 34, 39, 44,
          49, 54, 59, 64, 69, 74, 79, 84, 89, 94, float("inf")]

ETIQUETAS = [
    "Menos de 1 año", "De 1 a 4 años", "De 5 a 9 años", "De 10 a 14 años",
    "De 15 a 19 años", "De 20 a 24 años", "De 25 a 29 años", "De 30 a 34 años",
    "De 35 a 39 años", "De 40 a 44 años", "De 45 a 49 años", "De 50 a 54 años",
    "De 55 a 59 años", "De 60 a 64 años", "De 65 a 69 años", "De 70 a 74 años",
    "De 75 a 79 años", "De 80 a 84 años", "De 85 a 89 años", "De 90 a 94 años",
    "95 y más años",
]
ORDEN_TRAMOS = [TODAS] + ETIQUETAS

# Margen por redondeo de la fuente: 0,5 personas × 101 cifras individuales + 0,5 del total
TOLERANCIA = 51


def leer_y_filtrar():
    """Lee el CSV y se queda con enero y julio, total nacional, desde 1981."""
    df = pd.read_csv(RUTA_ENTRADA, sep=";", encoding="utf-8-sig", dtype=str)

    # Quitamos separadores de miles y pasamos a número; lo que no se pueda, NaN
    df["Total"] = df["Total"].str.replace(",", "", regex=False).str.replace(".", "", regex=False)
    df["Total"] = pd.to_numeric(df["Total"], errors="coerce")

    # Periodo: "1 de enero de 1981" -> mes (posición 2) y año (posición 4)
    df["Mes_numero"] = df["Periodo"].str.split().str[2].str.lower().map(MESES)
    df["Año"] = df["Periodo"].str.split().str[4].astype(int)

    # Solo enero y julio (completos en toda la serie), total nacional, desde 1981,
    # sin el agregado '85 y más años' (se solapa con las edades simples).
    df_enero_julio = df[
        (df["Mes_numero"].isin([1, 7]))
        & (df["Comunidades y ciudades autónomas"] == "Total Nacional")
        & (df["Año"] >= 1981)
        & (df["Edad simple"] != "85 y más años")
    ].reset_index(drop=True)

    assert df_enero_julio["Total"].isnull().sum() == 0, "Quedan valores nulos"

    # La suma de edades simples debe coincidir con 'Todas las edades'
    suma_edades = df_enero_julio[
        (df_enero_julio["Edad simple"] != TODAS) & (df_enero_julio["Sexo"] == "Total")
    ]["Total"].sum()
    suma_todas = df_enero_julio[
        (df_enero_julio["Edad simple"] == TODAS) & (df_enero_julio["Sexo"] == "Total")
    ]["Total"].sum()
    assert abs(suma_edades - suma_todas) < 35, "La suma de edades no coincide"

    # Hombres + Mujeres debe coincidir con Total
    suma_hm = df_enero_julio[
        (df_enero_julio["Sexo"].isin(["Hombres", "Mujeres"]))
        & (df_enero_julio["Edad simple"] == TODAS)
    ]["Total"].sum()
    suma_total = df_enero_julio[
        (df_enero_julio["Sexo"] == "Total") & (df_enero_julio["Edad simple"] == TODAS)
    ]["Total"].sum()
    assert abs(suma_hm - suma_total) < 2, "La suma de hombres y mujeres no coincide con el total"

    return df_enero_julio


def agrupar_en_tramos(df_enero_julio):
    """Agrupa las edades simples en los tramos de la 7947 y añade 'Todas las edades'."""
    assert len(CORTES) == len(ETIQUETAS) + 1, "Cortes y etiquetas no encajan"

    edades_simples = df_enero_julio[df_enero_julio["Edad simple"] != TODAS].copy()
    edad_num = edades_simples["Edad simple"].str.split().str[0].astype(int)

    edades_simples["Intervalos edad"] = pd.cut(edad_num, bins=CORTES, labels=ETIQUETAS, right=True)
    assert edades_simples["Intervalos edad"].notna().all(), "Hay edades sin tramo asignado"
    edades_simples["Intervalos edad"] = edades_simples["Intervalos edad"].astype(str)

    por_tramo = (
        edades_simples
        .groupby(CLAVES + ["Intervalos edad"], as_index=False)["Total"]
        .sum()
    )

    # Filas oficiales de 'Todas las edades', con la misma estructura
    totales = df_enero_julio[df_enero_julio["Edad simple"] == TODAS].copy()
    totales["Intervalos edad"] = TODAS
    totales = totales[CLAVES + ["Intervalos edad", "Total"]]

    # Unión, con los tramos ordenados por edad (no alfabéticamente)
    df_final = pd.concat([totales, por_tramo], ignore_index=True)
    df_final["Intervalos edad"] = pd.Categorical(
        df_final["Intervalos edad"], categories=ORDEN_TRAMOS, ordered=True
    )
    df_final = df_final.sort_values(CLAVES + ["Intervalos edad"]).reset_index(drop=True)

    assert df_final["Intervalos edad"].notna().all(), "Hay tramos no reconocidos"
    assert df_final["Intervalos edad"].nunique() == 22, "Debe haber 21 tramos + Todas las edades"

    oficial = df_final[df_final["Intervalos edad"] == TODAS].set_index(CLAVES)["Total"]
    suma_tramos = df_final[df_final["Intervalos edad"] != TODAS].groupby(CLAVES)["Total"].sum()
    assert (suma_tramos - oficial).abs().max() <= TOLERANCIA, "Una fecha supera el margen de redondeo"

    return df_final


def calcular_denominadores(df_final):
    """Media de enero t, julio t y enero t+1 por año, sexo y tramo."""
    # Copia de enero con el año desplazado (-1): el enero de t+1 pasa a la fila de t
    enero_siguiente = df_final[df_final["Mes_numero"] == 1].copy()
    enero_siguiente["Año"] = enero_siguiente["Año"] - 1
    enero_siguiente = enero_siguiente.rename(columns={"Total": "Enero_siguiente"})
    enero_siguiente = enero_siguiente[["Año", "Sexo", "Intervalos edad", "Enero_siguiente"]]

    # Enero y julio en columnas
    meses_columnas = df_final.pivot_table(
        index=["Año", "Sexo", "Intervalos edad"], columns="Mes_numero", values="Total"
    ).reset_index()

    denominadores = meses_columnas.merge(
        enero_siguiente, on=["Año", "Sexo", "Intervalos edad"], how="left"
    )
    denominadores = denominadores.rename(columns={1: "Enero", 7: "Julio"})
    denominadores["Media"] = denominadores[["Enero", "Julio", "Enero_siguiente"]].mean(
        axis=1, skipna=False
    )

    filas_nulas = denominadores[denominadores["Media"].isna()]
    assert (filas_nulas["Año"] == 2025).all(), "Hay NaN en años distintos de 2025"
    assert len(filas_nulas) == 66, "El número de NaN no es el esperado"

    return denominadores


def preparar_tabla_sql(denominadores):
    tabla = denominadores[["Sexo", "Intervalos edad", "Año", "Media"]]
    tabla = tabla.rename(columns={"Intervalos edad": "Edad", "Año": "Periodo"})
    tabla.insert(4, "Territorio", "Total Nacional")
    tabla["Edad"] = tabla["Edad"].astype(str)
    return tabla


def main():
    df_enero_julio = leer_y_filtrar()
    df_final = agrupar_en_tramos(df_enero_julio)
    denominadores = calcular_denominadores(df_final)
    recargar_tabla(preparar_tabla_sql(denominadores), "poblacion")


if __name__ == "__main__":
    main()
