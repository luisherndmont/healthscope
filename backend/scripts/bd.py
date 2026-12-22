"""Utilidades comunes de los scripts de carga: rutas y escritura en SQLite.

Las rutas se calculan a partir de la ubicación de este fichero, así que los
scripts funcionan se ejecuten desde la carpeta que se ejecuten (y en Windows,
macOS o Linux).
"""

import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]      # raíz del repositorio
RUTA_BD = RAIZ / "backend" / "data" / "processed" / "healthscope.db"
RUTA_SCHEMA = RAIZ / "backend" / "scripts" / "schema.sql"

# Solo se puede recargar una tabla de esta lista (el nombre se inserta en un DELETE).
TABLAS_CARGABLES = {
    "articulos",
    "articulos_causas",
    "causas",
    "historico_defunciones_por_causa",
    "historico_defunciones_por_comunidades",
    "poblacion",
    "poblacion_estandar",
    "poblacion_estandar_territorios",
    "poblacion_territorios",
}


def insertar(conexion, df, tabla, chunksize):
    """Inserta las filas de `df` en `tabla` SIN confirmar la transacción.

    Se usa en lugar de `DataFrame.to_sql` porque este hace su propio `commit()` y rompería
    la transacción única de `recargar_tablas`. Los vacíos de pandas (NaN, NA) se guardan como
    NULL, y los valores se pasan como objetos de Python que sqlite3 sabe guardar.
    """
    columnas = list(df.columns)
    existentes = {fila[1] for fila in conexion.execute(f"PRAGMA table_info({tabla})")}
    desconocidas = set(columnas) - existentes
    assert not desconocidas, f"{tabla}: columnas que no existen en la tabla: {sorted(desconocidas)}"

    sql = f"INSERT INTO {tabla} ({', '.join(columnas)}) VALUES ({', '.join('?' * len(columnas))})"
    for inicio in range(0, len(df), chunksize):
        bloque = df.iloc[inicio:inicio + chunksize]
        filas = bloque.astype(object).where(bloque.notna(), None).itertuples(index=False, name=None)
        conexion.executemany(sql, filas)


def recargar_tablas(tablas, chunksize=100_000):
    """Vacía y rellena varias tablas en UNA transacción: o se cargan todas o ninguna.

    `tablas` es un diccionario {nombre_de_tabla: DataFrame}. Es repetible: ejecutarla dos veces
    deja el mismo resultado. Si algo falla, se deshace todo y las tablas conservan sus datos
    anteriores. Solo sustituye los datos (nunca `if_exists='replace'`, que eliminaría las
    restricciones definidas en schema.sql). `chunksize` inserta por lotes para no construir
    millones de filas a la vez en memoria.
    """
    for nombre in tablas:
        if nombre not in TABLAS_CARGABLES:
            raise ValueError(f"Tabla no permitida: {nombre}")

    RUTA_BD.parent.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(RUTA_BD)
    try:
        # executescript confirma lo pendiente antes de ejecutar: va primero.
        conexion.executescript(RUTA_SCHEMA.read_text(encoding="utf-8"))
        for nombre, df in tablas.items():
            conexion.execute(f"DELETE FROM {nombre}")
            insertar(conexion, df, nombre, chunksize)
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()

    # El mensaje va tras el commit: solo se dice "cargadas" de lo que ya está guardado.
    for nombre, df in tablas.items():
        print(f"{nombre}: {len(df):,} filas cargadas en {RUTA_BD}")


def recargar_tabla(df, tabla, chunksize=100_000):
    """Recarga una sola tabla (ver `recargar_tablas`)."""
    recargar_tablas({tabla: df}, chunksize)
