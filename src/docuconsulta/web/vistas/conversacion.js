import { html, useEffect, useRef, useState } from "../vendor/preact-htm.js";
import {
  Boton, Icono, NOMBRES, Selector, TextoConCitas, TextoMarcado, Vacio, oracionCitada, usarApp,
} from "../componentes.js";

const SUGERENCIAS = [
  "¿Cuántos casos de dengue hubo en Loreto?",
  "¿Cómo se trata a un niño con diarrea?",
  "¿Qué se usa si la cloroquina no funciona?",
];

function Fuentes({ mensaje, activa, activar }) {
  const lista = useRef();
  useEffect(() => {
    if (activa) lista.current?.querySelector(`[data-n="${activa}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [activa, mensaje]);
  if (!mensaje?.fuentes?.length) {
    return html`<p class="nota">Aquí verás los fragmentos en los que se basa cada respuesta.</p>`;
  }
  return html`
    <ol ref=${lista} class="fuentes">
      ${mensaje.fuentes.map(({ fragmento: f }, i) => {
        const n = i + 1;
        const citada = mensaje.citadas.includes(n);
        const abierta = activa === n;
        return html`
          <li key=${f.id} data-n=${n} class=${`aparecer ${citada ? "citada" : ""} ${abierta ? "abierta" : ""}`} style=${`--i:${i}`}>
            <button type="button" aria-expanded=${abierta} onClick=${() => activar(abierta ? null : n)}>
              <span class="cita">${n}</span>
              <span class="nombre">${f.documento}${f.ubicacion && html`<small>${f.ubicacion}</small>`}</span>
              ${citada && html`<small class="etiqueta">citada</small>`}
            </button>
            <p>
              <${TextoMarcado}
                key=${abierta}
                texto=${f.texto}
                marca=${citada && mensaje.completo && oracionCitada(f.texto, mensaje.texto)}
              />
            </p>
          </li>
        `;
      })}
    </ol>
  `;
}

export function Conversacion() {
  const { motor, modelo, elegida, conversaciones, avisar, ir } = usarApp();
  const [mensajes, ponerMensajes] = useState([]);
  const [texto, escribir] = useState("");
  const [ocupado, ocupar] = useState(false);
  const [mirando, mirar] = useState({ mensaje: null, fuente: null });
  const [opciones, ponerOpciones] = useState({ estrategia: motor.estrategias[0], k: 5 });
  const [ajustes, abrirAjustes] = useState(false);
  const hilo = useRef();
  const turno = useRef(0);

  useEffect(() => {
    // Una respuesta en curso de otra colección deja de mostrarse.
    turno.current++;
    ocupar(false);
    ponerMensajes(conversaciones.get(elegida?.id) ?? []);
    mirar({ mensaje: null, fuente: null });
    return () => void turno.current++;
  }, [elegida?.id]);

  useEffect(() => {
    hilo.current?.scrollTo({ top: hilo.current.scrollHeight, behavior: "smooth" });
  }, [mensajes]);

  if (!elegida?.documentos) {
    return html`<${Vacio}
      titulo=${elegida ? `«${elegida.titulo}» está vacía` : "Aún no hay documentos"}
      acciones=${html`
        <${Boton} tipo="principal" icono="subir" onClick=${() => ir("biblioteca")}>Subir documentos<//>
        <${Boton} icono="tutorial" onClick=${() => ir("tutorial")}>Ver el tutorial<//>
      `}
    >Sube tus archivos o carga el ejemplo del tutorial para empezar a preguntar.<//>`;
  }

  const guardar = (lista) => {
    conversaciones.set(elegida.id, lista);
    ponerMensajes(lista);
  };

  const preguntar = async (pregunta) => {
    pregunta = pregunta.trim();
    if (!pregunta || ocupado) return;
    const mio = ++turno.current;
    const previas = mensajes.filter((m) => m.rol === "persona").map((m) => m.texto);
    const base = [...mensajes, { rol: "persona", texto: pregunta }];
    escribir("");
    ocupar(true);
    mirar({ mensaje: null, fuente: null });
    ponerMensajes([...base, { rol: "sistema", texto: "", fuentes: [], citadas: [] }]);
    try {
      let ultimo;
      for await (const r of motor.preguntar(elegida.id, { pregunta, previas, ...opciones })) {
        if (mio !== turno.current) return;
        ultimo = { rol: "sistema", ...r };
        ponerMensajes([...base, ultimo]);
      }
      guardar([...base, { ...ultimo, completo: true }]);
      mirar({ mensaje: base.length, fuente: ultimo.citadas[0] ?? null });
      localStorage.setItem("pregunto", "1");
    } catch (e) {
      if (mio !== turno.current) return;
      ponerMensajes(mensajes);
      escribir(pregunta);
      avisar(e.message, "mal");
    } finally {
      if (mio === turno.current) ocupar(false);
    }
  };

  const ultima = mensajes.findLastIndex((m) => m.fuentes?.length);
  const indice = mirando.mensaje ?? ultima;
  const preparando = motor.tipo === "navegador" && modelo.estado === "cargando";
  const esEjemplo = elegida.titulo.startsWith("Ejemplo");

  return html`
    <div class="charla">
      <section class="panel-chat">
        <header class="barra">
          <${Selector} />
          <${Boton} icono="ajustes" tipo="suave" aria-label="Opciones de búsqueda" aria-expanded=${ajustes} onClick=${() => abrirAjustes(!ajustes)} />
          <${Boton} icono="nuevo" tipo="suave" aria-label="Empezar una conversación nueva" disabled=${!mensajes.length || ocupado} onClick=${() => guardar([])} />
        </header>
        <div class=${`desplegable ${ajustes ? "abierto" : ""}`} inert=${!ajustes}>
          <div>
            <label>Forma de búsqueda
              <select value=${opciones.estrategia} onChange=${(e) => ponerOpciones({ ...opciones, estrategia: e.target.value })}>
                ${motor.estrategias.map((e) => html`<option value=${e}>${NOMBRES[e][0]}</option>`)}
              </select>
              <small>${NOMBRES[opciones.estrategia][1]}</small>
            </label>
            <label>Fragmentos por respuesta: ${opciones.k}
              <input type="range" min="1" max="10" value=${opciones.k} onInput=${(e) => ponerOpciones({ ...opciones, k: +e.target.value })} />
              <small>Más fragmentos dan más contexto; menos, respuestas más centradas.</small>
            </label>
          </div>
        </div>
        <div ref=${hilo} class="hilo" aria-live="polite">
          ${!mensajes.length &&
          html`<div class="bienvenida aparecer">
            <h1>¿Qué quieres saber?</h1>
            <p>Busco en ${elegida.documentos} ${elegida.documentos === 1 ? "documento" : "documentos"} de «${elegida.titulo}».</p>
            ${esEjemplo && html`<div class="sugerencias">
              ${SUGERENCIAS.map((s, i) => html`<button type="button" class="aparecer" style=${`--i:${i + 1}`} onClick=${() => preguntar(s)}>${s}</button>`)}
            </div>`}
          </div>`}
          ${mensajes.map((m, i) =>
            m.rol === "persona"
              ? html`<p key=${i} class="mensaje persona">${m.texto}</p>`
              : html`<div key=${i} class=${`mensaje sistema ${m.completo ? "" : "escribiendo"}`}>
                  ${m.texto
                    ? html`<p><${TextoConCitas} texto=${m.texto} total=${m.fuentes.length} alCitar=${(n) => mirar({ mensaje: i, fuente: n })} /></p>`
                    : html`<p class="pensando">Buscando en tus documentos<span /><span /><span /></p>`}
                </div>`,
          )}
        </div>
        ${preparando && html`<p class="nota aparecer">Mientras se prepara la búsqueda por significado, uso las palabras exactas de tu pregunta.</p>`}
        <form class="redactor" onSubmit=${(e) => { e.preventDefault(); preguntar(texto); }}>
          <textarea
            rows="1"
            maxlength="2000"
            aria-label="Tu pregunta"
            placeholder="Escribe tu pregunta"
            value=${texto}
            onInput=${(e) => escribir(e.target.value)}
            onKeyDown=${(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); preguntar(texto); }
            }}
          />
          <button type="submit" class="boton principal" disabled=${ocupado || !texto.trim()} aria-label="Enviar">
            ${ocupado ? html`<span class="giro" />` : html`<${Icono} n="enviar" />`}
          </button>
        </form>
      </section>
      <section class="panel-fuentes" aria-label="Fuentes">
        <h2>Fuentes</h2>
        <${Fuentes} key=${indice} mensaje=${mensajes[indice]} activa=${mirando.fuente} activar=${(n) => mirar({ mensaje: indice, fuente: n })} />
      </section>
    </div>
  `;
}
