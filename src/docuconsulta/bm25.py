"""Índice léxico BM25 en memoria, con listas invertidas sobre NumPy."""

import math
import re
import unicodedata
from collections import Counter, defaultdict

import numpy as np

_PALABRAS_VACIAS = """
a al ante con cual cuales cuando cuanto cuantos cuantas de del desde donde e el ella en entre
es esta este esto fue ha hay la las lo los mas me mi no o para pero por que quien se ser si
sin sobre son su sus un una unas uno unos y ya
an and are as at be by for from how in is it of on or that the this to was what when where
which who will with
"""
_VACIAS = frozenset(_PALABRAS_VACIAS.split())


def tokenizar(texto: str) -> list[str]:
    """Minúsculas, sin tildes ni palabras vacías."""
    plano = unicodedata.normalize("NFKD", texto.lower())
    plano = "".join(c for c in plano if not unicodedata.combining(c))
    return [t for t in re.findall(r"\w+", plano) if t not in _VACIAS]


class IndiceBM25:
    """Índice inmutable: ante un cambio en la colección se construye otro."""

    def __init__(self, textos: list[str], k1: float = 1.5, b: float = 0.75):
        self.total = len(textos)
        listas: dict[str, tuple[list[int], list[int]]] = defaultdict(lambda: ([], []))
        largos = np.zeros(self.total)
        for i, texto in enumerate(textos):
            tokens = tokenizar(texto)
            largos[i] = len(tokens)
            for termino, frecuencia in Counter(tokens).items():
                listas[termino][0].append(i)
                listas[termino][1].append(frecuencia)

        media = largos.mean() if self.total and largos.any() else 1.0
        norma = k1 * (1 - b + b * largos / media)
        # Los pesos no dependen de la consulta, así que se calculan una sola vez.
        self._pesos: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        for termino, (ids, frecuencias) in listas.items():
            indices, tf = np.array(ids), np.array(frecuencias, dtype=float)
            idf = math.log(1 + (self.total - len(ids) + 0.5) / (len(ids) + 0.5))
            self._pesos[termino] = (indices, idf * tf * (k1 + 1) / (tf + norma[indices]))

    def buscar(self, consulta: str, k: int) -> list[tuple[int, float]]:
        """Posiciones y puntajes de los ``k`` mejores textos con alguna coincidencia."""
        puntajes = np.zeros(self.total)
        for termino in set(tokenizar(consulta)):
            if termino in self._pesos:
                indices, pesos = self._pesos[termino]
                puntajes[indices] += pesos
        orden = np.argsort(-puntajes, kind="stable")[:k]
        return [(int(i), float(puntajes[i])) for i in orden if puntajes[i] > 0]
