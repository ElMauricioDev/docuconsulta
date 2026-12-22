from docuconsulta.bm25 import IndiceBM25, tokenizar


def test_tokenizar_ignora_tildes_mayusculas_y_palabras_vacias():
    assert tokenizar("¿Cuál es la Región del café?") == ["region", "cafe"]


def test_ordena_por_relevancia_y_omite_textos_sin_coincidencias():
    indice = IndiceBM25(["perro gato", "gato gato", "pez"])
    assert [i for i, _ in indice.buscar("gato", 5)] == [1, 0]


def test_un_termino_raro_pesa_mas_que_uno_comun():
    indice = IndiceBM25(["comun raro", "comun otro", "comun nada", "comun algo"])
    raro, comun = indice.buscar("raro", 1)[0][1], indice.buscar("comun", 1)[0][1]
    assert raro > comun > 0


def test_a_igual_frecuencia_favorece_al_texto_corto():
    indice = IndiceBM25(["clave " + "relleno " * 50, "clave breve"])
    assert indice.buscar("clave", 1)[0][0] == 1


def test_respeta_k_y_soporta_casos_vacios():
    assert len(IndiceBM25(["a1 b1"] * 10).buscar("b1", 3)) == 3
    assert IndiceBM25([]).buscar("algo", 3) == []
    assert IndiceBM25(["", "¿?"]).buscar("algo", 3) == []
    assert IndiceBM25(["texto"]).buscar("de la", 3) == []
