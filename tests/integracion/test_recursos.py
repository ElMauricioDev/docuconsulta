"""Los textos y ejemplos que se muestran deben corresponder con lo que hace el sistema."""

import re
from pathlib import Path

import pytest

from docuconsulta.api import WEB
from docuconsulta.cargadores import CARGADORES
from docuconsulta.config import Config
from docuconsulta.evaluacion import leer_casos
from docuconsulta.incluidas import RECURSOS, catalogo
from docuconsulta.tipos import Estrategia

RAIZ = Path(__file__).parents[2]


def leer(ruta: Path) -> str:
    return ruta.read_text(encoding="utf-8")


@pytest.mark.parametrize("datos", catalogo(), ids=lambda d: d["carpeta"])
def test_las_colecciones_incluidas_estan_completas(datos):
    existentes = {r.name for r in (RECURSOS / datos["carpeta"]).glob("*")}
    assert set(datos["documentos"]) == existentes
    casos = leer_casos(leer(RECURSOS / f"{datos['carpeta']}-preguntas.csv"))
    assert set().union(*(c.esperados for c in casos)) == existentes
    assert len(datos["sugerencias"]) == 3
    assert "ejemplo" not in datos["titulo"].lower()


def test_la_documentacion_menciona_formatos_estrategias_y_secciones():
    texto = leer(RECURSOS / "documentacion.md")
    partes = {s.split("\n", 1)[0]: s for s in re.split(r"^## ", texto, flags=re.M)[1:]}
    formatos = partes["Archivos admitidos"].lower()
    assert all(e.strip(".") in formatos for e in CARGADORES if e not in (".htm", ".md"))

    nombres = dict(re.findall(r'^  (\w+): \["([^"]+)"', leer(WEB / "componentes.js"), re.M))
    assert set(nombres) == {str(e) for e in Estrategia}
    assert all(n in partes["Formas de búsqueda"] for n in nombres.values())

    vistas = re.findall(r'^  \["\w+", "([^"]+)", "\w+", \w+\],$', leer(WEB / "app.js"), re.M)
    descritas = re.findall(r"^\| ([\wó]+) \|", partes["Qué hay en cada sección"], re.M)
    assert len(vistas) == 6
    assert set(descritas) - {"Sección"} == set(vistas)


def test_la_web_acepta_los_mismos_formatos_que_el_sistema():
    formatos = re.search(r"formatos = (\[.+\]);", leer(WEB / "motor/servidor.js")).group(1)
    assert {f".{f}" for f in re.findall(r"\w+", formatos)} == set(CARGADORES)


def test_los_archivos_que_enlaza_la_web_existen():
    for ruta in [WEB / "index.html", *WEB.glob("*.js"), *WEB.glob("vistas/*.js")]:
        enlaces = re.findall(r'(?:from|src=|href=)\s*"([\w./-]+\.\w+)"', leer(ruta))
        assert all((ruta.parent / e).is_file() or (WEB / e).is_file() for e in enlaces), ruta


def test_el_archivo_env_de_ejemplo_coincide_con_la_configuracion(monkeypatch):
    lineas = [x for x in leer(RAIZ / ".env.example").splitlines() if "=" in x and x[0] != "#"]
    ejemplo = dict(x.split("=", 1) for x in lineas)
    assert {f"DOCUCONSULTA_{c.upper()}" for c in Config.model_fields} == set(ejemplo)
    predeterminada = Config(_env_file=None)
    for nombre, valor in ejemplo.items():
        monkeypatch.setenv(nombre, valor)
    assert Config(_env_file=None) == predeterminada
