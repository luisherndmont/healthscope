# HealthScope — Catálogo técnico de fuentes de datos (v0.1)

**Fecha de revisión:** 9 de noviembre de 2026  
**Ámbito inicial:** mortalidad por enfermedad de Alzheimer en España; ampliable a otras causas y territorios.  
**Proveedor principal:** Instituto Nacional de Estadística (INE).  
**Estado:** inventario inicial; **no** equivale a una auditoría de calidad completa de los seis CSV.

## 1. Alcance y niveles de verificación

- **[ARCHIVO VERIFICADO]**: he inspeccionado directamente los bytes y las columnas del CSV compartido en la conversación.
- **[MUESTRA VERIFICADA]**: he inspeccionado un fragmento, no el archivo completo.
- **[FUENTE OFICIAL]**: el contenido y la unidad se han contrastado con la página oficial del INE, pero el CSV local no está disponible para su inspección.
- **[PENDIENTE]**: comprobación que deberá hacerse sobre el archivo local antes de incorporar datos al pipeline.

Todas las rutas son relativas a `backend/data/raw/` y reflejan los nombres mostrados en la captura de VS Code; los ficheros locales pueden cambiar de nombre sin cambiar la identidad de su tabla de origen.

## 2. Inventario de archivos

| ID INE | Ruta local bajo `backend/data/raw/` | Contenido | Estado |
|---|---|---|---|
| 7947 | `mortality/historical/7947_Historico_Defunciones_causa_sexo_edad_año.csv` | Defunciones históricas, nacional, causa × sexo × edad × año | ARCHIVO VERIFICADO |
| 10803 | `mortality/historical/10803_Historico_Defunciones_por_comunidades.csv` | Defunciones históricas por comunidad de residencia | MUESTRA VERIFICADA + FUENTE OFICIAL |
| 80185 | `mortality/annual/80185_Defunciones_causas_sexo_edad_2025.csv` | Defunciones nacionales, provisionales 2025 | ARCHIVO VERIFICADO + FUENTE OFICIAL |
| 80189 | `mortality/annual/80189_Tasas_mortalidad_causas_sexo_edad_2025.csv` | Tasas nacionales por causa, sexo y edad, 2025 | FUENTE OFICIAL |
| 80190 | `mortality/annual/80190_Defunciones_comunidad_y_ciudad_autónomas_causas_sexo_edad_2025.csv` | Defunciones por comunidad/ciudad autónoma, provisionales 2025 | FUENTE OFICIAL |
| 56940 | `population/56940_Población_residente_por_fecha_sexo_edad_desde_1971.csv` | Población residente por fecha, sexo y edad, con ámbito autonómico | FUENTE OFICIAL |

**Enlaces oficiales:**

- [7947 — INE](https://www.ine.es/jaxiT3/Tabla.htm?t=7947)
- [10803 — INE](https://www.ine.es/jaxiT3/Tabla.htm?t=10803)
- [80185 — INE](https://www.ine.es/jaxi/Tabla.htm?tpx=80185&L=0)
- [80189 — INE](https://www.ine.es/jaxi/Tabla.htm?tpx=80189&L=0)
- [80190 — INE](https://www.ine.es/jaxi/Tabla.htm?tpx=80190&L=0)
- [56940 — INE](https://www.ine.es/jaxiT3/Tabla.htm?t=56940)

## 3. Fichas individuales

### 3.1. INE 7947 — Mortalidad nacional histórica [ARCHIVO VERIFICADO]

- **Nombre oficial:** «Defunciones por causas (lista reducida) por sexo y grupos de edad».
- **Unidad:** personas/defunciones (recuento, no tasa).
- **Cobertura del CSV recibido:** 1980–2024, ambos inclusive; 45 periodos anuales.
- **Dimensiones/columnas:** `Causa de muerte`, `Sexo`, `Edad`, `Periodo`, `Total`.
- **Volumen recibido:** 356.400 filas × 5 columnas; aproximadamente 29,2 MB (decimal).
- **Categorías encontradas:** 120 causas o agrupaciones; 3 categorías de sexo; 22 categorías de edad.
- **Formato observado:** CSV con separador `;`, UTF-8 con BOM; puntos como separador de miles en los recuentos.
- **Comprobaciones preliminares:** 0 campos vacíos; 0 duplicados por (`Causa de muerte`, `Sexo`, `Edad`, `Periodo`); todos los `Total` cumplen la forma numérica observada, pero **no se han contrastado todavía todas las sumas ni la validez epidemiológica de la serie**.
- **Ejemplo de causa:** `051  Enfermedad de Alzheimer`. La categoría aparece en todos los años, pero la comparabilidad histórica necesita evaluación.
- **SHA-256 del fichero compartido:** `0d5f8880df449dd04aa4a8376a37d51150e014c04bf235ec33887d80a58fa28b`.

### 3.2. INE 10803 — Mortalidad histórica por comunidades [MUESTRA VERIFICADA + FUENTE OFICIAL]

- **Nombre oficial:** «Defunciones por causas (lista reducida) por sexo y grupos de edad», resultados por comunidad autónoma de residencia.
- **Unidad:** personas.
- **Columnas observadas en el fragmento:** `Causa de muerte`, `Sexo`, `Edad`, `Comunidades y Ciudades Autónomas`, `Periodo`, `Total`.
- **Cobertura del fragmento:** 1980–2024.
- **Categorías territoriales observadas:** `Nacional`, comunidades y ciudades autónomas, `Extranjero`.
- **Formato del fragmento:** separador `;`; cifras con punto de miles.
- **Precaución:** el texto compartido es un extracto truncado de «Todas las causas»; no acredita la calidad ni el tamaño total del CSV de 552 MB. La última línea del extracto está incompleta.
- **Observación de esquema:** el extracto incluye categorías de edad como `De 1 a 14 años`, distintas de las edades quinquenales de 7947. Antes de combinar tablas, hay que inspeccionar sus **conjuntos completos de edades y su granularidad**.
- **Uso previsto:** tendencias regionales, contraste con el agregado nacional y mapas; no sumar `Nacional` con sus comunidades.

### 3.3. INE 80185 — Defunciones nacionales 2025 [ARCHIVO VERIFICADO + FUENTE OFICIAL]

- **Nombre oficial:** «Defunciones por causas (lista reducida), sexo y edad».
- **Estado:** resultados provisionales de 2025, según la sección oficial de publicación.
- **Unidad:** defunciones.
- **Columnas:** `Causas (lista reducida)`, `Sexo`, `Edad`, `Total` (no contiene `Periodo`).
- **Volumen recibido:** 7.920 filas × 4 columnas; aproximadamente 624 kB.
- **Categorías encontradas:** 120 causas o agrupaciones; 3 categorías de sexo; 22 categorías de edad.
- **Formato:** CSV `;`, UTF-8 con BOM; puntos de miles.
- **Comprobaciones preliminares:** 0 campos vacíos; 0 duplicados por causa × sexo × edad; formatos de `Total` numéricos.
- **Diferencias respecto a 7947:** `Ambos sexos` en lugar de `Total`; `Menores de 1 año` frente a `Menos de 1 año`; `De 95 años y más` frente a `95 y más años`; causa `051 Enfermedad de Alzheimer` con espacios distintos.
- **Tratamiento previsto:** añadir `anio=2025` desde metadatos verificados; guardar `estado_publicacion=provisional` y fuente.
- **SHA-256 del fichero compartido:** `3a4ab91d54214e2f06bd3a961b3a01549f072d80c10500e35cde948a074d4057`.

### 3.4. INE 80189 — Tasas nacionales 2025 [FUENTE OFICIAL]

- **Nombre oficial:** «Tasas de mortalidad por causas (lista reducida), sexo y edad».
- **Unidad oficial:** defunciones por **100.000 habitantes por cada grupo de edad**.
- **Estado:** resultados provisionales 2025.
- **Uso previsto:** contrastar tasas calculadas y consultar tasas nacionales según sexo y edad.
- **Límite:** la tabla publicada no implica por sí sola que sus cifras sean **tasas estandarizadas por edad** ni que existan tasas por comunidad en este archivo.
- **[PENDIENTE]:** inspeccionar encabezados, filas, separador, decimales, edades y definiciones exactas en el CSV descargado.

### 3.5. INE 80190 — Defunciones regionales 2025 [FUENTE OFICIAL]

- **Nombre oficial:** «Defunciones por comunidad y ciudad autónoma de residencia, causas (lista reducida), sexo y edad».
- **Unidad:** defunciones.
- **Estado:** resultados provisionales 2025.
- **Uso previsto:** nueva capa geográfica anual y cotejo de totales con 80185.
- **[PENDIENTE]:** inspeccionar cabeceras, categorías territoriales, categorías de edad, separador, volumen y ausencia/presencia de agregados nacionales.

### 3.6. INE 56940 — Población residente [FUENTE OFICIAL]

- **Nombre oficial:** «Población residente por fecha, sexo y edad (desde 1971)».
- **Sección oficial:** resultados definitivos detallados hasta 2025, por comunidades autónomas.
- **Unidad:** personas.
- **Uso previsto:** denominadores poblacionales para tasas brutas y específicas por sexo, edad y comunidad.
- **[PENDIENTE]:** comprobar columnas, fechas disponibles, edad simple o agregada, territorios y fechas de referencia incluidas en el CSV local.
- **Precaución estadística:** elegir el denominador anual adecuado (por ejemplo, población media anual cuando corresponda) y documentar el procedimiento; **no asumir que cualquier fecha disponible sirve automáticamente como exposición anual**.

## 4. Incompatibilidades y riesgos detectados

1. **Solapamiento de fuentes:** 7947 y 10803 incluyen datos nacionales/territoriales; 80185 y 80190 aportan 2025. La consolidación debe definir precedencias y comprobar coincidencias, evitando cargar dos veces el mismo agregado.
2. **Distintos nombres para la misma categoría:** sexo, edad y textos de causa necesitan equivalencias documentadas. Preferir el código de causa cuando sea estable y esté validado; no agrupar solo por coincidencia textual.
3. **Granularidad de edades potencialmente distinta:** no agregar ni combinar grupos que se solapen de forma incompatible.
4. **Niveles de agregación:** «Todas las edades», «Total/Ambos sexos» y «Nacional» son agregados, no observaciones adicionales que puedan sumarse a sus desgloses.
5. **Provisionalidad y revisiones:** 2025 puede sustituirse más adelante por cifras definitivas. Registrar fecha de descarga, estado y versión; evitar duplicación en reejecuciones.
6. **Comparabilidad histórica:** revisar la transición de CIE-9 a CIE-10 en 1999 y cambios de codificación o definición de causas. No interpretar una subida histórica de Alzheimer únicamente como cambio del riesgo.
7. **Población denominadora:** para tasas y comparaciones territoriales se requiere correspondencia de años, territorio, sexo, edad, unidad y metodología.
8. **Cobertura geográfica:** `Extranjero` y `Nacional` requieren tratamiento específico al preparar un mapa de comunidades españolas.
9. **Datos ausentes vs. ceros:** comprobar códigos de no disponibilidad y cobertura de cada combinación; un cero puede ser observado o reflejar un problema de disponibilidad según la tabla y el año.

## 5. Propuesta de modelo normalizado (orientativa; no implementada)

Campos mínimos candidatos para un conjunto de mortalidad:

`anio`, `causa_codigo`, `causa_nombre`, `sexo_codigo`, `edad_grupo`, `territorio_codigo`, `territorio_nombre`, `defunciones`, `tipo_agregado`, `fuente_tabla`, `fecha_descarga`, `estado_publicacion`, `version_fuente`.

Las tasas y las poblaciones **no** deben mezclarse en una misma columna de defunciones; se almacenarán como métricas diferenciadas con unidad y metodología propias. Este esquema es una propuesta inicial, no una decisión cerrada sobre SQLite ni sobre las tablas definitivas.

## 6. Contratos de validación que debe diseñar e implementar el proyecto

- Comprobar encabezados y tipos esperados por familia de archivo.
- Normalizar categorías de sexo, edad y causa sin perder los valores originales.
- Verificar `anio`, recuentos enteros no negativos y códigos de valores no disponibles.
- Identificar la clave de unicidad correcta para cada conjunto (incluidos territorios y versión).
- Verificar totales contra desgloses comparables y contra fuentes solapadas, donde tenga sentido.
- Separar observaciones nacionales, regionales, sexo total y edades totales para evitar dobles sumas.
- Conservar metadatos y archivos originales; registrar revisiones entre publicaciones.
- Rechazar o poner en cuarentena cargas cuyo esquema o validaciones críticas fallen.
- Hacer la actualización idempotente: procesar dos veces el mismo archivo no duplica observaciones.

## 7. Resultado de la auditoría inicial y siguiente decisión

**Fuentes identificadas: 6. CSV completos inspeccionados: 2 (7947 y 80185). Fragmento inspeccionado: 1 (10803). Restantes CSV: 3 pendientes de inspección local (80189, 80190 y 56940).**

Esta ficha deja identificadas las fuentes y sus riesgos, pero no garantiza todavía consistencia, ausencia de revisiones o validez de todas las series. El siguiente paso técnico consiste en especificar e implementar la primera validación sobre `7947`, a cargo del desarrollador del proyecto, utilizando este catálogo como referencia.
