// División de textos. Equivale a fragmentador.py; un test comprueba que coinciden.

const FRONTERAS = [/(?<=\n\n)/, /(?<=\n)/, /(?<=[.!?;]\s)/, /(?<=\s)/];

function partir(texto, tamano, nivel = 0) {
  if (texto.length <= tamano) return [texto];
  if (nivel === FRONTERAS.length) {
    const piezas = [];
    for (let i = 0; i < texto.length; i += tamano) piezas.push(texto.slice(i, i + tamano));
    return piezas;
  }
  return texto.split(FRONTERAS[nivel]).flatMap((p) => partir(p, tamano, nivel + 1));
}

export function dividir(texto, tamano = 700, solape = 120) {
  const limpio = texto.replaceAll("\r\n", "\n").replace(/\n\s*\n+/g, "\n\n").trim();
  const fragmentos = [];
  const actual = [];
  let largo = 0;
  for (const pieza of partir(limpio, tamano)) {
    if (actual.length && largo + pieza.length > tamano) {
      fragmentos.push(actual.join("").trim());
      while (actual.length && (largo > solape || largo + pieza.length > tamano)) {
        largo -= actual.shift().length;
      }
    }
    actual.push(pieza);
    largo += pieza.length;
  }
  fragmentos.push(actual.join("").trim());
  return fragmentos.filter(Boolean);
}

// Un punto tras una sola letra («a. C.», «J. Pérez») o una abreviatura no termina la oración.
const ABREVIATURA = /(?<![\p{L}\p{N}])(?:\p{L}|dra?|sra?|ing|lic|prof|art|n[uú]m|p[aá]gs?|av|aprox)\.$/iu;

export function oraciones(texto) {
  return texto
    .replace(/^#+ .*$/gm, "")
    .split(/\n+/)
    .flatMap((linea) =>
      linea.split(/(?<=[.!?])(\s+)(?=[\p{Lu}\d¿¡])/u).reduce((lista, parte, i) => {
        // Las posiciones impares son los espacios que separan las partes.
        if (i % 2) return lista;
        if (i && ABREVIATURA.test(lista.at(-1))) lista.push(`${lista.pop()} ${parte}`);
        else lista.push(parte);
        return lista;
      }, []),
    )
    .map((o) => o.trim())
    .filter((o) => o.length > 3);
}
