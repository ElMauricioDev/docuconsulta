import pytest

from docuconsulta.asistente import SIN_RESULTADOS, extraer_citas
from docuconsulta.config import Config
from docuconsulta.tipos import Mensaje


@pytest.mark.parametrize(
    "texto,esperado",
    [
        ("Dato [2] y otro [1][2].", [2, 1]),
        ("Varias [1, 3]", [1, 3]),
        ("Inventada [9] y nula [0]", []),
        ("Sin citas [a] (1)", []),
    ],
)
def test_extraer_citas(texto, esperado):
    assert extraer_citas(texto, 3) == esperado


def test_responde_con_fuentes_y_citas(asistente, coleccion, llm):
    parciales = list(asistente.transmitir(coleccion, "¿Dónde está el volcán Misti?"))
    assert [p.texto for p in parciales] == ["Respuesta ", "Respuesta con cita [1]."]
    final = parciales[-1]
    assert final.citadas == [1]
    assert final.fuentes[0].fragmento.documento == "volcanes.txt"
    assert "[1] (volcanes.txt)" in llm.recibidos[-1][-1]["content"]


def test_sin_documentos_no_consulta_al_modelo(asistente, llm):
    vacia = asistente.almacen.crear_coleccion("Vacía").id
    assert asistente.preguntar(vacia, "¿Algo?").texto == SIN_RESULTADOS
    assert llm.recibidos == []


def conversacion(*preguntas):
    return [m for p in preguntas for m in (Mensaje("user", p), Mensaje("assistant", "Sí."))]


def test_una_pregunta_de_seguimiento_busca_con_las_anteriores(asistente, coleccion, llm):
    r = asistente.preguntar(coleccion, "¿Y dónde?", conversacion("Háblame del volcán Misti"))
    assert "volcanes.txt" in [f.fragmento.documento for f in r.fuentes[:2]]
    assert llm.recibidos[-1][-1]["content"].endswith(
        "Antes pregunté: Háblame del volcán Misti\nAhora responde: ¿Y dónde?"
    )


def test_al_cambiar_de_tema_encuentra_el_documento_nuevo(asistente, coleccion):
    previas = conversacion("Háblame del volcán Misti", "¿Qué ciudad domina el volcán?")
    r = asistente.preguntar(coleccion, "¿Cuánto duermen los gatos?", previas)
    assert "gatos.txt" in [f.fragmento.documento for f in r.fuentes[:2]]


def test_una_pregunta_hace_una_sola_llamada_al_modelo(asistente, coleccion, llm):
    asistente.preguntar(coleccion, "¿Y dónde?", conversacion("Háblame del Misti"))
    assert len(llm.recibidos) == 1


def test_precargar_usa_los_tres_modelos(asistente, llm):
    asistente.precargar()
    assert len(llm.recibidos) == 1


def test_recuerda_solo_las_ultimas_preguntas(asistente, coleccion, llm):
    asistente.preguntar(coleccion, "gatos", conversacion("uno", "dos", "tres", "cuatro"))
    assert "Antes pregunté: dos tres cuatro\n" in llm.recibidos[-1][-1]["content"]


def test_configuracion_desde_el_entorno(monkeypatch):
    monkeypatch.setenv("DOCUCONSULTA_MODELO_LLM", "otro")
    assert Config(_env_file=None).modelo_llm == "otro"
    with pytest.raises(ValueError, match="solape"):
        Config(_env_file=None, tamano_fragmento=100, solape_fragmento=100)
