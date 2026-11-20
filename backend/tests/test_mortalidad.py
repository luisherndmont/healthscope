from fastapi.testclient import TestClient
from app.main import app

cliente = TestClient(app)

def test_alzheimer():
    respuesta = cliente.get("/mortalidad")
    assert respuesta.status_code == 200, 'Esperaba código 200'

    datos = respuesta.json()['datos']
    assert len(datos) == 45, 'No hay 45 elementos'

    ultimo = datos[-1]
    assert ultimo['anio'] == 2024, f'El último año no es 2024, salió: {ultimo}' 
    assert ultimo['defunciones'] == 13055, 'No obtenemos el valor esperado'
