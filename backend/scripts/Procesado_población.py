#Auditoría y procesado de la tabla 56940 y preparación para base de datos

import pandas as pd

df = pd.read_csv(r'backend\data\raw\population\56940_Población_residente_por_fecha_sexo_edad_desde_1971.csv',
    sep = ';',
    encoding = 'utf-8-sig',
    dtype = str         
)

#Limpiamos y homogeneizamos los valores por si tienen puntos o comas para los miles...
df['Total'] = df['Total'].astype(str).str.replace(',','').str.replace('.','')
#Pasamos de string a número forzando a que si tienen un error lo pongamos como NaN
df['Total'] = pd.to_numeric(df['Total'], errors = 'coerce')


#Convertimos los meses en número
meses = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12
}

# 1. Partimos por espacios, cogemos el elemento [2] ('enero'), lo pasamos a minúsculas y lo traducimos
df["Mes_numero"] = df["Periodo"].str.split().str[2].str.lower().map(meses)

# 2. sacamos el año como número entero:
df["Año"] = df["Periodo"].str.split().str[4].astype(int)

#Nos quedamos solo con los valores de meses de enero y julio, son los que están completos en toda la serie 
#nos quedamos solo con los años desde 1981 hasta 2025 y con total nacional únicamente
df_enero_julio = df[
    (df['Mes_numero'].isin([1, 7])) &
    (df['Comunidades y ciudades autónomas'] == 'Total Nacional') &
    (df['Año'] >= 1981) &
    (df['Edad simple'] != '85 y más años')
    ].reset_index(drop=True)


assert df_enero_julio['Total'].isnull().sum() == 0, 'Quedan valores nulos'



# 1. Comprobar que la suma de todas las edades individuales (sin 'Todas las edades') 
#    coincide con las filas de 'Todas las edades' (filtrando el mismo sexo para no duplicar)
suma_edades_individuales = df_enero_julio[
    (df_enero_julio['Edad simple'] != 'Todas las edades') & 
    (df_enero_julio['Sexo'] == 'Total')
]['Total'].sum()

suma_todas_las_edades = df_enero_julio[
    (df_enero_julio['Edad simple'] == 'Todas las edades') & 
    (df_enero_julio['Sexo'] == 'Total')
]['Total'].sum()


assert abs(suma_edades_individuales-suma_todas_las_edades)<35, "La suma de edades no coincide"


# 2. Comprobar que la suma de Hombres + Mujeres es igual a Sexo == 'Total'
suma_hombres_mujeres = df_enero_julio[
    (df_enero_julio['Sexo'].isin(['Hombres', 'Mujeres'])) &
    (df_enero_julio['Edad simple'] == 'Todas las edades')
]['Total'].sum()

suma_sexo_total = df_enero_julio[
    (df_enero_julio['Sexo'] == 'Total') &
    (df_enero_julio['Edad simple'] == 'Todas las edades')
]['Total'].sum()

assert abs(suma_hombres_mujeres-suma_sexo_total) < 2, "La suma de hombres y mujeres no coincide con el total"



# ------------------------------------------------------------------
# Agrupación de edades simples en los tramos de la tabla de mortalidad
# ------------------------------------------------------------------
TODAS = 'Todas las edades'
CLAVES = ['Año', 'Mes_numero', 'Sexo']

CORTES = [-1, 0, 4, 9, 14, 19, 24, 29, 34, 39, 44,
          49, 54, 59, 64, 69, 74, 79, 84, 89, 94, float('inf')]

ETIQUETAS = [
    'Menos de 1 año', 'De 1 a 4 años', 'De 5 a 9 años', 'De 10 a 14 años',
    'De 15 a 19 años', 'De 20 a 24 años', 'De 25 a 29 años', 'De 30 a 34 años',
    'De 35 a 39 años', 'De 40 a 44 años', 'De 45 a 49 años', 'De 50 a 54 años',
    'De 55 a 59 años', 'De 60 a 64 años', 'De 65 a 69 años', 'De 70 a 74 años',
    'De 75 a 79 años', 'De 80 a 84 años', 'De 85 a 89 años', 'De 90 a 94 años',
    '95 y más años',
]
ORDEN_TRAMOS = [TODAS] + ETIQUETAS

# Margen por redondeo de la fuente: 0,5 personas × 101 cifras individuales + 0,5 del total
TOLERANCIA = 51

assert len(CORTES) == len(ETIQUETAS) + 1, 'Cortes y etiquetas no encajan'

# 1. Edades simples -> tramo de mortalidad
edades_simples = df_enero_julio[df_enero_julio['Edad simple'] != TODAS].copy()
edad_num = edades_simples['Edad simple'].str.split().str[0].astype(int)

edades_simples['Intervalos edad'] = pd.cut(
    edad_num, bins=CORTES, labels=ETIQUETAS, right=True
)
assert edades_simples['Intervalos edad'].notna().all(), 'Hay edades sin tramo asignado'
edades_simples['Intervalos edad'] = edades_simples['Intervalos edad'].astype(str)

# 2. Población por fecha, sexo y tramo
por_tramo = (
    edades_simples
    .groupby(CLAVES + ['Intervalos edad'], as_index=False)['Total']
    .sum()
)

# 3. Filas oficiales de 'Todas las edades', con la misma estructura
totales = df_enero_julio[df_enero_julio['Edad simple'] == TODAS].copy()
totales['Intervalos edad'] = TODAS
totales = totales[CLAVES + ['Intervalos edad', 'Total']]

# 4. Unión y orden de los tramos por edad (no alfabético)
df_final = pd.concat([totales, por_tramo], ignore_index=True)
df_final['Intervalos edad'] = pd.Categorical(
    df_final['Intervalos edad'], categories=ORDEN_TRAMOS, ordered=True
)
df_final = df_final.sort_values(CLAVES + ['Intervalos edad']).reset_index(drop=True)

# 5. Comprobaciones
assert df_final['Intervalos edad'].notna().all(), 'Hay tramos no reconocidos'
assert df_final['Intervalos edad'].nunique() == 22, 'Debe haber 21 tramos + Todas las edades'

oficial = df_final[df_final['Intervalos edad'] == TODAS].set_index(CLAVES)['Total']
suma_tramos = (
    df_final[df_final['Intervalos edad'] != TODAS]
    .groupby(CLAVES)['Total']
    .sum()
)
diferencia = (suma_tramos - oficial).abs()
assert diferencia.max() <= TOLERANCIA, 'Una fecha supera el margen de redondeo'


# ------------------------------------------------------------------
#Calculamos el denominador para las tasas, haciendo la media de enero, julio y enero del año siguiente
# ------------------------------------------------------------------

#Copia de enero con el año desplazado
enero_siguiente = df_final[df_final['Mes_numero'] == 1].copy()
enero_siguiente['Año'] = enero_siguiente['Año'] - 1
enero_siguiente = enero_siguiente.rename(columns={'Total': 'Enero_siguiente'})
enero_siguiente = enero_siguiente[['Año', 'Sexo', 'Intervalos edad', 'Enero_siguiente']]


#Tabla con enero y julio en columnas
meses_columnas = df_final.pivot_table(
    index = ['Año', 'Sexo', 'Intervalos edad'],
    columns =  'Mes_numero',
    values = 'Total'
).reset_index()

denominadores = meses_columnas.merge(enero_siguiente, on= ['Año', 'Sexo', 'Intervalos edad'], how='left')
denominadores = denominadores.rename(columns={1:'Enero', 7:'Julio'})
denominadores['Media'] = denominadores[['Enero','Julio','Enero_siguiente']].mean(axis=1, skipna=False)

filas_nulas = denominadores[denominadores['Media'].isna()]

assert (filas_nulas['Año'] == 2025).all(),  'Hay NaN en años distintos de 2025'
assert len(filas_nulas)==66,  'El número de NaN no es el esperado'


# ------------------------------------------------------------------
#Nos quedamos con las columnas que necesitamos para la tabla de SQL
# ------------------------------------------------------------------

tabla_sql_poblacion = denominadores[['Sexo', 'Intervalos edad', 'Año', 'Media']]
tabla_sql_poblacion = tabla_sql_poblacion.rename(columns={'Intervalos edad':'Edad','Año':'Periodo'})
tabla_sql_poblacion.insert(4, 'Territorio', 'Total Nacional')
tabla_sql_poblacion['Edad'] = tabla_sql_poblacion['Edad'].astype(str)



# ------------------------------------------------------------------
#Conectamos con la base de datos
# ------------------------------------------------------------------

import sqlite3

# 1. Conectamos con la base de datos (se crea el archivo .db si no existe)
conexion = sqlite3.connect('backend/data/processed/healthscope.db')
cursor = conexion.cursor()

# 2. Lees el contenido de tu archivo schema.sql
with open('backend/scripts/schema.sql', 'r', encoding='utf-8') as f:
    sql_script = f.read()

# 3. Ejecutas la creación de la tabla
cursor.executescript(sql_script)

cursor.execute('DELETE FROM poblacion') 

# 4. Pasamos datos del dataframe a la tabla
tabla_sql_poblacion.to_sql(
    'poblacion', 
    conexion,
    if_exists='append', 
    index=False
)

# 5. Guardas los cambios y cierras
conexion.commit()
conexion.close()