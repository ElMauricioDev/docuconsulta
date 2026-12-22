"""Recorrido de una persona usuaria contra el servidor real, en un proceso aparte.

Ollama se sustituye por un servidor HTTP que habla su mismo protocolo.
"""

import json
import os
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest
from gradio_client import Client, handle_file

RAIZ = Path(__file__).parents[2]


class OllamaSimulado(BaseHTTPRequestHandler):
    def do_POST(self):
        peticion = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        partes = ["Dato ", "confirmado ", "[1]."] if peticion.get("stream") else ["listo"]
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        for i, parte in enumerate(partes):
            mensaje = {
                "model": peticion["model"],
                "message": {"role": "assistant", "content": parte},
                "done": i == len(partes) - 1,
            }
            self.wfile.write(json.dumps(mensaje).encode() + b"\n")

    def log_message(self, *_):
        pass


def puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Servidor:
    def __init__(self, datos: Path, url_ollama: str):
        self.puerto = puerto_libre()
        self.url = f"http://127.0.0.1:{self.puerto}"
        self._registro = datos.parent / "servidor.log"
        self._entorno = os.environ | {
            "DOCUCONSULTA_DIRECTORIO_DATOS": str(datos),
            "DOCUCONSULTA_PUERTO": str(self.puerto),
            "DOCUCONSULTA_URL_OLLAMA": url_ollama,
            "PYTHONPATH": str(RAIZ / "src"),
            "PYTHONUTF8": "1",
        }

    def iniciar(self):
        with self._registro.open("a") as salida:
            self._proceso = subprocess.Popen(
                [sys.executable, str(Path(__file__).with_name("servidor.py"))],
                env=self._entorno,
                stdout=salida,
                stderr=subprocess.STDOUT,
            )
        limite = time.monotonic() + 60
        while time.monotonic() < limite and self._proceso.poll() is None:
            try:
                if httpx.get(f"{self.url}/api/salud", timeout=2).status_code == 200:
                    return
            except httpx.HTTPError:
                time.sleep(0.2)
        self.matar()
        pytest.fail(f"El servidor no inició:\n{self._registro.read_text(errors='replace')}")

    def matar(self):
        self._proceso.kill()
        self._proceso.wait()


@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    ollama = ThreadingHTTPServer(("127.0.0.1", 0), OllamaSimulado)
    threading.Thread(target=ollama.serve_forever, daemon=True).start()
    s = Servidor(tmp_path_factory.mktemp("e2e") / "datos", f"http://127.0.0.1:{ollama.server_port}")
    s.iniciar()
    yield s
    s.matar()
    ollama.shutdown()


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
        assert len(web.get("/api/colecciones").json()) == 2
        for _ in range(2):
            for id_, esperado in zip(ids, ("Uno.txt", "Dos.txt"), strict=True):
                r = web.post(f"/api/colecciones/{id_}/preguntar", json={"consulta": "¿Qué dice?"})
                assert r.json()["texto"] == "Dato confirmado [1]."
                assert r.json()["fuentes"][0]["fragmento"]["documento"] == esperado


def test_recorrido_por_la_interfaz_web(servidor, tmp_path):
    archivo = tmp_path / "manual.txt"
    archivo.write_text("La garantía dura 24 meses", encoding="utf-8")
    web = Client(servidor.url, verbose=False)
    coleccion = web.predict("Manuales", api_name="/crear")[0]["value"]
    informe, _ = web.predict(coleccion, [handle_file(archivo)], api_name="/subir")
    assert informe == "✓ manual.txt: agregado, 1 fragmentos"
    *_, fuentes = web.predict(
        coleccion, "¿Cuánto dura la garantía?", "hibrida", 3, api_name="/conversar"
    )
    assert "manual.txt" in fuentes
    assert "citada" in fuentes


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
