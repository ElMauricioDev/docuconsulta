// Motor que usa la API del programa instalado en el equipo.

async function pedir(ruta, opciones = {}) {
  let r;
  try {
    r = await fetch(`api/${ruta}`, opciones);
  } catch {
    throw new Error("El sistema no responde. Comprueba que la ventana de DocuConsulta siga abierta.");
  }
  if (r.ok) return r;
  const { detail } = await r.json().catch(() => ({}));
  throw new Error(typeof detail === "string" ? detail : "La solicitud no es válida.");
}

const json = (cuerpo) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(cuerpo),
});

export class MotorServidor {
  tipo = "servidor";
  estrategias = ["reordenada", "hibrida", "vectorial", "lexica", "expansion", "hyde"];
  formatos = ["pdf", "docx", "xlsx", "csv", "html", "htm", "md", "txt"];

  colecciones = async () => (await pedir("colecciones")).json();
  crearColeccion = async (titulo) => (await pedir("colecciones", json({ titulo }))).json();
  eliminarColeccion = (id) => pedir(`colecciones/${id}`, { method: "DELETE" });
  documentos = async (id) => (await pedir(`colecciones/${id}/documentos`)).json();
  eliminarDocumento = (id, doc) =>
    pedir(`colecciones/${id}/documentos/${doc}`, { method: "DELETE" });
  reponerIncluidas = () => pedir("incluidas", { method: "POST" });
  papelera = async () => (await pedir("papelera")).json();
  vaciarPapelera = () => pedir("papelera", { method: "DELETE" });
  restaurarColeccion = async (id) =>
    (await pedir(`papelera/${id}/restaurar`, { method: "POST" })).json();
  borrarDefinitivamente = (id) => pedir(`papelera/${id}`, { method: "DELETE" });
  /** Las colecciones incluidas se instalan en segundo plano la primera vez. */
  preparando = async () => (await (await pedir("salud")).json()).preparando;
  prepararVectores = async () => {};

  async subir(id, archivo) {
    const cuerpo = new FormData();
    cuerpo.append("archivo", archivo);
    return (await pedir(`colecciones/${id}/documentos`, { method: "POST", body: cuerpo })).json();
  }

  /** Lee una respuesta por líneas JSON y entrega cada avance. */
  async *preguntar(id, { pregunta, previas = [], estrategia, k }) {
    const historial = previas.map((contenido) => ({ rol: "user", contenido }));
    const r = await pedir(
      `colecciones/${id}/preguntar/flujo`,
      json({ consulta: pregunta, historial, estrategia, k }),
    );
    const lector = r.body.pipeThrough(new TextDecoderStream()).getReader();
    let pendiente = "";
    let fuentes = [];
    for (;;) {
      const { done, value } = await lector.read();
      if (done) return;
      const lineas = (pendiente + value).split("\n");
      pendiente = lineas.pop();
      for (const linea of lineas) {
        const parte = JSON.parse(linea);
        if (parte.error) throw new Error(parte.error);
        fuentes = parte.fuentes ?? fuentes;
        yield { ...parte, fuentes };
      }
    }
  }

  async evaluar(id, csv, estrategias, k) {
    return (await pedir(`colecciones/${id}/evaluar`, json({ csv, estrategias, k }))).json();
  }

  async juzgar(id, pregunta, referencia) {
    return (await pedir(`colecciones/${id}/juzgar`, json({ pregunta, referencia }))).json();
  }
}
