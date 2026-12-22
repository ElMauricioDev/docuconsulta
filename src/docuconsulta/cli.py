"""Línea de comandos."""

import argparse
import socket
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path

from docuconsulta import __version__
from docuconsulta.asistente import Asistente
from docuconsulta.cargadores import CARGADORES
from docuconsulta.config import Config
from docuconsulta.errores import ErrorAplicacion, NoEncontrado
from docuconsulta.evaluacion import comparar, leer_casos
from docuconsulta.incluidas import instalar
from docuconsulta.tipos import Estrategia

_SIN_LLM = [
    Estrategia.VECTORIAL,
    Estrategia.LEXICA,
    Estrategia.HIBRIDA,
    Estrategia.REORDENADA,
]


def _resolver(asistente: Asistente, nombre: str) -> str:
    """Acepta el título o el identificador de una colección."""
    for c in asistente.almacen.colecciones():
        if nombre in (c.id, c.titulo):
            return c.id
    raise NoEncontrado(f"No existe la colección «{nombre}».")


def _precargar(asistente: Asistente, preparando: threading.Event) -> None:
    try:
        instalar(asistente.almacen, asistente.config.directorio_datos)
        preparando.clear()
        asistente.precargar()
        print("Modelos listos.")
    except Exception as e:  # el servidor sigue siendo útil para gestionar documentos
        print(f"Aviso: {e}", file=sys.stderr)
    finally:
        preparando.clear()


def _ya_esta_abierto(direccion: str) -> bool:
    try:
        with urllib.request.urlopen(f"{direccion}/api/salud", timeout=2) as respuesta:
            return b"docuconsulta" in respuesta.read()
    except OSError:
        return False


def _direccion(args: argparse.Namespace, config: Config) -> tuple[str, int, str]:
    host, puerto = args.host or config.host, args.puerto or config.puerto
    return host, puerto, f"http://{host}:{puerto}"


def _elegir_puerto(args: argparse.Namespace) -> bool:
    """Busca un puerto libre. Devuelve ``False`` si el sistema ya está abierto.

    No se abre dos veces porque la base de datos admite un solo proceso.
    """
    host, inicial, _ = _direccion(args, Config())
    # Un puerto pedido de forma explícita no se cambia por otro.
    for puerto in [inicial] if args.puerto else range(inicial, min(inicial + 20, 65536)):
        with socket.socket() as prueba:
            if prueba.connect_ex((host, puerto)) != 0:
                args.puerto = puerto
                return True
        direccion = f"http://{host}:{puerto}"
        if _ya_esta_abierto(direccion):
            print(f"DocuConsulta ya está abierto en {direccion}")
            if args.abrir:
                webbrowser.open(direccion)
            return False
    raise ErrorAplicacion(f"Otro programa usa el puerto {puerto}. Elige otro con --puerto.")


def _servir(a: Asistente, args: argparse.Namespace) -> int:
    import uvicorn

    from docuconsulta.api import LOCALES, crear_api

    host, puerto, direccion = _direccion(args, a.config)
    preparando = threading.Event()
    preparando.set()
    app = crear_api(a, LOCALES if host in LOCALES else ("*",), preparando)
    print(f"Interfaz: {direccion}   API: {direccion}/docs")
    threading.Thread(target=_precargar, args=(a, preparando), daemon=True).start()
    if args.abrir:
        threading.Timer(1.5, webbrowser.open, [direccion]).start()
    uvicorn.run(app, host=host, port=puerto, log_level="warning")
    return 0


def _cargar(a: Asistente, args: argparse.Namespace) -> int:
    archivos: list[Path] = []
    for ruta in args.rutas:
        if ruta.is_dir():
            archivos += sorted(p for p in ruta.rglob("*") if p.suffix.lower() in CARGADORES)
        else:
            archivos.append(ruta)
    if not archivos:
        raise ErrorAplicacion("No hay archivos compatibles en las rutas indicadas.")
    try:
        coleccion = _resolver(a, args.coleccion)
    except NoEncontrado:
        coleccion = a.almacen.crear_coleccion(args.coleccion).id
    fallos = 0
    for archivo in archivos:
        try:
            r = a.almacen.agregar(coleccion, archivo.name, archivo.read_bytes())
            print(f"{r.estado:<12}{archivo.name} ({r.documento.fragmentos} fragmentos)")
        except (ErrorAplicacion, OSError) as e:
            fallos += 1
            print(f"{'error':<12}{e}", file=sys.stderr)
    return 1 if fallos else 0


def _listar(a: Asistente, args: argparse.Namespace) -> int:
    for c in a.almacen.colecciones():
        print(f"{c.titulo}  [{c.id}]  {c.fragmentos} fragmentos")
    return 0


def _buscar(a: Asistente, args: argparse.Namespace) -> int:
    coleccion = _resolver(a, args.coleccion)
    for i, r in enumerate(a.recuperador.buscar(coleccion, args.texto, args.estrategia, args.k), 1):
        f = r.fragmento
        print(f"[{i}] {r.puntaje:.4f}  {f.documento} {f.ubicacion}\n    {f.texto[:160]!r}")
    return 0


def _preguntar(a: Asistente, args: argparse.Namespace) -> int:
    escrito, respuesta = 0, None
    coleccion = _resolver(a, args.coleccion)
    for respuesta in a.transmitir(coleccion, args.texto, None, args.estrategia, args.k):
        print(respuesta.texto[escrito:], end="", flush=True)
        escrito = len(respuesta.texto)
    print()
    for n in respuesta.citadas if respuesta else []:
        f = respuesta.fuentes[n - 1].fragmento
        print(f"  [{n}] {f.documento} {f.ubicacion}")
    return 0


def _evaluar(a: Asistente, args: argparse.Namespace) -> int:
    casos = leer_casos(args.preguntas.read_text(encoding="utf-8-sig"))
    estrategias = args.estrategias or _SIN_LLM
    print(f"{'estrategia':<12}{'recall':>8}{'MRR':>8}{'nDCG':>8}{'media ms':>10}{'p95 ms':>9}")
    for m in comparar(a, _resolver(a, args.coleccion), casos, estrategias, args.k):
        print(
            f"{m.estrategia:<12}{m.recall:>8.3f}{m.mrr:>8.3f}{m.ndcg:>8.3f}"
            f"{m.latencia_ms:>10.1f}{m.latencia_p95_ms:>9.1f}"
        )
    return 0


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="docuconsulta", description="Consulta tus propios documentos."
    )
    parser.add_argument("--version", action="version", version=__version__)
    ordenes = parser.add_subparsers(required=True, metavar="orden")

    p = ordenes.add_parser("servir", help="inicia la interfaz web y la API")
    p.add_argument("--host")
    p.add_argument("--puerto", type=int)
    p.add_argument("--abrir", action="store_true", help="abre el navegador al iniciar")
    p.set_defaults(accion=_servir, previa=_elegir_puerto)

    p = ordenes.add_parser("cargar", help="indexa archivos o carpetas")
    p.add_argument("coleccion")
    p.add_argument("rutas", nargs="+", type=Path)
    p.set_defaults(accion=_cargar)

    p = ordenes.add_parser("colecciones", help="lista las colecciones")
    p.set_defaults(accion=_listar)

    for nombre, accion, ayuda in (
        ("buscar", _buscar, "muestra los fragmentos más relevantes"),
        ("preguntar", _preguntar, "responde con citas"),
    ):
        p = ordenes.add_parser(nombre, help=ayuda)
        p.add_argument("coleccion")
        p.add_argument("texto")
        p.add_argument(
            "-e", "--estrategia", choices=list(Estrategia), default=Estrategia.REORDENADA
        )
        p.add_argument("-k", type=int, default=5)
        p.set_defaults(accion=accion)

    p = ordenes.add_parser("evaluar", help="compara estrategias con un CSV de preguntas")
    p.add_argument("coleccion")
    p.add_argument("preguntas", type=Path)
    p.add_argument("-e", "--estrategias", nargs="+", choices=list(Estrategia))
    p.add_argument("-k", type=int, default=5)
    p.set_defaults(accion=_evaluar)
    return parser


def main(argv: list[str] | None = None, asistente: Asistente | None = None) -> int:
    for flujo in (sys.stdout, sys.stderr):
        # La consola de Windows no siempre usa UTF-8.
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")
    args = crear_parser().parse_args(argv)
    try:
        if "previa" in args and not args.previa(args):
            return 0
        return args.accion(asistente or Asistente(), args)
    except (ErrorAplicacion, OSError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
