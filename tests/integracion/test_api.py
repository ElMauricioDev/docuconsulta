import json

import pytest
from fastapi.testclient import TestClient

from docuconsulta.api import crear_api
from docuconsulta.errores import ErrorModelo
from docuconsulta.evaluacion import DIMENSIONES


@pytest.fixture
def cliente(asistente):
    return TestClient(crear_api(asistente), base_url="http://localhost")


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


def flujo(cliente, coleccion, **cuerpo):
    r = cliente.post(f"/api/colecciones/{coleccion}/preguntar/flujo", json=cuerpo)
    return r.status_code, [json.loads(x) for x in r.text.splitlines()]


def test_la_respuesta_llega_por_partes_con_las_fuentes_una_vez(cliente, coleccion):
    codigo, partes = flujo(cliente, coleccion, consulta="gatos")
    assert codigo == 200
    assert [p["texto"] for p in partes] == ["Respuesta ", "Respuesta con cita [1]."]
    assert partes[0]["fuentes"][0]["fragmento"]["documento"] == "gatos.txt"
    assert "fuentes" not in partes[1]
    assert partes[1]["citadas"] == [1]


def test_un_fallo_durante_la_respuesta_se_comunica(cliente, coleccion, asistente, monkeypatch):
    def falla(_):
        yield "Resp"
        raise ErrorModelo("se cortó")

    monkeypatch.setattr(asistente.llm, "transmitir", falla)
    assert flujo(cliente, coleccion, consulta="gatos")[1][-1] == {"error": "se cortó"}
    assert flujo(cliente, "nada", consulta="gatos")[0] == 404


def test_papelera_y_colecciones_incluidas(cliente, coleccion):
    todas = cliente.post("/api/incluidas").json()
    assert {"Epidemiología", "Astronomía", "Pruebas"} <= {c["titulo"] for c in todas}
    for c in todas:
        assert cliente.delete(f"/api/colecciones/{c['id']}").status_code == 204
    assert cliente.get("/api/colecciones").json() == []
    assert len(cliente.get("/api/papelera").json()) == len(todas)

    r = cliente.post(f"/api/papelera/{coleccion}/restaurar")
    assert (r.status_code, r.json()["titulo"]) == (200, "Pruebas")
    assert cliente.post(f"/api/papelera/{coleccion}/restaurar").status_code == 404
    assert cliente.delete(f"/api/papelera/{coleccion}").status_code == 404
    assert cliente.delete("/api/papelera").status_code == 204
    assert cliente.get("/api/papelera").json() == []
    assert [c["id"] for c in cliente.get("/api/colecciones").json()] == [coleccion]


def test_evaluar_y_puntuar(cliente, coleccion, llm):
    base = f"/api/colecciones/{coleccion}"
    cuerpo = {"csv": "pregunta,documento\ngatos,gatos.txt", "estrategias": ["lexica", "hibrida"]}
    tabla = cliente.post(f"{base}/evaluar", json=cuerpo).json()
    assert [(t["estrategia"], t["mrr"]) for t in tabla] == [("lexica", 1), ("hibrida", 1)]
    cuerpo["csv"] = "pregunta,documento\ngatos,otro.txt"
    assert "otro.txt" in cliente.post(f"{base}/evaluar", json=cuerpo).json()["detail"]

    llm.respuestas = [json.dumps(dict.fromkeys(DIMENSIONES, 4))]
    r = cliente.post(f"{base}/juzgar", json={"pregunta": "gatos"}).json()
    assert r == {"texto": "Respuesta con cita [1].", "puntajes": dict.fromkeys(DIMENSIONES, 4)}


def test_la_api_y_la_pagina_comparten_servidor(cliente):
    pagina = cliente.get("/")
    assert "DocuConsulta" in pagina.text
    assert pagina.headers["cache-control"] == "no-cache"
    assert "javascript" in cliente.get("/app.js").headers["content-type"]
    assert cliente.get("/docs").status_code == 200
