import pandas as pd
import sqlite3

df = pd.read_csv(r'backend\data\reference\esp2013.csv', sep = ';', encoding= 'utf-8')

assert len(df)==21, 'Faltan datos por cargar'
assert df['Peso'].sum() == 100000, 'La suma de los pesos no cuadra'


# ------------------------------------------------------------------
#Conectamos con la base de datos
# ------------------------------------------------------------------

# 1. Conectamos con la base de datos (se crea el archivo .db si no existe)
conexion = sqlite3.connect('backend/data/processed/healthscope.db')
cursor = conexion.cursor()

# 2. Lees el contenido de tu archivo schema.sql
with open('backend/scripts/schema.sql', 'r', encoding='utf-8') as f:
    sql_script = f.read()

# 3. Ejecutas la creación de la tabla
cursor.executescript(sql_script)

cursor.execute('DELETE FROM poblacion_estandar') 

# 4. Pasamos datos del dataframe a la tabla
df.to_sql(
    'poblacion_estandar', 
    conexion,
    if_exists='append', 
    index=False
)

# 5. Guardas los cambios y cierras
conexion.commit()
conexion.close()

