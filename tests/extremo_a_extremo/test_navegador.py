"""Recorridos en un navegador real, con la versión instalada y con la publicada en línea."""

import io
from datetime import datetime

import pytest

from docuconsulta.cargadores import cargar


def crear_coleccion(pagina, nombre):
    pagina.get_by_label("Nombre de la nueva colección").fill(nombre)
    pagina.get_by_role("button", name="Crear").click()
    pagina.get_by_role("heading", name=nombre).wait_for()


def abrir_conversacion(pagina, sitio, titulo="Epidemiología"):
    pagina.goto(sitio)
    pagina.locator(".disponibles").get_by_role("button", name=titulo).click()
    pagina.get_by_role("heading", name="¿Qué quieres saber?").wait_for()


def subir(pagina, *archivos):
    pagina.locator("input[type=file]").set_input_files(
        [{"name": n, "mimeType": "application/octet-stream", "buffer": d} for n, d in archivos]
    )


def preguntar(pagina, texto):
    pagina.get_by_label("Tu pregunta").fill(texto)
    pagina.get_by_role("button", name="Enviar").click()
    pagina.locator(".mensaje.sistema:not(.escribiendo)").last.wait_for()
    pagina.locator(".redactor .giro").wait_for(state="detached")
    return pagina.locator(".mensaje.sistema").last.inner_text()


def test_version_instalada_responde_y_cita(pagina, servidor):
    pagina.goto(f"{servidor.url}/#/biblioteca")
    crear_coleccion(pagina, "Manuales")
    subir(pagina, ("manual.txt", "La garantía dura 24 meses.".encode()), ("x.docx", b"no es word"))
    pagina.locator(".cola .bien", has_text="1 fragmento").wait_for()
    assert "dañado" in pagina.locator(".cola .mal").inner_text()
    pagina.get_by_role("button", name="Preguntar").click()
    assert "Dato confirmado" in preguntar(pagina, "¿Cuánto dura la garantía?")
    assert pagina.locator(".fuentes .citada .nombre").inner_text() == "manual.txt"


def test_version_en_linea_funciona_sin_modelo_ni_internet(pagina, sitio):
    abrir_conversacion(pagina, sitio)
    assert "3500 casos" in preguntar(pagina, "¿Cuántos casos de dengue hubo en Loreto?")
    assert "12 fallecidos" in preguntar(pagina, "¿Y cuántos fallecidos?")
    assert pagina.locator(".fuentes mark").inner_text() == "12 fallecidos."

    # Los documentos se conservan al volver a abrir la página.
    pagina.goto(f"{sitio}#/biblioteca")
    pagina.reload()
    tarjeta = pagina.locator(".tarjeta", has_text="Epidemiología")
    assert "12 documentos" in tarjeta.inner_text()
    assert pagina.locator(".tarjeta").count() == 5


@pytest.mark.parametrize("version", ["en línea", "instalada"])
def test_papelera(pagina, sitio, servidor, version):
    pagina.goto(f"{sitio if version == 'en línea' else servidor.url + '/'}#/biblioteca")
    tarjeta = pagina.locator(".tarjeta", has_text="Astronomía")
    mover = pagina.get_by_role("button", name="Mover Astronomía a la papelera")

    mover.click()
    pagina.get_by_role("button", name="Deshacer").click()
    tarjeta.wait_for()

    mover.click()
    tarjeta.wait_for(state="detached")
    pagina.reload()
    pagina.get_by_role("button", name="Papelera (1)").click()
    pagina.get_by_role("button", name="Restaurar Astronomía").click()
    pagina.get_by_text("La papelera está vacía").wait_for()
    pagina.get_by_role("button", name="Volver a la biblioteca").click()
    assert "9 documentos" in tarjeta.inner_text()

    mover.click()
    pagina.get_by_role("button", name="Papelera (1)").click()
    pagina.get_by_role("button", name="Vaciar papelera").click()
    pagina.get_by_role("button", name="Cancelar").click()
    assert pagina.locator(".documentos li").count() == 1
    pagina.get_by_role("button", name="Vaciar papelera").click()
    pagina.get_by_role("button", name="Borrar para siempre", exact=True).click()
    pagina.get_by_text("La papelera está vacía").wait_for()

    # Las incluidas se pueden recuperar incluso después de borrarlas para siempre.
    pagina.get_by_role("button", name="Volver a la biblioteca").click()
    pagina.get_by_role("button", name="Recuperarlas").click()
    tarjeta.wait_for()


def test_el_contenido_activo_de_un_documento_se_muestra_como_texto(pagina, sitio):
    pagina.goto(f"{sitio}#/biblioteca")
    crear_coleccion(pagina, "Hostil")
    trampa = "Clave zorro: <img src=x onerror=\"document.title='robado'\"> fin."
    subir(pagina, ("<b>trampa.txt", trampa.encode()))
    pagina.locator(".cola .bien").wait_for()
    pagina.get_by_role("button", name="Preguntar").click()
    assert "<img src=x" in preguntar(pagina, "¿Cuál es la clave zorro?")
    assert pagina.locator("main img, main b").count() == 0
    assert pagina.title() != "robado"


def test_evaluacion_en_linea(pagina, sitio):
    abrir_conversacion(pagina, sitio)
    pagina.goto(f"{sitio}#/evaluacion")
    pagina.get_by_role("button", name="Usar las incluidas").click()
    for nombre in ("Híbrida", "Por significado"):
        pagina.get_by_role("checkbox", name=nombre).uncheck()
    pagina.get_by_role("button", name="Comparar").click()
    fila = pagina.locator("tbody tr").inner_text().split("\t")
    assert (fila[0], fila[1], fila[2]) == ("Por palabras", "0,67", "0,61")


@pytest.mark.parametrize("ancho", [360, 768, 1280])
def test_ninguna_vista_se_desborda(pagina, sitio, ancho):
    pagina.set_viewport_size({"width": ancho, "height": 740})
    abrir_conversacion(pagina, sitio)
    for vista in (
        "inicio",
        "conversacion",
        "biblioteca",
        "evaluacion",
        "tutorial",
        "documentacion",
    ):
        pagina.goto(f"{sitio}#/{vista}")
        pagina.locator("main h1").wait_for()
        sobra = "e => e.scrollWidth - e.clientWidth"
        assert pagina.locator("html").evaluate(sobra) <= 0, vista
        assert pagina.locator("main").evaluate(sobra) <= 0, vista


def word():
    from docx import Document

    doc = Document()
    doc.add_paragraph("Primer párrafo")
    tabla = doc.add_table(rows=2, cols=2)
    for celda, texto in zip(tabla._cells, ("Producto", "Precio", "Café", "12"), strict=True):
        celda.text = texto
    doc.add_paragraph("Cierre")
    return doc


def excel():
    from openpyxl import Workbook

    libro = Workbook()
    libro.active.title = "Ventas"
    libro.active.append(["Fecha", "Monto", "Pagado", None, "Nota"])
    libro.active.append([datetime(2024, 3, 9, 14, 30), 12.5, True, "sin título", "año"])
    libro.active.append([None, 0, False, None, None])
    libro.create_sheet("Vacía")
    return libro


def pdf():
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    documento = PdfWriter()
    fuente = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    for texto in (b"Contrato numero 77", b"Vence en marzo"):
        hoja = documento.add_blank_page(300, 200)
        hoja[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): fuente})}
        )
        contenido = DecodedStreamObject()
        contenido.set_data(b"BT /F1 12 Tf 20 100 Td (" + texto + b") Tj ET")
        hoja[NameObject("/Contents")] = contenido
    memoria = io.BytesIO()
    documento.write(memoria)
    return memoria.getvalue()


def guardado(objeto):
    memoria = io.BytesIO()
    objeto.save(memoria)
    return memoria.getvalue()


@pytest.mark.parametrize(
    ("nombre", "datos"),
    [
        ("a.pdf", pdf),
        ("a.docx", lambda: guardado(word())),
        ("a.xlsx", lambda: guardado(excel())),
        ("a.csv", lambda: 'nombre;nota\n"Ana; María";20\nLuis;\n'.encode("cp1252")),
        ("a.html", lambda: b"<p>Uno</p><script>no()</script><div>Dos <b>tres</b></div>"),
        ("a.md", lambda: "# Título\n\nTexto con ñ".encode("utf-8-sig")),
    ],
)
def test_el_navegador_lee_los_archivos_igual_que_el_programa(pagina, sitio, nombre, datos):
    datos = datos()
    pagina.goto(sitio)
    leidas = pagina.evaluate(
        """async ([nombre, bytes]) => {
            const { leer } = await import(new URL("motor/lectores.js", document.baseURI));
            return leer(nombre, new Uint8Array(bytes));
        }""",
        [nombre, list(datos)],
    )
    esperadas = [(s.texto.split(), s.ubicacion) for s in cargar(nombre, datos)]
    assert [(s["texto"].split(), s["ubicacion"]) for s in leidas] == esperadas


def test_un_pdf_danado_avisa_y_no_se_queda_cargando(pagina, sitio):
    pagina.goto(f"{sitio}#/biblioteca")
    crear_coleccion(pagina, "PDF")
    subir(pagina, ("malo.pdf", b"%PDF-1.7 roto"), ("bueno.pdf", pdf()))
    pagina.locator(".cola .bien", has_text="2 fragmentos").wait_for()
    assert "dañado" in pagina.locator(".cola .mal").inner_text()
