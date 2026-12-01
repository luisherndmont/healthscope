"""Procesa la tabla 7947 del INE (defunciones por causa, sexo y edad) para Alzheimer
y la carga en `historico_defunciones_por_causa`.

Entrada:  backend/data/raw/mortality/historical/7947_...csv
Salida:   backend/data/processed/datos_alzheimer.csv y tabla SQLite
Repetible: puede ejecutarse varias veces; cada vez deja la tabla con los mismos datos.
"""

import pandas as pd

from bd import RAIZ, recargar_tabla

RUTA_ENTRADA = (RAIZ / "backend" / "data" / "raw" / "mortality" / "historical"
                / "7947_Historico_Defunciones_causa_sexo_edad_año.csv")
RUTA_CSV_SALIDA = RAIZ / "backend" / "data" / "processed" / "datos_alzheimer.csv"

CODIGO_CAUSA = "051"


def leer_y_limpiar():
    df = pd.read_csv(RUTA_ENTRADA, sep=";", encoding="utf-8-sig", dtype=str)

    # Quitamos separadores de miles y pasamos a número; lo que no se pueda, NaN
    df["Total"] = df["Total"].str.replace(",", "", regex=False).str.replace(".", "", regex=False)
    df["Total"] = pd.to_numeric(df["Total"], errors="coerce")
    df["Periodo"] = df["Periodo"].astype(int)

    assert df.shape[0] == 356400, "El documento no está completo"
    assert df["Total"].isnull().sum() == 0, "Hay valores vacíos en el número de defunciones"
    return df

def filtrar_alzheimer(df):
    # Separamos código y nombre y filtramos por CÓDIGO (decisión 4 de docs/decisiones.md),
    # no por el texto, que cambia de espaciado entre tablas.
    df = df.copy()
    df[["Causa_codigo", "Causa_nombre"]] = df["Causa de muerte"].str.split(n=1, expand=True)

    alzheimer = df[df["Causa_codigo"] == CODIGO_CAUSA].drop(columns="Causa de muerte")
    alzheimer = alzheimer.reset_index(drop=True)

    nombres = alzheimer["Causa_nombre"].unique()
    assert len(nombres) == 1, "El código devuelve más de una causa"
    assert "Alzheimer" in nombres[0], "El código no corresponde a Alzheimer"
    assert alzheimer.shape[0] == 2970, "El documento no se ha filtrado correctamente"
    assert alzheimer["Periodo"].nunique() == 45, "Faltan fechas del periodo"
    return alzheimer


def main():
    alzheimer = filtrar_alzheimer(leer_y_limpiar())

    RUTA_CSV_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    alzheimer.to_csv(RUTA_CSV_SALIDA, sep=";", index=False)

    recargar_tabla(alzheimer, "historico_defunciones_por_causa")


if __name__ == "__main__":
    main()
