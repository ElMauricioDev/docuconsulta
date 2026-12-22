import assert from "node:assert/strict";
import { test } from "node:test";
import { fusionar, leerCasos, resumirTiempos } from "../../src/docuconsulta/web/motor/calculos.js";
import { temaEnCurso } from "../../src/docuconsulta/web/motor/memoria.js";
import { oraciones } from "../../src/docuconsulta/web/motor/fragmentador.js";

const lista = (...ids) => ids.map((id) => ({ fragmento: { id } }));

test("la fusión premia lo que aparece en ambas búsquedas", () => {
  const fusion = fusionar([lista("a", "b"), lista("b", "c")], 2);
  assert.deepEqual(fusion.map((r) => r.fragmento.id), ["b", "a"]);
});

test("las oraciones no se cortan en decimales ni incluyen títulos", () => {
  const texto = "# Título\n\nSubió 2.8 puntos. ¿Por qué? Índice 8%. 12 fallecidos.";
  assert.deepEqual(oraciones(texto), [
    "Subió 2.8 puntos.",
    "¿Por qué?",
    "Índice 8%.",
    "12 fallecidos.",
  ]);
});

test("las abreviaturas no cortan la oración", () => {
  const texto = "Se trazaron desde el 500 a. C. Hasta hoy perduran. El Dr. Ruiz citó el art. 5. Fin de año.";
  assert.deepEqual(oraciones(texto), [
    "Se trazaron desde el 500 a. C. Hasta hoy perduran.",
    "El Dr. Ruiz citó el art. 5.",
    "Fin de año.",
  ]);
});

test("un CSV sin las columnas necesarias explica qué falta", () => {
  assert.throws(() => leerCasos("a,b\n1,2"), /columnas «pregunta» y «documento»/);
  assert.throws(() => leerCasos("pregunta,documento\n,\n"), /no contiene preguntas/);
});

test("el p95 de una sola medición es esa medición", () => {
  assert.deepEqual(resumirTiempos([7]), { media: 7, p95: 7 });
});

test("una pregunta de seguimiento recuerda el tema; una completa, no", () => {
  const dengue = "¿Cuántos casos de dengue hubo en Loreto?";
  assert.equal(temaEnCurso("¿Y cuántos fallecidos?", [dengue]), dengue);
  assert.equal(temaEnCurso("¿Qué serotipo fue?", [dengue, "¿Y cuántos fallecidos?"]), dengue);
  assert.equal(temaEnCurso("¿Cómo se trata a un niño con diarrea?", [dengue]), "");
  assert.equal(temaEnCurso("¿Y cuántos?", []), "");
});
