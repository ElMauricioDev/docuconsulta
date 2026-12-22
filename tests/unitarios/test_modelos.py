import pytest

from docuconsulta.errores import ErrorModelo
from docuconsulta.modelos import LLMOllama


def test_sin_ollama_el_error_explica_como_iniciarlo():
    llm = LLMOllama("modelo", "http://127.0.0.1:9", 0, 1024)
    mensajes = [{"role": "user", "content": "hola"}]
    with pytest.raises(ErrorModelo, match="ollama serve"):
        llm.generar(mensajes)
    with pytest.raises(ErrorModelo, match="ollama serve"):
        list(llm.transmitir(mensajes))


def test_modelo_no_descargado_sugiere_el_comando(monkeypatch):
    import ollama

    llm = LLMOllama("raro", "http://127.0.0.1:9", 0, 1024)

    def falla(**_):
        raise ollama.ResponseError("model not found", 404)

    monkeypatch.setattr(llm._cliente, "chat", falla)
    with pytest.raises(ErrorModelo, match="ollama pull raro"):
        llm.generar([])
