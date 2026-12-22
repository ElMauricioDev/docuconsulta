import pytest

from docuconsulta.incluidas import catalogo, instalar

TITULOS = sorted(d["titulo"] for d in catalogo())


@pytest.fixture
def titulos(asistente):
    return lambda: sorted(c.titulo for c in asistente.almacen.colecciones())


def test_se_instalan_una_sola_vez(asistente, titulos):
    almacen, datos = asistente.almacen, asistente.config.directorio_datos
    instalar(almacen, datos)
    assert titulos() == TITULOS
    assert all(c.documentos >= 8 for c in almacen.colecciones())

    # Si la persona elimina una, no reaparece al volver a abrir el sistema.
    almacen.eliminar_coleccion(almacen.colecciones()[0].id)
    instalar(almacen, datos)
    assert len(titulos()) == len(TITULOS) - 1


def test_reponer_restaura_desde_la_papelera_o_las_crea_de_nuevo(asistente, titulos):
    almacen, datos = asistente.almacen, asistente.config.directorio_datos
    instalar(almacen, datos)
    primera, segunda, *_ = almacen.colecciones()
    almacen.eliminar_coleccion(primera.id)
    almacen.borrar_definitivamente(primera.id)
    almacen.eliminar_coleccion(segunda.id)
    instalar(almacen, datos, reponer=True)
    assert titulos() == TITULOS
    assert almacen.papelera() == []
    assert segunda in almacen.colecciones()


def test_completa_una_instalacion_interrumpida(asistente, monkeypatch):
    almacen, datos = asistente.almacen, asistente.config.directorio_datos
    agregar, llamadas = almacen.agregar, []

    def se_corta(*args):
        llamadas.append(args)
        if len(llamadas) == 3:
            raise KeyboardInterrupt
        return agregar(*args)

    monkeypatch.setattr(almacen, "agregar", se_corta)
    with pytest.raises(KeyboardInterrupt):
        instalar(almacen, datos)
    instalar(almacen, datos)
    total = {c.titulo: c.documentos for c in almacen.colecciones()}
    assert total == {d["titulo"]: len(d["documentos"]) for d in catalogo()}


def test_no_toca_una_coleccion_propia_con_el_mismo_nombre(asistente):
    almacen = asistente.almacen
    propia = almacen.crear_coleccion(TITULOS[0]).id
    instalar(almacen, asistente.config.directorio_datos)
    assert almacen.documentos(propia) == []
    assert len(almacen.colecciones()) == len(TITULOS)
