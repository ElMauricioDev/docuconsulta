"""Propiedades que deben cumplirse con cualquier entrada, generada al azar por Hypothesis."""

import math
import re

from hypothesis import given, settings
from hypothesis import strategies as st

from docuconsulta.asistente import extraer_citas
from docuconsulta.bm25 import IndiceBM25, tokenizar
from docuconsulta.cargadores import cargar
from docuconsulta.errores import ErrorDocumento
from docuconsulta.evaluacion import puntuar_orden
from docuconsulta.fragmentador import dividir
from docuconsulta.recuperacion import fusionar
from docuconsulta.tipos import Fragmento, Resultado

palabras = st.lists(st.sampled_from(["sol", "luna", "mar", "río", "Él", "de"]), max_size=12)
textos = palabras.map(" ".join)


@st.composite
def tamano_y_solape(draw):
    tamano = draw(st.integers(1, 200))
    return tamano, draw(st.integers(0, tamano - 1))


@given(st.text(max_size=1500), tamano_y_solape())
def test_dividir_respeta_el_tamano_y_no_pierde_texto(texto, medidas):
    tamano, solape = medidas
    fragmentos = dividir(texto, tamano, solape)
    assert all(0 < len(f) <= tamano for f in fragmentos)
    if solape == 0:
        assert re.sub(r"\s", "", "".join(fragmentos)) == re.sub(r"\s", "", texto)


@given(st.lists(textos, max_size=15), textos, st.integers(1, 20))
def test_bm25_devuelve_solo_textos_con_coincidencias_y_en_orden(corpus, consulta, k):
    resultados = IndiceBM25(corpus).buscar(consulta, k)
    buscadas = set(tokenizar(consulta))
    coinciden = {i for i, t in enumerate(corpus) if buscadas & set(tokenizar(t))}
    puntajes = [p for _, p in resultados]
    assert {i for i, _ in resultados} <= coinciden
    assert len(resultados) == min(k, len(coinciden))
    assert puntajes == sorted(puntajes, reverse=True)
    assert all(math.isfinite(p) for p in puntajes)


@given(st.lists(st.lists(st.sampled_from("abcdef"), unique=True), max_size=5), st.integers(1, 10))
def test_la_fusion_no_repite_ni_inventa_fragmentos(listas, k):
    entrada = [[Resultado(Fragmento(i, i, i, i, 0), 0.0) for i in lista] for lista in listas]
    ids = [r.fragmento.id for r in fusionar(entrada, k)]
    todos = {i for lista in listas for i in lista}
    assert len(ids) == len(set(ids)) == min(k, len(todos))
    assert set(ids) <= todos


@given(st.lists(st.sampled_from("abcde")), st.frozensets(st.sampled_from("abcde"), min_size=1))
def test_las_metricas_estan_entre_cero_y_uno(recuperados, esperados):
    recall, mrr, ndcg = puntuar_orden(recuperados, esperados)
    assert all(0 <= m <= 1 + 1e-9 for m in (recall, mrr, ndcg))
    assert (recall > 0) == bool(set(recuperados) & esperados)


@given(st.text(alphabet="[]0123456789, ab", max_size=60), st.integers(0, 12))
def test_las_citas_siempre_apuntan_a_una_fuente_existente(texto, total):
    citas = extraer_citas(texto, total)
    assert all(1 <= c <= total for c in citas)
    assert len(citas) == len(set(citas))


# Sin límite de tiempo: la primera lectura de cada formato importa su librería.
@settings(deadline=None)
@given(
    st.sampled_from(["pdf", "docx", "xlsx", "csv", "html", "md", "txt"]), st.binary(max_size=400)
)
def test_un_archivo_cualquiera_se_lee_o_da_un_error_previsto(extension, datos):
    try:
        secciones = cargar(f"archivo.{extension}", datos)
    except ErrorDocumento:
        return
    assert all(s.texto.strip() for s in secciones)
