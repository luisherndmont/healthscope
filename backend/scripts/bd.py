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
    "causas",
    "historico_defunciones_por_causa",
    "historico_defunciones_por_comunidades",
    "poblacion",
    "poblacion_estandar",
    "articulos",
    "articulos_causas"
}


def recargar_tabla(df, tabla, chunksize=100_000):
    """Vacía `tabla` y la rellena con `df`, todo en una única transacción.

    Es repetible: ejecutarla dos veces deja el mismo resultado. Si la inserción
    falla, se deshace también el borrado y la tabla conserva sus datos anteriores.
    Sustituye solo los datos de su tabla (nunca `if_exists='replace'`, que
    eliminaría las restricciones definidas en schema.sql).

    `chunksize` inserta las filas por lotes: con millones de filas evita construir
    todas las tuplas de golpe en memoria.
    """
    if tabla not in TABLAS_CARGABLES:
        raise ValueError(f"Tabla no permitida: {tabla}")

    RUTA_BD.parent.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(RUTA_BD)
    try:
        # executescript confirma lo pendiente antes de ejecutar: va primero.
        conexion.executescript(RUTA_SCHEMA.read_text(encoding="utf-8"))
        conexion.execute(f"DELETE FROM {tabla}")
        df.to_sql(tabla, conexion, if_exists="append", index=False, chunksize=chunksize)
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()

    print(f"{tabla}: {len(df):,} filas cargadas en {RUTA_BD}")
