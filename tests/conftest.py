"""Dobles de prueba: permiten probar todo sin descargar modelos ni usar Ollama."""

import zlib

import numpy as np
import pytest

from docuconsulta.asistente import Asistente
from docuconsulta.bm25 import tokenizar
from docuconsulta.config import Config


class EmbedderFalso:
    """Bolsa de palabras proyectada por hash: textos con palabras comunes quedan cerca."""

    nombre = "falso"

    def __init__(self, dimension=256):
        self.dimension = dimension

    def codificar(self, textos, *, consulta=False):
        vectores = np.full((len(textos), self.dimension), 1e-6, dtype=np.float32)
        for i, texto in enumerate(textos):
            for token in tokenizar(texto):
                vectores[i, zlib.crc32(token.encode()) % self.dimension] += 1
        return vectores / np.linalg.norm(vectores, axis=1, keepdims=True)


class LLMFalso:
    """Devuelve respuestas programadas y guarda lo que recibió."""

    def __init__(self):
        self.respuestas = []
        self.flujo = ["Respuesta ", "con cita [1]."]
        self.recibidos = []

    def generar(self, mensajes, *, json=False):
        self.recibidos.append(mensajes)
        return self.respuestas.pop(0) if self.respuestas else ""

    def transmitir(self, mensajes):
        self.recibidos.append(mensajes)
        yield from self.flujo


class ReordenadorFalso:
    """Puntúa por cantidad de palabras compartidas con la consulta."""

    def puntuar(self, consulta, textos):
        palabras = set(tokenizar(consulta))
        return np.array([len(palabras & set(tokenizar(t))) for t in textos], dtype=float)


@pytest.fixture
def llm():
    return LLMFalso()


@pytest.fixture
def asistente(tmp_path, llm):
    config = Config(_env_file=None, directorio_datos=tmp_path / "datos", max_mb_archivo=1)
    return Asistente(config, embedder=EmbedderFalso(), llm=llm, reordenador=ReordenadorFalso())


@pytest.fixture
def coleccion(asistente):
    """Colección con tres documentos de temas distintos."""
    id_ = asistente.almacen.crear_coleccion("Pruebas").id
    for nombre, texto in {
        "gatos.txt": "Los gatos domésticos duermen dieciséis horas diarias.",
        "volcanes.txt": "El volcán Misti domina la ciudad de Arequipa.",
        "cafe.txt": "El café arábica crece en zonas altas y húmedas.",
    }.items():
        asistente.almacen.agregar(id_, nombre, texto.encode())
    return id_
