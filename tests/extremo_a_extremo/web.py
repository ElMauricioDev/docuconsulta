"""Herramientas para probar la página en un navegador real."""

import threading
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

WEB = Path(__file__).parents[2] / "src" / "docuconsulta" / "web"


@contextmanager
def abrir_navegador():
    """Usa Chrome o Edge ya instalados, para no descargar otro navegador."""
    from playwright.sync_api import Error, sync_playwright

    with sync_playwright() as p:
        for canal in ("chrome", "msedge", None):
            try:
                navegador = p.chromium.launch(channel=canal)
                break
            except Error:
                continue
        else:
            pytest.skip("No hay Chrome, Edge ni Chromium")
        yield navegador
        navegador.close()


class _Archivos(SimpleHTTPRequestHandler):
    extensions_map = SimpleHTTPRequestHandler.extensions_map | {".js": "text/javascript"}

    def log_message(self, *_):
        pass


@contextmanager
def servir_sitio():
    """Entrega la página como se publica en línea: solo archivos, sin programa detrás."""
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(_Archivos, directory=str(WEB))) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        yield f"http://127.0.0.1:{s.server_port}/"
        s.shutdown()
