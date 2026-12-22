// Motor sin servidor: lee, guarda y busca en el equipo de quien visita la página.

import * as almacen from "./almacen.js";
import { IndiceBM25 } from "./bm25.js";
import { fusionar, leerCasos, puntuarOrden, resumirTiempos } from "./calculos.js";
import { dividir, oraciones } from "./fragmentador.js";
import { LECTORES, leer } from "./lectores.js";
import { temaEnCurso } from "./memoria.js";

const EJEMPLO = "Ejemplo: Epidemiología";
const CANDIDATOS = 20;
const LOTE = 8;

const resultado = (fragmento, puntaje) => ({ fragmento, puntaje });
const coseno = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);

async function huella(datos) {
  const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", datos));
  return Array.from(hash.slice(0, 8), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** Comunica la página con el modelo de búsqueda, que corre en un hilo aparte. */
class Modelo {
  estado = "sin-cargar";
  #pendientes = new Map();
  #siguiente = 0;
  #trabajador;

  constructor(avisar) {
    this.avisar = avisar;
  }

  #iniciar() {
    if (this.#trabajador) return;
    this.#trabajador = new Worker(new URL("./trabajador.js", import.meta.url), { type: "module" });
    this.#trabajador.onmessage = ({ data }) => {
      if (data.tipo === "avance") return this.avisar({ estado: "cargando", ...data });
      const { ok, falla } = this.#pendientes.get(data.id);
      this.#pendientes.delete(data.id);
      if (data.tipo === "error") return falla(new Error(data.mensaje));
      ok(data.vectores);
    };
    this.#trabajador.onerror = () => {
      this.#pendientes.forEach(({ falla }) => falla(new Error("El modelo no pudo iniciar.")));
      this.#pendientes.clear();
      this.#trabajador = undefined;
    };
  }

  #cambiar(estado) {
    this.estado = estado;
    this.avisar({ estado });
  }

  async codificar(textos, consulta) {
    this.#iniciar();
    if (this.estado !== "listo") this.#cambiar("cargando");
    const id = this.#siguiente++;
    const prefijo = consulta ? "query: " : "passage: ";
    try {
      const vectores = await new Promise((ok, falla) => {
        this.#pendientes.set(id, { ok, falla });
        this.#trabajador.postMessage({ id, textos: textos.map((t) => prefijo + t) });
      });
      if (this.estado !== "listo") this.#cambiar("listo");
      return vectores;
    } catch (e) {
      this.#cambiar("fallo");
      throw e;
    }
  }
}

export class MotorNavegador {
  tipo = "navegador";
  estrategias = ["hibrida", "vectorial", "lexica"];
  formatos = Object.keys(LECTORES);
  #cache = new Map();
  #preparando = new Map();

  constructor(avisarModelo = () => {}) {
    this.modelo = new Modelo(avisarModelo);
  }

  async colecciones() {
    const [colecciones, documentos] = await Promise.all([
      almacen.listar("colecciones"),
      almacen.listar("documentos"),
    ]);
    return colecciones
      .map((c) => {
        const suyos = documentos.filter((d) => d.coleccion === c.id);
        const fragmentos = suyos.reduce((n, d) => n + d.fragmentos, 0);
        return { ...c, documentos: suyos.length, fragmentos };
      })
      .sort((a, b) => a.titulo.localeCompare(b.titulo));
  }

  async crearColeccion(titulo) {
    titulo = titulo.trim().replace(/\s+/g, " ").slice(0, 100);
    if (!titulo) throw new Error("La colección necesita un nombre.");
    const existentes = await almacen.listar("colecciones");
    if (existentes.some((c) => c.titulo === titulo)) {
      throw new Error(`Ya existe la colección «${titulo}».`);
    }
    const nueva = { id: crypto.randomUUID(), titulo };
    await almacen.guardar("colecciones", [nueva]);
    return nueva;
  }

  async eliminarColeccion(id) {
    await almacen.borrarColeccion(id);
    this.#cache.delete(id);
  }

  async documentos(coleccion) {
    const docs = await almacen.listar("documentos", coleccion);
    return docs.sort((a, b) => a.nombre.localeCompare(b.nombre));
  }

  async subir(coleccion, archivo) {
    const datos = new Uint8Array(await archivo.arrayBuffer());
    const id = await huella(datos);
    const docs = await this.documentos(coleccion);
    const igual = docs.find((d) => d.id === id);
    if (igual) return { documento: igual, estado: "duplicado" };

    const secciones = await leer(archivo.name, datos);
    const fragmentos = secciones
      .flatMap((s) => dividir(s.texto).map((texto) => ({ texto, ubicacion: s.ubicacion })))
      .map((f, i) => ({
        ...f,
        id: `${id}:${i}`,
        coleccion,
        doc_id: id,
        documento: archivo.name,
        posicion: i,
        vector: null,
      }));
    const documento = { id, coleccion, nombre: archivo.name, fragmentos: fragmentos.length };
    const anteriores = docs.filter((d) => d.nombre === archivo.name).map((d) => d.id);
    await almacen.reemplazarDocumento(documento, fragmentos, anteriores);
    this.#cache.delete(coleccion);
    return { documento, estado: anteriores.length ? "actualizado" : "agregado" };
  }

  async eliminarDocumento(coleccion, id) {
    await almacen.borrarDocumento(coleccion, id);
    this.#cache.delete(coleccion);
  }

  async cargarEjemplo(avance = () => {}) {
    const lista = await almacen.listar("colecciones");
    const destino = lista.find((c) => c.titulo === EJEMPLO) ?? (await this.crearColeccion(EJEMPLO));
    const casos = leerCasos(await this.preguntasEjemplo());
    const nombres = [...new Set(casos.flatMap((c) => [...c.esperados]))];
    for (const [i, nombre] of nombres.entries()) {
      const r = await fetch(`recursos/epidemiologia/${nombre}`);
      if (!r.ok) throw new Error("No se pudo descargar el ejemplo.");
      await this.subir(destino.id, new File([await r.blob()], nombre));
      avance((i + 1) / nombres.length);
    }
    return destino;
  }

  async preguntasEjemplo() {
    return (await fetch("recursos/epidemiologia-preguntas.csv")).text();
  }

  async #indice(coleccion) {
    if (!this.#cache.has(coleccion)) {
      const fragmentos = await almacen.listar("fragmentos", coleccion);
      const bm25 = new IndiceBM25(fragmentos.map((f) => f.texto));
      this.#cache.set(coleccion, { fragmentos, bm25 });
    }
    return this.#cache.get(coleccion);
  }

  /** Carga el modelo y calcula los vectores que falten. Hasta entonces se busca por palabras. */
  prepararVectores(coleccion, avance = () => {}) {
    const enCurso = this.#preparando.get(coleccion);
    if (enCurso) return enCurso;
    const tarea = this.#calcularVectores(coleccion, avance).finally(() =>
      this.#preparando.delete(coleccion),
    );
    this.#preparando.set(coleccion, tarea);
    return tarea;
  }

  async #calcularVectores(coleccion, avance) {
    const { fragmentos } = await this.#indice(coleccion);
    const faltan = fragmentos.filter((f) => !f.vector);
    // Aunque no falte ninguno, el modelo debe estar cargado para entender las preguntas.
    if (!faltan.length && fragmentos.length && this.modelo.estado !== "listo") {
      await this.modelo.codificar(["inicio"], true);
    }
    for (let i = 0; i < faltan.length; i += LOTE) {
      const lote = faltan.slice(i, i + LOTE);
      const vectores = await this.modelo.codificar(lote.map((f) => f.texto), false);
      // Si el documento se borró mientras tanto, no se debe volver a guardar.
      if (this.#cache.get(coleccion)?.fragmentos !== fragmentos) {
        return this.#calcularVectores(coleccion, avance);
      }
      lote.forEach((f, j) => (f.vector = vectores[j]));
      await almacen.guardar("fragmentos", lote);
      avance(Math.min(1, (i + LOTE) / faltan.length));
    }
  }

  async buscar(coleccion, consulta, estrategia, k) {
    const { fragmentos, bm25 } = await this.#indice(coleccion);
    const n = Math.max(k, CANDIDATOS);
    const lexica = () => bm25.buscar(consulta, n).map(([i, p]) => resultado(fragmentos[i], p));
    const completa = fragmentos.length > 0 && fragmentos.every((f) => f.vector);
    if (estrategia === "lexica" || !completa || this.modelo.estado !== "listo") {
      return lexica().slice(0, k);
    }
    const [vector] = await this.modelo.codificar([consulta], true);
    const vectorial = fragmentos
      .map((f) => resultado(f, coseno(vector, f.vector)))
      .sort((a, b) => b.puntaje - a.puntaje)
      .slice(0, n);
    if (estrategia === "vectorial") return vectorial.slice(0, k);
    return fusionar([vectorial, lexica()], k);
  }

  async *preguntar(coleccion, { pregunta, previas = [], estrategia = "hibrida", k = 5 }) {
    const tema = temaEnCurso(pregunta, previas);
    const completa = `${tema} ${pregunta}`.trim();
    const fuentes = await this.buscar(coleccion, completa, estrategia, k);
    if (!fuentes.length) {
      yield {
        texto: "No encontré información sobre eso en los documentos de la colección.",
        fuentes: [],
        citadas: [],
      };
      return;
    }
    yield { ...(await this.#extraer(tema ? [pregunta, completa] : [pregunta], fuentes)), fuentes };
  }

  /** Elige las oraciones más cercanas a la pregunta. No redacta: cita lo que dice el documento. */
  async #extraer(consultas, fuentes) {
    const candidatas = fuentes
      .slice(0, 3)
      .flatMap(({ fragmento }, i) => {
        const titulo = fragmento.texto.split("\n", 1)[0].replace(/^#+ /, "").slice(0, 120);
        return oraciones(fragmento.texto).map((o) => ({ o, titulo, n: i + 1 }));
      })
      .slice(0, 24);
    if (!candidatas.length) {
      return { texto: "El fragmento más relacionado es este [1].", citadas: [1] };
    }
    const textos = candidatas.map((c) => c.o);
    const puntos = new Array(textos.length).fill(0);
    if (this.modelo.estado === "listo") {
      const preguntas = await this.modelo.codificar(consultas, true);
      // Con su título, una frase corta como «12 fallecidos» conserva el tema.
      const contexto = candidatas.map((c) => `${c.titulo}. ${c.o}`);
      const vectores = await this.modelo.codificar(contexto, false);
      preguntas.forEach((p) => vectores.forEach((v, i) => (puntos[i] += coseno(p, v))));
    } else {
      const indice = new IndiceBM25(textos);
      consultas.forEach((q) => indice.buscar(q, textos.length).forEach(([i, p]) => (puntos[i] += p)));
    }
    // A igualdad de parecido se prefiere el fragmento mejor ubicado en la búsqueda.
    const mejor = candidatas
      .map((c, i) => ({ ...c, p: puntos[i] * (1 - 0.01 * (c.n - 1)) }))
      .sort((a, b) => b.p - a.p)[0];
    return { texto: `«${mejor.o}» [${mejor.n}]`, citadas: [mejor.n] };
  }

  async evaluar(coleccion, csv, estrategias, k, avance = () => {}) {
    const casos = leerCasos(csv);
    const nombres = new Set((await this.documentos(coleccion)).map((d) => d.nombre));
    const ausentes = [...new Set(casos.flatMap((c) => [...c.esperados]))].filter((n) => !nombres.has(n));
    if (ausentes.length) throw new Error(`La colección no contiene: ${ausentes.join(", ")}.`);
    if (estrategias.some((e) => e !== "lexica")) await this.prepararVectores(coleccion);
    const tabla = [];
    let hechos = 0;
    for (const estrategia of estrategias) {
      const puntos = [];
      const tiempos = [];
      for (const { pregunta, esperados } of casos) {
        const inicio = performance.now();
        const r = await this.buscar(coleccion, pregunta, estrategia, k);
        tiempos.push(performance.now() - inicio);
        puntos.push(puntuarOrden(r.map((x) => x.fragmento.documento), esperados));
        avance(++hechos / (casos.length * estrategias.length));
      }
      const media = (m) => puntos.reduce((a, p) => a + p[m], 0) / puntos.length;
      const t = resumirTiempos(tiempos);
      tabla.push({
        estrategia,
        recall: media("recall"),
        mrr: media("mrr"),
        ndcg: media("ndcg"),
        latencia_ms: t.media,
        latencia_p95_ms: t.p95,
      });
    }
    return tabla;
  }
}
