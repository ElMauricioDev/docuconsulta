"""Pruebas del script que revisa e instala los requisitos."""

import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

RUTA = Path(__file__).parents[2] / "herramientas" / "preparar.py"
especificacion = importlib.util.spec_from_file_location("preparar", RUTA)
preparar = importlib.util.module_from_spec(especificacion)
especificacion.loader.exec_module(preparar)


@pytest.fixture
def ordenes(monkeypatch):
    """Registra las órdenes en lugar de ejecutarlas."""
    lista = []
    monkeypatch.setattr(preparar, "ejecutar", lambda *orden: lista.append(orden))
    return lista


@pytest.fixture
def sin_ollama(monkeypatch, tmp_path):
    monkeypatch.setattr(preparar.shutil, "which", lambda _: None)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(preparar, "modelos_de_ollama", lambda _: None)


def test_detecta_librerias_ausentes_y_versiones_antiguas(tmp_path):
    proyecto = tmp_path / "pyproject.toml"
    proyecto.write_text(
        '[project]\nname = "pytest"\ndependencies = ["numpy>=1", "numpy>=999", "no-existe-xyz"]'
    )
    faltan = preparar.librerias_faltantes(proyecto)
    assert len(faltan) == 2
    assert faltan[0].startswith("numpy (instalada")
    assert faltan[1] == "no-existe-xyz"


@pytest.mark.parametrize(
    "modelo,disponibles,esperado",
    [
        ("llama3.2", ["llama3.2:latest"], True),
        ("llama3.2:1b", ["llama3.2:latest"], False),
        ("llama3", ["llama3.2:latest"], False),
    ],
)
def test_reconoce_los_modelos_descargados(modelo, disponibles, esperado):
    assert preparar.tiene_modelo(modelo, disponibles) is esperado


def test_revisar_no_instala_nada(ordenes, sin_ollama, monkeypatch):
    monkeypatch.setattr(preparar, "librerias_faltantes", lambda _: ["algo"])
    assert preparar.preparar_librerias(instalar=False) is False
    assert preparar.preparar_ollama("http://localhost:1", "m", instalar=False) is False
    assert ordenes == []


def test_instala_las_librerias_que_faltan(ordenes, monkeypatch):
    monkeypatch.setattr(preparar, "librerias_faltantes", lambda _: ["algo"])
    assert preparar.preparar_librerias(instalar=True)
    assert ordenes[0][1:4] == ("-m", "pip", "install")


def test_sin_winget_explica_como_instalar_ollama(ordenes, sin_ollama):
    with pytest.raises(preparar.Fallo, match="ollama.com/download"):
        preparar.preparar_ollama("http://localhost:1", "m", instalar=True)


def test_no_instala_ollama_si_el_servidor_configurado_es_remoto(ordenes, sin_ollama):
    with pytest.raises(preparar.Fallo, match="no responde"):
        preparar.preparar_ollama("http://otro-equipo:11434", "m", instalar=True)
    assert ordenes == []


def test_descarga_el_modelo_de_lenguaje_que_falta(ordenes, monkeypatch):
    monkeypatch.setattr(preparar, "modelos_de_ollama", lambda _: ["otro:latest"])
    monkeypatch.setattr(preparar, "buscar_ollama", lambda: "ollama")
    assert preparar.preparar_ollama("http://localhost:1", "llama3.2", instalar=True)
    assert ordenes == [("ollama", "pull", "llama3.2")]


def test_consulta_los_modelos_por_http():
    class Respuesta(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"models": [{"name": "a:latest"}]}).encode())

        def log_message(self, *_):
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Respuesta)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    assert preparar.modelos_de_ollama(f"http://127.0.0.1:{servidor.server_port}/") == ["a:latest"]
    servidor.shutdown()
    servidor.server_close()
    assert preparar.modelos_de_ollama("http://127.0.0.1:9") is None


def test_reintenta_una_descarga_interrumpida():
    fallos = [OSError("corte"), OSError("corte")]

    def descargar():
        if fallos:
            raise fallos.pop()

    preparar.reintentar(descargar, intentos=3, pausa=0)
    with pytest.raises(preparar.Fallo, match="sin red"):
        preparar.reintentar(lambda: (_ for _ in ()).throw(OSError("sin red")), 2, 0)
