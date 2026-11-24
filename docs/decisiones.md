# Registro de decisiones

Decisiones de método y de diseño tomadas hasta ahora, con su motivo. Si una decisión cambia, se añade una entrada nueva que la sustituye y no se borra la anterior.

## 1. Interfaz provisional servida por FastAPI

**Decisión:** mientras no exista el frontend en React, la interfaz es un HTML estático en `backend/app/static/`, servido por FastAPI en `/`.

**Motivo:** permite enseñar la serie de punta a punta sin montar todavía el frontend.

**Consecuencia:** cuando se construya el frontend en React vivirá en `frontend/` y la carpeta `backend/app/static/` se retirará.

## 2. Las tasas por edad empiezan en 1981

**Decisión:** las tasas específicas por edad se calculan solo desde 1981. Las defunciones (tabla 7947) empiezan en 1980, pero ese año queda sin tasa.

**Motivo:** en la tabla 56940 (población residente), la población nacional por edad simple tiene huecos antes de 1981 (48 valores vacíos en cada 1 de enero y 1 de julio de 1971 a 1980). Desde el 1 de enero de 1981 está completa. Con la regla del denominador (decisión 3), la tasa de 1980 necesitaría la población del 1 de enero de 1980, que está incompleta.

**Consecuencia:** cuando haya tasas por edad, la serie irá de 1981 a 2024. La serie de defunciones absolutas sigue empezando en 1980.

## 3. Regla del denominador

**Decisión:** el denominador de la tasa del año *t* es la **media de la población a 1 de enero de *t* y a 1 de enero de *t*+1**, del mismo sexo y grupo de edad (tabla 56940).

**Motivo:** las defunciones se acumulan durante todo el año, así que el denominador tiene que aproximar la población media expuesta durante ese año, no la de un único día. El catálogo de fuentes ya advertía que no se debe tomar cualquier fecha disponible como exposición anual.

**Consecuencias:**

- Para el último año de la serie (*t* = 2024) hace falta la población a 1 de enero de 2025, que ya está publicada.
- La 56940 viene por edad simple, así que hay que agregarla a los grupos quinquenales de la 7947 (incluido el grupo abierto `95 y más años`) antes de dividir.

## 4. Filtrar la causa por código y comprobar el nombre

**Decisión:** la causa se identifica por su **código** de la lista reducida del INE (por ejemplo `051`), no por el texto. Después de filtrar se comprueba que el nombre corresponde a la causa esperada (que contiene «Alzheimer») y que el filtro devuelve una sola causa.

**Motivo:** el texto de la causa no es estable entre tablas. En la 7947 aparece `051  Enfermedad de Alzheimer`, con dos espacios, y en la 80185 aparece con espacios distintos. El código es más robusto. La comprobación del nombre detecta el caso contrario: un código que no corresponde a lo que creemos.

**Consecuencia:** en SQLite la causa se guarda separada en `Causa_codigo` y `Causa_nombre`, y la API filtra por `Causa_codigo`.


## 5. Referencia para la tabla de pesos por intervalo de edad en la población:
 Eurostat Methodologies and Working Papers. Revision of the European Standard Population: Report of Eurostat's Taskforce, 2013.
https://ec.europa.eu/eurostat/documents/3859598/5926869/KS-RA-13-028-EN.PDF/e713fa79-1add-44e8-b23d-5e8fa09b3f8f
Usamos como referencia el anexo F:
Annex F Proposed EU-27 + EFTA standard population Age Group (years) Standard Population 0,0  1 000 1-4 4 000 5-9 5 500 10-14 5 500 15-19 5 500 20-24 6 000 25-29 6 000 30-34 6 500 35-39 7 000 40-44 7 000 45-49 7 000 50-54 7 000 55-59 6 500 60-64 6 000 65-69 5 500 70-74 5 000 75-79 4 000 80-84 2 500 85-89 1 500 90-94  800 95+  200 Total 100 


## 2026-11-24 — Umbral de aviso por pocas defunciones: 20

**Decisión.** Las series de tasas (bruta y estandarizada) se marcan como poco fiables
cuando el número de defunciones de ese año, causa y sexo es **menor de 20**.
Las filas no se eliminan: se devuelven con un indicador (`pocas_defunciones`) y la web avisa.

**Motivo.** Con n defunciones, el error relativo típico de una tasa es aproximadamente
1/√n (distribución de Poisson). Con n = 20 es cercano al 22 %. Además, 20 defunciones
es un umbral que usan algunos organismos de estadística sanitaria como criterio de
poca fiabilidad [verificar la fuente exacta antes de citarla].

**Alcance.** Se aplica a las defunciones totales de cada año y sexo, no a las de cada
tramo de edad. Las tasas por tramo, con cifras más pequeñas, necesitarán su propio
criterio si se muestran.

**Alternativas descartadas.**
- Ocultar las tasas por debajo del umbral: se pierde información y la decisión de usarla
  corresponde a quien lee.
- Reutilizar la tolerancia de 51 personas de la auditoría de población: es un margen
  por redondeo de otra tabla, no tiene relación con la fiabilidad de una tasa.

**Nota de honestidad.** El umbral se fijó después de ver la serie nacional (`Total`),
cuyo mínimo es 21 defunciones, por lo que en esa serie ningún año queda marcado.
Se justifica por el error relativo, no por los años que marca. Se revisará su efecto
en las series por sexo.