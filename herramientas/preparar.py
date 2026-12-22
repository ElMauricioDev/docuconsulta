"""Revisa los requisitos de DocuConsulta e instala los que falten.

Se ejecuta antes de instalar las librerías, por eso el módulo solo importa la biblioteca
estándar y ``pip``. Con ``--revisar`` informa sin cambiar nada.
"""

import json
import os
import shutil
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.request
from importlib import metadata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LOCALES = ("localhost", "127.0.0.1", "[::1]")


class Fallo(Exception):
    """Un requisito no se pudo cumplir."""


def informar(marca: str, texto: str) -> None:
    print(f" [{marca}] {texto}", flush=True)


def librerias_faltantes(pyproject: Path) -> list[str]:
    """Dependencias ausentes o con una versión que no cumple lo que pide el proyecto."""
    from pip._vendor.packaging.requirements import Requirement

    proyecto = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]
    faltan = []
    for texto in [*proyecto["dependencies"], proyecto["name"]]:
        requisito = Requirement(texto)
        try:
            version = metadata.version(requisito.name)
        except metadata.PackageNotFoundError:
            faltan.append(requisito.name)
            continue
        if not requisito.specifier.contains(version, prereleases=True):
            faltan.append(f"{requisito.name} (instalada {version})")
    return faltan


def buscar_ollama() -> str | None:
    """Ruta del ejecutable, también si se acaba de instalar y aún no está en el PATH."""
    ruta = shutil.which("ollama")
    if ruta:
        return ruta
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/ollama.exe"
    return str(local) if local.is_file() else None


def modelos_de_ollama(url: str) -> list[str] | None:
    """Modelos descargados, o ``None`` si el servicio no responde."""
    try:
        with urllib.request.urlopen(f"{url.rstrip('/')}/api/tags", timeout=3) as respuesta:
            return [m["name"] for m in json.load(respuesta)["models"]]
    except (urllib.error.URLError, OSError, ValueError, KeyError):
        return None


def tiene_modelo(modelo: str, disponibles: list[str]) -> bool:
    return (modelo if ":" in modelo else f"{modelo}:latest") in disponibles


def ejecutar(*orden: str) -> None:
    try:
        subprocess.run(orden, check=True, cwd=RAIZ)
    except (OSError, subprocess.CalledProcessError) as e:
        raise Fallo(f"Falló la orden: {' '.join(orden)}") from e


def preparar_librerias(instalar: bool) -> bool:
    faltan = librerias_faltantes(RAIZ / "pyproject.toml")
    if not faltan:
        informar("OK", "Librerías de Python")
        return True
    informar("--", f"Librerías por instalar: {', '.join(faltan)}")
    if not instalar:
        return False
    informar("..", "Instalando librerías. La primera vez puede tardar varios minutos.")
    orden = (sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q")
    ejecutar(*orden, "--retries", "10", "-e", ".")
    informar("OK", "Librerías de Python")
    return True


def preparar_ollama(url: str, modelo: str, instalar: bool) -> bool:
    disponibles = modelos_de_ollama(url)
    if disponibles is None:
        if not any(nombre in url for nombre in LOCALES):
            raise Fallo(f"El servidor de Ollama configurado no responde: {url}")
        programa = buscar_ollama()
        if programa is None:
            informar("--", "Ollama: falta")
            if not instalar:
                return False
            programa = instalar_ollama()
        if not instalar:
            informar("--", "Ollama: instalado, pero no está en ejecución")
            return False
        disponibles = iniciar_ollama(programa, url)
    informar("OK", "Ollama")

    if not tiene_modelo(modelo, disponibles):
        informar("--", f"Modelo de lenguaje {modelo}: falta")
        if not instalar:
            return False
        programa = buscar_ollama()
        if programa is None:
            raise Fallo(f"Descarga el modelo en el servidor con: ollama pull {modelo}")
        informar("..", f"Descargando {modelo}. Puede ocupar varios GB.")
        ejecutar(programa, "pull", modelo)
    informar("OK", f"Modelo de lenguaje {modelo}")
    return True


def instalar_ollama() -> str:
    if not shutil.which("winget"):
        raise Fallo("Instala Ollama desde https://ollama.com/download y vuelve a intentarlo.")
    informar("..", "Instalando Ollama")
    acuerdos = ("--accept-source-agreements", "--accept-package-agreements")
    ejecutar("winget", "install", "--id", "Ollama.Ollama", "--exact", *acuerdos)
    programa = buscar_ollama()
    if programa is None:
        raise Fallo("Ollama se instaló, pero no se encuentra. Abre una ventana nueva y reintenta.")
    return programa


def iniciar_ollama(programa: str, url: str, espera: float = 40) -> list[str]:
    informar("..", "Iniciando Ollama")
    opciones = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
    nulo = subprocess.DEVNULL
    subprocess.Popen([programa, "serve"], stdout=nulo, stderr=nulo, stdin=nulo, **opciones)
    limite = time.monotonic() + espera
    while time.monotonic() < limite:
        disponibles = modelos_de_ollama(url)
        if disponibles is not None:
            return disponibles
        time.sleep(0.5)
    raise Fallo("Ollama no respondió a tiempo.")


def modelo_descargado(modelo: str) -> bool:
    from huggingface_hub import try_to_load_from_cache

    from docuconsulta.modelos import REVISIONES

    if Path(modelo).is_dir():
        return True
    revision = REVISIONES.get(modelo)
    archivos = ("model.safetensors", "pytorch_model.bin")
    return any(
        isinstance(try_to_load_from_cache(modelo, a, revision=revision), str) for a in archivos
    )


def reintentar(accion, intentos: int = 10, pausa: float = 5) -> None:
    """Repite una descarga interrumpida; cada intento continúa donde quedó el anterior."""
    for intento in range(1, intentos + 1):
        try:
            accion()
            return
        except Exception as e:  # cada librería de red lanza sus propios errores
            if intento == intentos:
                raise Fallo(f"No se pudo descargar: {e}") from e
            informar("..", f"La descarga se interrumpió. Reintento {intento} de {intentos - 1}.")
            time.sleep(pausa)


def preparar_modelos_de_busqueda(embeddings: str, reordenador: str, instalar: bool) -> bool:
    faltan = [m for m in (embeddings, reordenador) if not modelo_descargado(m)]
    if faltan:
        informar("--", f"Modelos de búsqueda por descargar: {', '.join(faltan)}")
        if not instalar:
            return False
        informar("..", "Descargando modelos de búsqueda (cerca de 1 GB en total)")
        from docuconsulta.modelos import EmbedderLocal, ReordenadorLocal

        if embeddings in faltan:
            reintentar(lambda: EmbedderLocal(embeddings).codificar(["prueba"]))
        if reordenador in faltan:
            reintentar(lambda: ReordenadorLocal(reordenador).puntuar("prueba", ["prueba"]))
    informar("OK", "Modelos de búsqueda")
    return True


def main(argumentos: list[str]) -> int:
    instalar = "--revisar" not in argumentos
    # El protocolo de descarga alternativo se queda detenido en conexiones lentas.
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    try:
        if not preparar_librerias(instalar):
            return 1
        os.chdir(RAIZ)
        # Las librerías pueden haberse instalado recién: en ese caso Python aún no ve el proyecto.
        sys.path.insert(0, str(RAIZ / "src"))
        from docuconsulta.config import Config

        config = Config()
        listo = preparar_ollama(config.url_ollama, config.modelo_llm, instalar)
        modelos = (config.modelo_embeddings, config.modelo_reordenador)
        return 0 if preparar_modelos_de_busqueda(*modelos, instalar) and listo else 1
    except Fallo as e:
        informar("XX", str(e))
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
