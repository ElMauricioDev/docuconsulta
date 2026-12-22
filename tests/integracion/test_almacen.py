import pytest
from chromadb.api.client import SharedSystemClient

from docuconsulta.almacen import Almacen
from docuconsulta.errores import ErrorAplicacion, ErrorDocumento, NoEncontrado


def nombres(asistente, coleccion):
    return [d.nombre for d in asistente.almacen.documentos(coleccion)]


def test_crea_lista_y_elimina_colecciones(asistente):
    creada = asistente.almacen.crear_coleccion("  Informes  de Año 2024 ")
    assert creada.titulo == "Informes de Año 2024"
    assert [c.titulo for c in asistente.almacen.colecciones()] == ["Informes de Año 2024"]
    asistente.almacen.eliminar_coleccion(creada.id)
    assert asistente.almacen.colecciones() == []


@pytest.mark.parametrize("titulo", ["日本語", "a", "¡¿?!", "x" * 200, "../../etc"])
def test_acepta_cualquier_titulo(asistente, titulo):
    id_ = asistente.almacen.crear_coleccion(titulo).id
    assert asistente.almacen.documentos(id_) == []


def test_titulos_parecidos_no_chocan(asistente):
    ids = {asistente.almacen.crear_coleccion(t).id for t in ("Año", "Ano", "año")}
    assert len(ids) == 3


def test_rechaza_titulos_vacios_o_repetidos(asistente, coleccion):
    for titulo in ("  ", "Pruebas"):
        with pytest.raises(ErrorAplicacion):
            asistente.almacen.crear_coleccion(titulo)


def test_el_mismo_contenido_no_se_indexa_dos_veces(asistente, coleccion):
    antes = asistente.almacen.colecciones()[0].fragmentos
    r = asistente.almacen.agregar(
        coleccion, "copia.txt", "El volcán Misti domina la ciudad de Arequipa.".encode()
    )
    assert (r.estado, r.documento.nombre) == ("duplicado", "volcanes.txt")
    assert asistente.almacen.colecciones()[0].fragmentos == antes


def test_un_archivo_con_el_mismo_nombre_reemplaza_al_anterior(asistente, coleccion):
    r = asistente.almacen.agregar(coleccion, "gatos.txt", b"Contenido felino renovado")
    assert r.estado == "actualizado"
    assert nombres(asistente, coleccion) == ["cafe.txt", "gatos.txt", "volcanes.txt"]
    assert asistente.almacen.buscar_lexica(coleccion, "duermen", 5) == []
    assert len(asistente.almacen.buscar_lexica(coleccion, "renovado", 5)) == 1


def test_si_la_nueva_version_falla_se_conserva_la_anterior(asistente, coleccion):
    with pytest.raises(ErrorDocumento):
        asistente.almacen.agregar(coleccion, "gatos.txt", b"   ")
    assert len(asistente.almacen.buscar_lexica(coleccion, "duermen", 5)) == 1


def test_eliminar_un_documento_lo_quita_de_ambas_busquedas(asistente, coleccion):
    almacen = asistente.almacen
    almacen.buscar_lexica(coleccion, "misti", 5)  # deja el índice en memoria
    doc = next(d for d in almacen.documentos(coleccion) if d.nombre == "volcanes.txt")
    almacen.eliminar_documento(coleccion, doc.id)
    assert almacen.buscar_lexica(coleccion, "misti", 5) == []
    restantes = {r.fragmento.documento for r in almacen.buscar_vectorial(coleccion, "misti", 5)}
    assert restantes == {"cafe.txt", "gatos.txt"}
    with pytest.raises(NoEncontrado):
        almacen.eliminar_documento(coleccion, doc.id)


@pytest.mark.parametrize("ruta", ["C:\\docs\\nota.txt", "/tmp/nota.txt", "nota.txt"])
def test_guarda_solo_el_nombre_del_archivo(asistente, coleccion, ruta):
    assert asistente.almacen.agregar(coleccion, ruta, b"hola mundo").documento.nombre == "nota.txt"


def test_las_colecciones_estan_aisladas(asistente, coleccion):
    otra = asistente.almacen.crear_coleccion("Otra").id
    assert asistente.almacen.buscar_vectorial(otra, "gatos", 5) == []
    assert asistente.almacen.buscar_lexica(otra, "gatos", 5) == []


def test_coleccion_inexistente(asistente):
    with pytest.raises(NoEncontrado):
        asistente.almacen.documentos("no-existe")


def test_los_datos_persisten_y_se_detecta_un_cambio_de_modelo(asistente, coleccion):
    from conftest import EmbedderFalso

    directorio = asistente.config.directorio_datos
    reabierto = Almacen(directorio, EmbedderFalso())
    assert len(reabierto.documentos(coleccion)) == 3

    otro = EmbedderFalso()
    otro.nombre = "otro-modelo"
    with pytest.raises(ErrorAplicacion, match="otro-modelo"):
        Almacen(directorio, otro).buscar_vectorial(coleccion, "gatos", 1)


def test_muchas_colecciones_siguen_disponibles_tras_reiniciar(asistente):
    """Regresión: con la caché predeterminada de Chroma fallaba parte de las búsquedas."""
    from conftest import EmbedderFalso

    ids = [asistente.almacen.crear_coleccion(f"Colección {i}").id for i in range(40)]
    for id_ in ids:
        asistente.almacen.agregar(id_, "a.txt", b"contenido de prueba")

    SharedSystemClient.clear_system_cache()  # equivale a abrir la base en otro proceso
    reabierto = Almacen(asistente.config.directorio_datos, EmbedderFalso())
    for _ in range(2):
        for id_ in ids:
            assert len(reabierto.buscar_vectorial(id_, "prueba", 1)) == 1


def test_una_coleccion_de_otro_modelo_se_puede_ver_y_eliminar(asistente, coleccion):
    asistente._embedder.nombre = "modelo-nuevo"
    almacen = asistente.almacen
    assert len(almacen.documentos(coleccion)) == 3
    for accion in (almacen.buscar_vectorial, almacen.buscar_lexica):
        with pytest.raises(ErrorAplicacion, match="modelo-nuevo"):
            accion(coleccion, "gatos", 1)
    with pytest.raises(ErrorAplicacion, match="modelo-nuevo"):
        almacen.agregar(coleccion, "otro.txt", b"texto")
    almacen.eliminar_coleccion(coleccion)
    assert almacen.colecciones() == []


def test_una_coleccion_eliminada_se_puede_restaurar_con_sus_documentos(asistente, coleccion):
    almacen = asistente.almacen
    almacen.eliminar_coleccion(coleccion)
    assert almacen.colecciones() == []
    (borrada,) = almacen.papelera()
    assert (borrada.titulo, borrada.documentos) == ("Pruebas", 3)
    for accion in (almacen.documentos, almacen.eliminar_coleccion):
        with pytest.raises(NoEncontrado):
            accion(coleccion)
    with pytest.raises(NoEncontrado):
        almacen.buscar_lexica(coleccion, "gatos", 1)

    # La papelera sobrevive a un reinicio.
    from conftest import EmbedderFalso

    SharedSystemClient.clear_system_cache()
    reabierto = Almacen(asistente.config.directorio_datos, EmbedderFalso())
    assert reabierto.restaurar_coleccion(coleccion).eliminada == ""
    assert reabierto.papelera() == []
    assert reabierto.buscar_vectorial(coleccion, "gatos", 1)[0].fragmento.documento == "gatos.txt"


def test_restaurar_no_choca_con_otra_del_mismo_nombre(asistente, coleccion):
    almacen = asistente.almacen
    almacen.eliminar_coleccion(coleccion)
    almacen.crear_coleccion("Pruebas")
    assert almacen.restaurar_coleccion(coleccion).titulo == "Pruebas (2)"
    assert [c.titulo for c in almacen.colecciones()] == ["Pruebas", "Pruebas (2)"]


def test_borrar_para_siempre_solo_afecta_a_la_papelera(asistente, coleccion):
    almacen = asistente.almacen
    with pytest.raises(NoEncontrado):
        almacen.borrar_definitivamente(coleccion)
    otra = almacen.crear_coleccion("Otra").id
    almacen.eliminar_coleccion(otra)
    almacen.borrar_definitivamente(otra)
    almacen.vaciar_papelera()
    assert [c.id for c in almacen.colecciones()] == [coleccion]
    almacen.eliminar_coleccion(coleccion)
    almacen.vaciar_papelera()
    assert almacen.papelera() == almacen.colecciones() == []
