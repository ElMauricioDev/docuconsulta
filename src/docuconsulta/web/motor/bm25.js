// Índice léxico. Equivale a bm25.py; un test comprueba que coinciden.

const VACIAS = new Set(
  `a al ante con cual cuales cuando cuanto cuantos cuantas de del desde donde e el ella en entre
  es esta este esto fue ha hay la las lo los mas me mi no o para pero por que quien se ser si
  sin sobre son su sus un una unas uno unos y ya
  an and are as at be by for from how in is it of on or that the this to was what when where
  which who will with`.split(/\s+/),
);

export function tokenizar(texto) {
  const plano = texto.toLowerCase().normalize("NFKD").replace(/\p{M}/gu, "");
  return (plano.match(/[\p{L}\p{N}_]+/gu) ?? []).filter((t) => !VACIAS.has(t));
}

export class IndiceBM25 {
  constructor(textos, k1 = 1.5, b = 0.75) {
    this.total = textos.length;
    const listas = new Map();
    const largos = textos.map((texto, i) => {
      const tokens = tokenizar(texto);
      const cuenta = new Map();
      for (const t of tokens) cuenta.set(t, (cuenta.get(t) ?? 0) + 1);
      for (const [t, tf] of cuenta) {
        if (!listas.has(t)) listas.set(t, []);
        listas.get(t).push([i, tf]);
      }
      return tokens.length;
    });
    const media = largos.reduce((a, x) => a + x, 0) / this.total || 1;
    this.pesos = new Map();
    for (const [t, lista] of listas) {
      const idf = Math.log(1 + (this.total - lista.length + 0.5) / (lista.length + 0.5));
      this.pesos.set(
        t,
        lista.map(([i, tf]) => {
          const norma = k1 * (1 - b + (b * largos[i]) / media);
          return [i, (idf * tf * (k1 + 1)) / (tf + norma)];
        }),
      );
    }
  }

  buscar(consulta, k) {
    const puntajes = new Map();
    for (const t of new Set(tokenizar(consulta))) {
      for (const [i, peso] of this.pesos.get(t) ?? []) puntajes.set(i, (puntajes.get(i) ?? 0) + peso);
    }
    return [...puntajes].sort((x, y) => y[1] - x[1] || x[0] - y[0]).slice(0, k);
  }
}
