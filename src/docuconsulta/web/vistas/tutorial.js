import { html } from "../vendor/preact-htm.js";
import { Boton, Icono, usarApp } from "../componentes.js";

export function Tutorial() {
  const { colecciones, elegir, ir } = usarApp();
  const lista = colecciones.find((c) => c.incluida === "epidemiologia") ?? colecciones[0];
  const propia = colecciones.find((c) => !c.incluida && c.documentos);
  const abrir = (vista) => {
    if (lista) elegir(lista.id);
    ir(vista);
  };

  const pasos = [
    ["Mira las colecciones incluidas", "Cada colección reúne documentos de un tema. El sistema ya trae varias para que practiques sin subir nada.",
      colecciones.length > 0,
      html`<${Boton} icono="biblioteca" onClick=${() => ir("biblioteca")}>Abrir la biblioteca<//>`],
    ["Haz tu primera pregunta", "En «Epidemiología», prueba «¿Cuántos casos de dengue hubo en Loreto?» y después «¿Y cuántos fallecidos?». Entiende que sigues con el mismo tema.",
      Boolean(localStorage.getItem("pregunto")),
      html`<${Boton} icono="chat" disabled=${!lista} onClick=${() => abrir("conversacion")}>Ir a la conversación<//>`],
    ["Comprueba la respuesta", "Pulsa el número que acompaña a cada dato. Se abre la fuente con la frase marcada, para que confirmes que dice lo mismo."],
    ["Crea tu colección", "Ponle el nombre de un tema y arrastra tus archivos. Si vuelves a subir uno con el mismo nombre, reemplaza al anterior.",
      Boolean(propia),
      html`<${Boton} icono="subir" onClick=${() => ir("biblioteca")}>Abrir la biblioteca<//>`],
    ["Mide la calidad", "Si conoces la respuesta de varias preguntas, compara qué forma de búsqueda encuentra mejor tus documentos. Es opcional.",
      undefined,
      html`<${Boton} icono="medir" disabled=${!lista} onClick=${() => abrir("evaluacion")}>Ir a la evaluación<//>`],
    ["Recupera lo que elimines", "Las colecciones eliminadas van a la papelera de la biblioteca. Desde ahí puedes restaurarlas o borrarlas para siempre.",
      undefined,
      html`<${Boton} icono="borrar" onClick=${() => ir("biblioteca/papelera")}>Ver la papelera<//>`],
  ];

  return html`
    <header class="titular aparecer"><div><h1>Tutorial</h1><p>Seis pasos para aprender a usar DocuConsulta.</p></div></header>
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
