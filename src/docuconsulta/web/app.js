import { html, render, useCallback, useEffect, useRef, useState } from "./vendor/preact-htm.js";
import { Contexto, Icono } from "./componentes.js";
import { MotorNavegador } from "./motor/navegador.js";
import { MotorServidor } from "./motor/servidor.js";
import { Ayuda } from "./vistas/ayuda.js";
import { Biblioteca } from "./vistas/biblioteca.js";
import { Conversacion } from "./vistas/conversacion.js";
import { Evaluacion } from "./vistas/evaluacion.js";
import { Inicio } from "./vistas/inicio.js";
import { Tutorial } from "./vistas/tutorial.js";

const VISTAS = [
  ["inicio", "Inicio", "inicio", Inicio],
  ["conversacion", "Conversación", "chat", Conversacion],
  ["biblioteca", "Biblioteca", "biblioteca", Biblioteca],
  ["evaluacion", "Evaluación", "medir", Evaluacion],
  ["tutorial", "Tutorial", "tutorial", Tutorial],
  ["documentacion", "Documentación", "ayuda", Ayuda],
];

const rutaActual = () => {
  const id = location.hash.slice(2).split("/")[0];
  return VISTAS.some(([v]) => v === id) ? id : "inicio";
};

/** Con el programa instalado se usa su API; en la página pública, el propio navegador. */
async function elegirMotor(avisarModelo) {
  if (location.hostname.endsWith(".github.io")) return new MotorNavegador(avisarModelo);
  try {
    const r = await fetch("api/salud");
    if (r.ok && (await r.json()).sistema === "docuconsulta") return new MotorServidor();
  } catch {
    // Sin API: es la versión en línea.
  }
  return new MotorNavegador(avisarModelo);
}

function EstadoMotor({ motor, modelo }) {
  if (motor.tipo === "servidor") {
    return html`<p class="estado"><${Icono} n="candado" /> Todo se procesa en tu equipo</p>`;
  }
  const porcentaje = modelo.total ? Math.round((100 * modelo.listo) / modelo.total) : 0;
  const texto = {
    "sin-cargar": "Tus documentos no salen de este navegador",
    cargando: porcentaje < 100 ? `Descargando el buscador: ${porcentaje} %` : "Preparando el buscador",
    listo: "Búsqueda por significado lista",
    fallo: "Sin buscador: se usan las palabras exactas",
  }[modelo.estado];
  return html`
    <div class="estado" role="status">
      <${Icono} n=${modelo.estado === "listo" ? "bien" : "candado"} /> ${texto}
      ${modelo.estado === "cargando" && html`<progress max="100" value=${porcentaje} />`}
    </div>
  `;
}

function Aplicacion() {
  const [motor, ponerMotor] = useState(null);
  const [vista, ponerVista] = useState(rutaActual);
  const [colecciones, ponerColecciones] = useState([]);
  const [idElegida, ponerElegida] = useState(localStorage.getItem("coleccion"));
  const [modelo, ponerModelo] = useState({ estado: "sin-cargar" });
  const [avisos, ponerAvisos] = useState([]);
  const [catalogo, ponerCatalogo] = useState([]);
  const [preparando, ponerPreparando] = useState(true);
  const [tema, ponerTema] = useState(document.documentElement.dataset.tema);
  const conversaciones = useRef(new Map());
  const principal = useRef();

  const quitarAviso = (id) => ponerAvisos((a) => a.filter((x) => x.id !== id));
  const avisar = useCallback((texto, tipo = "bien", accion = null) => {
    const id = crypto.randomUUID();
    ponerAvisos((a) => [...a.slice(-2), { id, texto, tipo, accion }]);
    setTimeout(() => quitarAviso(id), tipo === "mal" || accion ? 8000 : 3500);
  }, []);

  useEffect(() => {
    elegirMotor((m) => ponerModelo((previo) => ({ ...previo, ...m }))).then(ponerMotor);
    const cambiar = () => {
      const aplicar = () => ponerVista(rutaActual());
      const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (document.startViewTransition && !quieto) document.startViewTransition(aplicar);
      else aplicar();
      principal.current?.scrollTo(0, 0);
    };
    addEventListener("hashchange", cambiar);
    return () => removeEventListener("hashchange", cambiar);
  }, []);

  const elegida = colecciones.find((c) => c.id === idElegida) ?? colecciones[0];

  const elegir = useCallback((id) => {
    localStorage.setItem("coleccion", id);
    ponerElegida(id);
  }, []);

  const recargar = useCallback(async () => {
    try {
      ponerColecciones(await motor.colecciones());
    } catch (e) {
      avisar(e.message, "mal");
    }
  }, [motor]);

  useEffect(() => {
    if (!motor) return;
    fetch("recursos/colecciones.json").then((r) => r.json()).then(ponerCatalogo, () => {});
    let vigente = true;
    (async () => {
      let falta = true;
      while (vigente && falta) {
        falta = (await motor.preparando?.().catch(() => false)) ?? false;
        await recargar();
        ponerPreparando(falta);
        if (falta) await new Promise((r) => setTimeout(r, 1200));
      }
    })();
    return () => (vigente = false);
  }, [motor]);

  // El modelo pesa: solo se descarga al entrar en una sección que busca.
  const necesitaBuscar = vista === "conversacion" || vista === "evaluacion";
  useEffect(() => {
    if (!motor || !necesitaBuscar || !elegida?.fragmentos) return;
    motor.prepararVectores(elegida.id).catch(() => {});
  }, [motor, necesitaBuscar, elegida?.id, elegida?.fragmentos]);

  const alternarTema = () => {
    const nuevo = tema === "oscuro" ? "claro" : "oscuro";
    localStorage.setItem("tema", nuevo);
    document.documentElement.dataset.tema = nuevo;
    ponerTema(nuevo);
  };

  if (!motor) return html`<div class="cargando"><span class="giro" /></div>`;

  const ir = (id) => (location.hash = `/${id}`);
  const indice = VISTAS.findIndex(([v]) => v === vista);
  const Vista = VISTAS[indice][3];
  const app = {
    motor, modelo, catalogo, preparando, colecciones, elegida, elegir, recargar, avisar, ir,
    conversaciones: conversaciones.current,
  };
  return html`
    <${Contexto.Provider} value=${app}>
      <aside>
        <a class="marca" href="#/inicio"><img src="icono.svg" alt="" width="34" height="34" />DocuConsulta</a>
        <nav aria-label="Secciones" style=${`--activa:${indice}`}>
          ${VISTAS.map(
            ([id, nombre, icono]) => html`
              <a href=${`#/${id}`} aria-current=${id === vista ? "page" : undefined}>
                <${Icono} n=${icono} /><span>${nombre}</span>
              </a>
            `,
          )}
        </nav>
        <${EstadoMotor} motor=${motor} modelo=${modelo} />
        <button class="tema" type="button" onClick=${alternarTema} aria-label="Cambiar entre tema claro y oscuro">
          <${Icono} n=${tema === "oscuro" ? "sol" : "luna"} /><span>Tema ${tema === "oscuro" ? "claro" : "oscuro"}</span>
        </button>
      </aside>
      <main ref=${principal}><${Vista} key=${vista} /></main>
      <div class="avisos" role="status" aria-live="polite">
        ${avisos.map(
          (a) => html`<p key=${a.id} class=${`aviso ${a.tipo}`}><${Icono} n=${a.tipo} /><span>${a.texto}</span>${a.accion && html`<button type="button" onClick=${() => { quitarAviso(a.id); a.accion.hacer(); }}>${a.accion.nombre}</button>`}</p>`,
        )}
      </div>
    <//>
  `;
}

render(html`<${Aplicacion} />`, document.getElementById("app"));
