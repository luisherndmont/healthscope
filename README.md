# HealthScope

HealthScope es una aplicación web para explorar estadísticas oficiales de salud en España. El objetivo a medio plazo se describe en [docs/product-brief.md](docs/product-brief.md).

## Qué muestra hoy

Una demo mínima con una sola serie:

- **Defunciones anuales por enfermedad de Alzheimer en España, 1980–2024**, por sexo y grupo de edad, a partir de la tabla 7947 del INE.
- Una API (`GET /mortalidad`) que devuelve esa serie y una página HTML provisional que la muestra.

**Lo que todavía no muestra:**

- **No muestra tasas.** Las cifras son defunciones absolutas. No están ajustadas a la población, así que no sirven para comparar el riesgo entre años o grupos. Parte de la subida de la serie puede deberse al envejecimiento y al crecimiento de la población.
- No muestra datos por comunidad autónoma ni otras causas de muerte.
- No incluye la búsqueda en PubMed.

## Estructura

```
backend/
  app/main.py           API FastAPI (endpoint /mortalidad y página estática)
  app/static/           interfaz provisional (ver docs/decisiones.md)
  scripts/              carga de datos (Procesado_alzheimer.py), esquema y consultas SQL
  notebooks/            auditorías de las tablas del INE
  tests/                tests de la API
  data/raw/             CSV originales del INE (no versionados)
  data/processed/       CSV y base SQLite generados (no versionados)
docs/                   product brief, catálogo de fuentes, auditorías y decisiones
```

## 1. Preparar el entorno

Se necesita Python 3.14 (es la versión con la que se ha probado).

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
cd ..
pip install -r requirements.txt
```

`requirements.txt` incluye también Jupyter, matplotlib y seaborn para los notebooks. La demo solo necesita `pandas`, `fastapi`, `uvicorn`, `httpx` y `pytest`.

## 2. Descargar los datos

Los datos no están en el repositorio: `backend/data/raw/` y `backend/data/processed/` están en `.gitignore`.

1. Abre la tabla 7947 del INE, *Defunciones por causas (lista reducida) por sexo y grupos de edad*: <https://www.ine.es/jaxiT3/Tabla.htm?t=7947>
2. Selecciona **todas** las causas, sexos, edades y años, y descárgala como **CSV separado por `;`**. El fichero completo tiene 356.400 filas y las columnas `Causa de muerte;Sexo;Edad;Periodo;Total`.
3. Guárdalo con este nombre exacto, porque el script lo busca así:

```
backend/data/raw/mortality/historical/7947_Historico_Defunciones_causa_sexo_edad_año.csv
```

El catálogo de las demás tablas (10803, 80185, 80189, 80190, 56940) está en [docs/healthscope_catalogo_fuentes_v0_1.md](docs/healthscope_catalogo_fuentes_v0_1.md). La demo actual no las usa.

## 3. Cargar los datos en SQLite

Hay que ejecutarlo **desde la raíz del repositorio**, porque el script usa rutas relativas a ella:

```powershell
python backend/scripts/Procesado_alzheimer.py
```

El script:

1. Lee el CSV.
2. Comprueba que tiene 356.400 filas y ningún valor vacío.
3. Filtra la causa `051 Enfermedad de Alzheimer` y comprueba que quedan 2.970 filas y 45 años.
4. Genera `backend/data/processed/datos_alzheimer.csv`.
5. Crea `backend/data/processed/healthscope.db` (tabla `historico_defunciones_por_causa`, definida en [backend/scripts/schema.sql](backend/scripts/schema.sql)).

Si alguna comprobación falla, el script se detiene con un `AssertionError`.

> **Si vuelves a ejecutarlo**, borra antes `backend/data/processed/healthscope.db`. Los datos se añaden a la tabla, y la restricción `UNIQUE` hace que la segunda carga falle.

## 4. Arrancar la API

Desde `backend/`:

```powershell
cd backend
uvicorn app.main:app --reload
```

- Página: <http://127.0.0.1:8000/>
- Documentación interactiva: <http://127.0.0.1:8000/docs>
- Ejemplo: <http://127.0.0.1:8000/mortalidad?sexo=Mujeres&edad=De%2085%20a%2089%20años&desde=2000&hasta=2024>

Parámetros de `/mortalidad` (todos opcionales):

| Parámetro | Por defecto | Valores |
|---|---|---|
| `causa` | `051` | Código de causa del INE. Hoy solo está cargado `051` |
| `sexo` | `Total` | `Total`, `Hombres`, `Mujeres` |
| `edad` | `Todas las edades` | Los grupos de edad de la tabla 7947, con el texto exacto (`De 85 a 89 años`, `95 y más años`…) |
| `desde`, `hasta` | `1980`, `2024` | Años incluidos |

Respuesta: `{"causa", "sexo", "edad", "datos": [{"anio", "defunciones"}]}`. Si una combinación no existe, devuelve `datos: []`; no devuelve un error.

## 5. Ejecutar los tests

Los tests necesitan la base SQLite generada en el paso 3. Se lanzan desde `backend/` con `python -m pytest`, que añade `backend/` al path para que funcione `from app.main import app`:

```powershell
cd backend
python -m pytest
```

El test comprueba que la serie por defecto tiene 45 años, que termina en 2024 y que ese año hubo 13.055 defunciones.

## Limitaciones conocidas

- **Salto de 1999 (pregunta abierta).** En 1999 el INE pasó de la CIE-9 a la CIE-10. Ese año las defunciones por Alzheimer suben un 56 % (de 3.264 a 5.086). Es el mayor salto de la serie después de 1987, y en muchas otras causas también hay saltos en 1998–1999. Todavía no sabemos qué parte se debe al cambio de clasificación y qué parte a un cambio real. Hasta resolverlo, no hay que interpretar la serie como continua a través de 1999. Detalle en [docs/auditorias/7947_mortalidad_historica.md](docs/auditorias/7947_mortalidad_historica.md).
- **Defunciones, no riesgo.** Ver «Qué muestra hoy».
- **Comprobaciones internas.** Las auditorías verifican la coherencia interna de la tabla: no hay nulos ni duplicados, y Hombres + Mujeres = Total. No verifican que la fuente sea correcta.
- **Script solo para Windows.** El script de carga usa rutas con `\`, así que en macOS/Linux hay que adaptarlas.
- **Interfaz provisional.** Ver [docs/decisiones.md](docs/decisiones.md).

## Decisiones

Las decisiones de diseño y de método están en [docs/decisiones.md](docs/decisiones.md).
