"""La versión publicada, con su modelo real, debe encontrar los documentos correctos."""

import io
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "extremo_a_extremo"))
from web import abrir_navegador, servir_sitio  # noqa: E402

pytestmark = pytest.mark.calidad

# En GitHub la descarga tarda segundos; en una conexión doméstica lenta, varios minutos.
ESPERA_MS = 180_000 if os.environ.get("CI") else 900_000


@pytest.fixture(scope="module")
def pagina():
    with servir_sitio() as sitio, abrir_navegador() as navegador:
        p = navegador.new_context(reduced_motion="reduce", locale="es").new_page()
        mensajes = []
        p.on("console", lambda m: mensajes.append(m.text))
        p.on("requestfailed", lambda r: mensajes.append(f"{r.url[:120]}: {r.failure}"))
        p.goto(sitio)
        p.locator(".disponibles").get_by_role("button", name="Epidemiología").click()
        estado = p.locator(".estado")
        final = estado.filter(has_text=re.compile("lista|Sin buscador"))
        try:
            final.wait_for(timeout=ESPERA_MS)
        finally:
            print(estado.inner_text(), *mensajes, sep="\n")
        assert "lista" in estado.inner_text()
        yield p


def test_encuentra_los_documentos_correctos(pagina):
    pagina.evaluate("location.hash = '/evaluacion'")
    pagina.get_by_role("button", name="Usar las incluidas").click()
    pagina.get_by_role("button", name="Comparar").click()
    pagina.locator("tbody tr").first.wait_for(timeout=120_000)
    filas = [f.split("\t") for f in pagina.locator("tbody tr").all_inner_texts()]
    medidas = {f[0]: [float(x.replace(",", ".")) for x in f[1:3]] for f in filas}
    recall, mrr = medidas["Híbrida"]
    assert recall >= 0.9
    assert mrr >= 0.75
    assert mrr > medidas["Por palabras"][1]


def test_elige_la_frase_que_responde(pagina):
    pagina.evaluate("location.hash = '/conversacion'")
    respuestas = {
        "¿Cuántos casos de dengue hubo en Loreto?": "3500",
        "¿Y cuántos murieron?": "12 fallecidos",
        "¿Cómo se trata a un niño con diarrea?": "SRO y zinc",
        "¿Qué eficacia tiene BPaLM?": "89%",
        "¿Y cuánto dura?": "6 meses",
    }
    for n, (pregunta, esperado) in enumerate(respuestas.items(), 1):
        pagina.get_by_label("Tu pregunta").fill(pregunta)
        pagina.get_by_role("button", name="Enviar").click()
        respuesta = pagina.locator(".mensaje.sistema:not(.escribiendo)").nth(n - 1)
        assert esperado in respuesta.inner_text(timeout=60_000)


def test_lee_un_pdf(pagina):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    pdf = PdfWriter()
    hoja = pdf.add_blank_page(300, 200)
    fuente = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    hoja[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): fuente})}
    )
    contenido = DecodedStreamObject()
    contenido.set_data(b"BT /F1 12 Tf 20 100 Td (Contrato numero 77) Tj ET")
    hoja[NameObject("/Contents")] = contenido
    memoria = io.BytesIO()
    pdf.write(memoria)
    secciones = pagina.evaluate(
        """async (bytes) => {
            const { leer } = await import(new URL("motor/lectores.js", document.baseURI));
            return leer("a.pdf", new Uint8Array(bytes));
        }""",
        list(memoria.getvalue()),
    )
    assert secciones == [{"texto": "Contrato numero 77", "ubicacion": "pág. 1"}]
