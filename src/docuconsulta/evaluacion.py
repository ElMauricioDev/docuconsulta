"""Medición de la calidad de búsqueda y de las respuestas."""

import csv
import io
import json
import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass

import numpy as np

from docuconsulta.asistente import Asistente
from docuconsulta.errores import ErrorAplicacion, ErrorModelo
from docuconsulta.tipos import Estrategia, Respuesta

DIMENSIONES = ("fidelidad", "relevancia", "completitud")

_PROMPT_JUEZ = """Evalúa la respuesta de un asistente. Puntúa cada dimensión de 1 a 5:
- fidelidad: todo lo que afirma está respaldado por el contexto.
- relevancia: contesta lo que se preguntó.
- completitud: cubre lo que contiene la respuesta de referencia.

Pregunta: {pregunta}

Contexto:
{contexto}

Respuesta del asistente: {respuesta}

Respuesta de referencia: {referencia}

Devuelve solo un objeto JSON con las claves fidelidad, relevancia y completitud."""


@dataclass(frozen=True)
class Caso:
    pregunta: str
    esperados: frozenset[str]


@dataclass(frozen=True)
class Metricas:
    estrategia: str
    recall: float
    mrr: float
    ndcg: float
    latencia_ms: float
    latencia_p95_ms: float


def leer_casos(texto: str) -> list[Caso]:
    """Lee un CSV con ``pregunta`` y ``documento``; varios documentos se separan con ``;``."""
    lector = csv.DictReader(io.StringIO(texto.lstrip("\ufeff")))
    if not {"pregunta", "documento"} <= set(lector.fieldnames or []):
        raise ErrorAplicacion("El CSV debe tener las columnas «pregunta» y «documento».")
    casos = []
    for fila in lector:
        esperados = frozenset(d.strip() for d in (fila["documento"] or "").split(";") if d.strip())
        if (fila["pregunta"] or "").strip() and esperados:
            casos.append(Caso(fila["pregunta"].strip(), esperados))
    if not casos:
        raise ErrorAplicacion("El CSV no contiene preguntas válidas.")
    return casos


def puntuar_orden(recuperados: list[str], esperados: frozenset[str]) -> tuple[float, float, float]:
    """Recall, rango recíproco y nDCG a nivel de documento."""
    unicos = list(dict.fromkeys(recuperados))
    aciertos = [i for i, d in enumerate(unicos, 1) if d in esperados]
    if not aciertos:
        return 0.0, 0.0, 0.0
    ideal = sum(1 / math.log2(i + 1) for i in range(1, len(esperados) + 1))
    dcg = sum(1 / math.log2(i + 1) for i in aciertos)
    return len(aciertos) / len(esperados), 1 / aciertos[0], dcg / ideal


def comparar(
    asistente: Asistente,
    coleccion: str,
    casos: list[Caso],
    estrategias: Iterable[Estrategia],
    k: int = 5,
    avance: Callable[[float, str], None] | None = None,
) -> list[Metricas]:
    """Ejecuta todos los casos con cada estrategia."""
    nombres = {d.nombre for d in asistente.almacen.documentos(coleccion)}
    ausentes = sorted(set().union(*(c.esperados for c in casos)) - nombres)
    if ausentes:
        raise ErrorAplicacion(f"La colección no contiene: {', '.join(ausentes)}.")

    estrategias = list(estrategias)
    tabla = []
    for n, estrategia in enumerate(estrategias):
        if avance:
            avance(n / len(estrategias), str(estrategia))
        # Una búsqueda previa evita atribuir a la primera medición la carga de los modelos.
        asistente.recuperador.buscar(coleccion, casos[0].pregunta, estrategia, k)
        puntos, tiempos = [], []
        for caso in casos:
            inicio = time.perf_counter()
            resultados = asistente.recuperador.buscar(coleccion, caso.pregunta, estrategia, k)
            tiempos.append((time.perf_counter() - inicio) * 1000)
            puntos.append(
                puntuar_orden([r.fragmento.documento for r in resultados], caso.esperados)
            )
        recall, mrr, ndcg = np.mean(puntos, axis=0)
        tabla.append(
            Metricas(
                str(estrategia),
                round(float(recall), 3),
                round(float(mrr), 3),
                round(float(ndcg), 3),
                round(float(np.mean(tiempos)), 1),
                round(float(np.percentile(tiempos, 95)), 1),
            )
        )
    return tabla


def juzgar(
    asistente: Asistente, pregunta: str, respuesta: Respuesta, referencia: str
) -> dict[str, int]:
    """Pide al modelo de lenguaje que puntúe una respuesta. Es orientativo, no una verdad."""
    peticion = _PROMPT_JUEZ.format(
        pregunta=pregunta,
        contexto="\n\n".join(r.fragmento.texto for r in respuesta.fuentes),
        respuesta=respuesta.texto,
        referencia=referencia or "(no disponible)",
    )
    crudo = asistente.llm.generar([{"role": "user", "content": peticion}], json=True)
    try:
        datos = json.loads(crudo)
        return {d: min(5, max(1, round(float(datos[d])))) for d in DIMENSIONES}
    except (ValueError, KeyError, TypeError) as e:
        raise ErrorModelo("El modelo no devolvió una evaluación válida.") from e
