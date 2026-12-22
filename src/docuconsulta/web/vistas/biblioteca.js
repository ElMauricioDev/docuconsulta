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

export function Biblioteca() {
  const { motor, colecciones, elegida, elegir, recargar, avisar } = usarApp();
  const [abierta, abrir] = useState(false);
  const [titulo, escribir] = useState("");
  const [borrar, pedirBorrar] = useState(null);

  if (abierta && elegida) return html`<${Coleccion} key=${elegida.id} abrir=${abrir} />`;

  const crear = async (e) => {
    e.preventDefault();
    try {
      const { id } = await motor.crearColeccion(titulo);
      await recargar();
      elegir(id);
      escribir("");
      abrir(true);
    } catch (error) {
      avisar(error.message, "mal");
    }
  };

  return html`
    <header class="titular aparecer">
      <div>
        <h1>Biblioteca</h1>
        <p>Cada colección reúne documentos de un tema. Las preguntas buscan en una colección a la vez.</p>
      </div>
    </header>
    <form class="crear aparecer" style="--i:1" onSubmit=${crear}>
      <input aria-label="Nombre de la nueva colección" placeholder="Nombre de la nueva colección" maxlength="100" value=${titulo} onInput=${(e) => escribir(e.target.value)} />
      <button class="boton principal" disabled=${!titulo.trim()}><${Icono} n="mas" /><span>Crear</span></button>
    </form>
    <ul class="colecciones">
      ${colecciones.map((c, i) => html`
        <li key=${c.id} class="aparecer" style=${`--i:${i + 2}`}>
          <button type="button" class="tarjeta" onClick=${() => { elegir(c.id); abrir(true); }}>
            <span class="hojas" aria-hidden="true"><i /><i /><i /></span>
            <strong>${c.titulo}</strong>
            <span>${c.documentos ? plural(c.documentos, "documento", "documentos") : "Vacía"}</span>
          </button>
          <${Boton} icono="borrar" tipo="suave" aria-label=${`Eliminar la colección ${c.titulo}`} onClick=${() => pedirBorrar(c)} />
        </li>
      `)}
    </ul>
    ${!colecciones.length && html`<p class="nota aparecer" style="--i:2">Todavía no tienes colecciones. Crea la primera con el nombre de un tema, por ejemplo «Contratos 2026».</p>`}
    ${borrar && html`
      <${Confirmar}
        titulo=${`¿Eliminar «${borrar.titulo}»?`}
        accion="Eliminar colección"
        alCerrar=${() => pedirBorrar(null)}
        alConfirmar=${async () => {
          try {
            await motor.eliminarColeccion(borrar.id);
            avisar("Colección eliminada");
          } catch (e) { avisar(e.message, "mal"); }
          await recargar();
        }}
      >Se borrarán ${plural(borrar.documentos, "documento", "documentos")} de DocuConsulta. No se puede deshacer, aunque tus archivos originales no se tocan.<//>
    `}
  `;
}
