"""Recorrido por la API contra el servidor real, incluido un cierre forzado."""

import subprocess
import sys

import httpx


def test_recorrido_completo_por_api_con_reinicio_forzado(servidor):
    with httpx.Client(base_url=servidor.url, timeout=30) as web:
        ids = []
        for titulo, texto in (("Uno", "El faro mide 40 metros"), ("Dos", "La torre es roja")):
            id_ = web.post("/api/colecciones", json={"titulo": titulo}).json()["id"]
            archivos = {"archivo": (f"{titulo}.txt", texto.encode())}
            assert web.post(f"/api/colecciones/{id_}/documentos", files=archivos).status_code == 201
            ids.append(id_)

    # Como un corte de luz: se mata el proceso y se vuelve a abrir la misma base.
    servidor.matar()
    servidor.iniciar()

    with httpx.Client(base_url=servidor.url, timeout=30) as web:
        assert set(ids) <= {c["id"] for c in web.get("/api/colecciones").json()}
        for _ in range(2):
            for id_, esperado in zip(ids, ("Uno.txt", "Dos.txt"), strict=True):
                r = web.post(f"/api/colecciones/{id_}/preguntar", json={"consulta": "¿Qué dice?"})
                assert r.json()["texto"] == "Dato confirmado [1]."
                assert r.json()["fuentes"][0]["fragmento"]["documento"] == esperado


def test_un_segundo_inicio_detecta_que_ya_esta_abierto(servidor):
    r = subprocess.run(
        [sys.executable, "-m", "docuconsulta", "servir"],
        env=servidor._entorno,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert r.returncode == 0
    assert "ya está abierto" in r.stdout
