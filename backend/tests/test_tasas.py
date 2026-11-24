from fastapi.testclient import TestClient
from app.main import app

cliente = TestClient(app)


def test_tasas_total():
    respuesta = cliente.get("/tasas")
    assert respuesta.status_code == 200, 'Esperaba código 200'

    datos = respuesta.json()['datos']
    assert len(datos) == 44, 'No hay los 44 años esperados (1981-2024)'

    ultimo = datos[-1]
    assert ultimo['anio'] == 2024, f'El último año no es 2024, salió: {ultimo}'
    assert ultimo['defunciones'] == 13055, 'Defunciones distintas de las esperadas'
    assert round(ultimo['tasa_bruta'], 2) == 26.72, 'Tasa bruta distinta de la esperada'
    assert round(ultimo['tasa_estandarizada'], 2) == 21.84, 'Tasa estandarizada distinta de la esperada'
    assert ultimo['pocas_defunciones'] is False, 'No debería marcarse como poco fiable'


def test_tasas_sexo_invalido():
    respuesta = cliente.get("/tasas", params={"sexo": "Pepe"})
    assert respuesta.status_code == 422, 'Debería rechazar un sexo no permitido'