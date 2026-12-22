// Preguntas de seguimiento, como «¿y cuántos?», que dependen de la conversación.

import { tokenizar } from "./bm25.js";

const esSeguimiento = (q) => /^[¿\s]*y\s/i.test(q) || new Set(tokenizar(q)).size <= 2;

/** Última pregunta completa si la nueva la necesita para entenderse; si no, nada. */
export function temaEnCurso(pregunta, previas) {
  if (!previas.length || !esSeguimiento(pregunta)) return "";
  return previas.findLast((p) => !esSeguimiento(p)) ?? previas[0];
}
