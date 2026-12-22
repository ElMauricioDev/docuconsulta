"""Los textos y ejemplos que se muestran deben corresponder con lo que hace el sistema."""

import re
from pathlib import Path

from docuconsulta.cargadores import CARGADORES
from docuconsulta.config import Config
from docuconsulta.evaluacion import leer_casos
from docuconsulta.interfaz import ESTRATEGIAS, RECURSOS, crear_interfaz, secciones

RAIZ = Path(__file__).parents[2]


def leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


def test_las_preguntas_de_ejemplo_apuntan_a_documentos_existentes():
    casos = leer_casos(leer(RECURSOS / "epidemiologia-preguntas.csv"))
    existentes = {r.name for r in (RECURSOS / "epidemiologia").glob("*.md")}
    assert set().union(*(c.esperados for c in casos)) == existentes


def test_la_documentacion_menciona_formatos_estrategias_y_pestanas(asistente):
    partes = dict(secciones(leer(RECURSOS / "documentacion.md")))
    formatos = partes["Archivos admitidos"].lower()
    assert all(e.strip(".") in formatos for e in CARGADORES if e not in (".htm", ".md"))
    busquedas = partes["Formas de búsqueda"]
    assert all(nombre.split(" (")[0] in busquedas for nombre, _ in ESTRATEGIAS)

    pestanas = {
        b.label for b in crear_interfaz(asistente).blocks.values() if type(b).__name__ == "Tab"
    }
    descritas = set(re.findall(r"^\| (\w+) \|", partes["Qué hay en cada pestaña"], re.M))
    assert descritas - {"Pestaña"} <= pestanas


def test_el_archivo_env_de_ejemplo_coincide_con_la_configuracion(monkeypatch):
    lineas = [x for x in leer(RAIZ / ".env.example").splitlines() if "=" in x and x[0] != "#"]
    ejemplo = dict(x.split("=", 1) for x in lineas)
    assert {f"DOCUCONSULTA_{c.upper()}" for c in Config.model_fields} == set(ejemplo)
    predeterminada = Config(_env_file=None)
    for nombre, valor in ejemplo.items():
        monkeypatch.setenv(nombre, valor)
    assert Config(_env_file=None) == predeterminada
