# HealthScope

HealthScope es una aplicación web para explorar estadísticas oficiales de salud en España. El objetivo a medio plazo se describe en [docs/product-brief.md](docs/product-brief.md).

## Qué muestra hoy

Una demo con un caso piloto, la **enfermedad de Alzheimer** (causa `051` de la lista reducida del INE), a partir de dos tablas del INE. La tabla de defunciones guarda las **105 causas individuales** de la lista reducida, cada una con su capítulo (grupo); de momento las tasas solo están habilitadas para Alzheimer:

- **Defunciones anuales, 1980–2024**, por sexo y grupo de edad (tabla 7947).
- **Tasas de mortalidad, 1981–2024**, por 100.000 habitantes: la tasa bruta y la **tasa estandarizada por edad** (población estándar europea 2013), para Total, Hombres y Mujeres. El denominador sale de la población residente (tabla 56940).

Además, la base de datos contiene las defunciones por **comunidad autónoma** de las 105 causas (tabla 10803, 1980–2024) y, con la población por comunidad, la API calcula sus tasas para un **mapa** (`/mapa`). También guarda artículos de **PubMed** sobre cada causa (de momento, Alzheimer), que la API ya ofrece en `/literatura`.

La API tiene dos endpoints (`/mortalidad` y `/tasas`) y una página HTML provisional.

**Lo que todavía no hace:**

- La página provisional solo dibuja las defunciones; la gráfica de tasas está pendiente. Las tasas se consultan hoy por la API.
- El mapa es por comunidades y ciudades autónomas, no por provincias (no hay datos provinciales cargados).
- No hay tasas de 2025: falta la población a 1 de enero de 2026.
- Los artículos de PubMed se consultan desde la API (`/literatura`), pero la página todavía no los muestra.

## Estructura

```
backend/
  app/main.py              API FastAPI (/causas, /mortalidad, /tasas, /mapa, /literatura y página estática)
  app/static/              interfaz provisional (ver docs/decisiones.md, decisión 1)
  scripts/
    schema.sql             tablas y vistas de SQLite
    bd.py                  rutas y carga común en SQLite
    Procesado_causas.py        tabla 7947 -> defunciones de las 105 causas
    Procesado_territorios.py   tabla 10803 -> defunciones por comunidad y catálogo de causas
    Procesado_población.py     tabla 56940 -> denominadores nacionales
    Procesado_poblacion_territorios.py  tabla 56940 -> denominadores por comunidad (mapa)
    Generar_geometria.py       Eurostat/GISCO (internet) -> app/static/data/comunidades.geojson
    Carga_tabla_referencia.py  población estándar ESP 2013
    Procesado_pubmed.py        PubMed (internet) -> artículos de cada causa
    analisis.sql           consultas de exploración
  notebooks/               auditorías de las tablas del INE
  tests/                   tests de la API, de las tablas cargadas y de PubMed (fixtures/: respuestas de ejemplo)
  data/raw/                CSV originales del INE (no versionados)
  data/reference/          población estándar ESP 2013 (versionada)
  data/processed/          CSV y base SQLite generados (no versionados)
docs/                      product brief, catálogo de fuentes, auditorías y decisiones
```

## Cómo fluyen los datos

```
INE 7947 (defunciones)  -> Procesado_causas.py     -> tabla historico_defunciones_por_causa --+
INE 56940 (población)   -> Procesado_población.py  -> tabla poblacion ------------------------+--> vistas tasas_edad
ESP 2013 (esp2013.csv)  -> Carga_tabla_referencia.py -> tabla poblacion_estandar -------------+    y tasas_estandarizadas
                                                                                                   --> API --> web

INE 10803 (por comunidad) -> Procesado_territorios.py -> tablas causas y historico_defunciones_por_comunidades
                              + INE 56940 -> Procesado_poblacion_territorios.py -> poblacion_territorios --> /mapa

PubMed (E-utilities)      -> Procesado_pubmed.py -> tablas articulos y articulos_causas
                              (aún sin usar en la API; necesita la tabla causas)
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
| [10803](https://www.ine.es/jaxiT3/Tabla.htm?t=10803) | Defunciones por causas (lista reducida), sexo, grupos de edad y comunidad autónoma | `backend/data/raw/mortality/historical/10803_Historico_Defunciones_por_comunidades.csv` |
| 56940 | Población residente por fecha, sexo y edad simple, desde 1971 | `backend/data/raw/population/56940_Población_residente_por_fecha_sexo_edad_desde_1971.csv` |

Para ambas, selecciona **todas** las opciones de cada variable y descarga **CSV separado por `;`**. Los nombres de fichero deben ser exactamente los de la tabla, porque los scripts los buscan así.

- La 7947 completa tiene 356.400 filas y las columnas `Causa de muerte;Sexo;Edad;Periodo;Total`.
- La 10803 completa tiene 5.783.400 filas (≈ 566 MB) y las columnas `Causa de muerte;Sexo;Edad;Comunidades y Ciudades Autónomas;Periodo;Total`. Auditoría en [docs/auditorias/10803_mortalidad_territorios.md](docs/auditorias/10803_mortalidad_territorios.md).
- Para la 56940, la fecha de descarga y las comprobaciones están en [docs/auditorias/56940_poblacion.md](docs/auditorias/56940_poblacion.md).

El catálogo del resto de tablas (80185, 80189, 80190) está en [docs/healthscope_catalogo_fuentes_v0_1.md](docs/healthscope_catalogo_fuentes_v0_1.md); la demo actual no las usa.

## 3. Cargar los datos en SQLite

Ejecuta los scripts del INE y la población estándar, desde cualquier carpeta (las rutas se calculan a partir del propio fichero):

```powershell
python backend/scripts/Procesado_causas.py
python backend/scripts/Procesado_territorios.py
python backend/scripts/Procesado_población.py
python backend/scripts/Procesado_poblacion_territorios.py
python backend/scripts/Carga_tabla_referencia.py
```

El quinto script, `Procesado_pubmed.py`, es opcional para las tasas. Necesita internet, la tabla `causas` (la carga `Procesado_territorios.py`) y estas variables de entorno:

| Variable | Obligatoria | Para qué |
|---|---|---|
| `NCBI_EMAIL` | Sí | Email de contacto que NCBI pide a los programas. Si falta, el script se detiene sin descargar nada |
| `NCBI_API_KEY` | No | Clave de NCBI; se envía solo si existe |

```powershell
$env:NCBI_EMAIL = "tu_email"        # solo dura mientras esté abierta esta terminal
python backend/scripts/Procesado_pubmed.py
```

No escribas estos valores en el código ni los subas al repositorio. La consulta de cada causa está en `backend/data/reference/causas_mesh.csv` (decisión 22). Antes de cargar, comprueba cuántos artículos tiene PubMed para cada una (no descarga ni escribe nada):

```powershell
python backend/scripts/Procesado_pubmed.py --comprobar
```

Para cambiar o añadir una consulta, edita ese CSV; las filas con la consulta vacía son causas sin término MeSH específico.

**Si ya habías cargado PubMed antes del 2026-12-22**, las dos tablas no tienen las columnas `Fecha_origen` y `Posicion`. Bórralas una vez y vuelve a ejecutar el script (necesita internet):

```powershell
python -c "import sqlite3; c = sqlite3.connect('backend/data/processed/healthscope.db'); c.executescript('DROP TABLE IF EXISTS articulos_causas; DROP TABLE IF EXISTS articulos;'); c.commit(); c.close()"
python backend/scripts/Procesado_pubmed.py
```

Cada script crea (si no existe) `backend/data/processed/healthscope.db` con las tablas y vistas de [backend/scripts/schema.sql](backend/scripts/schema.sql), vacía **sus propias tablas** y las vuelve a llenar. Si alguna comprobación falla, se detiene con un `AssertionError` y la tabla conserva sus datos anteriores.

| Script | Hace | Comprueba |
|---|---|---|
| `Procesado_causas.py` | Separa código y nombre de la causa, descarta el total general (`001-102`) y los totales de capítulo (códigos con guion), asigna a cada causa su capítulo (`Grupo_codigo`, `Grupo_nombre`) y carga `historico_defunciones_por_causa`; también genera `causas.csv` | 356.400 filas de partida, sin vacíos, ninguna causa sin capítulo |
| `Procesado_territorios.py` | Valida la tabla 10803 (estructura, cuadrícula completa, sin duplicados), asigna cada causa a su capítulo, comprueba que las 105 causas suman el total y cada capítulo su fila, y carga `causas` y `historico_defunciones_por_comunidades` (5.060.475 filas: 105 causas × 3 sexos × 17 edades × 21 territorios × 45 años) | Columnas, categorías, años desde 1980 sin huecos, sumas de causas y capítulos |
| `Procesado_población.py` | Calcula el denominador (media de enero y julio de *t* y enero de *t*+1) y carga `poblacion` | Sin nulos, sumas por edad y por sexo, 22 tramos, margen de redondeo, NaN solo en 2025 |
| `Procesado_poblacion_territorios.py` | Audita la 56940 (los tramos suman el total, hombres + mujeres = total, las comunidades suman el nacional, el agregado 85+ coincide con las edades simples desde 2002) y carga `poblacion_territorios` (14 tramos de edad + total, por comunidad) y `poblacion_estandar_territorios` (pesos ESP 2013 agrupados) (decisión 23) | Las cuatro sumas anteriores, 19 territorios, NaN solo en 2025 |
| `Carga_tabla_referencia.py` | Carga `poblacion_estandar` | 21 grupos de edad y pesos que suman 100.000 |
| `Procesado_pubmed.py` | Por cada causa con consulta en `causas_mesh.csv`, busca en PubMed 20 artículos por relevancia y 20 por fecha, y carga `articulos` (con su fecha de publicación electrónica) y `articulos_causas` (con la posición en la lista de PubMed) (decisiones 19 y 21). Si falla la red, se detiene con un `RuntimeError` antes de tocar la base | La causa existe en `causas`, PMIDs únicos, sin artículos huérfanos, 20 como máximo por causa y origen, títulos no vacíos |

**Es seguro repetir cualquier script**: no hace falta borrar el `.db`. Los scripts son independientes (salvo `Procesado_pubmed.py`, que necesita la tabla `causas`), pero las tasas nacionales necesitan que estén cargadas `historico_defunciones_por_causa`, `poblacion` y `poblacion_estandar`. La base completa ocupa unos 350 MB. En las consultas sobre `historico_defunciones_por_comunidades` hay que filtrar siempre `Territorio`, `Sexo` y `Edad`: `Nacional`, `Total` y `Todas las edades` son sumas de otras filas.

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
| `causa` | `051` | Código de una causa individual del INE (por ejemplo `051`; también `00A`–`00C` para COVID). Los códigos de capítulo (con guion) no están cargados: devuelven `datos: []` |
| `sexo` | `Total` | `Total`, `Hombres`, `Mujeres` |
| `edad` | `Todas las edades` | Los grupos de edad de la tabla 7947, con el texto exacto (`De 85 a 89 años`, `95 y más años`…) |
| `desde`, `hasta` | `1980`, `2024` | Años incluidos |

Respuesta: `{"causa", "sexo", "edad", "datos": [{"anio", "defunciones"}]}`. Si una combinación no existe, devuelve `datos: []`; no devuelve un error.

### `GET /tasas` — tasas por 100.000 habitantes

Ejemplo: <http://127.0.0.1:8000/tasas?sexo=Mujeres&desde=2000>

| Parámetro | Por defecto | Valores |
|---|---|---|
| `causa` | `051` | Cualquier código del catálogo (`/causas`); uno desconocido devuelve 404 |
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

### `GET /mapa` — tasas por comunidad autónoma en un año

Ejemplo: <http://127.0.0.1:8000/mapa?causa=051&sexo=Total&anio=2024>

| Parámetro | Por defecto | Valores |
|---|---|---|
| `causa` | `051` | Cualquier código del catálogo; uno desconocido devuelve 404 |
| `sexo` | `Total` | `Total`, `Hombres`, `Mujeres` |
| `anio` | `2024` | 1981 o posterior; un año sin datos devuelve `datos: []` y un `mensaje` |

Respuesta: una fila por comunidad (17 más Ceuta y Melilla, ordenadas por código del INE; sin `Nacional` ni `Extranjero`):

```json
{
  "causa": "051", "sexo": "Total", "anio": 2024,
  "unidad": "defunciones por 100.000 habitantes",
  "umbral_defunciones": 20, "mensaje": null,
  "datos": [
    {"codigo": "13", "territorio": "Madrid", "defunciones": 1500,
     "tasa_bruta": 22.1, "tasa_estandarizada": 19.8, "pocas_defunciones": false}
  ]
}
```

La tasa estandarizada usa 14 tramos de edad, no 21, así que difiere ligeramente de la de `/tasas` (decisión 23). Los valores `null` significan «sin dato», nunca cero. El mapa se dibuja con `app/static/data/comunidades.geojson` (© EuroGeographics, Eurostat/GISCO; Canarias desplazada).

## 5. Ejecutar los tests

Los tests necesitan la base SQLite generada en el paso 3 (menos las tablas de PubMed), salvo los de `test_pubmed.py`, que usan una base temporal y nunca llaman a internet. Se lanzan desde `backend/` con `python -m pytest`, que añade `backend/` al path para que funcione `from app.main import app`:

```powershell
cd backend
python -m pytest
```

Hay 34 tests (los cinco de `test_comunidades.py` se omiten si la tabla territorial no está cargada):

- `/mortalidad`: la serie por defecto tiene 45 años, termina en 2024 y ese año hubo 13.055 defunciones.
- `/tasas`: 44 años (1981–2024); en 2024 hay 13.055 defunciones, tasa bruta 26,72 y estandarizada 21,84; `pocas_defunciones` es `false`.
- `/tasas` con un sexo no válido devuelve 422.
- `test_comunidades.py`: la cuadrícula está completa, el catálogo tiene 105 causas (el COVID cuelga de `001-008` y `051` es Alzheimer), no hay causas huérfanas, la serie nacional de Alzheimer coincide con la 7947 y `Nacional` es la suma de territorios (con `Extranjero`).
- `test_bd.py` (6 tests): la carga es atómica (si falla la segunda tabla, la primera conserva sus datos), es repetible, guarda los vacíos como `NULL` y rechaza tablas y columnas no permitidas.
- `test_pubmed.py` (20 tests): lectura del XML (abstract en partes o ausente, fechas parciales, sin autores), reintentos, PMID repetido entre búsquedas, carga completa y base intacta si falla la red.

## Limitaciones conocidas

- **Salto de 1999 (pregunta abierta).** En 1999 el INE pasó de la CIE-9 a la CIE-10. Ese año las defunciones por Alzheimer suben un 56 % (de 3.264 a 5.086). Todavía no está verificado qué parte se debe al cambio de clasificación y qué parte a un cambio real. Hasta resolverlo, no hay que interpretar la serie como continua a través de 1999. Ver [docs/decisiones.md](docs/decisiones.md), «Preguntas abiertas».
- **La tasa estandarizada sirve para comparar, no mide el riesgo individual.** La bruta refleja también el envejecimiento de la población; la estandarizada lo elimina usando una estructura de edad fija (ESP 2013).
- **Pocas defunciones.** Con menos de 20 defunciones al año, la tasa tiene un error relativo de alrededor del 22 % o más; la API lo señala con `pocas_defunciones`.
- **Solo ámbito nacional y una causa en la API.** Hay datos por comunidad y de las 105 causas en la base, pero la API y la web solo muestran Alzheimer a nivel nacional.
- **Un caso de 1982 no cuadra entre niveles.** En la 10803, una defunción de mujer menor de un año figura en la causa `043` a nivel nacional y en la `042` sumando territorios. El total no cambia (ver la auditoría de la 10803).
- **Comprobaciones internas.** Las auditorías verifican la coherencia interna de cada tabla: no hay nulos ni duplicados, y Hombres + Mujeres = Total. No verifican que la fuente sea correcta.
- **Interfaz provisional.** Ver [docs/decisiones.md](docs/decisiones.md), decisión 1.

## Decisiones

Las decisiones de diseño y de método están en [docs/decisiones.md](docs/decisiones.md).
