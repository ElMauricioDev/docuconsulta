import re

import pytest

from docuconsulta.fragmentador import dividir, fragmentar
from docuconsulta.tipos import Seccion

PARRAFO = "Una oración corta. Otra oración un poco más larga; con pausa. ¿Y una pregunta? "


@pytest.mark.parametrize("tamano,solape", [(100, 0), (100, 30), (250, 60), (700, 120)])
def test_respeta_el_tamano_y_conserva_todas_las_palabras(tamano, solape):
    texto = "\n\n".join(f"Bloque{i}. {PARRAFO * 3}" for i in range(20))
    fragmentos = dividir(texto, tamano, solape)
    assert all(0 < len(f) <= tamano for f in fragmentos)
    assert set(texto.split()) == {p for f in fragmentos for p in f.split()}


def test_sin_solape_no_repite_ni_pierde_caracteres():
    texto = PARRAFO * 40
    unido = "".join(dividir(texto, 120, 0))
    assert re.sub(r"\s", "", unido) == re.sub(r"\s", "", texto)


def test_el_solape_repite_el_final_del_fragmento_anterior():
    fragmentos = dividir(" ".join(f"p{i:03}" for i in range(200)), 100, 30)
    for previo, siguiente in zip(fragmentos, fragmentos[1:], strict=False):
        assert siguiente.split()[0] in previo.split()


def test_corta_palabras_mas_largas_que_el_fragmento():
    assert [len(f) for f in dividir("x" * 250, 100, 20)] == [100, 100, 50]


def test_prefiere_cortar_entre_parrafos():
    assert dividir("a" * 60 + "\n\n" + "b" * 60, 100, 0) == ["a" * 60, "b" * 60]


@pytest.mark.parametrize("texto", ["", "   \n\n  "])
def test_texto_vacio(texto):
    assert dividir(texto, 100, 10) == []


@pytest.mark.parametrize("solape", [-1, 100, 150])
def test_rechaza_solape_invalido(solape):
    with pytest.raises(ValueError):
        dividir("texto", 100, solape)


def test_fragmentar_numera_de_corrido_y_conserva_la_ubicacion():
    fragmentos = fragmentar(
        [Seccion("uno", "pág. 1"), Seccion("dos", "pág. 2")], "abc", "d.pdf", 100, 10
    )
    assert [(f.id, f.ubicacion) for f in fragmentos] == [("abc:0", "pág. 1"), ("abc:1", "pág. 2")]
