import pytest
from fastapi.testclient import TestClient

from docuconsulta.api import crear_api
from docuconsulta.errores import ErrorModelo


@pytest.fixture
def cliente(asistente):
    return TestClient(crear_api(asistente))


def subir(cliente, coleccion, nombre, datos):
    return cliente.post(
        f"/api/colecciones/{coleccion}/documentos", files={"archivo": (nombre, datos)}
    )


def test_recorrido_completo(cliente):
    assert cliente.get("/api/salud").json()["estado"] == "ok"
    id_ = cliente.post("/api/colecciones", json={"titulo": "API"}).json()["id"]
    r = subir(cliente, id_, "nota.txt", b"La llama vive en los Andes")
    assert (r.status_code, r.json()["estado"]) == (201, "agregado")

    base = f"/api/colecciones/{id_}"
    encontrados = cliente.post(f"{base}/buscar", json={"consulta": "llama Andes"}).json()
    assert encontrados[0]["fragmento"]["documento"] == "nota.txt"
    respuesta = cliente.post(f"{base}/preguntar", json={"consulta": "¿Dónde vive la llama?"}).json()
    assert respuesta["citadas"] == [1]

    doc = cliente.get(f"{base}/documentos").json()[0]["id"]
    assert cliente.delete(f"{base}/documentos/{doc}").status_code == 204
    assert cliente.delete(base).status_code == 204
    assert cliente.get("/api/colecciones").json() == []


def test_codigos_de_error(cliente, coleccion, asistente, monkeypatch):
    base = f"/api/colecciones/{coleccion}"
    assert cliente.get("/api/colecciones/nada/documentos").status_code == 404
    assert cliente.post("/api/colecciones", json={"titulo": "Pruebas"}).status_code == 400
    assert subir(cliente, coleccion, "a.exe", b"x").status_code == 422
    assert subir(cliente, coleccion, "a.txt", b"x" * (1024 * 1024 + 1)).status_code == 413
    for cuerpo in (
        {"consulta": ""},
        {"consulta": "a", "k": 0},
        {"consulta": "a", "estrategia": "z"},
    ):
        assert cliente.post(f"{base}/buscar", json=cuerpo).status_code == 422

    def falla(_):
        raise ErrorModelo("sin conexión")

    monkeypatch.setattr(asistente.llm, "transmitir", falla)
    r = cliente.post(f"{base}/preguntar", json={"consulta": "gatos"})
    assert (r.status_code, r.json()["detail"]) == (503, "sin conexión")
