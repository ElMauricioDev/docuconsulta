// Ejecuta el modelo de búsqueda fuera del hilo principal, para no congelar la página.

const BIBLIOTECA =
  "https://cdn.jsdelivr.net/npm/@huggingface/transformers@4.3.2/dist/transformers.min.js";
const MODELO = "Xenova/multilingual-e5-small";
const REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78";

let extractor;

function cargar() {
  extractor ??= (async () => {
    const { env, pipeline } = await import(BIBLIOTECA);
    env.allowLocalModels = false;
    const avance = {};
    return pipeline("feature-extraction", MODELO, {
      revision: REVISION,
      dtype: "int8",
      device: "wasm",
      progress_callback: (p) => {
        if (p.status !== "progress" || !p.total) return;
        avance[p.file] = [p.loaded, p.total];
        const [listo, total] = Object.values(avance).reduce(([a, b], [x, y]) => [a + x, b + y], [0, 0]);
        postMessage({ tipo: "avance", listo, total });
      },
    });
  })();
  extractor.catch(() => (extractor = undefined));
  return extractor;
}

onmessage = async ({ data: { id, textos } }) => {
  try {
    const modelo = await cargar();
    const vectores = [];
    // Uno a uno: agruparlos rellena los cortos y no resulta más rápido en WebAssembly.
    for (const texto of textos) {
      const salida = await modelo(texto, { pooling: "mean", normalize: true });
      vectores.push(new Float32Array(salida.data));
    }
    postMessage({ tipo: "resultado", id, vectores });
  } catch (e) {
    postMessage({ tipo: "error", id, mensaje: e.message });
  }
};
