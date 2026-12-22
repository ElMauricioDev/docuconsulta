"""Estructuras de datos compartidas."""

from dataclasses import dataclass, field
from enum import StrEnum


class Estrategia(StrEnum):
    VECTORIAL = "vectorial"
    LEXICA = "lexica"
    HIBRIDA = "hibrida"
    REORDENADA = "reordenada"
    EXPANSION = "expansion"
    HYDE = "hyde"


@dataclass(frozen=True)
class Seccion:
    """Parte de un documento con su ubicación legible (página, hoja...)."""

    texto: str
    ubicacion: str = ""


@dataclass(frozen=True)
class Fragmento:
    id: str
    texto: str
    doc_id: str
    documento: str
    posicion: int
    ubicacion: str = ""


@dataclass(frozen=True)
class Resultado:
    fragmento: Fragmento
    puntaje: float


@dataclass(frozen=True)
class Documento:
    id: str
    nombre: str
    fragmentos: int


@dataclass(frozen=True)
class Coleccion:
    id: str
    titulo: str
    documentos: int
    fragmentos: int
    incluida: str = ""  # carpeta de origen si vino con el sistema
    eliminada: str = ""  # fecha en que se movió a la papelera


@dataclass(frozen=True)
class Ingesta:
    """Resultado de cargar un archivo: ``agregado``, ``actualizado`` o ``duplicado``."""

    documento: Documento
    estado: str


@dataclass(frozen=True)
class Mensaje:
    rol: str  # "user" o "assistant"
    contenido: str


@dataclass
class Respuesta:
    texto: str
    fuentes: list[Resultado]
    citadas: list[int] = field(default_factory=list)
