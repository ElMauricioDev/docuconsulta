"""Estrategias de búsqueda y fusión de resultados."""

import re

from docuconsulta.almacen import Almacen
from docuconsulta.modelos import ModeloLenguaje, Reordenador
from docuconsulta.tipos import Estrategia, Resultado

_PROMPT_EXPANSION = """Reformula la pregunta de 3 maneras distintas, con sinónimos y otros \
términos que podrían aparecer en un documento. Mantén el idioma original. Escribe solo las \
reformulaciones, una por línea, sin numerarlas.

Pregunta: {consulta}"""

_PROMPT_HYDE = """Escribe un párrafo breve, de 2 o 3 oraciones, que podría aparecer en un \
documento que responde a la pregunta. Mantén el idioma original y no agregues comentarios.

Pregunta: {consulta}"""


def fusionar(listas: list[list[Resultado]], k: int, constante: int = 60) -> list[Resultado]:
    """Reciprocal Rank Fusion: combina por posición, sin comparar escalas de puntaje."""
    puntajes: dict[str, float] = {}
    fragmentos = {}
    for lista in listas:
        for rango, r in enumerate(lista, 1):
            id_ = r.fragmento.id
            puntajes[id_] = puntajes.get(id_, 0.0) + 1 / (constante + rango)
            fragmentos[id_] = r.fragmento
    orden = sorted(puntajes, key=puntajes.__getitem__, reverse=True)[:k]
    return [Resultado(fragmentos[i], puntajes[i]) for i in orden]


class Recuperador:
    def __init__(
        self, almacen: Almacen, llm: ModeloLenguaje, reordenador: Reordenador, candidatos: int = 20
    ):
        self._almacen = almacen
        self._llm = llm
        self._reordenador = reordenador
        self._candidatos = candidatos

    def buscar(
        self, coleccion: str, consulta: str, estrategia: Estrategia, k: int = 5
    ) -> list[Resultado]:
        if k < 1:
            raise ValueError("k debe ser mayor que cero.")
        if not consulta.strip():
            return []
        n = max(k, self._candidatos)
        match Estrategia(estrategia):
            case Estrategia.VECTORIAL:
                return self._almacen.buscar_vectorial(coleccion, consulta, k)
            case Estrategia.LEXICA:
                return self._almacen.buscar_lexica(coleccion, consulta, k)
            case Estrategia.HIBRIDA:
                return fusionar(self._ambas(coleccion, consulta, n), k)
            case Estrategia.REORDENADA:
                candidatos = fusionar(self._ambas(coleccion, consulta, n), n)
                return self._reordenar(consulta, candidatos)[:k]
            case Estrategia.EXPANSION:
                consultas = [consulta, *self._expandir(consulta)]
                return fusionar([r for q in consultas for r in self._ambas(coleccion, q, n)], k)
            case Estrategia.HYDE:
                hipotesis = self._pedir(_PROMPT_HYDE, consulta)
                vectorial = self._almacen.buscar_vectorial(coleccion, hipotesis or consulta, n)
                # La parte léxica usa la consulta original: la hipótesis puede traer datos falsos.
                lexica = self._almacen.buscar_lexica(coleccion, consulta, n)
                return fusionar([vectorial, lexica], k)

    def _ambas(self, coleccion: str, consulta: str, n: int) -> list[list[Resultado]]:
        return [
            self._almacen.buscar_vectorial(coleccion, consulta, n),
            self._almacen.buscar_lexica(coleccion, consulta, n),
        ]

    def _reordenar(self, consulta: str, resultados: list[Resultado]) -> list[Resultado]:
        if not resultados:
            return []
        puntajes = self._reordenador.puntuar(consulta, [r.fragmento.texto for r in resultados])
        nuevos = [
            Resultado(r.fragmento, float(p)) for r, p in zip(resultados, puntajes, strict=True)
        ]
        return sorted(nuevos, key=lambda r: r.puntaje, reverse=True)

    def _pedir(self, plantilla: str, consulta: str) -> str:
        contenido = plantilla.format(consulta=consulta)
        return self._llm.generar([{"role": "user", "content": contenido}]).strip()

    def _expandir(self, consulta: str) -> list[str]:
        lineas = self._pedir(_PROMPT_EXPANSION, consulta).splitlines()
        limpias = [re.sub(r"^\s*(?:\d+[.)]|[-*•])\s*", "", linea).strip() for linea in lineas]
        return [x for x in limpias if len(x) > 10 and not x.endswith(":")][:3]
