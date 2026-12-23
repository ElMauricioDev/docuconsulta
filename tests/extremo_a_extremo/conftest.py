"""Servidor real en un proceso aparte, con Ollama sustituido por uno que habla su protocolo."""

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
from web import abrir_navegador, servir_sitio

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


@pytest.fixture(scope="session")
def navegador():
    with abrir_navegador() as n:
        yield n


@pytest.fixture(scope="session")
def sitio():
    with servir_sitio() as url:
        yield url


@pytest.fixture
def pagina(navegador):
    """Página sin internet: el modelo de búsqueda no carga y no debe hacer falta."""
    contexto = navegador.new_context(reduced_motion="reduce", locale="es")
    contexto.route(
        lambda url: "127.0.0.1" not in url and url.startswith("http"), lambda r: r.abort()
    )
    p = contexto.new_page()
    p.set_default_timeout(45_000 if os.environ.get("CI") else 15_000)
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    yield p
    contexto.close()
    assert not errores
