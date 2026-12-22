"""API REST. La interfaz web se monta sobre la misma aplicación."""

from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from docuconsulta import __version__
from docuconsulta.asistente import Asistente
from docuconsulta.errores import ErrorAplicacion, ErrorDocumento, ErrorModelo, NoEncontrado
from docuconsulta.tipos import (
    Coleccion,
    Documento,
    Estrategia,
    Ingesta,
    Mensaje,
    Respuesta,
    Resultado,
)


class NuevaColeccion(BaseModel):
    titulo: str = Field(min_length=1, max_length=100)


class Busqueda(BaseModel):
    consulta: str = Field(min_length=1, max_length=2000)
    estrategia: Estrategia = Estrategia.REORDENADA
    k: int = Field(5, ge=1, le=20)


class MensajePrevio(BaseModel):
    rol: Literal["user", "assistant"]
    contenido: str


class Pregunta(Busqueda):
    historial: list[MensajePrevio] = []


_CODIGOS = {NoEncontrado: 404, ErrorDocumento: 422, ErrorModelo: 503}


def crear_api(asistente: Asistente) -> FastAPI:
    app = FastAPI(title="DocuConsulta", version=__version__)
    almacen = asistente.almacen
    limite = asistente.config.max_mb_archivo * 1024 * 1024

    @app.exception_handler(ErrorAplicacion)
    def _error(_: Request, error: ErrorAplicacion) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, _CODIGOS.get(type(error), 400))

    @app.get("/api/salud")
    def salud() -> dict[str, str]:
        return {"sistema": "docuconsulta", "estado": "ok", "version": __version__}

    @app.get("/api/colecciones")
    def listar_colecciones() -> list[Coleccion]:
        return almacen.colecciones()

    @app.post("/api/colecciones", status_code=201)
    def crear_coleccion(datos: NuevaColeccion) -> Coleccion:
        return almacen.crear_coleccion(datos.titulo)

    @app.delete("/api/colecciones/{coleccion}", status_code=204)
    def eliminar_coleccion(coleccion: str) -> None:
        almacen.eliminar_coleccion(coleccion)

    @app.get("/api/colecciones/{coleccion}/documentos")
    def listar_documentos(coleccion: str) -> list[Documento]:
        return almacen.documentos(coleccion)

    @app.post("/api/colecciones/{coleccion}/documentos", status_code=201)
    def subir_documento(coleccion: str, archivo: Annotated[UploadFile, ...]) -> Ingesta:
        datos = archivo.file.read(limite + 1)
        if len(datos) > limite:
            raise HTTPException(413, f"El archivo supera {asistente.config.max_mb_archivo} MB.")
        return almacen.agregar(coleccion, Path(archivo.filename or "sin-nombre").name, datos)

    @app.delete("/api/colecciones/{coleccion}/documentos/{documento}", status_code=204)
    def eliminar_documento(coleccion: str, documento: str) -> None:
        almacen.eliminar_documento(coleccion, documento)

    @app.post("/api/colecciones/{coleccion}/buscar")
    def buscar(coleccion: str, datos: Busqueda) -> list[Resultado]:
        return asistente.recuperador.buscar(coleccion, datos.consulta, datos.estrategia, datos.k)

    @app.post("/api/colecciones/{coleccion}/preguntar")
    def preguntar(coleccion: str, datos: Pregunta) -> Respuesta:
        historial = [Mensaje(m.rol, m.contenido) for m in datos.historial]
        return asistente.preguntar(coleccion, datos.consulta, historial, datos.estrategia, datos.k)

    return app
