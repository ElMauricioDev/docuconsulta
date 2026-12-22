import { html, useState } from "../vendor/preact-htm.js";
import { Boton, Icono, NOMBRES, Selector, Vacio, usarApp } from "../componentes.js";

const METRICAS = [
  ["mrr", "Orden (MRR)", "Qué tan arriba aparece el documento correcto. 1 es siempre el primero."],
  ["recall", "Hallazgos (recall)", "Proporción de documentos correctos que se encontraron."],
];
const decimales = (n) => n.toLocaleString("es", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const milisegundos = (n) => `${n.toLocaleString("es", { maximumFractionDigits: n < 10 ? 1 : 0 })} ms`;

function Comparar() {
  const { motor, elegida, avisar } = usarApp();
  const [csv, ponerCsv] = useState(null);
  const [marcadas, marcar] = useState(motor.estrategias.filter((e) => !["expansion", "hyde"].includes(e)));
  const [avance, avanzar] = useState(null);
  const [tabla, ponerTabla] = useState(null);

  const medir = async () => {
    avanzar(0);
    ponerTabla(null);
    try {
      const orden = motor.estrategias.filter((e) => marcadas.includes(e));
      ponerTabla(await motor.evaluar(elegida.id, csv.texto, orden, 5, avanzar));
    } catch (e) {
      avisar(e.message, "mal");
    } finally {
      avanzar(null);
    }
  };

  const mejor = tabla && Math.max(...tabla.map((t) => t.mrr));
  return html`
    <div class="ficha aparecer" style="--i:1">
      <h2>1. Preguntas con respuesta conocida</h2>
      <p>Un CSV con las columnas <code>pregunta</code> y <code>documento</code>, el archivo que contiene la respuesta.</p>
      <div class="acciones">
        ${elegida.incluida && html`<${Boton} icono="bien" onClick=${async () => ponerCsv({ nombre: `Preguntas de ${elegida.titulo}`, texto: await (await fetch(`recursos/${elegida.incluida}-preguntas.csv`)).text() })}>Usar las incluidas<//>`}
        <label class="boton"><${Icono} n="subir" /><span>Subir CSV</span>
          <input type="file" accept=".csv" class="oculto" onChange=${async (e) => { const a = e.target.files[0]; if (a) ponerCsv({ nombre: a.name, texto: await a.text() }); e.target.value = ""; }} />
        </label>
        ${csv && html`<span class="etiqueta aparecer">${csv.nombre}</span>`}
      </div>
    </div>
    <div class="ficha aparecer" style="--i:2">
      <h2>2. Formas de búsqueda por comparar</h2>
      <div class="opciones">
        ${motor.estrategias.map((e) => html`
          <label title=${NOMBRES[e][1]}>
            <input type="checkbox" checked=${marcadas.includes(e)} onChange=${() => marcar(marcadas.includes(e) ? marcadas.filter((m) => m !== e) : [...marcadas, e])} />
            <span>${NOMBRES[e][0]}</span>
          </label>
        `)}
      </div>
      <${Boton} tipo="principal" icono="medir" ocupado=${avance !== null} disabled=${!csv || !marcadas.length || avance !== null} onClick=${medir}>
        ${avance === null ? "Comparar" : avance ? `Midiendo ${Math.round(avance * 100)} %` : "Midiendo"}
      <//>
    </div>
    ${tabla && html`
      <div class="graficas">
        ${METRICAS.map(([clave, nombre, ayuda], j) => html`
          <figure class="ficha aparecer" style=${`--i:${j}`}>
            <figcaption><strong>${nombre}</strong><small>${ayuda}</small></figcaption>
            ${tabla.map((t, i) => html`
              <div class=${`fila ${clave === "mrr" && t.mrr === mejor ? "mejor" : ""}`}>
                <span>${NOMBRES[t.estrategia][0]}${clave === "mrr" && t.mrr === mejor && html` <small class="etiqueta">mejor</small>`}</span>
                <span class="pista"><i style=${`--v:${t[clave]};--i:${i}`} /></span>
                <b>${decimales(t[clave])}</b>
              </div>
            `)}
          </figure>
        `)}
      </div>
      <div class="ficha tabla aparecer" style="--i:3"><table>
        <thead><tr><th>Forma de búsqueda</th><th>Recall</th><th>MRR</th><th>nDCG</th><th>Tiempo medio</th><th>p95</th></tr></thead>
        <tbody>${tabla.map((t) => html`<tr>
          <td>${NOMBRES[t.estrategia][0]}</td><td>${decimales(t.recall)}</td><td>${decimales(t.mrr)}</td><td>${decimales(t.ndcg)}</td>
          <td>${milisegundos(t.latencia_ms)}</td><td>${milisegundos(t.latencia_p95_ms)}</td>
        </tr>`)}</tbody>
      </table></div>
    `}
  `;
}

function Puntuar() {
  const { motor, elegida, avisar } = usarApp();
  const [datos, cambiar] = useState({ pregunta: "", referencia: "" });
  const [ocupado, ocupar] = useState(false);
  const [veredicto, ponerVeredicto] = useState(null);
  const puntuar = async (e) => {
    e.preventDefault();
    ocupar(true);
    ponerVeredicto(null);
    try {
      ponerVeredicto(await motor.juzgar(elegida.id, datos.pregunta, datos.referencia));
    } catch (error) {
      avisar(error.message, "mal");
    }
    ocupar(false);
  };
  return html`
    <form class="ficha aparecer" style="--i:1" onSubmit=${puntuar}>
      <p>El modelo responde y luego se evalúa a sí mismo. Úsalo como orientación.</p>
      <label>Pregunta<input required maxlength="2000" value=${datos.pregunta} onInput=${(e) => cambiar({ ...datos, pregunta: e.target.value })} /></label>
      <label>Respuesta correcta (opcional)<textarea rows="3" maxlength="5000" value=${datos.referencia} onInput=${(e) => cambiar({ ...datos, referencia: e.target.value })} /></label>
      <button class="boton principal" disabled=${ocupado || !datos.pregunta.trim()}>${ocupado && html`<span class="giro" />`}<span>Responder y puntuar</span></button>
    </form>
    ${veredicto && html`<div class="ficha aparecer">
      <p>${veredicto.texto}</p>
      ${Object.entries(veredicto.puntajes).map(([nombre, p], i) => html`
        <div class="fila"><span>${nombre[0].toUpperCase() + nombre.slice(1)}</span><span class="pista"><i style=${`--v:${p / 5};--i:${i}`} /></span><b>${p}/5</b></div>
      `)}
    </div>`}
  `;
}

export function Evaluacion() {
  const { motor, elegida, ir } = usarApp();
  const [pestana, cambiar] = useState("comparar");
  if (!elegida?.documentos) {
    return html`<${Vacio} titulo="Necesitas una colección con documentos" acciones=${html`<${Boton} tipo="principal" icono="biblioteca" onClick=${() => ir("biblioteca")}>Ir a la biblioteca<//>`}>
      La evaluación mide qué forma de búsqueda encuentra mejor tus documentos.
    <//>`;
  }
  return html`
    <header class="titular aparecer">
      <div><h1>Evaluación</h1><p>Mide qué forma de búsqueda funciona mejor con tus documentos.</p></div>
      <${Selector} />
    </header>
    ${motor.juzgar && html`<div class="segmentos" role="tablist" style=${`--activa:${pestana === "comparar" ? 0 : 1}`}>
      ${[["comparar", "Comparar búsquedas"], ["puntuar", "Puntuar una respuesta"]].map(([id, nombre]) => html`
        <button type="button" role="tab" aria-selected=${pestana === id} onClick=${() => cambiar(id)}>${nombre}</button>`)}
    </div>`}
    ${pestana === "comparar" ? html`<${Comparar} key=${elegida.id} />` : html`<${Puntuar} />`}
  `;
}
