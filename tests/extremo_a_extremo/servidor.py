"""Inicia la aplicación completa con embeddings simulados y el cliente real de Ollama."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

from conftest import EmbedderFalso, ReordenadorFalso

from docuconsulta.asistente import Asistente
from docuconsulta.cli import main

if __name__ == "__main__":
    asistente = Asistente(embedder=EmbedderFalso(), reordenador=ReordenadorFalso())
    raise SystemExit(main(["servir"], asistente))
