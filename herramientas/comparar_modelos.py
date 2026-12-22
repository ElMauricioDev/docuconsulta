"""Compara combinaciones de modelos de búsqueda con el corpus de ejemplo.

Uso: python herramientas/comparar_modelos.py EMBEDDINGS+REORDENADOR [...]
"""

import sys
import tempfile
from pathlib import Path

from docuconsulta.asistente import Asistente
from docuconsulta.config import Config
from docuconsulta.evaluacion import comparar, leer_casos
from docuconsulta.incluidas import RECURSOS
from docuconsulta.tipos import Estrategia

ESTRATEGIAS = [Estrategia.REORDENADA, Estrategia.HIBRIDA, Estrategia.VECTORIAL]


def medir(embeddings: str, reordenador: str) -> None:
    config = Config(
        _env_file=None,
        directorio_datos=Path(tempfile.mkdtemp()),
        modelo_embeddings=embeddings,
        modelo_reordenador=reordenador,
    )
    asistente = Asistente(config)
    coleccion = asistente.almacen.crear_coleccion("Comparación").id
    for ruta in sorted((RECURSOS / "epidemiologia").glob("*.md")):
        asistente.almacen.agregar(coleccion, ruta.name, ruta.read_bytes())
    casos = leer_casos((RECURSOS / "epidemiologia-preguntas.csv").read_text(encoding="utf-8"))
    nombres = " + ".join(m.split("/")[-1] for m in (embeddings, reordenador))
    for m in comparar(asistente, coleccion, casos, ESTRATEGIAS):
        fila = (nombres, m.estrategia, m.recall, m.mrr, m.ndcg, f"{m.latencia_ms:.0f}")
        print(f"| {' | '.join(map(str, fila))} |", flush=True)


if __name__ == "__main__":
    print("| Modelos | Estrategia | Recall | MRR | nDCG | ms |\n|---|---|---|---|---|---|")
    for combinacion in sys.argv[1:]:
        medir(*combinacion.split("+"))
