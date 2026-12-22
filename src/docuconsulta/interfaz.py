"""Interfaz web con Gradio."""

import re
from functools import wraps
from pathlib import Path

import gradio as gr
import matplotlib
import pandas as pd
from fastapi import FastAPI

from docuconsulta.api import crear_api
from docuconsulta.asistente import Asistente
from docuconsulta.cargadores import CARGADORES
from docuconsulta.errores import ErrorAplicacion
from docuconsulta.evaluacion import DIMENSIONES, Metricas, comparar, juzgar, leer_casos
from docuconsulta.tipos import Estrategia, Mensaje, Resultado

matplotlib.use("Agg")

ESTRATEGIAS = [
    ("Híbrida con reordenamiento (recomendada)", Estrategia.REORDENADA),
    ("Híbrida", Estrategia.HIBRIDA),
    ("Vectorial (significado)", Estrategia.VECTORIAL),
    ("Léxica (palabras exactas)", Estrategia.LEXICA),
    ("Expansión de consulta (más lenta)", Estrategia.EXPANSION),
    ("HyDE (más lenta)", Estrategia.HYDE),
]
RECURSOS = Path(__file__).parent / "recursos"
EJEMPLO = "Ejemplo: Epidemiología"

_COLUMNAS_COLECCIONES = ["Colección", "Documentos", "Fragmentos"]
_COLUMNAS_DOCS = ["Documento", "Fragmentos"]
_COLUMNAS_EVAL = ["Estrategia", "Recall", "MRR", "nDCG", "Media (ms)", "p95 (ms)"]
_COLUMNAS_JUEZ = ["Dimensión", "Puntaje (1-5)"]
_CSS = "#fuentes pre, #fuentes pre code { white-space: pre-wrap; overflow-wrap: anywhere; }"
_BIENVENIDA = (
    "### ¿Qué quieres saber?\nElige una colección y escribe tu pregunta.\n\n"
    "¿Aún no tienes documentos? Abre **Tutorial** y carga el ejemplo."
)
_SIN_FUENTES = "Las fuentes de la última respuesta aparecerán aquí."


def _avisar(funcion):
    """Muestra los errores previstos como avisos y deja la pantalla como estaba.

    Con ``gr.Error`` los controles quedarían tapados hasta cerrar el mensaje.
    """

    @wraps(funcion)
    def envoltura(*args, **kwargs):
        try:
            return funcion(*args, **kwargs)
        except ErrorAplicacion as e:
            gr.Warning(str(e), title="Aviso")
            return gr.skip()

    return envoltura


def _exigir(coleccion: str | None) -> str:
    if not coleccion:
        raise ErrorAplicacion("Primero crea o elige una colección.")
    return coleccion


def formatear_fuentes(fuentes: list[Resultado], citadas: list[int]) -> str:
    """Lista de fuentes; el texto va como bloque de código para no interpretar su contenido."""
    if not fuentes:
        return _SIN_FUENTES
    bloques = []
    for i, r in enumerate(fuentes, 1):
        f = r.fragmento
        lugar = f", {f.ubicacion}" if f.ubicacion else ""
        marca = " · citada" if i in citadas else ""
        extracto = " ".join(f.texto.split()).replace("`", "'")
        extracto = extracto[:300] + ("…" if len(extracto) > 300 else "")
        nombre = f"{f.documento}{lugar}".replace("`", "'")
        bloques.append(f"**[{i}]** `{nombre}`{marca}\n```text\n{extracto}\n```")
    return "\n\n".join(bloques)


def graficar(tabla: list[Metricas]):
    """Calidad y latencia en paneles separados, porque sus escalas no son comparables."""
    from matplotlib.figure import Figure

    figura = Figure(figsize=(10, 0.55 * len(tabla) + 1.6), layout="constrained")
    ejes = figura.subplots(1, 2, sharey=True)
    nombres = [m.estrategia for m in tabla]
    paneles = (
        ([m.mrr for m in tabla], "MRR (más es mejor)", "#2563eb", "{:.2f}"),
        (
            [m.latencia_ms for m in tabla],
            "Latencia media en ms (menos es mejor)",
            "#64748b",
            "{:.3g}",
        ),
    )
    for eje, (valores, titulo, color, formato) in zip(ejes, paneles, strict=True):
        barras = eje.barh(nombres, valores, color=color, height=0.6)
        eje.bar_label(barras, [formato.format(v) for v in valores], padding=4)
        eje.set_title(titulo, loc="left", fontsize=11)
        eje.set_xlim(0, max([*valores, 0.01]) * 1.15)
        eje.spines[["top", "right", "bottom"]].set_visible(False)
        eje.tick_params(left=False, bottom=False, labelbottom=False)
    ejes[0].invert_yaxis()
    return figura


def secciones(markdown: str) -> list[tuple[str, str]]:
    """Separa un documento en pares (título, contenido) según sus encabezados ``##``."""
    partes = re.split(r"^## (.+)$", markdown, flags=re.MULTILINE)[1:]
    return [(t.strip(), c.strip()) for t, c in zip(partes[::2], partes[1::2], strict=True)]


def crear_interfaz(asistente: Asistente) -> gr.Blocks:
    almacen = asistente.almacen

    def opciones(elegida: str | None = None):
        lista = [(c.titulo, c.id) for c in almacen.colecciones()]
        ids = [id_ for _, id_ in lista]
        valor = elegida if elegida in ids else (ids[0] if ids else None)
        return gr.Dropdown(choices=lista, value=valor)

    def ver_colecciones():
        filas = [
            (c.titulo, len(almacen.documentos(c.id)), c.fragmentos) for c in almacen.colecciones()
        ]
        return pd.DataFrame(filas, columns=_COLUMNAS_COLECCIONES)

    @_avisar
    def cargar_ejemplo(progreso=gr.Progress()):  # noqa: B008
        existente = next((c for c in almacen.colecciones() if c.titulo == EJEMPLO), None)
        destino = existente or almacen.crear_coleccion(EJEMPLO)
        rutas = sorted((RECURSOS / "epidemiologia").glob("*.md"))
        for i, ruta in enumerate(rutas):
            progreso(i / len(rutas), desc=ruta.name)
            almacen.agregar(destino.id, ruta.name, ruta.read_bytes())
        return opciones(destino.id), gr.Tabs(selected="conversacion")

    @_avisar
    def ver_documentos(coleccion):
        docs = almacen.documentos(coleccion) if coleccion else []
        filas = pd.DataFrame([(d.nombre, d.fragmentos) for d in docs], columns=_COLUMNAS_DOCS)
        return filas, gr.Dropdown(choices=[(d.nombre, d.id) for d in docs], value=None)

    @_avisar
    def crear(titulo):
        nueva = almacen.crear_coleccion(titulo)
        return opciones(nueva.id), ""

    @_avisar
    def eliminar_coleccion(coleccion, confirmado):
        _exigir(coleccion)
        if not confirmado:
            raise ErrorAplicacion("Marca la casilla de confirmación para eliminar la colección.")
        almacen.eliminar_coleccion(coleccion)
        return opciones(), False

    @_avisar
    def subir(coleccion, rutas, progreso=gr.Progress()):  # noqa: B008
        _exigir(coleccion)
        if not rutas:
            raise ErrorAplicacion("Elige al menos un archivo.")
        lineas = []
        for i, ruta in enumerate(map(Path, rutas)):
            progreso(i / len(rutas), desc=ruta.name)
            try:
                r = almacen.agregar(coleccion, ruta.name, ruta.read_bytes())
                detalle = f"{r.estado}, {r.documento.fragmentos} fragmentos"
                if r.estado == "duplicado":
                    detalle = f"omitido, mismo contenido que {r.documento.nombre}"
                lineas.append(f"✓ {ruta.name}: {detalle}")
            except ErrorAplicacion as e:
                lineas.append(f"✗ {e}")
        return "\n".join(lineas), None

    @_avisar
    def eliminar_documento(coleccion, documento):
        _exigir(coleccion)
        if not documento:
            raise ErrorAplicacion("Elige el documento que quieres eliminar.")
        almacen.eliminar_documento(coleccion, documento)
        return "Documento eliminado."

    def conversar(coleccion, pregunta, historial, estrategia, k):
        previos = [Mensaje(m["role"], m["content"]) for m in historial]
        base = [*historial, {"role": "user", "content": pregunta}]
        try:
            _exigir(coleccion)
            if not pregunta.strip():
                raise ErrorAplicacion("Escribe una pregunta.")
            yield "", base, historial, "Buscando en los documentos…"
            for r in asistente.transmitir(coleccion, pregunta, previos, estrategia, int(k)):
                actual = [*base, {"role": "assistant", "content": r.texto}]
                yield "", actual, actual, formatear_fuentes(r.fuentes, r.citadas)
        except ErrorAplicacion as e:
            # Se devuelve la pregunta al cuadro de texto para poder reintentar.
            gr.Warning(str(e), title="Aviso")
            yield pregunta, historial, historial, _SIN_FUENTES

    @_avisar
    def evaluar_busqueda(coleccion, archivo, estrategias, k, progreso=gr.Progress()):  # noqa: B008
        _exigir(coleccion)
        if not archivo or not estrategias:
            raise ErrorAplicacion("Elige un CSV y al menos una estrategia.")
        try:
            texto = Path(archivo).read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as e:
            raise ErrorAplicacion("El CSV debe estar guardado en UTF-8.") from e
        tabla = comparar(asistente, coleccion, leer_casos(texto), estrategias, int(k), progreso)
        filas = [
            (m.estrategia, m.recall, m.mrr, m.ndcg, m.latencia_ms, m.latencia_p95_ms) for m in tabla
        ]
        return pd.DataFrame(filas, columns=_COLUMNAS_EVAL), graficar(tabla)

    @_avisar
    def evaluar_respuesta(coleccion, pregunta, referencia, estrategia):
        _exigir(coleccion)
        if not pregunta.strip():
            raise ErrorAplicacion("Escribe una pregunta.")
        r = asistente.preguntar(coleccion, pregunta, None, estrategia)
        puntajes = juzgar(asistente, pregunta, r, referencia)
        filas = [(d.capitalize(), puntajes[d]) for d in DIMENSIONES]
        return r.texto, pd.DataFrame(filas, columns=_COLUMNAS_JUEZ)

    with gr.Blocks(title="DocuConsulta", analytics_enabled=False) as demo:
        gr.Markdown(
            "# DocuConsulta\nPregunta a tus propios documentos y comprueba de dónde sale cada "
            "respuesta. Si es tu primera vez, empieza por **Tutorial**."
        )
        coleccion = gr.Dropdown(
            label="Colección", info="Las preguntas solo buscan en esta colección", interactive=True
        )

        with gr.Tabs() as pestanas:
            with gr.Tab("Conversación", id="conversacion"), gr.Row():
                with gr.Column(scale=3):
                    chat = gr.Chatbot(label="Conversación", height=460, placeholder=_BIENVENIDA)
                    memoria = gr.State([])
                    with gr.Row():
                        pregunta = gr.Textbox(
                            label="Pregunta",
                            show_label=False,
                            placeholder="Escribe tu pregunta",
                            scale=5,
                        )
                        enviar = gr.Button("Enviar", variant="primary", scale=1, min_width=90)
                    limpiar = gr.Button("Nueva conversación", size="sm")
                with gr.Column(scale=2):
                    gr.Markdown("### Fuentes")
                    fuentes = gr.Markdown(_SIN_FUENTES, elem_id="fuentes")
                    with gr.Accordion("Opciones de búsqueda", open=False):
                        estrategia = gr.Dropdown(
                            ESTRATEGIAS, value=Estrategia.REORDENADA, label="Forma de búsqueda"
                        )
                        k = gr.Slider(1, 10, value=5, step=1, label="Fragmentos por respuesta")

            with gr.Tab("Colecciones", id="colecciones"), gr.Row():
                with gr.Column():
                    titulo = gr.Textbox(label="Nueva colección", placeholder="Nombre")
                    boton_crear = gr.Button("Crear", variant="primary")
                with gr.Column():
                    tabla_colecciones = gr.Dataframe(
                        headers=_COLUMNAS_COLECCIONES, label="Tus colecciones", interactive=False
                    )
                    with gr.Accordion("Eliminar la colección elegida arriba", open=False):
                        confirmar = gr.Checkbox(
                            label="Entiendo que se borrarán todos sus documentos"
                        )
                        boton_eliminar = gr.Button("Eliminar colección", variant="stop")

            with gr.Tab("Documentos", id="documentos"), gr.Row():
                with gr.Column():
                    archivos = gr.File(
                        label="Archivos", file_count="multiple", file_types=list(CARGADORES)
                    )
                    boton_subir = gr.Button("Agregar a la colección", variant="primary")
                    informe = gr.Textbox(label="Resultado", lines=4, interactive=False)
                with gr.Column():
                    tabla_docs = gr.Dataframe(
                        headers=_COLUMNAS_DOCS,
                        label="Documentos de la colección",
                        interactive=False,
                    )
                    documento = gr.Dropdown(label="Documento por eliminar", interactive=True)
                    boton_quitar = gr.Button("Eliminar documento")

            with gr.Tab("Evaluación", id="evaluacion"), gr.Tabs():
                with gr.Tab("Comparar búsquedas"):
                    gr.Markdown(
                        "Mide qué forma de búsqueda encuentra mejor tus documentos. Necesitas un "
                        "CSV con las columnas `pregunta` y `documento` (el nombre del archivo que "
                        "contiene la respuesta)."
                    )
                    with gr.Row():
                        with gr.Column():
                            csv_casos = gr.File(label="Preguntas (CSV)", file_types=[".csv"])
                            boton_ejemplo = gr.Button("Usar preguntas de ejemplo", size="sm")
                        with gr.Column():
                            elegidas = gr.CheckboxGroup(
                                ESTRATEGIAS,
                                value=[
                                    Estrategia.REORDENADA,
                                    Estrategia.HIBRIDA,
                                    Estrategia.VECTORIAL,
                                    Estrategia.LEXICA,
                                ],
                                label="Formas de búsqueda",
                            )
                            k_eval = gr.Slider(
                                1, 10, value=5, step=1, label="Fragmentos recuperados"
                            )
                            boton_comparar = gr.Button("Comparar", variant="primary")
                    tabla_eval = gr.Dataframe(
                        headers=_COLUMNAS_EVAL, label="Resultados", interactive=False
                    )
                    grafica = gr.Plot(show_label=False)
                with gr.Tab("Puntuar una respuesta"), gr.Row():
                    with gr.Column():
                        p_juez = gr.Textbox(label="Pregunta")
                        ref_juez = gr.Textbox(label="Respuesta correcta (opcional)", lines=3)
                        boton_juez = gr.Button("Responder y puntuar", variant="primary")
                    with gr.Column():
                        r_juez = gr.Textbox(label="Respuesta generada", lines=5, interactive=False)
                        t_juez = gr.Dataframe(
                            headers=_COLUMNAS_JUEZ, label="Puntajes orientativos", interactive=False
                        )

            with gr.Tab("Tutorial", id="tutorial"):
                boton_tutorial = gr.Button("Cargar el ejemplo y empezar", variant="primary")
                gr.Markdown((RECURSOS / "tutorial.md").read_text(encoding="utf-8"))

            with gr.Tab("Documentación", id="documentacion"):
                texto = (RECURSOS / "documentacion.md").read_text(encoding="utf-8")
                for i, (nombre, contenido) in enumerate(secciones(texto)):
                    with gr.Accordion(nombre, open=i == 0):
                        gr.Markdown(contenido)

        vista_docs = {"fn": ver_documentos, "inputs": coleccion, "outputs": [tabla_docs, documento]}
        vista_colecciones = {"fn": ver_colecciones, "outputs": tabla_colecciones}

        def reiniciar():
            return [], [], _SIN_FUENTES

        demo.load(opciones, coleccion, coleccion).then(**vista_docs).then(**vista_colecciones)
        # Cambiar de colección también reinicia la conversación: su contexto ya no aplica.
        coleccion.change(**vista_docs).then(reiniciar, None, [chat, memoria, fuentes])

        gr.on(
            [enviar.click, pregunta.submit],
            conversar,
            [coleccion, pregunta, memoria, estrategia, k],
            [pregunta, chat, memoria, fuentes],
        )
        limpiar.click(reiniciar, None, [chat, memoria, fuentes])

        gr.on([boton_crear.click, titulo.submit], crear, titulo, [coleccion, titulo]).then(
            **vista_colecciones
        )
        boton_eliminar.click(
            eliminar_coleccion, [coleccion, confirmar], [coleccion, confirmar]
        ).then(**vista_colecciones)
        boton_subir.click(subir, [coleccion, archivos], [informe, archivos]).then(
            **vista_docs
        ).then(**vista_colecciones)
        boton_quitar.click(eliminar_documento, [coleccion, documento], informe).then(
            **vista_docs
        ).then(**vista_colecciones)
        boton_tutorial.click(cargar_ejemplo, None, [coleccion, pestanas]).then(**vista_docs).then(
            **vista_colecciones
        )

        boton_ejemplo.click(lambda: str(RECURSOS / "epidemiologia-preguntas.csv"), None, csv_casos)
        boton_comparar.click(
            evaluar_busqueda, [coleccion, csv_casos, elegidas, k_eval], [tabla_eval, grafica]
        )
        boton_juez.click(
            evaluar_respuesta, [coleccion, p_juez, ref_juez, estrategia], [r_juez, t_juez]
        )
    return demo


def crear_app(asistente: Asistente) -> FastAPI:
    """API REST e interfaz web en un mismo servidor."""
    return gr.mount_gradio_app(
        crear_api(asistente),
        crear_interfaz(asistente),
        path="/",
        footer_links=["settings"],
        css=_CSS,
        allowed_paths=[str(RECURSOS)],
        run_history=False,
        theme=gr.themes.Soft(
            # Fuentes del sistema, para no pedirlas a servidores externos.
            primary_hue="blue",
            font=["system-ui", "sans-serif"],
            font_mono=["Consolas", "monospace"],
        ),
        max_file_size=asistente.config.max_mb_archivo * 1024 * 1024,
    )
