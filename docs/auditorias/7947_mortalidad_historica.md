# Auditoría tabla 7947

En esta primera comprobación, en el notebook 01_auditoria_mortalidad_tabla_7947.ipynb hemos buscado inconsistencias internas:

- Tamaño: 356.400 filas, 5 columnas
- Valores nulos: 0 encontrados.
- Valores duplicados: 0 encontrados.
- Suma de subcategorías como hombre+mujer=Total: Coincide.
- Sobre el cambio de CIE-9 a CIE-10: se produce en 1999 y el INE indica:
    - La comparabilidad temporal de las causas básicas está garantizada cuando se utiliza la misma versión de la CIE.
    - Existen equivalencias entre las versiones 9 y 10 para determinadas listas reducidas de enfermedades, que permiten construir series comparables desde 1980 a ese nivel.
    - Esto no significa que todas las categorías detalladas tengan equivalencia perfecta.
- Tabla estudiada: 7947_Historico_Defunciones_causa_sexo_edad_año.csv el 11/11/2026.
- Las comprobaciones son de consistencia interna, y no aseguran que la fuente, aunque oficial, sea correcta.