// Fusión de resultados, métricas y lectura de tablas.

export function fusionar(listas, k, constante = 60) {
  const puntajes = new Map();
  const fragmentos = new Map();
  for (const lista of listas) {
    lista.forEach(({ fragmento }, i) => {
      puntajes.set(fragmento.id, (puntajes.get(fragmento.id) ?? 0) + 1 / (constante + i + 1));
      fragmentos.set(fragmento.id, fragmento);
    });
  }
  return [...puntajes]
    .sort((a, b) => b[1] - a[1])
    .slice(0, k)
    .map(([id, puntaje]) => ({ fragmento: fragmentos.get(id), puntaje }));
}

export function puntuarOrden(recuperados, esperados) {
  const posiciones = [...new Set(recuperados)]
    .map((d, i) => (esperados.has(d) ? i + 1 : 0))
    .filter(Boolean);
  if (!posiciones.length) return { recall: 0, mrr: 0, ndcg: 0 };
  const ganancia = (n) => 1 / Math.log2(n + 1);
  let ideal = 0;
  for (let i = 1; i <= esperados.size; i++) ideal += ganancia(i);
  return {
    recall: posiciones.length / esperados.size,
    mrr: 1 / posiciones[0],
    ndcg: posiciones.reduce((a, p) => a + ganancia(p), 0) / ideal,
  };
}

/** Lee CSV con comillas y detecta el separador más frecuente en la primera línea. */
export function leerCSV(texto) {
  texto = texto.replace(/^\ufeff/, "");
  const primera = texto.split(/\r?\n/, 1)[0];
  const separador = [",", ";", "\t", "|"].reduce((a, s) =>
    primera.split(s).length > primera.split(a).length ? s : a,
  );
  const filas = [];
  let fila = [];
  let celda = "";
  let entreComillas = false;
  for (let i = 0; i < texto.length; i++) {
    const c = texto[i];
    if (entreComillas) {
      if (c !== '"') celda += c;
      else if (texto[i + 1] === '"') celda += texto[i++];
      else entreComillas = false;
    } else if (c === '"' && !celda) entreComillas = true;
    else if (c === separador) fila.push(celda), (celda = "");
    else if (c === "\n") fila.push(celda), filas.push(fila), (fila = []), (celda = "");
    else if (c !== "\r") celda += c;
  }
  if (celda || fila.length) fila.push(celda), filas.push(fila);
  return filas;
}

export function filasATexto(filas) {
  const [cabecera = [], ...resto] = filas.map((f) => f.map((c) => String(c ?? "").trim()));
  const lineas = resto
    .map((f) =>
      f
        .map((v, i) => (v ? `${cabecera[i] || `columna ${i + 1}`}: ${v}` : ""))
        .filter(Boolean)
        .join("; "),
    )
    .filter(Boolean);
  return lineas.join("\n") || cabecera.filter(Boolean).join("; ");
}

export function leerCasos(texto) {
  const [cabecera = [], ...filas] = leerCSV(texto);
  const p = cabecera.indexOf("pregunta");
  const d = cabecera.indexOf("documento");
  if (p < 0 || d < 0) throw new Error("El CSV debe tener las columnas «pregunta» y «documento».");
  const casos = filas
    .map((f) => ({
      pregunta: (f[p] ?? "").trim(),
      esperados: new Set((f[d] ?? "").split(";").map((x) => x.trim()).filter(Boolean)),
    }))
    .filter((c) => c.pregunta && c.esperados.size);
  if (!casos.length) throw new Error("El CSV no contiene preguntas válidas.");
  return casos;
}

export function resumirTiempos(tiempos) {
  const orden = [...tiempos].sort((a, b) => a - b);
  const media = orden.reduce((a, t) => a + t, 0) / orden.length;
  return { media, p95: orden[Math.min(orden.length - 1, Math.ceil(orden.length * 0.95) - 1)] };
}
