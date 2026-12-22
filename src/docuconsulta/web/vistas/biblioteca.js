import { html, useEffect, useRef, useState } from "../vendor/preact-htm.js";
import { Boton, Confirmar, Icono, usarApp } from "../componentes.js";

const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
const extension = (nombre) => nombre.split(".").pop().toLowerCase();

function Coleccion({ abrir }) {
  const { motor, elegida, recargar, avisar, ir } = usarApp();
  const [documentos, ponerDocumentos] = useState(null);
  const [cola, ponerCola] = useState([]);
  const [encima, ponerEncima] = useState(false);
  const [borrar, pedirBorrar] = useState(null);
  const entrada = useRef();
  const ocupado = cola.some((c) => c.estado === "leyendo" || c.estado === "espera");

  const actualizar = async () => {
    try {
      ponerDocumentos(await motor.documentos(elegida.id));
      await recargar();
    } catch (e) {
      avisar(e.message, "mal");
    }
  };
  useEffect(() => void actualizar(), [elegida.id]);

  const subir = async (archivos) => {
    const lista = [...archivos];
    if (!lista.length || ocupado) return;
    let estado = lista.map((a) => ({ nombre: a.name, estado: "espera" }));
    const marcar = (i, cambio) => ponerCola((estado = estado.with(i, { ...estado[i], ...cambio })));
    ponerCola(estado);
    for (const [i, archivo] of lista.entries()) {
      marcar(i, { estado: "leyendo" });
      try {
        const r = await motor.subir(elegida.id, archivo);
        const detalle = {
          agregado: plural(r.documento.fragmentos, "fragmento", "fragmentos"),
          actualizado: "Reemplaza la versión anterior",
          duplicado: `Ya estaba como ${r.documento.nombre}`,
        }[r.estado];
        marcar(i, { estado: "bien", detalle });
      } catch (e) {
        marcar(i, { estado: "mal", detalle: e.message });
      }
    }
    await actualizar();
  };

  return html`
    <header class="titular aparecer">
      <${Boton} icono="atras" tipo="suave" aria-label="Volver a la biblioteca" onClick=${() => abrir(false)} />
      <div>
        <h1>${elegida.titulo}</h1>
        <p>${plural(elegida.documentos, "documento", "documentos")}, ${plural(elegida.fragmentos, "fragmento", "fragmentos")}</p>
      </div>
      <${Boton} tipo="principal" icono="chat" disabled=${!elegida.documentos} onClick=${() => ir("conversacion")}>Preguntar<//>
    </header>
    <div
      class=${`soltar aparecer ${encima ? "encima" : ""} ${ocupado ? "ocupado" : ""}`}
      style="--i:1"
      onDragOver=${(e) => { e.preventDefault(); ponerEncima(true); }}
      onDragLeave=${(e) => { if (!e.currentTarget.contains(e.relatedTarget)) ponerEncima(false); }}
      onDrop=${(e) => { e.preventDefault(); ponerEncima(false); subir(e.dataTransfer.files); }}
    >
      <div class="hojas" aria-hidden="true"><i /><i /><i /></div>
      <h2>${encima ? "Suéltalos aquí" : "Arrastra tus archivos"}</h2>
      <p>PDF, Word, Excel, CSV, HTML, Markdown o texto</p>
      <${Boton} icono="subir" ocupado=${ocupado} onClick=${() => entrada.current.click()}>Elegir archivos<//>
      <input ref=${entrada} type="file" multiple hidden accept=${motor.formatos.map((f) => `.${f}`).join()} onChange=${(e) => { subir(e.target.files); e.target.value = ""; }} />
    </div>
    ${cola.length > 0 && html`
      <ul class="cola" aria-live="polite">
        ${cola.map((c, i) => html`
          <li key=${i} class=${`aparecer ${c.estado}`}>
            ${c.estado === "leyendo" ? html`<span class="giro" />` : c.estado === "espera" ? html`<span class="punto" />` : html`<${Icono} n=${c.estado} />`}
            <strong>${c.nombre}</strong><span>${c.detalle ?? (c.estado === "leyendo" ? "Leyendo" : "En espera")}</span>
          </li>
        `)}
      </ul>
    `}
    <ul class="documentos">
      ${documentos?.map((d, i) => html`
        <li key=${d.id} class="aparecer" style=${`--i:${Math.min(i, 12)}`}>
          <span class="tipo" data-tipo=${extension(d.nombre)}>${extension(d.nombre)}</span>
          <span class="nombre">${d.nombre}<small>${plural(d.fragmentos, "fragmento", "fragmentos")}</small></span>
          <${Boton} icono="borrar" tipo="suave" aria-label=${`Eliminar ${d.nombre}`} onClick=${() => pedirBorrar(d)} />
        </li>
      `)}
    </ul>
    ${borrar && html`
      <${Confirmar}
        titulo="¿Eliminar este documento?"
        accion="Eliminar"
        alCerrar=${() => pedirBorrar(null)}
        alConfirmar=${async () => {
          try {
            await motor.eliminarDocumento(elegida.id, borrar.id);
            avisar("Documento eliminado");
          } catch (e) { avisar(e.message, "mal"); }
          await actualizar();
        }}
      >«${borrar.nombre}» dejará de aparecer en las respuestas. El archivo original no se toca.<//>
    `}
  `;
}

const FECHA = new Intl.DateTimeFormat("es", { dateStyle: "long", timeStyle: "short" });

function Papelera({ actualizarTotal }) {
  const { motor, colecciones, elegir, recargar, avisar, ir } = usarApp();
  const [lista, ponerLista] = useState(null);
  const [borrar, pedirBorrar] = useState(null);

  const actualizar = async () => {
    const nueva = await motor.papelera();
    ponerLista(nueva);
    actualizarTotal(nueva.length);
  };
  const intentar = async (accion) => {
    try {
      await accion();
    } catch (e) {
      avisar(e.message, "mal");
    }
    await recargar();
  };
  useEffect(() => void actualizar().catch((e) => avisar(e.message, "mal")), [colecciones]);

  const restaurar = (c) =>
    intentar(async () => {
      const { id, titulo } = await motor.restaurarColeccion(c.id);
      elegir(id);
      avisar(`«${titulo}» volvió a la biblioteca`);
    });

  return html`
    <header class="titular aparecer">
      <${Boton} icono="atras" tipo="suave" aria-label="Volver a la biblioteca" onClick=${() => ir("biblioteca")} />
      <div>
        <h1>Papelera</h1>
        <p>Las colecciones se quedan aquí hasta que las restaures o las borres para siempre.</p>
      </div>
      ${lista?.length > 0 && html`<${Boton} icono="borrar" onClick=${() => pedirBorrar("todo")}>Vaciar papelera<//>`}
    </header>
    <ul class="documentos">
      ${lista?.map((c, i) => html`
        <li key=${c.id} class="aparecer" style=${`--i:${Math.min(i, 12)}`}>
          <span class="nombre">${c.titulo}<small>${plural(c.documentos, "documento", "documentos")}. Eliminada el ${FECHA.format(new Date(c.eliminada))}</small></span>
          <${Boton} icono="restaurar" aria-label=${`Restaurar ${c.titulo}`} onClick=${() => restaurar(c)}>Restaurar<//>
          <${Boton} icono="borrar" tipo="suave" aria-label=${`Borrar ${c.titulo} para siempre`} onClick=${() => pedirBorrar(c)} />
        </li>
      `)}
    </ul>
    ${lista?.length === 0 && html`<p class="nota aparecer" style="--i:1">La papelera está vacía.</p>`}
    ${borrar && html`
      <${Confirmar}
        titulo=${borrar === "todo" ? "¿Vaciar la papelera?" : `¿Borrar «${borrar.titulo}» para siempre?`}
        accion="Borrar para siempre"
        alCerrar=${() => pedirBorrar(null)}
        alConfirmar=${() => intentar(() => borrar === "todo" ? motor.vaciarPapelera() : motor.borrarDefinitivamente(borrar.id))}
      >${borrar === "todo" ? `Se borrarán ${plural(lista.length, "colección", "colecciones")} con sus documentos.` : `Se borrarán sus ${plural(borrar.documentos, "documento", "documentos")} de DocuConsulta.`} No se puede deshacer. Tus archivos originales no se tocan.<//>
    `}
  `;
}

export function Biblioteca() {
  const { motor, catalogo, preparando, colecciones, elegida, elegir, recargar, avisar, ir } = usarApp();
  const [abierta, abrir] = useState(false);
  const [titulo, escribir] = useState("");
  const [enPapelera, contar] = useState(0);
  const [ruta, cambiarRuta] = useState(location.hash);
  const [reponiendo, reponer] = useState(false);

  useEffect(() => {
    const seguir = () => cambiarRuta(location.hash);
    addEventListener("hashchange", seguir);
    return () => removeEventListener("hashchange", seguir);
  }, []);
  useEffect(() => void motor.papelera().then((p) => contar(p.length), () => {}), [colecciones]);

  if (ruta.endsWith("/papelera")) return html`<${Papelera} actualizarTotal=${contar} />`;
  if (abierta && elegida) return html`<${Coleccion} key=${elegida.id} abrir=${abrir} />`;

  const intentar = async (accion) => {
    try {
      await accion();
    } catch (e) {
      avisar(e.message, "mal");
    }
    await recargar();
  };
  const crear = (e) => {
    e.preventDefault();
    return intentar(async () => {
      const { id } = await motor.crearColeccion(titulo);
      await recargar();
      elegir(id);
      escribir("");
      abrir(true);
    });
  };
  const eliminar = (c) =>
    intentar(async () => {
      await motor.eliminarColeccion(c.id);
      avisar(`«${c.titulo}» está en la papelera`, "bien", {
        nombre: "Deshacer",
        hacer: () => intentar(() => motor.restaurarColeccion(c.id)),
      });
    });
  const faltan = catalogo.filter((d) => !colecciones.some((c) => c.incluida === d.carpeta || c.titulo === d.titulo));

  return html`
    <header class="titular aparecer">
      <div>
        <h1>Biblioteca</h1>
        <p>Cada colección reúne documentos de un tema. Las preguntas buscan en una colección a la vez.</p>
      </div>
      <${Boton} icono="borrar" onClick=${() => ir("biblioteca/papelera")}>Papelera${enPapelera > 0 && ` (${enPapelera})`}<//>
    </header>
    <form class="crear aparecer" style="--i:1" onSubmit=${crear}>
      <input aria-label="Nombre de la nueva colección" placeholder="Nombre de la nueva colección" maxlength="100" value=${titulo} onInput=${(e) => escribir(e.target.value)} />
      <button class="boton principal" disabled=${!titulo.trim()}><${Icono} n="mas" /><span>Crear</span></button>
    </form>
    <ul class="colecciones">
      ${colecciones.map((c, i) => html`
        <li key=${c.id} class="aparecer" style=${`--i:${i + 2};--color:var(--c${i % 5})`}>
          <button type="button" class="tarjeta" onClick=${() => { elegir(c.id); abrir(true); }}>
            <span class="hojas" aria-hidden="true"><i /><i /><i /></span>
            <strong>${c.titulo}</strong>
            <span>${c.documentos ? plural(c.documentos, "documento", "documentos") : "Vacía"}</span>
          </button>
          <${Boton} icono="borrar" tipo="suave" aria-label=${`Mover ${c.titulo} a la papelera`} onClick=${() => eliminar(c)} />
        </li>
      `)}
    </ul>
    ${preparando && html`<p class="nota"><span class="giro" />Agregando las colecciones incluidas. Solo ocurre la primera vez.</p>`}
    ${!preparando && faltan.length > 0 && html`
      <div class="reponer aparecer" style="--i:3">
        <p>Colecciones incluidas que ya no tienes: ${faltan.map((d) => d.titulo).join(", ")}.</p>
        <${Boton} icono="restaurar" ocupado=${reponiendo} onClick=${async () => { reponer(true); await intentar(() => motor.reponerIncluidas()); reponer(false); }}>Recuperarlas<//>
      </div>`}
  `;
}
