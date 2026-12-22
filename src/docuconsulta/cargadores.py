"""Extracción de texto según el formato del archivo."""

import csv
import io
from collections.abc import Callable, Iterable
from pathlib import Path

from docuconsulta.errores import ErrorDocumento
from docuconsulta.tipos import Seccion


def _decodificar(datos: bytes) -> str:
    try:
        return datos.decode("utf-8-sig")
    except UnicodeDecodeError:
        return datos.decode("cp1252", errors="replace")


def _filas_a_texto(filas: Iterable[Iterable[object]]) -> str:
    """Convierte cada fila en ``columna: valor`` para que se entienda fuera de la tabla."""
    iterador = iter(filas)
    cabecera = [str(c).strip() if c is not None else "" for c in next(iterador, [])]
    lineas = []
    for fila in iterador:
        pares = []
        for i, valor in enumerate(fila):
            if valor is None or not str(valor).strip():
                continue
            nombre = cabecera[i] if i < len(cabecera) and cabecera[i] else f"columna {i + 1}"
            pares.append(f"{nombre}: {str(valor).strip()}")
        if pares:
            lineas.append("; ".join(pares))
    # Una tabla de una sola fila no tiene datos bajo la cabecera, pero sí texto útil.
    return "\n".join(lineas) or "; ".join(c for c in cabecera if c)


def _texto(datos: bytes) -> list[Seccion]:
    return [Seccion(_decodificar(datos))]


def _csv(datos: bytes) -> list[Seccion]:
    texto = _decodificar(datos)
    try:
        dialecto = csv.Sniffer().sniff(texto[:4096], delimiters=",;\t|")
    except csv.Error:
        dialecto = csv.excel
    return [Seccion(_filas_a_texto(csv.reader(io.StringIO(texto, newline=""), dialecto)))]


def _pdf(datos: bytes) -> list[Seccion]:
    from pypdf import PdfReader

    lector = PdfReader(io.BytesIO(datos))
    if lector.is_encrypted and not lector.decrypt(""):
        raise ErrorDocumento("El PDF está protegido con contraseña.")
    return [
        Seccion(pagina.extract_text() or "", f"pág. {n}")
        for n, pagina in enumerate(lector.pages, 1)
    ]


def _docx(datos: bytes) -> list[Seccion]:
    from docx import Document
    from docx.table import Table

    bloques = []
    for bloque in Document(io.BytesIO(datos)).iter_inner_content():
        if isinstance(bloque, Table):
            bloques.append(_filas_a_texto([c.text for c in fila.cells] for fila in bloque.rows))
        else:
            bloques.append(bloque.text)
    return [Seccion("\n\n".join(b for b in bloques if b.strip()))]


def _xlsx(datos: bytes) -> list[Seccion]:
    from openpyxl import load_workbook

    libro = load_workbook(io.BytesIO(datos), read_only=True, data_only=True)
    try:
        return [
            Seccion(_filas_a_texto(hoja.iter_rows(values_only=True)), f"hoja {hoja.title}")
            for hoja in libro.worksheets
        ]
    finally:
        libro.close()


def _html(datos: bytes) -> list[Seccion]:
    from bs4 import BeautifulSoup

    sopa = BeautifulSoup(datos, "html.parser")
    for etiqueta in sopa(["script", "style", "noscript", "template"]):
        etiqueta.decompose()
    return [Seccion(sopa.get_text("\n", strip=True))]


CARGADORES: dict[str, Callable[[bytes], list[Seccion]]] = {
    ".pdf": _pdf,
    ".docx": _docx,
    ".xlsx": _xlsx,
    ".csv": _csv,
    ".html": _html,
    ".htm": _html,
    ".md": _texto,
    ".txt": _texto,
}


def cargar(nombre: str, datos: bytes) -> list[Seccion]:
    """Devuelve las secciones con texto del archivo o lanza ``ErrorDocumento``."""
    extension = Path(nombre).suffix.lower()
    cargador = CARGADORES.get(extension)
    if cargador is None:
        admitidos = ", ".join(sorted(CARGADORES))
        raise ErrorDocumento(f"{nombre}: formato no admitido. Usa {admitidos}.")
    try:
        secciones = [s for s in cargador(datos) if s.texto.strip()]
    except ErrorDocumento as e:
        raise ErrorDocumento(f"{nombre}: {e}") from e
    except Exception as e:  # cada librería lanza sus propios errores ante archivos dañados
        raise ErrorDocumento(f"{nombre}: el archivo está dañado o no es {extension}.") from e
    if not secciones:
        detalle = " Si es un PDF escaneado, aplica OCR antes." if extension == ".pdf" else ""
        raise ErrorDocumento(f"{nombre}: no contiene texto.{detalle}")
    return secciones
