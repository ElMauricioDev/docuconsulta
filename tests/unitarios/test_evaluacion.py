import pytest

from docuconsulta.errores import ErrorAplicacion, ErrorModelo
from docuconsulta.evaluacion import comparar, juzgar, leer_casos, puntuar_orden
from docuconsulta.tipos import Estrategia, Respuesta


def test_metricas_con_valores_calculados_a_mano():
    assert puntuar_orden(["a", "b"], frozenset({"a"})) == (1, 1, 1)
    recall, mrr, ndcg = puntuar_orden(["x", "a", "y"], frozenset({"a", "b"}))
    assert (recall, mrr) == (0.5, 0.5)
    assert ndcg == pytest.approx(0.6309 / 1.6309, abs=1e-3)
    assert puntuar_orden(["x"], frozenset({"a"})) == (0, 0, 0)


def test_varios_fragmentos_del_mismo_documento_cuentan_una_vez():
    assert puntuar_orden(["x", "x", "x", "a"], frozenset({"a"}))[1] == 0.5


def test_leer_casos():
    casos = leer_casos("\ufeffpregunta,documento\n¿Uno?,a.txt; b.txt\n,c.txt\n¿Dos?,\n")
    assert [(c.pregunta, c.esperados) for c in casos] == [("¿Uno?", {"a.txt", "b.txt"})]


@pytest.mark.parametrize("texto", ["", "otra,cosa\n1,2", "pregunta,documento\n"])
def test_leer_casos_invalidos(texto):
    with pytest.raises(ErrorAplicacion):
        leer_casos(texto)


def test_comparar_estrategias(asistente, coleccion):
    casos = leer_casos("pregunta,documento\nvolcán Misti,volcanes.txt\ngatos duermen,gatos.txt")
    tabla = comparar(asistente, coleccion, casos, [Estrategia.LEXICA, Estrategia.HIBRIDA], 3)
    assert [m.estrategia for m in tabla] == ["lexica", "hibrida"]
    assert all(m.recall == m.mrr == m.ndcg == 1 and m.latencia_ms > 0 for m in tabla)


def test_comparar_avisa_si_falta_un_documento(asistente, coleccion):
    with pytest.raises(ErrorAplicacion, match="falta.txt"):
        comparar(
            asistente,
            coleccion,
            leer_casos("pregunta,documento\nx,falta.txt"),
            [Estrategia.LEXICA],
        )


def test_juez_acota_los_puntajes(asistente, llm):
    llm.respuestas = ['{"fidelidad": 9, "relevancia": "4", "completitud": 0}']
    puntajes = juzgar(asistente, "p", Respuesta("r", [], "p"), "ref")
    assert puntajes == {"fidelidad": 5, "relevancia": 4, "completitud": 1}


@pytest.mark.parametrize("salida", ["no es json", "{}", "[]", '{"fidelidad": null}'])
def test_juez_con_salida_invalida(asistente, llm, salida):
    llm.respuestas = [salida]
    with pytest.raises(ErrorModelo):
        juzgar(asistente, "p", Respuesta("r", [], "p"), "")
