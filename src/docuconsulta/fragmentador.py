"""División de textos en fragmentos solapados que respetan párrafos y oraciones."""

import re

from docuconsulta.tipos import Fragmento, Seccion

# De la frontera más natural a la menos natural; si ninguna alcanza, se corta por longitud.
_FRONTERAS = (r"(?<=\n\n)", r"(?<=\n)", r"(?<=[.!?;]\s)", r"(?<=\s)")


def _partir(texto: str, tamano: int, nivel: int = 0) -> list[str]:
    if len(texto) <= tamano:
        return [texto]
    if nivel == len(_FRONTERAS):
        return [texto[i : i + tamano] for i in range(0, len(texto), tamano)]
    piezas = []
    for parte in re.split(_FRONTERAS[nivel], texto):
        piezas.extend(_partir(parte, tamano, nivel + 1))
    return piezas


def dividir(texto: str, tamano: int, solape: int) -> list[str]:
    """Agrupa piezas hasta ``tamano`` y repite las últimas (hasta ``solape``) en el siguiente."""
    if not 0 <= solape < tamano:
        raise ValueError("El solape debe ser no negativo y menor que el tamaño.")
    texto = re.sub(r"\n\s*\n+", "\n\n", texto.replace("\r\n", "\n")).strip()
    fragmentos: list[str] = []
    actual: list[str] = []
    largo = 0
    for pieza in _partir(texto, tamano):
        if actual and largo + len(pieza) > tamano:
            fragmentos.append("".join(actual).strip())
            while actual and (largo > solape or largo + len(pieza) > tamano):
                largo -= len(actual.pop(0))
        actual.append(pieza)
        largo += len(pieza)
    fragmentos.append("".join(actual).strip())
    return [f for f in fragmentos if f]


def fragmentar(
    secciones: list[Seccion], doc_id: str, documento: str, tamano: int, solape: int
) -> list[Fragmento]:
    pares = [(t, s.ubicacion) for s in secciones for t in dividir(s.texto, tamano, solape)]
    return [
        Fragmento(f"{doc_id}:{i}", texto, doc_id, documento, i, ubicacion)
        for i, (texto, ubicacion) in enumerate(pares)
    ]
