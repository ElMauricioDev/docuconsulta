import pytest

from docuconsulta.recuperacion import fusionar
from docuconsulta.tipos import Estrategia, Fragmento, Resultado


def lista(*ids):
    return [Resultado(Fragmento(i, i, i, i, 0), 0.0) for i in ids]


def test_fusion_premia_aparecer_en_varias_listas():
    orden = [r.fragmento.id for r in fusionar([lista("a", "b"), lista("c", "b")], 3)]
    assert orden[0] == "b"
    assert set(orden) == {"a", "b", "c"}


def test_fusion_calcula_el_puntaje_esperado():
    assert fusionar([lista("a"), lista("b", "a")], 1)[0].puntaje == pytest.approx(1 / 61 + 1 / 62)


@pytest.mark.parametrize("estrategia", list(Estrategia))
def test_todas_las_estrategias_encuentran_el_documento(asistente, coleccion, estrategia):
    resultados = asistente.recuperador.buscar(coleccion, "volcán Misti Arequipa", estrategia, 2)
    assert resultados[0].fragmento.documento == "volcanes.txt"
    assert len(resultados) <= 2
    puntajes = [r.puntaje for r in resultados]
    assert puntajes == sorted(puntajes, reverse=True)


@pytest.mark.parametrize("estrategia", list(Estrategia))
def test_consulta_o_coleccion_vacia(asistente, coleccion, estrategia):
    vacia = asistente.almacen.crear_coleccion("Vacía").id
    assert asistente.recuperador.buscar(vacia, "algo", estrategia) == []
    assert asistente.recuperador.buscar(coleccion, "  ", estrategia) == []


def test_expansion_usa_las_reformulaciones_y_limpia_la_lista(asistente, coleccion, llm):
    llm.respuestas = [
        "Aquí tienes las opciones:\n1. montaña volcán Misti\n- cerro de Arequipa\n\nok"
    ]
    assert asistente.recuperador._expandir("x") == ["montaña volcán Misti", "cerro de Arequipa"]
    llm.respuestas = ["1. montaña volcán Misti"]
    r = asistente.recuperador.buscar(coleccion, "cumbre nevada", Estrategia.EXPANSION, 1)
    assert r[0].fragmento.documento == "volcanes.txt"


def test_hyde_busca_con_la_hipotesis(asistente, coleccion, llm):
    llm.respuestas = ["El volcán Misti domina la ciudad de Arequipa."]
    r = asistente.recuperador.buscar(coleccion, "cumbre nevada", Estrategia.HYDE, 1)
    assert r[0].fragmento.documento == "volcanes.txt"


def test_rechaza_k_invalido(asistente, coleccion):
    with pytest.raises(ValueError):
        asistente.recuperador.buscar(coleccion, "gatos", Estrategia.HIBRIDA, 0)
