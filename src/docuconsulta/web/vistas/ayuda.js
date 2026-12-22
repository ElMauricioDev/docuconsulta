import { html, useEffect, useMemo, useState } from "../vendor/preact-htm.js";
import { Markdown } from "../componentes.js";
import { tokenizar } from "../motor/bm25.js";

/** Separa la documentación en secciones según sus encabezados «##». */
export const secciones = (texto) =>
  texto.split(/^## /m).slice(1).map((s) => {
    const fin = s.indexOf("\n");
    return { titulo: s.slice(0, fin).trim(), contenido: s.slice(fin) };
  });

export function Ayuda() {
  const [lista, ponerLista] = useState([]);
  const [filtro, filtrar] = useState("");
  useEffect(() => {
    fetch("recursos/documentacion.md").then((r) => r.text()).then((t) => ponerLista(secciones(t)));
  }, []);
  const visibles = useMemo(() => {
    const buscadas = tokenizar(filtro);
    return lista.filter((s) => {
      const texto = tokenizar(`${s.titulo} ${s.contenido}`).join(" ");
      return buscadas.every((b) => texto.includes(b));
    });
  }, [lista, filtro]);
  return html`
    <header class="titular aparecer">
      <div><h1>Documentación</h1><p>Cómo funciona cada parte y qué hacer si algo falla.</p></div>
      <input type="search" class="filtro" aria-label="Buscar en la documentación" placeholder="Buscar en la documentación" value=${filtro} onInput=${(e) => filtrar(e.target.value)} />
    </header>
    <div class="acordeon">
      ${visibles.map((s, i) => html`
        <details key=${s.titulo} class="aparecer" style=${`--i:${i + 1}`} open=${filtro ? true : i === 0}>
          <summary>${s.titulo}</summary>
          <div><${Markdown} texto=${s.contenido} /></div>
        </details>
      `)}
      ${lista.length > 0 && !visibles.length && html`<p class="nota">Nada coincide con «${filtro}». Prueba con otra palabra.</p>`}
    </div>
  `;
}
