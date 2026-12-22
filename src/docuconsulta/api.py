"""API REST y servidor de la interfaz web."""

import json
from collections.abc import Iterator
from dataclasses import asdict
from pathlib import Path
from threading import Event
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from docuconsulta import __version__
from docuconsulta.asistente import Asistente
from docuconsulta.errores import ErrorAplicacion, ErrorDocumento, ErrorModelo, NoEncontrado
from docuconsulta.evaluacion import Metricas, comparar, juzgar, leer_casos
from docuconsulta.incluidas import instalar
from docuconsulta.tipos import (
    Coleccion,
    Documento,
    Estrategia,
    Ingesta,
    Mensaje,
    Respuesta,
    Resultado,
)

WEB = Path(__file__).parent / "web"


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


class Evaluacion(BaseModel):
    csv: str = Field(max_length=1_000_000)
    estrategias: list[Estrategia] = Field(min_length=1)
    k: int = Field(5, ge=1, le=20)


class Juicio(BaseModel):
    pregunta: str = Field(min_length=1, max_length=2000)
    referencia: str = Field("", max_length=5000)


class Veredicto(BaseModel):
    texto: str
    puntajes: dict[str, int]


_CODIGOS = {NoEncontrado: 404, ErrorDocumento: 422, ErrorModelo: 503}


LOCALES = ("127.0.0.1", "localhost")


def crear_api(
    asistente: Asistente,
    hosts: tuple[str, ...] = LOCALES,
    preparando: Event | None = None,
) -> FastAPI:
    """``preparando`` está activo mientras se instalan las colecciones incluidas."""
    preparando = preparando or Event()
    app = FastAPI(title="DocuConsulta", version=__version__)
    # Un dominio ajeno que apunte a este equipo no debe poder leer los documentos.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(hosts))
    almacen = asistente.almacen
    limite = asistente.config.max_mb_archivo * 1024 * 1024

    @app.middleware("http")
    async def solo_misma_pagina(peticion: Request, siguiente):
        """Impide que otra página abierta en el navegador use la API sin permiso."""
        origen = peticion.headers.get("origin")
        if origen and urlsplit(origen).netloc != peticion.headers.get("host"):
            return JSONResponse({"detail": "Origen no permitido."}, 403)
        respuesta = await siguiente(peticion)
        # Al actualizar el programa, el navegador no debe mezclar archivos de dos versiones.
        respuesta.headers.setdefault("Cache-Control", "no-cache")
        return respuesta

    @app.exception_handler(ErrorAplicacion)
    def _error(_: Request, error: ErrorAplicacion) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, _CODIGOS.get(type(error), 400))

    @app.get("/api/salud")
    def salud() -> dict[str, str | bool]:
        return {
            "sistema": "docuconsulta",
            "estado": "ok",
            "version": __version__,
            "preparando": preparando.is_set(),
        }

    # --- Colecciones y documentos ---

    @app.get("/api/colecciones")
    def listar_colecciones() -> list[Coleccion]:
        return almacen.colecciones()

    @app.post("/api/colecciones", status_code=201)
    def crear_coleccion(datos: NuevaColeccion) -> Coleccion:
        return almacen.crear_coleccion(datos.titulo)

    @app.delete("/api/colecciones/{coleccion}", status_code=204)
    def eliminar_coleccion(coleccion: str) -> None:
        almacen.eliminar_coleccion(coleccion)

    @app.post("/api/incluidas", status_code=201)
    def reponer_incluidas() -> list[Coleccion]:
        instalar(almacen, asistente.config.directorio_datos, reponer=True)
        return almacen.colecciones()

    @app.get("/api/papelera")
    def ver_papelera() -> list[Coleccion]:
        return almacen.papelera()

    @app.delete("/api/papelera", status_code=204)
    def vaciar_papelera() -> None:
        almacen.vaciar_papelera()

    @app.post("/api/papelera/{coleccion}/restaurar")
    def restaurar(coleccion: str) -> Coleccion:
        return almacen.restaurar_coleccion(coleccion)

    @app.delete("/api/papelera/{coleccion}", status_code=204)
    def borrar_definitivamente(coleccion: str) -> None:
        almacen.borrar_definitivamente(coleccion)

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

    # --- Preguntas ---

    @app.post("/api/colecciones/{coleccion}/buscar")
    def buscar(coleccion: str, datos: Busqueda) -> list[Resultado]:
        return asistente.recuperador.buscar(coleccion, datos.consulta, datos.estrategia, datos.k)

    def argumentos(coleccion: str, datos: Pregunta) -> tuple:
        historial = [Mensaje(m.rol, m.contenido) for m in datos.historial]
        return coleccion, datos.consulta, historial, datos.estrategia, datos.k

    @app.post("/api/colecciones/{coleccion}/preguntar")
    def preguntar(coleccion: str, datos: Pregunta) -> Respuesta:
        return asistente.preguntar(*argumentos(coleccion, datos))

    @app.post("/api/colecciones/{coleccion}/preguntar/flujo")
    def preguntar_flujo(coleccion: str, datos: Pregunta) -> StreamingResponse:
        """Respuesta por partes, una línea JSON por avance. Las fuentes van solo en la primera."""
        almacen.documentos(coleccion)  # un 404 debe salir antes de empezar a transmitir

        def lineas() -> Iterator[str]:
            enviadas = False
            try:
                for r in asistente.transmitir(*argumentos(coleccion, datos)):
                    parte = {"texto": r.texto, "citadas": r.citadas}
                    if not enviadas:
                        parte["fuentes"] = [asdict(f) for f in r.fuentes]
                        enviadas = True
                    yield json.dumps(parte, ensure_ascii=False) + "\n"
            except ErrorAplicacion as e:
                yield json.dumps({"error": str(e)}, ensure_ascii=False) + "\n"

        return StreamingResponse(lineas(), media_type="application/x-ndjson")

    # --- Evaluación ---

    @app.post("/api/colecciones/{coleccion}/evaluar")
    def evaluar(coleccion: str, datos: Evaluacion) -> list[Metricas]:
        return comparar(asistente, coleccion, leer_casos(datos.csv), datos.estrategias, datos.k)

    @app.post("/api/colecciones/{coleccion}/juzgar")
    def juzgar_respuesta(coleccion: str, datos: Juicio) -> Veredicto:
        respuesta = asistente.preguntar(coleccion, datos.pregunta)
        puntajes = juzgar(asistente, datos.pregunta, respuesta, datos.referencia)
        return Veredicto(texto=respuesta.texto, puntajes=puntajes)

    app.mount("/", StaticFiles(directory=WEB, html=True))
    return app
