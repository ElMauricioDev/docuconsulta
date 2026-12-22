"""Pruebas de rendimiento con dobles de los modelos: miden el código propio y ChromaDB.

Los límites son holgados a propósito. Detectan regresiones graves, no variaciones del equipo.
"""

import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

from docuconsulta.bm25 import IndiceBM25
from docuconsulta.fragmentador import dividir
from docuconsulta.tipos import Estrategia

pytestmark = pytest.mark.rendimiento

VOCABULARIO = np.array([f"termino{i}" for i in range(5000)])


def textos(cantidad, palabras=60):
    azar = np.random.default_rng(7)
    # Distribución sesgada: pocas palabras muy frecuentes, como en un idioma real.
    indices = np.minimum(azar.zipf(1.3, (cantidad, palabras)) - 1, len(VOCABULARIO) - 1)
    return [" ".join(fila) for fila in VOCABULARIO[indices]]


def percentil(funcion, consultas, p=95):
    tiempos = []
    for consulta in consultas:
        inicio = time.perf_counter()
        funcion(consulta)
        tiempos.append((time.perf_counter() - inicio) * 1000)
    return float(np.percentile(tiempos, p))


@pytest.fixture(scope="module")
def corpus():
    return textos(10_000)


@pytest.fixture
def grande(asistente):
    """Colección de unos 3000 fragmentos repartidos en 30 documentos."""
    id_ = asistente.almacen.crear_coleccion("Grande").id
    filas = textos(3000)
    inicio = time.perf_counter()
    for i in range(30):
        contenido = "\n\n".join(filas[i * 100 : (i + 1) * 100])
        asistente.almacen.agregar(id_, f"doc{i}.txt", contenido.encode())
    segundos = time.perf_counter() - inicio
    total = asistente.almacen.colecciones()[0].fragmentos
    return id_, total, segundos


def test_fragmentacion(medicion):
    texto = "\n\n".join(textos(4000))
    inicio = time.perf_counter()
    dividir(texto, 700, 120)
    velocidad = len(texto) / 1e6 / (time.perf_counter() - inicio)
    medicion("Fragmentación", velocidad, "MB/s", minimo=1)


def test_bm25_construccion(medicion, corpus):
    inicio = time.perf_counter()
    IndiceBM25(corpus)
    segundos = time.perf_counter() - inicio
    medicion("BM25: indexar 10 000 fragmentos", segundos, "s", maximo=10)


def test_bm25_consulta(medicion, corpus):
    indice = IndiceBM25(corpus)
    p95 = percentil(lambda q: indice.buscar(q, 20), textos(200, 8))
    medicion("BM25: consulta p95 en 10 000 fragmentos", p95, "ms", maximo=50)


def test_ingesta_y_busqueda(medicion, asistente, grande):
    id_, total, segundos = grande
    medicion(f"Ingesta sin embeddings ({total} fragmentos)", total / segundos, "frag/s", minimo=50)
    consultas = textos(50, 8)
    asistente.recuperador.buscar(id_, consultas[0], Estrategia.HIBRIDA)
    for estrategia in (Estrategia.VECTORIAL, Estrategia.LEXICA, Estrategia.HIBRIDA):
        p95 = percentil(lambda q, e=estrategia: asistente.recuperador.buscar(id_, q, e), consultas)
        medicion(f"Búsqueda {estrategia} p95", p95, "ms", maximo=250)


def test_consultas_simultaneas(medicion, asistente, grande):
    """Ocho hilos deben obtener lo mismo que una ejecución en serie."""
    id_, *_ = grande
    consultas = textos(80, 8)

    def ids(q):
        resultados = asistente.recuperador.buscar(id_, q, Estrategia.HIBRIDA)
        return [r.fragmento.id for r in resultados]

    serie = [ids(q) for q in consultas]
    inicio = time.perf_counter()
    with ThreadPoolExecutor(8) as hilos:
        paralelo = list(hilos.map(ids, consultas))
    rendimiento = len(consultas) / (time.perf_counter() - inicio)
    assert paralelo == serie
    medicion("Consultas híbridas con 8 hilos", rendimiento, "consultas/s", minimo=10)


def test_lecturas_durante_una_carga(asistente, grande):
    """Buscar mientras se agregan documentos no debe fallar ni devolver datos obsoletos."""
    id_, *_ = grande
    with ThreadPoolExecutor(5) as hilos:
        lecturas = [
            hilos.submit(asistente.recuperador.buscar, id_, "termino1", Estrategia.HIBRIDA)
            for _ in range(40)
        ]
        escrituras = [
            hilos.submit(asistente.almacen.agregar, id_, f"n{i}.txt", f"novedad{i}".encode())
            for i in range(10)
        ]
        assert all(f.result() for f in lecturas)
        assert all(f.result().estado == "agregado" for f in escrituras)
    for i in range(10):
        assert len(asistente.almacen.buscar_lexica(id_, f"novedad{i}", 5)) == 1
