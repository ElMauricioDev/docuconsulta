// Extracción de texto en el navegador, sin enviar el archivo a ningún servidor.

import { strFromU8, unzipSync } from "../vendor/fflate.js";
import { filasATexto, leerCSV } from "./calculos.js";

const PDFJS = "https://cdn.jsdelivr.net/npm/pdfjs-dist@6.5.438/build";

function decodificar(datos) {
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(datos);
  } catch {
    return new TextDecoder("windows-1252").decode(datos);
  }
}

const xml = (partes, ruta) =>
  partes[ruta] && new DOMParser().parseFromString(strFromU8(partes[ruta]), "application/xml");
const hijos = (nodo, nombre) => [...nodo.children].filter((h) => h.localName === nombre);
const todos = (nodo, nombre) => [...nodo.getElementsByTagNameNS("*", nombre)];
const textos = (nodo) => todos(nodo, "t").map((t) => t.textContent).join("");

function docx(datos) {
  const cuerpo = todos(xml(unzipSync(datos), "word/document.xml"), "body")[0];
  const bloques = [...cuerpo.children].map((b) => {
    if (b.localName === "p") return textos(b);
    if (b.localName !== "tbl") return "";
    return filasATexto(hijos(b, "tr").map((f) => hijos(f, "tc").map(textos)));
  });
  return [{ texto: bloques.filter((b) => b.trim()).join("\n\n"), ubicacion: "" }];
}

const columna = (ref) =>
  [...ref.match(/^[A-Z]+/)[0]].reduce((n, c) => n * 26 + c.charCodeAt(0) - 64, 0) - 1;

/** Estilos que muestran una fecha: Excel la guarda como número de días desde 1900. */
function estilosDeFecha(partes) {
  const estilos = xml(partes, "xl/styles.xml");
  if (!estilos) return new Set();
  const propios = new Set(
    todos(estilos, "numFmt")
      .filter((f) => /[ymdhs]/i.test(f.getAttribute("formatCode").replace(/"[^"]*"|\[[^\]]*\]|\\./g, "")))
      .map((f) => Number(f.getAttribute("numFmtId"))),
  );
  const esFecha = (n) => (n >= 14 && n <= 22) || (n >= 45 && n <= 47) || propios.has(n);
  const formatos = todos(todos(estilos, "cellXfs")[0] ?? estilos, "xf");
  return new Set(
    formatos.flatMap((f, i) => (esFecha(Number(f.getAttribute("numFmtId"))) ? [String(i)] : [])),
  );
}

const fecha = (dias) =>
  new Date(Math.round((dias - 25569) * 86400) * 1000).toISOString().slice(0, 19).replace("T", " ");

function xlsx(datos) {
  const partes = unzipSync(datos);
  const cadenas = xml(partes, "xl/sharedStrings.xml");
  const compartidas = cadenas ? todos(cadenas, "si").map(textos) : [];
  const fechas = estilosDeFecha(partes);
  const rutas = Object.fromEntries(
    todos(xml(partes, "xl/_rels/workbook.xml.rels"), "Relationship").map((r) => [
      r.getAttribute("Id"),
      r.getAttribute("Target").replace(/^\/?(xl\/)?/, "xl/"),
    ]),
  );
  return todos(xml(partes, "xl/workbook.xml"), "sheet").map((hoja) => {
    const id = [...hoja.attributes].find((a) => a.localName === "id" && a.prefix)?.value;
    const filas = todos(xml(partes, rutas[id]), "row").map((fila) => {
      const celdas = [];
      hijos(fila, "c").forEach((c, i) => {
        const valor = hijos(c, "v")[0]?.textContent ?? "";
        const tipo = c.getAttribute("t");
        let texto = valor;
        if (tipo === "s") texto = compartidas[valor];
        else if (tipo === "inlineStr") texto = textos(c);
        else if (tipo === "b") texto = valor === "1" ? "True" : "False";
        else if (valor && !tipo?.match(/^(str|e|d)$/) && fechas.has(c.getAttribute("s"))) {
          texto = fecha(Number(valor));
        }
        celdas[c.hasAttribute("r") ? columna(c.getAttribute("r")) : i] = texto;
      });
      return Array.from(celdas, (c) => c ?? "");
    });
    return { texto: filasATexto(filas), ubicacion: `hoja ${hoja.getAttribute("name")}` };
  });
}

function html(datos) {
  const documento = new DOMParser().parseFromString(decodificar(datos), "text/html");
  documento.querySelectorAll("script, style, noscript, template").forEach((e) => e.remove());
  documento.querySelectorAll("p, div, li, tr, h1, h2, h3, h4, br").forEach((e) => e.append("\n"));
  return [{ texto: documento.body.textContent.replace(/[ \t]+/g, " "), ubicacion: "" }];
}

async function pdf(datos) {
  let pdfjs;
  try {
    pdfjs = await import(`${PDFJS}/pdf.min.mjs`);
  } catch {
    throw new Error("no se pudo cargar el lector de PDF. Revisa tu conexión.");
  }
  // Un worker de otro dominio solo se admite a través de un módulo propio.
  const codigo = new Blob([`import "${PDFJS}/pdf.worker.min.mjs";`], { type: "text/javascript" });
  pdfjs.GlobalWorkerOptions.workerPort ??= new Worker(URL.createObjectURL(codigo), {
    type: "module",
  });
  const documento = await pdfjs.getDocument({ data: datos }).promise;
  const paginas = [];
  for (let n = 1; n <= documento.numPages; n++) {
    const { items } = await (await documento.getPage(n)).getTextContent();
    const texto = items.map((i) => (i.str ?? "") + (i.hasEOL ? "\n" : "")).join("");
    paginas.push({ texto, ubicacion: `pág. ${n}` });
  }
  return paginas;
}

const texto = (datos) => [{ texto: decodificar(datos), ubicacion: "" }];
const csv = (datos) => [{ texto: filasATexto(leerCSV(decodificar(datos))), ubicacion: "" }];

export const LECTORES = { pdf, docx, xlsx, csv, html, htm: html, md: texto, txt: texto };

export async function leer(nombre, datos) {
  const extension = nombre.split(".").pop().toLowerCase();
  const lector = nombre.includes(".") && Object.hasOwn(LECTORES, extension) && LECTORES[extension];
  if (!lector) throw new Error(`${nombre}: formato no admitido.`);
  let secciones;
  try {
    secciones = await lector(datos);
  } catch (e) {
    if (e.message?.startsWith("no se pudo")) throw new Error(`${nombre}: ${e.message}`);
    if (e.name === "PasswordException") throw new Error(`${nombre}: está protegido con contraseña.`);
    throw new Error(`${nombre}: el archivo está dañado o no es .${extension}.`);
  }
  secciones = secciones.filter((s) => s.texto.trim());
  if (!secciones.length) {
    const ayuda = extension === "pdf" ? " Si está escaneado, aplica OCR antes." : "";
    throw new Error(`${nombre}: no contiene texto.${ayuda}`);
  }
  return secciones;
}
