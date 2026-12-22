"""Calidad de búsqueda con los modelos reales. Descarga cerca de 1 GB la primera vez."""

import pytest

from docuconsulta.asistente import Asistente
from docuconsulta.config import Config
from docuconsulta.evaluacion import comparar, leer_casos
from docuconsulta.interfaz import RECURSOS
from docuconsulta.tipos import Estrategia

pytestmark = pytest.mark.calidad


@pytest.fixture(scope="module")
def resultados(tmp_path_factory):
    datos = tmp_path_factory.mktemp("calidad") / "datos"
    asistente = Asistente(Config(_env_file=None, directorio_datos=datos), llm=object())
    coleccion = asistente.almacen.crear_coleccion("Epidemiología").id
    for ruta in (RECURSOS / "epidemiologia").glob("*.md"):
        asistente.almacen.agregar(coleccion, ruta.name, ruta.read_bytes())
    casos = leer_casos((RECURSOS / "epidemiologia-preguntas.csv").read_text(encoding="utf-8"))
    estrategias = [Estrategia.REORDENADA, Estrategia.HIBRIDA, Estrategia.VECTORIAL]
    return {m.estrategia: m for m in comparar(asistente, coleccion, casos, estrategias)}


def test_encuentra_casi_todos_los_documentos(resultados):
    assert resultados["hibrida"].recall >= 0.9


def test_coloca_arriba_el_documento_correcto(resultados):
    assert resultados["reordenada"].mrr >= 0.75


def test_reordenar_mejora_el_orden(resultados):
    assert resultados["reordenada"].mrr > resultados["hibrida"].mrr
