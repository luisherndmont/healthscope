# HealthScope — Product Brief

**Versión:** 0.2  
**Fecha:** 1 de diciembre de 2026 (v0.1: 9 de noviembre de 2026)  
**Estado:** Definición en revisión; backend de mortalidad en desarrollo (ver sección 13)  
**Tipo:** Aplicación web de exploración epidemiológica y evidencia científica

## 1. Visión del producto

HealthScope es una plataforma web diseñada para facilitar la exploración de estadísticas oficiales de salud y la consulta de evidencia científica relacionada con distintas enfermedades.

Permite pasar de una pregunta de investigación inicial a un conjunto organizado de indicadores, visualizaciones y publicaciones científicas con referencias verificables.

**Propuesta de valor:** reducir el tiempo y la complejidad de recopilar, explorar y contextualizar información epidemiológica y bibliográfica al comenzar una investigación.

## 2. Problema que queremos resolver

Quien comienza una investigación sobre una enfermedad suele necesitar:

- Localizar estadísticas epidemiológicas fiables.
- Comprender qué representan los indicadores y cómo se calculan.
- Explorar tendencias temporales y diferencias entre poblaciones.
- Localizar publicaciones científicas relevantes.
- Organizar las fuentes para consultarlas y citarlas posteriormente.

Esta información se encuentra distribuida entre portales estadísticos y bases bibliográficas que tienen diferentes interfaces y estructuras.

**Hipótesis por validar:** integrar estos recursos en un mismo flujo de trabajo permitirá reducir el tiempo necesario para obtener una primera visión documentada de una enfermedad.

## 3. Público objetivo

**Usuario principal del MVP:** estudiante de posgrado, investigador en formación o profesional sanitario que comienza a preparar una revisión bibliográfica, un proyecto de investigación o una presentación científica.

**Usuarios secundarios:** estudiantes universitarios, analistas de datos sanitarios y personas interesadas en información científica de salud.

HealthScope será accesible para el público general, pero no estará diseñado para ofrecer diagnósticos, tratamientos personalizados ni recomendaciones médicas.

## 4. Funcionalidades principales

### A. Explorador epidemiológico

Permitirá consultar datos oficiales asociados a una enfermedad.

Funciones previstas:

- Seleccionar una enfermedad.
- Consultar los indicadores disponibles.
- Visualizar series temporales.
- Examinar diferencias entre grupos cuando los datos lo permitan.
- Consultar definiciones, unidades, periodos y fuentes.
- Descargar los resultados analíticos cuando se implemente la exportación.

Los resultados se obtendrán de cálculos reproducibles realizados con Python, no de estimaciones generadas por un LLM.

### B. Explorador de evidencia científica

Permitirá buscar publicaciones relacionadas con una enfermedad utilizando PubMed.

Funciones previstas:

- Buscar publicaciones por enfermedad o términos específicos.
- Filtrar por año y otros criterios disponibles.
- Visualizar título, autores, año, revista y resumen, cuando exista.
- Acceder al artículo original mediante PMID o DOI.
- Consultar la búsqueda utilizada para recuperar los resultados.

La selección de publicaciones no implica que sean automáticamente relevantes, de alta calidad o suficientes para responder una pregunta clínica.

### C. Espacio de investigación integrado

Una enfermedad seleccionada actuará como contexto compartido entre los módulos.

Por ejemplo, al explorar el Alzheimer, el usuario podrá visualizar un indicador de mortalidad y acceder a una búsqueda de publicaciones relacionadas sin volver a introducir el tema.

Los indicadores epidemiológicos y los estudios científicos se mostrarán como fuentes complementarias. **No se inferirán relaciones causales entre ambas fuentes por el simple hecho de presentarlas juntas.**

### D. Asistente de IA — fase posterior

Permitirá realizar preguntas en lenguaje natural acerca de los datos y las publicaciones recuperadas.

Su funcionamiento estará limitado a información disponible y verificable.

La IA podrá ayudar a interpretar consultas y redactar explicaciones, pero no inventará valores estadísticos, referencias ni conclusiones científicas.

## 5. Primera experiencia de usuario

**Escenario: una investigadora quiere preparar una introducción sobre la enfermedad de Alzheimer.**

1. Accede a HealthScope y selecciona Alzheimer.
2. Consulta una serie temporal oficial de mortalidad y sus definiciones.
3. Examina cómo cambia el indicador durante el periodo disponible.
4. Abre la sección de evidencia científica.
5. Busca estudios sobre Alzheimer, mortalidad y tendencias epidemiológicas.
6. Examina las publicaciones y accede a sus referencias originales.
7. Reúne los datos y las referencias necesarios para continuar su trabajo.

**Resultado esperado:** dispone de un primer panorama epidemiológico y bibliográfico trazable, sin tener que construir manualmente el conjunto desde cero.

## 6. MVP — primera versión funcional

El MVP probará el flujo completo con un alcance deliberadamente limitado.

**Enfermedad piloto:** Alzheimer, con la definición exacta de la fuente estadística: causa `051 Enfermedad de Alzheimer` de la lista reducida de causas de muerte del INE. *(Cambio respecto a la v0.1, que proponía Parkinson.)*

**Ámbito geográfico:** España.

**Indicador inicial:** tasa de mortalidad por 100.000 habitantes, mostrada como **tasa bruta** y como **tasa estandarizada por edad** (estandarización directa con la población estándar europea 2013). La serie de tasas va de 1981 a 2024; además se muestran las defunciones absolutas (1980–2024). Las series se marcan como poco fiables cuando hay menos de 20 defunciones al año.

**Fuentes estadísticas:** INE, tabla 7947 (defunciones por causa, sexo y edad) y tabla 56940 (población residente, para el denominador); Eurostat, población estándar europea 2013 (Anexo F). Las comprobaciones de cada tabla están en `docs/auditorias/`.

**Fuente bibliográfica:** PubMed, mediante las E-utilities del NCBI.

**Funcionalidades incluidas:**

- Una página funcional de exploración de enfermedades.
- Visualización de una serie temporal oficial.
- Información de procedencia, definición y unidades del indicador.
- Búsqueda de publicaciones en PubMed.
- Resultados bibliográficos con enlaces verificables.
- Contexto compartido entre explorador estadístico y PubMed.
- Gestión comprensible de errores y ausencia de resultados.

La incorporación de una segunda enfermedad dependerá de que la primera esté completamente validada.

## 7. Criterios de aceptación del MVP

El MVP se considerará terminado cuando se cumplan estas condiciones:

**CA-01 — Datos oficiales.** La aplicación utiliza un conjunto de datos cuya procedencia, fecha de consulta y definición están documentadas.

**CA-02 — Exactitud estadística.** Los valores mostrados coinciden con los de la fuente oficial o con cálculos reproducibles y comprobados a partir de ella.

**CA-03 — Visualización.** El usuario puede consultar una serie temporal con ejes, unidades, periodo y fuente correctamente identificados.

**CA-04 — Interpretación.** La aplicación diferencia mortalidad, incidencia y prevalencia, y no presenta comparaciones metodológicamente incompatibles.

**CA-05 — PubMed.** El usuario puede buscar publicaciones y abrir los resultados mediante identificadores bibliográficos reales.

**CA-06 — Integración.** La enfermedad seleccionada se conserva al pasar del explorador estadístico al bibliográfico.

**CA-07 — Gestión de errores.** La aplicación informa de forma comprensible cuando faltan datos, una consulta no devuelve artículos o una fuente externa falla.

**CA-08 — Reproducibilidad.** Otra persona puede identificar el origen de los datos, entender las transformaciones y ejecutar la aplicación siguiendo su documentación.

**CA-09 — Validación técnica.** Existen pruebas básicas que comprueban los cálculos y los principales contratos de la API.

**CA-10 — Usabilidad.** Al menos una persona externa al desarrollo puede completar los dos flujos principales sin instrucciones del desarrollador. Esta prueba se realizará antes de considerar validada la utilidad del MVP.

## 8. Funcionalidades excluidas inicialmente

No formarán parte del MVP:

- Incorporación de decenas de enfermedades.
- Predicciones clínicas o diagnósticos.
- Modelos de riesgo individual.
- Cálculos epidemiológicos sin validación.
- Búsqueda semántica avanzada o RAG complejo.
- Evaluación automática de la calidad de todos los estudios.
- Comparaciones internacionales con fuentes heterogéneas.
- Generación automática de revisiones sistemáticas.
- Una experiencia completa de preguntas libres con IA generativa.

Estas posibilidades podrán evaluarse después de validar la primera versión.

## 9. Arquitectura y responsabilidades

**Frontend: React + TypeScript.**

Desarrollado principalmente con ayuda de Claude Code. Responsable de navegación, diseño, componentes visuales, formularios, gráficos y comunicación con el backend.

**Backend: Python + FastAPI.**

Desarrollado y comprendido por el responsable del proyecto. Gestionará la obtención y transformación de datos, cálculos estadísticos, validaciones, consultas a PubMed y endpoints de la aplicación.

**Almacenamiento:** SQLite (`healthscope.db`), con tablas cargadas por scripts repetibles y las tasas calculadas en vistas SQL (ver `docs/decisiones.md`).

**Inteligencia artificial:** incorporación progresiva de OpenAI u Ollama mediante un servicio independiente.

**Principio de arquitectura:** el frontend presenta la información; el backend controla los datos, los cálculos y sus reglas de validez.

## 10. Calidad científica y limitaciones

- Los datos agregados de mortalidad no representan necesariamente la incidencia ni la prevalencia de una enfermedad.
- Las comparaciones entre poblaciones deben considerar las diferencias demográficas y la metodología del indicador.
- Los cambios en clasificaciones diagnósticas o procedimientos de registro pueden afectar a las series temporales.
- Los artículos recuperados por PubMed no se considerarán evidencia de igual calidad.
- El resumen de un artículo no sustituye la lectura del texto completo.
- La aplicación indicará las limitaciones de información y evitará establecer relaciones causales no demostradas.
- El producto no utilizará datos clínicos personales durante su desarrollo inicial.

## 11. Cómo evaluaremos la utilidad

Antes de ampliar las funcionalidades se realizarán pruebas con usuarios potenciales.

**Hipótesis de producto:** HealthScope facilita una primera exploración documentada de una enfermedad en comparación con realizar el mismo trabajo utilizando las fuentes por separado.

**Métricas propuestas:**

- Porcentaje de usuarios capaces de completar una tarea definida.
- Tiempo necesario para localizar un indicador y sus metadatos.
- Tiempo necesario para recuperar artículos relevantes para una consulta concreta.
- Número de errores al interpretar o identificar las fuentes.
- Valoración cualitativa de claridad, confianza y facilidad de uso.

La originalidad y utilidad del producto se considerarán hipótesis hasta disponer de evidencia de usuarios.

## 12. Evolución posterior

Tras validar el MVP se estudiará:

1. Ampliación modular a nuevas enfermedades e indicadores.
2. Comparaciones por región, sexo o edad cuando sean metodológicamente válidas.
3. Exportación de conjuntos de datos y referencias bibliográficas.
4. Fichas reproducibles de investigación.
5. Consultas en lenguaje natural y explicaciones fundamentadas.
6. Evaluación sistemática de respuestas generadas mediante LLM.
7. Despliegue público y documentación orientada a usuarios y desarrolladores.

**Objetivo final:** construir una herramienta científica útil y un proyecto de portfolio que demuestre competencias reales de análisis de datos, ingeniería de datos, desarrollo de APIs e ingeniería de IA.

## 13. Estado de implementación (22 de diciembre de 2026)

| Criterio | Estado | Pendiente |
|---|---|---|
| CA-01 Datos oficiales | Casi cumplido | Hay auditoría de las tres tablas del INE (`docs/auditorias/`) y fuentes en la página; confirmar que cada una indica la fecha de descarga |
| CA-02 Exactitud estadística | Parcial | La tasa bruta y el denominador coinciden con el INE (`docs/auditorias/comprobacion_ine_2025.md`). Falta contrastar la **tasa estandarizada** con una fuente externa y verificar el salto de 1999 (CIE-9/CIE-10) |
| CA-03 Visualización | Cumplido | Series con ejes, unidades, periodo y fuente; probado en Chrome. Sin probar en Firefox, Safari ni lector de pantalla |
| CA-04 Interpretación | Cumplido | La página distingue mortalidad de incidencia y prevalencia, explica las tasas, el umbral de pocas defunciones, el salto de 1999 y la lectura del mapa. Revisar la redacción con una persona externa |
| CA-05 PubMed | Parcial | Listados por enfermedad (20 relevantes y 20 recientes, 75 de 105 causas) con enlaces a PubMed por PMID real. No hay búsqueda libre |
| CA-06 Integración | Cumplido | Una sola enfermedad seleccionada alimenta series, mapa y literatura, y se conserva en la URL |
| CA-07 Gestión de errores | Parcial | La página muestra estados de carga, vacío y error (404, 503). Pendiente: `/mortalidad` con una causa desconocida devuelve 200 y lista vacía, mientras que `/tasas` y `/mapa` devuelven 404 |
| CA-08 Reproducibilidad | Parcial | Scripts repetibles y README actualizado; falta confirmar la ejecución completa desde cero siguiendo el README |
| CA-09 Validación técnica | Parcial | 79 tests: contratos de la API, cálculo de las tasas del mapa con datos inventados, scripts de carga y PubMed. La página (JavaScript) no tiene tests automáticos |
| CA-10 Usabilidad | No iniciado | Prueba con una persona externa |

## 14. Historial de cambios

| Versión | Fecha | Cambios |
|---|---|---|
| 0.1 | 2026-11-09 | Definición inicial (piloto: Parkinson; indicador: tasa ajustada por edad) |
| 0.2 | 2026-12-01 | Piloto: Alzheimer. Indicador concretado (tasa bruta y estandarizada por 100.000, ESP 2013). Fuentes y almacenamiento actualizados. Añadidos el estado de implementación y este historial |
| 0.3 | 2026-12-22 | Estado de implementación actualizado: página con series, mapa por comunidades y literatura de 75 causas; tasas para las 105 causas; rango inicial 2002–2024 |
