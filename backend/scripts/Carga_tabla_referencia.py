"""Carga la población estándar europea 2013 (ESP 2013) en la tabla `poblacion_estandar`.

Fuente: Eurostat, Revision of the European Standard Population (2013), Anexo F.
Ver docs/decisiones.md (decisión 5).
"""

import pandas as pd

from bd import RAIZ, recargar_tabla

RUTA_ESP = RAIZ / "backend" / "data" / "reference" / "esp2013.csv"


def leer_esp2013():
    df = pd.read_csv(RUTA_ESP, sep=";", encoding="utf-8")

    assert len(df) == 21, "Faltan grupos de edad por cargar"
    assert df["Peso"].sum() == 100000, "La suma de los pesos no cuadra"
    return df


def main():
    recargar_tabla(leer_esp2013(), "poblacion_estandar")


if __name__ == "__main__":
    main()
