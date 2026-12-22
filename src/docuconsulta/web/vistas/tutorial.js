import { html, useState } from "../vendor/preact-htm.js";
import { Boton, Icono, usarApp } from "../componentes.js";

export function Tutorial() {
  const { motor, colecciones, elegir, recargar, avisar, ir } = usarApp();
  const [avance, avanzar] = useState(null);
  const ejemplo = colecciones.find((c) => c.titulo.startsWith("Ejemplo"));
  const propia = colecciones.find((c) => !c.titulo.startsWith("Ejemplo"));

  const cargar = async () => {
    avanzar(0);
    try {
      const { id } = await motor.cargarEjemplo(avanzar);
      await recargar();
      elegir(id);
      avisar("Ejemplo cargado: 12 textos sobre salud pública");
    } catch (e) {
      avisar(e.message, "mal");
    }
    avanzar(null);
  };
  const preguntar = () => {
    if (ejemplo) elegir(ejemplo.id);
    ir("conversacion");
  };

  const pasos = [
    ["Carga el ejemplo", "Crea una colección con 12 textos breves sobre salud pública en Perú, lista para preguntar.",
      Boolean(ejemplo?.documentos),
      html`<${Boton} tipo=${ejemplo ? "" : "principal"} icono="biblioteca" ocupado=${avance !== null} onClick=${cargar}>${ejemplo ? "Volver a cargar" : "Cargar el ejemplo"}<//>`],
    ["Haz tu primera pregunta", "Prueba «¿Cuántos casos de dengue hubo en Loreto?» y después «¿Y cuántos fallecidos?». Entiende que sigues con el mismo tema.",
      Boolean(localStorage.getItem("pregunto")),
      html`<${Boton} icono="chat" disabled=${!ejemplo} onClick=${preguntar}>Ir a la conversación<//>`],
    ["Comprueba la respuesta", "Pulsa el número que acompaña a cada dato. Se abre la fuente con la frase marcada, para que confirmes que dice lo mismo."],
    ["Crea tu colección", "Ponle el nombre de un tema y arrastra tus archivos. Si vuelves a subir uno con el mismo nombre, reemplaza al anterior.",
      Boolean(propia?.documentos),
      html`<${Boton} icono="subir" onClick=${() => ir("biblioteca")}>Abrir la biblioteca<//>`],
    ["Mide la calidad", "Si conoces la respuesta de varias preguntas, compara qué forma de búsqueda encuentra mejor tus documentos. Es opcional.",
      undefined,
      html`<${Boton} icono="medir" disabled=${!ejemplo} onClick=${() => { elegir(ejemplo.id); ir("evaluacion"); }}>Evaluar el ejemplo<//>`],
  ];

  return html`
    <header class="titular aparecer"><div><h1>Tutorial</h1><p>Cinco pasos para aprender a usar DocuConsulta.</p></div></header>
    <ol class="recorrido">
      ${pasos.map(([titulo, texto, hecho, accion], i) => html`
        <li class=${`aparecer ${hecho ? "hecho" : ""}`} style=${`--i:${i + 1}`}>
          <span class="numero">${hecho ? html`<${Icono} n="bien" />` : i + 1}</span>
          <div><h2>${titulo}</h2><p>${texto}</p>${accion}</div>
        </li>
      `)}
    </ol>
  `;
}
