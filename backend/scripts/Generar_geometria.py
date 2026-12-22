"""Genera el mapa de comunidades autónomas que usa la página: `comunidades.geojson`.

Entrada:  Nuts2json (Eurostat/GISCO), NUTS 2021 nivel 2, escala 1:3M: el fichero de Europa
          (EPSG:3035) para la península, Baleares, Ceuta y Melilla, y el de Canarias (EPSG:32628,
          UTM 28N), porque el de Europa recorta Canarias y deja solo dos islas.
          https://github.com/eurostat/Nuts2json  (datos: © EuroGeographics, Eurostat/GISCO)
Salida:   backend/app/static/data/comunidades.geojson  (lon/lat en grados, EPSG:4326)

Qué hace (y por qué):
1. Se queda con las 19 regiones NUTS 2 de España. En España coinciden con las 17
   comunidades más Ceuta y Melilla, que son los 19 territorios de las tablas del INE.
2. Pasa las coordenadas a lon/lat (EPSG:4326) con pyproj, cada fichero desde su proyección.
3. Traslada Canarias junto a la península (como en cualquier mapa de España) y guarda en
   `recuadro_canarias` el rectángulo donde ha quedado, para poder dibujarle un marco.
   El desplazamiento es solo cartográfico: no cambia ningún dato.
4. Añade a cada región el código del INE (`codigo`, "01".."19"), el que usan las tablas.

Es repetible. Solo hace falta ejecutarlo si se quiere regenerar el mapa:
    pip install pyproj
    python backend/scripts/Generar_geometria.py
Los datos geográficos tienen condiciones de uso propias: ver docs/decisiones.md (decisión 23).
"""

import json
import urllib.request

from pyproj import Transformer

from bd import RAIZ

BASE = "https://raw.githubusercontent.com/eurostat/Nuts2json/master/pub/v2/2021"
URL_ESPANA = f"{BASE}/3035/03M/nutsrg_2.json"        # Europa en EPSG:3035 (Canarias recortada)
URL_CANARIAS = f"{BASE}/IC/32628/03M/nutsrg_2.json"  # Canarias en EPSG:32628
RUTA_SALIDA = RAIZ / "backend" / "app" / "static" / "data" / "comunidades.geojson"

# NUTS 2 -> (código del INE, nombre que se muestra).
REGIONES = {
    "ES61": ("01", "Andalucía"),
    "ES24": ("02", "Aragón"),
    "ES12": ("03", "Asturias"),
    "ES53": ("04", "Illes Balears"),
    "ES70": ("05", "Canarias"),
    "ES13": ("06", "Cantabria"),
    "ES41": ("07", "Castilla y León"),
    "ES42": ("08", "Castilla-La Mancha"),
    "ES51": ("09", "Cataluña"),
    "ES52": ("10", "Comunitat Valenciana"),
    "ES43": ("11", "Extremadura"),
    "ES11": ("12", "Galicia"),
    "ES30": ("13", "Madrid"),
    "ES62": ("14", "Murcia"),
    "ES22": ("15", "Navarra"),
    "ES21": ("16", "País Vasco"),
    "ES23": ("17", "La Rioja"),
    "ES63": ("18", "Ceuta"),
    "ES64": ("19", "Melilla"),
}
# Territorios demasiado pequeños para verse en el mapa: la página les dibuja un círculo.
MARCADOR = {"18", "19"}

# Esquina inferior izquierda donde se coloca Canarias (grados lon, lat).
ESQUINA_CANARIAS = (-10.0, 33.0)
MARGEN_RECUADRO = 0.3


def descargar(url):
    with urllib.request.urlopen(url, timeout=60) as respuesta:
        return json.load(respuesta)


def transformar(coordenadas, funcion):
    """Aplica `funcion(x, y)` a todos los puntos de una geometría, sea cual sea su anidación."""
    if isinstance(coordenadas[0], (int, float)):
        return list(funcion(coordenadas[0], coordenadas[1]))
    return [transformar(c, funcion) for c in coordenadas]


def todos_los_puntos(coordenadas):
    if isinstance(coordenadas[0], (int, float)):
        yield coordenadas
    else:
        for c in coordenadas:
            yield from todos_los_puntos(c)


def construir(datos_espana, datos_canarias):
    redondear = lambda lon, lat: (round(lon, 3), round(lat, 3))
    desde_3035 = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)
    desde_utm28 = Transformer.from_crs("EPSG:32628", "EPSG:4326", always_xy=True)

    # El fichero de Europa trae una Canarias recortada: se descarta y se usa la del suyo.
    elegidas = [(f, desde_3035) for f in datos_espana["features"]
                if f["properties"]["id"] in REGIONES and f["properties"]["id"] != "ES70"]
    elegidas += [(f, desde_utm28) for f in datos_canarias["features"]
                 if f["properties"]["id"] == "ES70"]
    assert len(elegidas) == 19, f"Se esperaban 19 regiones, hay {len(elegidas)}"

    features = []
    recuadro = None
    for f, transformador in elegidas:
        nuts = f["properties"]["id"]
        codigo, nombre = REGIONES[nuts]
        coords = transformar(f["geometry"]["coordinates"],
                             lambda x, y: redondear(*transformador.transform(x, y)))

        if nuts == "ES70":
            puntos = list(todos_los_puntos(coords))
            min_lon = min(p[0] for p in puntos)
            max_lon = max(p[0] for p in puntos)
            min_lat = min(p[1] for p in puntos)
            max_lat = max(p[1] for p in puntos)
            dlon = ESQUINA_CANARIAS[0] - min_lon
            dlat = ESQUINA_CANARIAS[1] - min_lat
            coords = transformar(coords, lambda lon, lat: redondear(lon + dlon, lat + dlat))
            m = MARGEN_RECUADRO
            recuadro = [round(ESQUINA_CANARIAS[0] - m, 3), round(ESQUINA_CANARIAS[1] - m, 3),
                        round(ESQUINA_CANARIAS[0] + (max_lon - min_lon) + m, 3),
                        round(ESQUINA_CANARIAS[1] + (max_lat - min_lat) + m, 3)]

        features.append({
            "type": "Feature",
            "properties": {"codigo": codigo, "nombre": nombre, "nuts": nuts,
                           "marcador": codigo in MARCADOR, "desplazada": nuts == "ES70"},
            "geometry": {"type": f["geometry"]["type"], "coordinates": coords},
        })

    features.sort(key=lambda f: f["properties"]["codigo"])
    assert [f["properties"]["codigo"] for f in features] == [f"{i:02d}" for i in range(1, 20)]
    assert recuadro is not None
    return {
        "type": "FeatureCollection",
        "recuadro_canarias": recuadro,
        "atribucion": ("Límites administrativos: © EuroGeographics. "
                       "Fuente: Comisión Europea – Eurostat/GISCO (NUTS 2021, 1:3M, vía Nuts2json). "
                       "Canarias se muestra desplazada."),
        "features": features,
    }


def main():
    geojson = construir(descargar(URL_ESPANA), descargar(URL_CANARIAS))
    RUTA_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    RUTA_SALIDA.write_text(json.dumps(geojson, ensure_ascii=False, separators=(",", ":")),
                           encoding="utf-8")
    print(f"{len(geojson['features'])} regiones guardadas en {RUTA_SALIDA} "
          f"({RUTA_SALIDA.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
