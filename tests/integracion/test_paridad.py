"""El motor del navegador y el de Python deben dar los mismos resultados."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from docuconsulta.api import WEB
from docuconsulta.bm25 import IndiceBM25, tokenizar
from docuconsulta.cargadores import cargar
from docuconsulta.evaluacion import leer_casos, puntuar_orden
from docuconsulta.fragmentador import dividir
from docuconsulta.incluidas import RECURSOS

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node.js no está instalado")

TEXTOS = [r.read_text(encoding="utf-8") for r in sorted((RECURSOS / "epidemiologia").glob("*.md"))]
LARGO = "\r\n\r\n".join(TEXTOS * 3) + "\n \n" + "palabra" * 200 + " ¿Qué? ¡Sí! fin; ya."


def en_node(codigo: str, datos) -> object:
    guion = f"""
        import * as bm25 from "{(WEB / "motor/bm25.js").as_uri()}";
        import * as calculos from "{(WEB / "motor/calculos.js").as_uri()}";
        import * as fragmentador from "{(WEB / "motor/fragmentador.js").as_uri()}";
        import {{ text }} from "node:stream/consumers";
        const datos = JSON.parse(await text(process.stdin));
        console.log(JSON.stringify({codigo}));
    """
    r = subprocess.run(
        ["node", "--input-type=module", "-e", guion],
        input=json.dumps(datos),
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        cwd=Path(WEB),
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pytest.mark.parametrize(("tamano", "solape"), [(700, 120), (200, 50), (40, 0)])
def test_division_de_textos(tamano, solape):
    codigo = "fragmentador.dividir(datos[0], datos[1], datos[2])"
    assert en_node(codigo, [LARGO, tamano, solape]) == dividir(LARGO, tamano, solape)


def test_palabras_y_puntajes_bm25():
    consultas = [c.pregunta for c in leer_casos(csv_ejemplo())] + ["TB-MDR 2024", "nada_igual"]
    codigo = """(() => {
        const indice = new bm25.IndiceBM25(datos.textos);
        return datos.consultas.map((q) => [bm25.tokenizar(q), indice.buscar(q, 5)]);
    })()"""
    obtenido = en_node(codigo, {"textos": TEXTOS, "consultas": consultas})
    indice = IndiceBM25(TEXTOS)
    for consulta, (tokens, resultados) in zip(consultas, obtenido, strict=True):
        assert tokens == tokenizar(consulta)
        esperados = indice.buscar(consulta, 5)
        assert [i for i, _ in resultados] == [i for i, _ in esperados]
        assert [p for _, p in resultados] == pytest.approx([p for _, p in esperados])


def test_metricas():
    casos = [(["a", "a", "b"], ["b"]), (["c", "b", "a"], ["a", "b"]), (["x"], ["a"]), ([], ["a"])]
    codigo = "datos.map(([r, e]) => Object.values(calculos.puntuarOrden(r, new Set(e))))"
    for (recuperados, esperados), obtenido in zip(casos, en_node(codigo, casos), strict=True):
        assert obtenido == pytest.approx(puntuar_orden(recuperados, frozenset(esperados)))


def csv_ejemplo() -> str:
    return (RECURSOS / "epidemiologia-preguntas.csv").read_text(encoding="utf-8")


def test_lectura_de_csv():
    tablas = ['a,b\n"x, y","di ""hola"""\r\n1,2', "uno;dos\n3;\n;4\n", "solo,cabecera"]
    codigo = "datos.map((t) => calculos.filasATexto(calculos.leerCSV(t)))"
    assert en_node(codigo, tablas) == [cargar("t.csv", t.encode())[0].texto for t in tablas]
    casos = en_node(
        "calculos.leerCasos(datos).map((c) => [c.pregunta, [...c.esperados]])", csv_ejemplo()
    )
    assert [(p, frozenset(e)) for p, e in casos] == [
        (c.pregunta, c.esperados) for c in leer_casos(csv_ejemplo())
    ]
