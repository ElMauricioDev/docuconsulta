import { html, useEffect, useState } from "../vendor/preact-htm.js";
import { Boton, Icono, usarApp } from "../componentes.js";

const PREGUNTA = "¿Cuántos fallecidos hubo?";
const DURACIONES = [2200, 1500, 1300, 4200];

/** Muestra el recorrido completo: preguntar, buscar, marcar la frase y responder. */
function Demostracion() {
  const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const [fase, avanzar] = useState(quieto ? 3 : 0);
  useEffect(() => {
    if (quieto) return;
    const reloj = setTimeout(() => avanzar((fase + 1) % DURACIONES.length), DURACIONES[fase]);
    return () => clearTimeout(reloj);
  }, [fase]);
  return html`
    <div class="demo" data-fase=${fase} aria-hidden="true">
      <p class="demo-pregunta"><span style=${`--letras:${PREGUNTA.length}`}>${PREGUNTA}</span></p>
      <div class="demo-hoja">
        <b>Brote de dengue en Loreto</b>
        <i style="width:92%" /><i style="width:78%" />
        <em>Índice aédico 8 %. <mark>12 fallecidos.</mark></em>
        <i style="width:85%" /><i style="width:60%" />
        <span class="haz" />
      </div>
      <p class="demo-respuesta">Hubo 12 fallecidos <span class="cita">1</span></p>
    </div>
  `;
}

export function Inicio() {
  const { motor, ir, elegir, colecciones } = usarApp();
  const enLinea = motor.tipo === "navegador";
  return html`
    <section class="portada">
      <div class="aparecer">
        <h1>Pregunta a tus documentos y mira <mark>de dónde sale</mark> cada respuesta</h1>
        <p class="entrada">
          Sube PDF, Word, Excel o texto. DocuConsulta busca la respuesta y marca la frase exacta en el
          documento original para que puedas comprobarla.
        </p>
        <div class="acciones">
          <${Boton} tipo="principal" icono="chat" onClick=${() => ir("conversacion")}>
            Empezar a preguntar
          <//>
          <${Boton} icono="subir" onClick=${() => ir("biblioteca")}>Subir mis documentos<//>
        </div>
        <p class="nota">
          <${Icono} n="candado" />
          ${enLinea
            ? "Tus archivos se leen y se guardan en este navegador. No se envían a ningún servidor."
            : "Tus archivos se procesan en este equipo. No se envían a internet."}
        </p>
      </div>
      <${Demostracion} />
    </section>
    ${colecciones.length > 0 &&
    html`<section class="disponibles aparecer" style="--i:1">
      <h2>Pregunta ahora sobre</h2>
      <div class="sugerencias en-linea">
        ${colecciones.slice(0, 8).map(
          (c, i) => html`<button type="button" class="aparecer" style=${`--i:${i + 2}`} onClick=${() => { elegir(c.id); ir("conversacion"); }}>
            <${Icono} n="biblioteca" />${c.titulo}
          </button>`,
        )}
      </div>
    </section>`}
    <ol class="pasos">
      ${[
        ["biblioteca", "Reúne", "Crea una colección por tema y arrastra tus archivos. Se dividen en fragmentos cortos."],
        ["chat", "Pregunta", "Escribe como hablas. También entiende preguntas de seguimiento, como «¿y cuántos?»."],
        ["bien", "Comprueba", "Pulsa el número de la cita y verás la frase marcada, con su documento y página."],
      ].map(
        ([icono, titulo, texto], i) => html`
          <li class="aparecer" style=${`--i:${i + 2}`}>
            <${Icono} n=${icono} />
            <h2>${titulo}</h2>
            <p>${texto}</p>
          </li>
        `,
      )}
    </ol>
    ${enLinea &&
    html`<p class="nota ancha aparecer" style="--i:5">
      Esta versión en línea localiza y cita las frases que responden. La versión instalable en Windows
      además redacta las respuestas con un modelo de lenguaje.
      <a href="https://github.com/ElMauricioDev/docuconsulta" target="_blank" rel="noopener">Ver en GitHub</a>
    </p>`}
  `;
}
