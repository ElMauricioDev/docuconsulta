"""Calidad de búsqueda con los modelos reales. Descarga cerca de 1 GB la primera vez."""

import pytest

from docuconsulta.asistente import Asistente
from docuconsulta.config import Config
from docuconsulta.evaluacion import comparar, leer_casos
from docuconsulta.incluidas import RECURSOS, catalogo, instalar
from docuconsulta.tipos import Estrategia

pytestmark = pytest.mark.calidad


@pytest.fixture(scope="module")
def asistente(tmp_path_factory):
    datos = tmp_path_factory.mktemp("calidad") / "datos"
    a = Asistente(Config(_env_file=None, directorio_datos=datos), llm=object())
    instalar(a.almacen, datos)
    return a


def medir(asistente, carpeta, estrategias):
    coleccion = next(c.id for c in asistente.almacen.colecciones() if c.incluida == carpeta)
    casos = leer_casos((RECURSOS / f"{carpeta}-preguntas.csv").read_text(encoding="utf-8"))
    return {m.estrategia: m for m in comparar(asistente, coleccion, casos, estrategias)}


@pytest.fixture(scope="module")
def resultados(asistente):
    estrategias = [Estrategia.REORDENADA, Estrategia.HIBRIDA, Estrategia.VECTORIAL]
    return medir(asistente, "epidemiologia", estrategias)


def test_encuentra_casi_todos_los_documentos(resultados):
    assert resultados["hibrida"].recall >= 0.9


def test_coloca_arriba_el_documento_correcto(resultados):
    assert resultados["reordenada"].mrr >= 0.8


def test_reordenar_mejora_el_orden(resultados):
    assert resultados["reordenada"].mrr > resultados["hibrida"].mrr


@pytest.mark.parametrize("carpeta", [d["carpeta"] for d in catalogo()])
def test_las_colecciones_incluidas_responden_sus_preguntas(asistente, carpeta):
    medida = medir(asistente, carpeta, [Estrategia.REORDENADA])["reordenada"]
    assert medida.recall >= 0.9
    assert medida.mrr >= 0.8
