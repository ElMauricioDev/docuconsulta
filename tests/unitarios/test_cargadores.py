import io

import pytest
from docx import Document
from openpyxl import Workbook
from pypdf import PdfWriter

from docuconsulta.cargadores import cargar
from docuconsulta.errores import ErrorDocumento


def pdf_con_texto(*paginas: str) -> bytes:
    """PDF mínimo escrito a mano, para no depender de una librería de generación."""
    n = len(paginas)
    objetos = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Count {n} /Kids [{' '.join(f'{4 + 2 * i} 0 R' for i in range(n))}] >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, texto in enumerate(paginas):
        flujo = f"BT /F1 12 Tf 50 700 Td ({texto}) Tj ET"
        objetos.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>"
        )
        objetos.append(f"<< /Length {len(flujo)} >>\nstream\n{flujo}\nendstream")
    salida, posiciones = "%PDF-1.4\n", []
    for i, objeto in enumerate(objetos, 1):
        posiciones.append(len(salida))
        salida += f"{i} 0 obj\n{objeto}\nendobj\n"
    inicio = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n"
    salida += "".join(f"{p:010} 00000 n \n" for p in posiciones)
    salida += f"trailer << /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{inicio}\n%%EOF"
    return salida.encode("latin-1")


def guardar(objeto) -> bytes:
    memoria = io.BytesIO()
    objeto.save(memoria) if hasattr(objeto, "save") else objeto.write(memoria)
    return memoria.getvalue()


@pytest.mark.parametrize("codificacion", ["utf-8", "utf-8-sig", "cp1252"])
def test_texto_en_varias_codificaciones(codificacion):
    assert cargar("a.TXT", "Año y café".encode(codificacion))[0].texto == "Año y café"


@pytest.mark.parametrize("separador", [",", ";", "\t"])
def test_csv_asocia_cada_valor_con_su_columna(separador):
    filas = [["ciudad", "casos"], ["Lima", "12"], ["Cusco", ""]]
    datos = "\n".join(separador.join(f) for f in filas).encode()
    assert cargar("a.csv", datos)[0].texto == "ciudad: Lima; casos: 12\nciudad: Cusco"


def test_pdf_conserva_el_numero_de_pagina():
    secciones = cargar("a.pdf", pdf_con_texto("Primera", "Segunda"))
    assert [(s.texto.strip(), s.ubicacion) for s in secciones] == [
        ("Primera", "pág. 1"),
        ("Segunda", "pág. 2"),
    ]


def test_docx_incluye_parrafos_y_tablas_en_orden():
    documento = Document()
    documento.add_paragraph("Antes")
    tabla = documento.add_table(rows=2, cols=1)
    tabla.cell(0, 0).text, tabla.cell(1, 0).text = "nombre", "Ana"
    documento.add_paragraph("Después")
    assert cargar("a.docx", guardar(documento))[0].texto == "Antes\n\nnombre: Ana\n\nDespués"


def test_xlsx_separa_hojas_y_omite_las_vacias():
    libro = Workbook()
    libro.active.title = "Ventas"
    libro.active.append(["mes", "total"])
    libro.active.append(["enero", 5])
    libro.create_sheet("Vacía")
    secciones = cargar("a.xlsx", guardar(libro))
    assert [(s.texto, s.ubicacion) for s in secciones] == [("mes: enero; total: 5", "hoja Ventas")]


def test_html_descarta_codigo():
    datos = b"<html><script>x()</script><style>p{}</style><p>Hola</p></html>"
    assert cargar("a.html", datos)[0].texto == "Hola"


@pytest.mark.parametrize(
    "nombre,datos,mensaje",
    [
        ("a.exe", b"MZ", "formato no admitido"),
        ("sin_extension", b"x", "formato no admitido"),
        ("a.txt", b"  \n ", "no contiene texto"),
        ("a.csv", b"", "no contiene texto"),
        ("a.pdf", b"esto no es un pdf", "dañado"),
        ("a.docx", b"esto no es un docx", "dañado"),
        ("a.xlsx", b"esto no es un xlsx", "dañado"),
    ],
)
def test_errores_legibles(nombre, datos, mensaje):
    with pytest.raises(ErrorDocumento, match=mensaje):
        cargar(nombre, datos)


def test_pdf_sin_texto_sugiere_ocr():
    escritor = PdfWriter()
    escritor.add_blank_page(100, 100)
    with pytest.raises(ErrorDocumento, match="OCR"):
        cargar("escaneado.pdf", guardar(escritor))
