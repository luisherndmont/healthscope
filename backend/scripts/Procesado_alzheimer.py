import pandas as pd

df = pd.read_csv(r"backend\data\raw\mortality\historical\7947_Historico_Defunciones_causa_sexo_edad_año.csv",
    sep = ';',
    encoding = 'utf-8-sig',
    dtype = str
    )

#Limpiamos y homogeneizamos los valores por si tienes puntos o comas para los miles...
df['Total'] = df['Total'].astype(str).str.replace(',','').str.replace('.','')

#Pasamos de string a número forzando a que si tienen un error lo pongamos como NaN
df['Total'] = pd.to_numeric(df['Total'], errors = 'coerce')
df['Periodo'] = df['Periodo'].astype(int)


#Comprobaciones con la función assert
comprobacion_filas = df.shape
assert comprobacion_filas[0] == 356400, 'El documento no está completo'

comprobacion_total = df['Total'].isnull().sum()
assert comprobacion_total == 0, 'Hay valores vacíos en el número de defunciones'


#Filtramos para alzheimer
alzheimer_datos = df[
    (df['Causa de muerte'] == '051  Enfermedad de Alzheimer')
].copy()

causas_unicas = alzheimer_datos['Causa de muerte'].unique()
assert len(causas_unicas) == 1, "Hay más de una causa igual"
assert 'Alzheimer' in causas_unicas[0], f"No contiene 'Alzheimer'"

comprobacion_filas_filtradas = alzheimer_datos.shape
assert comprobacion_filas_filtradas[0] == 2970, 'El documento no se ha filtrado correctamente'

num_columnas_periodo = alzheimer_datos['Periodo'].nunique()
assert num_columnas_periodo == 45, 'Faltan fechas del periodo'


alzheimer_datos[['Causa_codigo', 'Causa_nombre']] = (alzheimer_datos['Causa de muerte'].str.split(n=1, expand=True))

alzheimer_datos = (alzheimer_datos.drop(columns='Causa de muerte').reset_index(drop=True))


alzheimer_datos.to_csv(r"backend\data\processed\datos_alzheimer.csv", sep = ';', index = False)


import sqlite3

# 1. Conectas con la base de datos (se crea el archivo .db si no existe)
conexion = sqlite3.connect('backend/data/processed/healthscope.db')
cursor = conexion.cursor()

# 2. Lees el contenido de tu archivo schema.sql
with open('backend/scripts/schema.sql', 'r', encoding='utf-8') as f:
    sql_script = f.read()

# 3. Ejecutas la creación de la tabla
cursor.executescript(sql_script)

# 4. Pasamos datos del dataframe a la tabla
alzheimer_datos.to_sql(
    'historico_defunciones_por_causa', 
    conexion, 
    if_exists='append', 
    index=False
)

# 5. Guardas los cambios y cierras
conexion.commit()
conexion.close()