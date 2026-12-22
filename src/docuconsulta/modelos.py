"""Adaptadores de los modelos: embeddings, reordenador y modelo de lenguaje."""

import re
import threading
from collections.abc import Iterator, Sequence
from functools import cached_property
from typing import Protocol

import numpy as np

from docuconsulta.errores import ErrorModelo


class Embedder(Protocol):
    nombre: str

    def codificar(self, textos: Sequence[str], *, consulta: bool = False) -> np.ndarray: ...


class Reordenador(Protocol):
    def puntuar(self, consulta: str, textos: Sequence[str]) -> np.ndarray: ...


class ModeloLenguaje(Protocol):
    def generar(self, mensajes: list[dict[str, str]], *, json: bool = False) -> str: ...

    def transmitir(self, mensajes: list[dict[str, str]]) -> Iterator[str]: ...


# Versión exacta de los modelos iniciales, para que los resultados no cambien sin aviso.
REVISIONES = {
    "intfloat/multilingual-e5-small": "614241f622f53c4eeff9890bdc4f31cfecc418b3",
    "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1": "1427fd652930e4ba29e8149678df786c240d8825",
}


def cargar_modelo(clase, nombre: str):
    """Usa la copia local y solo recurre a internet si el modelo no está descargado."""
    revision = REVISIONES.get(nombre)
    try:
        return clase(nombre, revision=revision, local_files_only=True)
    except (OSError, ValueError):
        return clase(nombre, revision=revision)


def prefijo_e5(modelo: str, consulta: bool) -> str:
    """Los modelos E5 se entrenaron distinguiendo preguntas y pasajes con un prefijo."""
    if not re.search(r"(^|[/-])e5-", modelo.lower()):
        return ""
    return "query: " if consulta else "passage: "


class EmbedderLocal:
    """Embeddings normalizados con sentence-transformers. El modelo se carga al primer uso."""

    def __init__(self, nombre: str):
        self.nombre = nombre
        self._cerrojo = threading.Lock()

    @cached_property
    def _modelo(self):
        from sentence_transformers import SentenceTransformer

        return cargar_modelo(SentenceTransformer, self.nombre)

    def codificar(self, textos: Sequence[str], *, consulta: bool = False) -> np.ndarray:
        prefijo = prefijo_e5(self.nombre, consulta)
        with self._cerrojo:
            return self._modelo.encode(
                [prefijo + t for t in textos],
                normalize_embeddings=True,
                batch_size=64,
                show_progress_bar=False,
            )


class ReordenadorLocal:
    """Cross-encoder: puntúa cada par consulta-texto leyéndolos juntos."""

    def __init__(self, nombre: str):
        self.nombre = nombre
        self._cerrojo = threading.Lock()

    @cached_property
    def _modelo(self):
        from sentence_transformers import CrossEncoder

        return cargar_modelo(CrossEncoder, self.nombre)

    def puntuar(self, consulta: str, textos: Sequence[str]) -> np.ndarray:
        with self._cerrojo:
            return self._modelo.predict([(consulta, t) for t in textos], show_progress_bar=False)


class LLMOllama:
    def __init__(self, nombre: str, url: str, temperatura: float, contexto: int):
        import ollama

        self.nombre = nombre
        self._cliente = ollama.Client(host=url, timeout=180)
        self._opciones = {"temperature": temperatura, "num_ctx": contexto}

    def _traducir(self, error: Exception) -> ErrorModelo:
        import httpx

        if getattr(error, "status_code", None) == 404:
            return ErrorModelo(
                f"Ollama no tiene el modelo «{self.nombre}». Descárgalo con: "
                f"ollama pull {self.nombre}"
            )
        if isinstance(error, (ConnectionError, httpx.ConnectError)):
            return ErrorModelo("No hay conexión con Ollama. Inícialo con: ollama serve")
        return ErrorModelo(f"Ollama devolvió un error: {error}")

    def _errores(self) -> tuple[type[Exception], ...]:
        import httpx
        import ollama

        return (ConnectionError, httpx.HTTPError, ollama.ResponseError)

    def generar(self, mensajes: list[dict[str, str]], *, json: bool = False) -> str:
        try:
            r = self._cliente.chat(
                model=self.nombre,
                messages=mensajes,
                options=self._opciones,
                format="json" if json else None,
            )
        except self._errores() as e:
            raise self._traducir(e) from e
        return r["message"]["content"] or ""

    def transmitir(self, mensajes: list[dict[str, str]]) -> Iterator[str]:
        try:
            for parte in self._cliente.chat(
                model=self.nombre, messages=mensajes, options=self._opciones, stream=True
            ):
                yield parte["message"]["content"] or ""
        except self._errores() as e:
            raise self._traducir(e) from e
