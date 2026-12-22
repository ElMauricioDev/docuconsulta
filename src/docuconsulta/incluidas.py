"""Colecciones que vienen con el sistema, listas para preguntar desde el primer inicio."""

import json
import threading
from pathlib import Path

from docuconsulta.almacen import Almacen

RECURSOS = Path(__file__).parent / "web" / "recursos"

_cerrojo = threading.Lock()


def catalogo() -> list[dict]:
    return json.loads((RECURSOS / "colecciones.json").read_text(encoding="utf-8"))


def instalar(almacen: Almacen, directorio: Path, *, reponer: bool = False) -> None:
    """Agrega las colecciones incluidas que falten.

    Cada una se instala una sola vez, para que no reaparezca si la persona la elimina. Con
    ``reponer`` vuelven todas las que falten; las que están en la papelera se restauran.
    """
    registro = directorio / "incluidas.json"
    with _cerrojo:
        hechas = json.loads(registro.read_text(encoding="utf-8")) if registro.exists() else []
        for datos in catalogo():
            carpeta = datos["carpeta"]
            if carpeta in hechas and not reponer:
                continue
            _instalar_una(almacen, datos, reponer)
            hechas = sorted({*hechas, carpeta})
            registro.write_text(json.dumps(hechas), encoding="utf-8")


def _instalar_una(almacen: Almacen, datos: dict, reponer: bool) -> None:
    carpeta, titulo = datos["carpeta"], datos["titulo"]
    actuales = almacen.colecciones()
    destino = next((c for c in actuales if c.incluida == carpeta), None)
    if destino is None and reponer:
        borrada = next((c for c in almacen.papelera() if c.incluida == carpeta), None)
        destino = almacen.restaurar_coleccion(borrada.id) if borrada else None
    if destino is None:
        if any(c.titulo == titulo for c in actuales):
            return  # la persona ya tiene una propia con ese nombre
        destino = almacen.crear_coleccion(titulo, carpeta)
    presentes = {d.nombre for d in almacen.documentos(destino.id)}
    for nombre in datos["documentos"]:
        if nombre not in presentes:
            almacen.agregar(destino.id, nombre, (RECURSOS / carpeta / nombre).read_bytes())
