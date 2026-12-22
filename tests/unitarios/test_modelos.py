import pytest

from docuconsulta.config import Config
from docuconsulta.errores import ErrorModelo
from docuconsulta.modelos import REVISIONES, LLMOllama, cargar_modelo, prefijo_e5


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


def test_usa_la_copia_local_antes_de_recurrir_a_internet():
    llamadas = []

    def modelo(nombre, *, revision, local_files_only=False):
        llamadas.append(local_files_only)
        if local_files_only and nombre == "no-descargado":
            raise OSError("no está en la caché")
        return nombre

    assert cargar_modelo(modelo, "descargado") == "descargado"
    assert llamadas == [True]
    assert cargar_modelo(modelo, "no-descargado") == "no-descargado"
    assert llamadas == [True, True, False]


def test_los_modelos_iniciales_tienen_una_version_fija():
    config = Config(_env_file=None)
    assert {config.modelo_embeddings, config.modelo_reordenador} == set(REVISIONES)


@pytest.mark.parametrize(
    "modelo,consulta,esperado",
    [
        ("intfloat/multilingual-e5-small", True, "query: "),
        ("intfloat/multilingual-e5-small", False, "passage: "),
        ("sentence-transformers/all-MiniLM-L6-v2", True, ""),
        ("autor/modelo5-base", True, ""),
    ],
)
def test_prefijo_de_los_modelos_e5(modelo, consulta, esperado):
    assert prefijo_e5(modelo, consulta) == esperado
