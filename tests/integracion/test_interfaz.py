import pytest
from fastapi.testclient import TestClient

from docuconsulta.errores import ErrorModelo
from docuconsulta.evaluacion import Metricas
from docuconsulta.interfaz import crear_app, crear_interfaz, formatear_fuentes, graficar
from docuconsulta.tipos import Fragmento, Resultado


def test_la_interfaz_y_la_api_comparten_servidor(asistente):
    with TestClient(crear_app(asistente)) as cliente:
        assert "DocuConsulta" in cliente.get("/").text
        assert cliente.get("/api/salud").json()["estado"] == "ok"


def test_las_fuentes_no_interpretan_el_contenido_del_documento():
    malicioso = "``` <img src=x onerror=alert(1)>\n# título"
    fuente = Resultado(Fragmento("i", malicioso, "d", "a.pdf", 0, "pág. 2"), 1.0)
    texto = formatear_fuentes([fuente], [1])
    assert texto.startswith("**[1]** `a.pdf, pág. 2` · citada")
    assert texto.count("```") == 2


def test_grafica_con_una_o_varias_estrategias():
    m = Metricas("lexica", 1, 0, 1, 0.0, 0.0)
    assert len(graficar([m]).axes) == 2
    assert len(graficar([m, m]).axes) == 2


@pytest.fixture
def evento(asistente):
    """Devuelve la función que la interfaz ejecuta ante un evento."""
    demo = crear_interfaz(asistente)
    return lambda nombre: next(f.fn for f in demo.fns.values() if f.name == nombre)


def test_subir_informa_el_resultado_de_cada_archivo(evento, coleccion, tmp_path):
    bueno, copia, malo = (tmp_path / n for n in ("bueno.txt", "copia.txt", "malo.docx"))
    bueno.write_text("texto nuevo")
    copia.write_text("texto nuevo")
    malo.write_text("no es word")
    informe, _ = evento("subir")(coleccion, [bueno, copia, malo])
    lineas = informe.splitlines()
    assert lineas[0] == "✓ bueno.txt: agregado, 1 fragmentos"
    assert lineas[1] == "✓ copia.txt: omitido, mismo contenido que bueno.txt"
    assert lineas[2].startswith("✗ malo.docx")


def test_eliminar_una_coleccion_exige_confirmar(evento, asistente, coleccion):
    evento("eliminar_coleccion")(coleccion, False)
    assert len(asistente.almacen.colecciones()) == 1
    evento("eliminar_coleccion")(coleccion, True)
    assert asistente.almacen.colecciones() == []


def test_conversar_acumula_el_historial(evento, coleccion):
    conversar = evento("conversar")
    *_, (_, _, memoria, fuentes) = conversar(coleccion, "gatos", [], "hibrida", 3)
    assert [m["role"] for m in memoria] == ["user", "assistant"]
    assert "gatos.txt" in fuentes
    *_, (_, _, memoria, _) = conversar(coleccion, "¿y el café?", memoria, "hibrida", 3)
    assert len(memoria) == 4


def test_si_falla_el_modelo_se_recupera_la_pregunta(evento, asistente, coleccion, monkeypatch):
    def falla(_):
        raise ErrorModelo("sin conexión")

    monkeypatch.setattr(asistente.llm, "transmitir", falla)
    *_, (pregunta, chat, memoria, _) = evento("conversar")(coleccion, "gatos", [], "hibrida", 3)
    assert (pregunta, chat, memoria) == ("gatos", [], [])


def test_acciones_sin_coleccion_no_fallan(evento):
    list(evento("conversar")(None, "hola", [], "hibrida", 3))
    evento("subir")(None, [])
    evento("eliminar_documento")(None, None)
    evento("evaluar_busqueda")(None, None, [], 5)
    evento("evaluar_respuesta")(None, "", "", "hibrida")
