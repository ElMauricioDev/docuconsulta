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


def test_una_pregunta_de_seguimiento_se_reescribe_para_buscar(asistente, coleccion, llm):
    llm.respuestas = ["¿En qué ciudad está el volcán Misti?"]
    historial = [Mensaje("user", "Háblame del Misti"), Mensaje("assistant", "Es un volcán.")]
    r = asistente.preguntar(coleccion, "¿Y dónde está?", historial)
    assert r.consulta == "¿En qué ciudad está el volcán Misti?"
    assert r.fuentes[0].fragmento.documento == "volcanes.txt"
    enviados = llm.recibidos[-1]
    assert [m["role"] for m in enviados] == ["system", "user", "assistant", "user"]
    assert enviados[-1]["content"].endswith("¿Y dónde está?")


@pytest.mark.parametrize("salida", ["", "x" * 500])
def test_si_la_reescritura_falla_usa_la_pregunta_original(asistente, coleccion, llm, salida):
    llm.respuestas = [salida]
    r = asistente.preguntar(coleccion, "¿Y los gatos?", [Mensaje("user", "Hola")])
    assert r.consulta == "¿Y los gatos?"


def test_precargar_usa_los_tres_modelos(asistente, llm):
    asistente.precargar()
    assert len(llm.recibidos) == 1


def test_limita_el_historial(asistente, coleccion, llm):
    asistente.preguntar(coleccion, "gatos", [Mensaje("user", f"m{i}") for i in range(50)])
    assert len(llm.recibidos[-1]) == 1 + 6 + 1


def test_configuracion_desde_el_entorno(monkeypatch):
    monkeypatch.setenv("DOCUCONSULTA_MODELO_LLM", "otro")
    assert Config(_env_file=None).modelo_llm == "otro"
    with pytest.raises(ValueError, match="solape"):
        Config(_env_file=None, tamano_fragmento=100, solape_fragmento=100)
