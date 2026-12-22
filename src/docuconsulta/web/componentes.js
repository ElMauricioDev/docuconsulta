import {
  createContext,
  html,
  useContext,
  useEffect,
  useRef,
  useState,
} from "./vendor/preact-htm.js";
import { tokenizar } from "./motor/bm25.js";
import { oraciones } from "./motor/fragmentador.js";

export const Contexto = createContext();
export const usarApp = () => useContext(Contexto);

export const NOMBRES = {
  reordenada: ["Híbrida con reordenamiento", "La más precisa. Combina significado y palabras, y revisa los candidatos."],
  hibrida: ["Híbrida", "Combina significado y palabras exactas."],
  vectorial: ["Por significado", "Encuentra ideas parecidas aunque cambien las palabras."],
  lexica: ["Por palabras", "Para códigos, siglas y nombres exactos."],
  expansion: ["Expansión de consulta", "Reformula la pregunta. Tarda más."],
  hyde: ["HyDE", "Busca con una respuesta hipotética. Tarda más."],
};

const TRAZOS = {
  inicio: "M4 11 12 4l8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z",
  chat: "M5 5h14a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-7l-5 4v-4H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z",
  biblioteca: "M5 4h3v16H5zM10.500 4h3v16h-3zM16 5l3-.8L22 19l-3 .8z",
  medir: "M4 20h16M7 20v-6M12 20V8M17 20V4",
  tutorial: "M12 5 2.500 9.500 12 14l9.500-4.500zM6 11.500V17c3.500 2.500 8.500 2.500 12 0v-5.500",
  ayuda: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.500 9.500a2.500 2.500 0 1 1 3.600 2.200c-.8.4-1.100.9-1.100 1.800M12 16.800v.1",
  enviar: "M5 12h13M12 5.500 18.500 12 12 18.500",
  subir: "M12 16V5M7 9.500 12 4.500l5 5M5 19.500h14",
  borrar: "M5 7h14M10 7V4.500h4V7M7 7l1 13h8l1-13M10.500 11v5M13.500 11v5",
  mas: "M12 5v14M5 12h14",
  restaurar: "M4 9h10a5.500 5.500 0 0 1 0 11H9M4 9l4.500-4.500M4 9l4.500 4.500",
  atras: "M19 12H6M11.500 6 5.500 12l6 6",
  abajo: "M6 9.500 12 15.500l6-6",
  bien: "M5 12.500 10 17.500 19.500 7",
  mal: "M7 7l10 10M17 7 7 17",
  sol: "M12 16.500a4.500 4.500 0 1 0 0-9 4.500 4.500 0 0 0 0 9zM12 2.500v2M12 19.500v2M2.500 12h2M19.500 12h2M5.300 5.300l1.400 1.400M17.300 17.300l1.400 1.400M5.300 18.700l1.400-1.400M17.300 6.700l1.400-1.400",
  luna: "M20 14.500A8.500 8.500 0 0 1 9.500 4a8.500 8.500 0 1 0 10.500 10.500z",
  nuevo: "M4 12a8 8 0 1 1 2.500 5.800M4 20v-4.500h4.500",
  ajustes: "M4 7h9M17 7h3M4 17h3M11 17h9M15 9.500a2.500 2.500 0 1 0 0-5 2.500 2.500 0 0 0 0 5zM9 19.500a2.500 2.500 0 1 0 0-5 2.500 2.500 0 0 0 0 5z",
  candado: "M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 0 1 7 0v3",
};

export const Icono = ({ n }) => html`
  <svg class="icono" viewBox="0 0 24 24" aria-hidden="true"><path d=${TRAZOS[n]} /></svg>
`;

export function Boton({ icono, tipo = "", ocupado, children, ...resto }) {
  return html`
    <button type="button" class=${`boton ${tipo}`} disabled=${ocupado || resto.disabled} ...${resto}>
      ${ocupado ? html`<span class="giro" />` : icono && html`<${Icono} n=${icono} />`}
      ${children && html`<span>${children}</span>`}
    </button>
  `;
}

/** Separa el texto en partes y convierte [1] o [1, 2] en botones que abren la fuente. */
export function TextoConCitas({ texto, total, alCitar }) {
  return texto.split(/(\[\d+(?:\s*,\s*\d+)*\])/).map((parte) => {
    if (!/^\[\d/.test(parte)) return parte;
    return parte
      .match(/\d+/g)
      .map(Number)
      .map((n) =>
        n >= 1 && n <= total
          ? html`<button
              type="button"
              class="cita"
              aria-label=${`Ver la fuente ${n}`}
              onClick=${() => alCitar(n)}
            >
              ${n}
            </button>`
          : `[${n}]`,
      );
  });
}

/** Oración del fragmento que más se parece a la respuesta: es la que se marca. */
export function oracionCitada(fragmento, respuesta) {
  const buscadas = new Set(tokenizar(respuesta));
  let mejor = null;
  let maximo = 0;
  for (const oracion of oraciones(fragmento)) {
    const tokens = new Set(tokenizar(oracion));
    const comunes = [...tokens].filter((t) => buscadas.has(t)).length;
    const puntaje = comunes / Math.sqrt(tokens.size || 1);
    if (puntaje > maximo) [mejor, maximo] = [oracion, puntaje];
  }
  return mejor;
}

export function TextoMarcado({ texto, marca }) {
  const limpio = texto.replace(/^#+ /gm, "");
  const i = marca ? limpio.indexOf(marca) : -1;
  if (i < 0) return limpio;
  return html`${limpio.slice(0, i)}<mark>${marca}</mark>${limpio.slice(i + marca.length)}`;
}

export function Selector({ etiqueta = "Colección" }) {
  const { colecciones, elegida, elegir } = usarApp();
  if (!colecciones.length) return null;
  return html`
    <label class="selector">
      <span>${etiqueta}</span>
      <select value=${elegida?.id} onChange=${(e) => elegir(e.target.value)}>
        ${colecciones.map((c) => html`<option value=${c.id}>${c.titulo}</option>`)}
      </select>
      <${Icono} n="abajo" />
    </label>
  `;
}

export function Vacio({ titulo, children, acciones }) {
  return html`
    <div class="vacio aparecer">
      <div class="hojas" aria-hidden="true"><i /><i /><i /></div>
      <h2>${titulo}</h2>
      <p>${children}</p>
      <div class="acciones">${acciones}</div>
    </div>
  `;
}

export const Preparando = () => html`
  <div class="vacio">
    <span class="giro" />
    <h2>Preparando tus colecciones</h2>
    <p>Solo ocurre la primera vez.</p>
  </div>
`;

export function Confirmar({ titulo, children, accion, alConfirmar, alCerrar }) {
  const dialogo = useRef();
  const [ocupado, ocupar] = useState(false);
  useEffect(() => dialogo.current.showModal(), []);
  const confirmar = async () => {
    ocupar(true);
    await alConfirmar();
    alCerrar();
  };
  return html`
    <dialog ref=${dialogo} onClose=${alCerrar} aria-labelledby="titulo-dialogo">
      <h2 id="titulo-dialogo">${titulo}</h2>
      <p>${children}</p>
      <div class="acciones">
        <${Boton} onClick=${() => dialogo.current.close()}>Cancelar<//>
        <${Boton} tipo="peligro" ocupado=${ocupado} onClick=${confirmar}>${accion}<//>
      </div>
    </dialog>
  `;
}

const escaparLinea = (texto) =>
  texto.split(/(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/).map((p) => {
    if (p.startsWith("**")) return html`<strong>${p.slice(2, -2)}</strong>`;
    if (p.startsWith("`")) return html`<code>${p.slice(1, -1)}</code>`;
    const enlace = p.match(/^\[(.+)\]\((.+)\)$/);
    return enlace ? html`<a href=${enlace[2]} target="_blank" rel="noopener">${enlace[1]}</a>` : p;
  });

/** Markdown básico para la documentación propia: párrafos, listas y tablas. */
export function Markdown({ texto }) {
  return texto.trim().split(/\n\n+/).map((bloque) => {
    const lineas = bloque.split("\n");
    if (lineas[0].startsWith("|")) {
      const [cabeza, , ...filas] = lineas.map((l) => l.slice(1, -1).split("|").map((c) => c.trim()));
      return html`<div class="tabla"><table>
        <thead><tr>${cabeza.map((c) => html`<th>${escaparLinea(c)}</th>`)}</tr></thead>
        <tbody>${filas.map((f) => html`<tr>${f.map((c) => html`<td>${escaparLinea(c)}</td>`)}</tr>`)}</tbody>
      </table></div>`;
    }
    if (/^(-|\d+\.) /.test(lineas[0])) {
      const Lista = lineas[0].startsWith("-") ? "ul" : "ol";
      return html`<${Lista}>${lineas.map((l) => html`<li>${escaparLinea(l.replace(/^(-|\d+\.) /, ""))}</li>`)}<//>`;
    }
    return html`<p>${escaparLinea(bloque)}</p>`;
  });
}
