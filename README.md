# HealthScope

HealthScope es una aplicación web para explorar estadísticas oficiales de salud en España. El objetivo a medio plazo se describe en [docs/product-brief.md](docs/product-brief.md).

## Qué muestra hoy

Una demo con un caso piloto, la **enfermedad de Alzheimer** (causa `051` de la lista reducida del INE), a partir de dos tablas del INE:

- **Defunciones anuales, 1980–2024**, por sexo y grupo de edad (tabla 7947).
- **Tasas de mortalidad, 1981–2024**, por 100.000 habitantes: la tasa bruta y la **tasa estandarizada por edad** (población estándar europea 2013), para Total, Hombres y Mujeres. El denominador sale de la población residente (tabla 56940).

La API tiene dos endpoints (`/mortalidad` y `/tasas`) y una página HTML provisional.

**Lo que todavía no hace:**

- La página provisional solo dibuja las defunciones; la gráfica de tasas está pendiente. Las tasas se consultan hoy por la API.
- No hay datos por comunidad autónoma ni otras causas de muerte.
- No hay tasas de 2025: falta la población a 1 de enero de 2026.
- No incluye la búsqueda en PubMed.

## Estructura

```
backend/
  app/main.py              API FastAPI (/mortalidad, /tasas y página estática)
  app/static/              interfaz provisional (ver docs/decisiones.md, decisión 1)
  scripts/
    schema.sql             tablas y vistas de SQLite
    bd.py                  rutas y carga común en SQLite
    Procesado_alzheimer.py     tabla 7947 -> defunciones
    Procesado_población.py     tabla 56940 -> denominadores
    Carga_tabla_referencia.py  población estándar ESP 2013
    analisis.sql           consultas de exploración
  notebooks/               auditorías de las tablas del INE
  tests/                   tests de la API
  data/raw/                CSV originales del INE (no versionados)
  data/reference/          población estándar ESP 2013 (versionada)
  data/processed/          CSV y base SQLite generados (no versionados)
docs/                      product brief, catálogo de fuentes, auditorías y decisiones
```

## Cómo fluyen los datos

```
INE 7947 (defunciones)  -> Procesado_alzheimer.py  -> tabla historico_defunciones_por_causa --+
INE 56940 (población)   -> Procesado_población.py  -> tabla poblacion ------------------------+--> vistas tasas_edad
ESP 2013 (esp2013.csv)  -> Carga_tabla_referencia.py -> tabla poblacion_estandar -------------+    y tasas_estandarizadas
                                                                                                   --> API --> web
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

`requirements.txt` incluye también Jupyter, matplotlib y seaborn para los notebooks. La API y los scripts solo necesitan `pandas`, `fastapi`, `uvicorn`, `httpx` y `pytest`.

## 2. Descargar los datos

Los datos del INE no están en el repositorio: `backend/data/raw/` y `backend/data/processed/` están en `.gitignore`. La población estándar (`backend/data/reference/esp2013.csv`) sí está versionada.

| Tabla | Contenido | Guardar como |
|---|---|---|
| [7947](https://www.ine.es/jaxiT3/Tabla.htm?t=7947) | Defunciones por causas (lista reducida), sexo y grupos de edad | `backend/data/raw/mortality/historical/7947_Historico_Defunciones_causa_sexo_edad_año.csv` |
| 56940 | Población residente por fecha, sexo y edad simple, desde 1971 | `backend/data/raw/population/56940_Población_residente_por_fecha_sexo_edad_desde_1971.csv` |

Para ambas, selecciona **todas** las opciones de cada variable y descarga **CSV separado por `;`**. Los nombres de fichero deben ser exactamente los de la tabla, porque los scripts los buscan así.

- La 7947 completa tiene 356.400 filas y las columnas `Causa de muerte;Sexo;Edad;Periodo;Total`.
- Para la 56940, la fecha de descarga y las comprobaciones están en [docs/auditorias/56940_poblacion.md](docs/auditorias/56940_poblacion.md).

El catálogo del resto de tablas (10803, 80185, 80189, 80190) está en [docs/healthscope_catalogo_fuentes_v0_1.md](docs/healthscope_catalogo_fuentes_v0_1.md); la demo actual no las usa.

## 3. Cargar los datos en SQLite

Ejecuta los tres scripts, en este orden, desde cualquier carpeta (las rutas se calculan a partir del propio fichero):

```powershell
python backend/scripts/Procesado_alzheimer.py
python backend/scripts/Procesado_población.py
python backend/scripts/Carga_tabla_referencia.py
```

Cada uno crea (si no existe) `backend/data/processed/healthscope.db` con las tablas y vistas de [backend/scripts/schema.sql](backend/scripts/schema.sql), vacía **su propia tabla** y la vuelve a llenar. Si alguna comprobación falla, se detiene con un `AssertionError` y la tabla conserva sus datos anteriores.

| Script | Hace | Comprueba |
|---|---|---|
| `Procesado_alzheimer.py` | Filtra la causa `051` y carga `historico_defunciones_por_causa`; también genera `datos_alzheimer.csv` | 356.400 filas de partida, sin vacíos, una sola causa, 2.970 filas y 45 años |
| `Procesado_población.py` | Calcula el denominador (media de enero y julio de *t* y enero de *t*+1) y carga `poblacion` | Sin nulos, sumas por edad y por sexo, 22 tramos, margen de redondeo, NaN solo en 2025 |
| `Carga_tabla_referencia.py` | Carga `poblacion_estandar` | 21 grupos de edad y pesos que suman 100.000 |

**Es seguro repetir cualquier script**: no hace falta borrar el `.db`. Los scripts son independientes, pero las tasas necesitan que estén cargadas las tres tablas.

## 4. Arrancar la API

Desde `backend/`:

```powershell
cd backend
uvicorn app.main:app --reload
```

- Página: <http://127.0.0.1:8000/>
- Documentación interactiva: <http://127.0.0.1:8000/docs>

### `GET /mortalidad` — defunciones

Ejemplo: <http://127.0.0.1:8000/mortalidad?sexo=Mujeres&edad=De%2085%20a%2089%20años&desde=2000&hasta=2024>

| Parámetro | Por defecto | Valores |
|---|---|---|
| `causa` | `051` | Código de causa del INE. Hoy solo está cargado `051` |
| `sexo` | `Total` | `Total`, `Hombres`, `Mujeres` |
| `edad` | `Todas las edades` | Los grupos de edad de la tabla 7947, con el texto exacto (`De 85 a 89 años`, `95 y más años`…) |
| `desde`, `hasta` | `1980`, `2024` | Años incluidos |

Respuesta: `{"causa", "sexo", "edad", "datos": [{"anio", "defunciones"}]}`. Si una combinación no existe, devuelve `datos: []`; no devuelve un error.

### `GET /tasas` — tasas por 100.000 habitantes

Ejemplo: <http://127.0.0.1:8000/tasas?sexo=Mujeres&desde=2000>

| Parámetro | Por defecto | Valores |
|---|---|---|
| `causa` | `051` | Solo `051` |
| `sexo` | `Total` | `Total`, `Hombres`, `Mujeres` |
| `desde`, `hasta` | `1981`, `2024` | Años incluidos |

Un valor no permitido en `causa` o `sexo` devuelve un error 422.

Respuesta:

```json
{
  "causa": "051",
  "sexo": "Total",
  "unidad": "defunciones por 100.000 habitantes",
  "umbral_defunciones": 20,
  "datos": [
    {"anio": 2024, "defunciones": 13055, "tasa_bruta": 26.72,
     "tasa_estandarizada": 21.84, "pocas_defunciones": false}
  ]
}
```

`pocas_defunciones` es `true` cuando ese año hubo menos de 20 defunciones y la tasa es poco fiable (decisión 13).

## 5. Ejecutar los tests

Los tests necesitan la base SQLite generada en el paso 3 (las tres tablas). Se lanzan desde `backend/` con `python -m pytest`, que añade `backend/` al path para que funcione `from app.main import app`:

```powershell
cd backend
python -m pytest
```

Hay 3 tests:

- `/mortalidad`: la serie por defecto tiene 45 años, termina en 2024 y ese año hubo 13.055 defunciones.
- `/tasas`: 44 años (1981–2024); en 2024 hay 13.055 defunciones, tasa bruta 26,72 y estandarizada 21,84; `pocas_defunciones` es `false`.
- `/tasas` con un sexo no válido devuelve 422.

## Limitaciones conocidas

- **Salto de 1999 (pregunta abierta).** En 1999 el INE pasó de la CIE-9 a la CIE-10. Ese año las defunciones por Alzheimer suben un 56 % (de 3.264 a 5.086). Todavía no está verificado qué parte se debe al cambio de clasificación y qué parte a un cambio real. Hasta resolverlo, no hay que interpretar la serie como continua a través de 1999. Ver [docs/decisiones.md](docs/decisiones.md), «Preguntas abiertas».
- **La tasa estandarizada sirve para comparar, no mide el riesgo individual.** La bruta refleja también el envejecimiento de la población; la estandarizada lo elimina usando una estructura de edad fija (ESP 2013).
- **Pocas defunciones.** Con menos de 20 defunciones al año, la tasa tiene un error relativo de alrededor del 22 % o más; la API lo señala con `pocas_defunciones`.
- **Solo ámbito nacional y una causa.** La demo no tiene comunidades autónomas ni otras causas.
- **Comprobaciones internas.** Las auditorías verifican la coherencia interna de cada tabla: no hay nulos ni duplicados, y Hombres + Mujeres = Total. No verifican que la fuente sea correcta.
- **Interfaz provisional.** Ver [docs/decisiones.md](docs/decisiones.md), decisión 1.

## Decisiones

Las decisiones de diseño y de método están en [docs/decisiones.md](docs/decisiones.md).
