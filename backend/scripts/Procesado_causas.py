# Este será el script para almacenar todas las causas en la tabla historico_defunciones_por_causa de la base de datos

import pandas as pd
from bd import RAIZ, recargar_tabla

#Definimos de dónde viene y a donde va cada archivo
RUTA_ENTRADA = (RAIZ / "backend" / "data" / "raw" / "mortality" / "historical"
                / "7947_Historico_Defunciones_causa_sexo_edad_año.csv")
RUTA_CSV_SALIDA = RAIZ / "backend" / "data" / "processed" / "causas.csv"

def leer_y_limpiar():
    df = pd.read_csv(RUTA_ENTRADA, sep=";", encoding="utf-8-sig", dtype=str)

    # Quitamos separadores de miles y pasamos a número; lo que no se pueda, NaN
    df["Total"] = df["Total"].str.replace(",", "", regex=False).str.replace(".", "", regex=False)
    df["Total"] = pd.to_numeric(df["Total"], errors="coerce")
    df["Periodo"] = df["Periodo"].astype(int)

    assert df.shape[0] == 356400, "El documento no está completo"
    assert df["Total"].isnull().sum() == 0, "Hay valores vacíos en el número de defunciones"
    return df



def filtrar_causas(df):
    #Vamos a separar las causas de los grupos de causas para no sobrecontar

    df = df.copy()
    
    # 1. Separamos código y nombre (el INE a veces mete doble espacio, str.split(n=1) los limpia ambos)
    df[['Causa_codigo', 'Causa_nombre']] = df['Causa de muerte'].str.split(n=1, expand=True)
    
    # 2. Excluimos el total general ('001-102')
    df = df[df['Causa_codigo'] != '001-102'].copy()
    
    # 3. Detectamos los 17 encabezados de capítulo (llevan número romano seguido de punto, ej. 'I.', 'VI-VIII.', 'XII.')
    es_capitulo = df['Causa_nombre'].str.match(r'^[IVX]+(-[IVX]+)?\.', na=False)
    
    # Propagamos el código y nombre del capítulo hacia abajo (.ffill())
    df['Grupo_codigo'] = df['Causa_codigo'].where(es_capitulo).ffill()
    df['Grupo_nombre'] = df['Causa_nombre'].where(es_capitulo).ffill()
    
    # 4. Eliminamos SOLO los totales de capítulo con guion (ej. '001-008'), conservando las causas únicas ('073', '081', '082')
    es_total_grupo = df['Causa_codigo'].str.contains('-', na=False)
    causas = df[~es_total_grupo].drop(columns=['Causa de muerte']).reset_index(drop=True)
    
    # 5. Limpiamos el prefijo romano ('I.', 'XII.') de 'Causa_nombre' en las causas únicas ('073', '081', '082') si quieres uniformidad
    causas['Causa_nombre'] = causas['Causa_nombre'].str.replace(r'^[IVX]+(-[IVX]+)?\.', '', regex=True).str.strip()

    assert not causas['Grupo_nombre'].isnull().any(), "Quedaron causas sin grupo asignado"
    return causas


def main():
    causas = filtrar_causas(leer_y_limpiar())

    RUTA_CSV_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    causas.to_csv(RUTA_CSV_SALIDA, sep=";", index=False)

    recargar_tabla(causas, "historico_defunciones_por_causa")


if __name__ == "__main__":
    main()