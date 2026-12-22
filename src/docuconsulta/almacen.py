"""Persistencia de colecciones en ChromaDB, con un índice BM25 derivado de cada una."""

import hashlib
import itertools
import re
import secrets
import threading
import unicodedata
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import chromadb
from chromadb.api.rust import RustBindingsAPI
from chromadb.config import Settings
from chromadb.errors import NotFoundError

from docuconsulta.bm25 import IndiceBM25
from docuconsulta.cargadores import cargar
from docuconsulta.errores import ErrorAplicacion, NoEncontrado
from docuconsulta.fragmentador import fragmentar
from docuconsulta.modelos import Embedder
from docuconsulta.tipos import Coleccion, Documento, Fragmento, Ingesta, Resultado

_LOTE = 1000


_iniciar_chroma = RustBindingsAPI.start


def _iniciar_con_cache_amplia(self: RustBindingsAPI) -> None:
    """Evita que Chroma descarte de memoria índices que aún no escribió en disco.

    La caché predeterminada es pequeña (unas 100 entradas en Windows) y no es configurable. Al
    desalojar un índice sin guardar, las búsquedas en esa colección fallan con «Nothing found
    on disk».
    """
    self.hnsw_cache_size = max(self.hnsw_cache_size, 10_000)
    _iniciar_chroma(self)


RustBindingsAPI.start = _iniciar_con_cache_amplia


def _identificador(titulo: str) -> str:
    """Nombre válido para Chroma. La parte aleatoria permite repetir títulos de la papelera."""
    plano = unicodedata.normalize("NFKD", titulo).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", plano).strip("-")[:40].strip("-") or "coleccion"
    return f"{base}-{secrets.token_hex(4)}"


def _a_fragmento(id_: str, texto: str, meta: dict) -> Fragmento:
    return Fragmento(
        id_, texto, meta["doc_id"], meta["documento"], meta["posicion"], meta["ubicacion"]
    )


class Almacen:
    def __init__(self, directorio: Path, embedder: Embedder, tamano: int = 700, solape: int = 120):
        self._cliente = chromadb.PersistentClient(
            path=str(directorio), settings=Settings(anonymized_telemetry=False)
        )
        self._embedder = embedder
        self._tamano = tamano
        self._solape = solape
        self._cerrojo = threading.RLock()
        self._lexicos: dict[str, tuple[IndiceBM25, list[Fragmento]]] = {}

    # --- Colecciones ---

    def crear_coleccion(self, titulo: str, incluida: str = "") -> Coleccion:
        titulo = " ".join(titulo.split())
        if not titulo:
            raise ErrorAplicacion("La colección necesita un nombre.")
        id_ = _identificador(titulo)
        with self._cerrojo:
            if any(c.titulo == titulo for c in self.colecciones()):
                raise ErrorAplicacion(f"Ya existe la colección «{titulo}».")
            self._cliente.create_collection(
                id_,
                metadata={
                    "titulo": titulo,
                    "modelo": self._embedder.nombre,
                    "incluida": incluida,
                },
                configuration={"hnsw": {"space": "cosine"}},
                embedding_function=None,
            )
        return Coleccion(id_, titulo, 0, 0, incluida)

    def colecciones(self) -> list[Coleccion]:
        return sorted(self._listar(eliminadas=False), key=lambda c: c.titulo.lower())

    def _listar(self, *, eliminadas: bool) -> list[Coleccion]:
        return [
            self._describir(c)
            for c in self._cliente.list_collections()
            if bool((c.metadata or {}).get("eliminada")) == eliminadas
        ]

    @staticmethod
    def _describir(coleccion) -> Coleccion:
        metas = coleccion.get(include=["metadatas"])["metadatas"] or []
        datos = coleccion.metadata or {}
        return Coleccion(
            coleccion.name,
            datos.get("titulo", coleccion.name),
            len({m["doc_id"] for m in metas}),
            len(metas),
            datos.get("incluida", ""),
            datos.get("eliminada", ""),
        )

    def _abrir(self, id_: str, *, eliminada: bool = False):
        lugar = " en la papelera" if eliminada else ""
        try:
            coleccion = self._cliente.get_collection(id_, embedding_function=None)
        except (NotFoundError, ValueError) as e:
            raise NoEncontrado(f"No existe la colección «{id_}»{lugar}.") from e
        if bool((coleccion.metadata or {}).get("eliminada")) != eliminada:
            raise NoEncontrado(f"No existe la colección «{id_}»{lugar}.")
        return coleccion

    # --- Papelera ---

    def papelera(self) -> list[Coleccion]:
        return sorted(self._listar(eliminadas=True), key=lambda c: c.eliminada, reverse=True)

    def eliminar_coleccion(self, id_: str) -> None:
        """La mueve a la papelera: deja de verse y de consultarse, pero se puede restaurar."""
        with self._cerrojo:
            coleccion = self._abrir(id_)
            fecha = datetime.now(UTC).isoformat(timespec="milliseconds")
            coleccion.modify(metadata={**(coleccion.metadata or {}), "eliminada": fecha})
            self._lexicos.pop(id_, None)

    def restaurar_coleccion(self, id_: str) -> Coleccion:
        with self._cerrojo:
            coleccion = self._abrir(id_, eliminada=True)
            datos = dict(coleccion.metadata)
            titulo, usados = datos.get("titulo", id_), {c.titulo for c in self.colecciones()}
            libres = (titulo if n == 1 else f"{titulo} ({n})" for n in itertools.count(1))
            # Si entretanto se creó otra con ese nombre, ambas se conservan.
            datos["titulo"] = next(t for t in libres if t not in usados)
            datos["eliminada"] = ""
            coleccion.modify(metadata=datos)
            return self._describir(self._abrir(id_))

    def borrar_definitivamente(self, id_: str) -> None:
        with self._cerrojo:
            self._abrir(id_, eliminada=True)
            self._cliente.delete_collection(id_)

    def vaciar_papelera(self) -> None:
        with self._cerrojo:
            for c in self._listar(eliminadas=True):
                self._cliente.delete_collection(c.id)

    def _abrir_compatible(self, id_: str):
        """Abre una colección para leer o escribir vectores con el modelo actual."""
        coleccion = self._abrir(id_)
        modelo = (coleccion.metadata or {}).get("modelo")
        if modelo != self._embedder.nombre:
            # Vectores de modelos distintos no son comparables aunque coincida la dimensión.
            raise ErrorAplicacion(
                f"La colección se indexó con «{modelo}» y el modelo actual es "
                f"«{self._embedder.nombre}». Vuelve a crearla o restaura el modelo."
            )
        return coleccion

    # --- Documentos ---

    def agregar(self, coleccion_id: str, nombre: str, datos: bytes) -> Ingesta:
        """Indexa un archivo. Si ya había otro con el mismo nombre, lo reemplaza."""
        coleccion = self._abrir_compatible(coleccion_id)
        # Se admiten rutas de Windows y POSIX: solo interesa el nombre.
        nombre = re.split(r"[\\/]", nombre)[-1]
        doc_id = hashlib.sha256(datos).hexdigest()[:16]
        existente = self._buscar_documento(coleccion_id, doc_id)
        if existente:
            return Ingesta(existente, "duplicado")

        fragmentos = fragmentar(cargar(nombre, datos), doc_id, nombre, self._tamano, self._solape)
        vectores = self._embedder.codificar([f.texto for f in fragmentos])

        with self._cerrojo:
            anteriores = [d for d in self.documentos(coleccion_id) if d.nombre == nombre]
            for i in range(0, len(fragmentos), _LOTE):
                lote = fragmentos[i : i + _LOTE]
                coleccion.upsert(
                    ids=[f.id for f in lote],
                    documents=[f.texto for f in lote],
                    embeddings=vectores[i : i + _LOTE],
                    metadatas=[
                        {
                            "doc_id": f.doc_id,
                            "documento": f.documento,
                            "posicion": f.posicion,
                            "ubicacion": f.ubicacion,
                        }
                        for f in lote
                    ],
                )
            # La versión anterior se borra al final para no perderla si falla la carga.
            for anterior in anteriores:
                if anterior.id != doc_id:
                    coleccion.delete(where={"doc_id": anterior.id})
            self._lexicos.pop(coleccion_id, None)
        estado = "actualizado" if anteriores else "agregado"
        return Ingesta(Documento(doc_id, nombre, len(fragmentos)), estado)

    def documentos(self, coleccion_id: str) -> list[Documento]:
        metas = self._abrir(coleccion_id).get(include=["metadatas"])["metadatas"] or []
        cuenta = Counter((m["doc_id"], m["documento"]) for m in metas)
        lista = [Documento(id_, nombre, n) for (id_, nombre), n in cuenta.items()]
        return sorted(lista, key=lambda d: d.nombre.lower())

    def _buscar_documento(self, coleccion_id: str, doc_id: str) -> Documento | None:
        metas = self._abrir(coleccion_id).get(where={"doc_id": doc_id}, include=["metadatas"])
        metas = metas["metadatas"]
        return Documento(doc_id, metas[0]["documento"], len(metas)) if metas else None

    def eliminar_documento(self, coleccion_id: str, doc_id: str) -> None:
        with self._cerrojo:
            if not self._buscar_documento(coleccion_id, doc_id):
                raise NoEncontrado(f"No existe el documento «{doc_id}».")
            self._abrir(coleccion_id).delete(where={"doc_id": doc_id})
            self._lexicos.pop(coleccion_id, None)

    # --- Búsqueda ---

    def buscar_vectorial(self, coleccion_id: str, consulta: str, k: int) -> list[Resultado]:
        coleccion = self._abrir_compatible(coleccion_id)
        total = coleccion.count()
        if not total:
            return []
        r = coleccion.query(
            query_embeddings=self._embedder.codificar([consulta], consulta=True),
            n_results=min(k, total),
            include=["documents", "metadatas", "distances"],
        )
        filas = zip(
            r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0], strict=True
        )
        return [Resultado(_a_fragmento(i, t, m), 1 - float(d)) for i, t, m, d in filas]

    def buscar_lexica(self, coleccion_id: str, consulta: str, k: int) -> list[Resultado]:
        indice, fragmentos = self._lexico(coleccion_id)
        return [Resultado(fragmentos[i], p) for i, p in indice.buscar(consulta, k)]

    def _lexico(self, coleccion_id: str) -> tuple[IndiceBM25, list[Fragmento]]:
        with self._cerrojo:
            coleccion = self._abrir_compatible(coleccion_id)
            guardado = self._lexicos.get(coleccion_id)
            if guardado:
                return guardado
            r = coleccion.get(include=["documents", "metadatas"])
            filas = zip(r["ids"], r["documents"], r["metadatas"], strict=True)
            fragmentos = [_a_fragmento(*fila) for fila in filas]
            nuevo = (IndiceBM25([f.texto for f in fragmentos]), fragmentos)
            self._lexicos[coleccion_id] = nuevo
            return nuevo
