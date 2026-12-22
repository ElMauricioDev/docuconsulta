import socket
import threading

import pytest

from docuconsulta.cli import _elegir_puerto, _precargar, crear_parser, main
from docuconsulta.errores import ErrorModelo
from docuconsulta.incluidas import catalogo


def test_cargar_buscar_preguntar_y_evaluar(asistente, tmp_path, capsys):
    carpeta = tmp_path / "docs" / "sub"
    carpeta.mkdir(parents=True)
    (carpeta / "misti.txt").write_text("El Misti es un volcán", encoding="utf-8")
    (carpeta / "ignorado.bin").write_bytes(b"\0")
    preguntas = tmp_path / "p.csv"
    preguntas.write_text("pregunta,documento\n¿Qué es el Misti?,misti.txt\n", encoding="utf-8")

    assert main(["cargar", "Mi colección", str(tmp_path / "docs")], asistente) == 0
    assert main(["buscar", "Mi colección", "volcán"], asistente) == 0
    assert main(["preguntar", "Mi colección", "¿Qué es el Misti?"], asistente) == 0
    assert main(["evaluar", "Mi colección", str(preguntas)], asistente) == 0
    salida = capsys.readouterr().out
    assert "agregado" in salida and "ignorado" not in salida
    assert "Respuesta con cita [1].\n  [1] misti.txt" in salida
    assert "reordenada" in salida


@pytest.mark.parametrize(
    "orden", [["buscar", "Nada", "x"], ["cargar", "C", "no-existe.txt"], ["cargar", "C", "."]]
)
def test_los_errores_devuelven_codigo_1(asistente, tmp_path, monkeypatch, capsys, orden):
    (tmp_path / "vacia").mkdir()
    monkeypatch.chdir(tmp_path / "vacia")
    assert main(orden, asistente) == 1
    assert capsys.readouterr().err


def test_si_falta_ollama_el_servidor_avisa_y_continua(asistente, monkeypatch, capsys):
    def falla(*_, **__):
        raise ErrorModelo("Ollama no responde")

    monkeypatch.setattr(asistente.llm, "generar", falla)
    preparando = threading.Event()
    preparando.set()
    _precargar(asistente, preparando)
    assert not preparando.is_set()
    assert len(asistente.almacen.colecciones()) == len(catalogo())
    assert "Aviso: Ollama no responde" in capsys.readouterr().err


def test_si_otro_programa_usa_el_puerto_pasa_al_siguiente(monkeypatch, capsys):
    with socket.socket() as otro:
        otro.bind(("127.0.0.1", 0))
        otro.listen()
        ocupado = otro.getsockname()[1]
        monkeypatch.setenv("DOCUCONSULTA_PUERTO", str(ocupado))
        args = crear_parser().parse_args(["servir"])
        assert _elegir_puerto(args)
        assert args.puerto > ocupado
        # Si el puerto se pidió de forma explícita, se avisa en lugar de cambiarlo.
        assert main(["servir", "--puerto", str(ocupado)]) == 1
    assert "Otro programa usa el puerto" in capsys.readouterr().err
