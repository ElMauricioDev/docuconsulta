// Colecciones guardadas en el navegador con IndexedDB.

const promesa = (peticion) =>
  new Promise((ok, falla) => {
    peticion.onsuccess = () => ok(peticion.result);
    peticion.onerror = () => falla(peticion.error);
  });

let conexion;

function abrir() {
  conexion ??= new Promise((ok, falla) => {
    const peticion = indexedDB.open("docuconsulta", 1);
    peticion.onupgradeneeded = () => {
      const bd = peticion.result;
      bd.createObjectStore("colecciones", { keyPath: "id" });
      for (const nombre of ["documentos", "fragmentos"]) {
        const almacen = bd.createObjectStore(nombre, { keyPath: ["coleccion", "id"] });
        almacen.createIndex("coleccion", "coleccion");
        almacen.createIndex("documento", ["coleccion", "doc_id"]);
      }
    };
    peticion.onsuccess = () => ok(peticion.result);
    peticion.onerror = () => falla(new Error("El navegador no permite guardar datos en este modo."));
  });
  return conexion;
}

async function transaccion(almacenes, modo, accion) {
  const bd = await abrir();
  const tx = bd.transaction(almacenes, modo);
  const fin = new Promise((ok, falla) => {
    tx.oncomplete = ok;
    tx.onerror = tx.onabort = () =>
      falla(
        tx.error?.name === "QuotaExceededError"
          ? new Error("No queda espacio en el navegador para más documentos.")
          : tx.error,
      );
  });
  const resultado = await accion(...almacenes.map((a) => tx.objectStore(a)));
  await fin;
  return resultado;
}

export const listar = (almacen, coleccion) =>
  transaccion([almacen], "readonly", (a) =>
    promesa(coleccion ? a.index("coleccion").getAll(coleccion) : a.getAll()),
  );

export const guardar = (almacen, objetos) =>
  transaccion([almacen], "readwrite", (a) => objetos.forEach((o) => a.put(o)));

async function borrarPorIndice(almacen, indice, clave) {
  const claves = await promesa(almacen.index(indice).getAllKeys(clave));
  claves.forEach((c) => almacen.delete(c));
}

/** Guarda una colección completa: o entra entera, o no entra nada. */
export const guardarColeccion = (coleccion, documentos, fragmentos) =>
  transaccion(["colecciones", "documentos", "fragmentos"], "readwrite", (c, docs, frags) => {
    c.put(coleccion);
    documentos.forEach((d) => docs.put(d));
    fragmentos.forEach((f) => frags.put(f));
  });

/** Guarda el documento y quita su versión anterior en una sola transacción. */
export const reemplazarDocumento = (documento, fragmentos, anteriores) =>
  transaccion(["documentos", "fragmentos"], "readwrite", async (docs, frags) => {
    for (const id of anteriores) {
      docs.delete([documento.coleccion, id]);
      await borrarPorIndice(frags, "documento", [documento.coleccion, id]);
    }
    docs.put(documento);
    fragmentos.forEach((f) => frags.put(f));
  });

export const borrarDocumento = (coleccion, id) =>
  transaccion(["documentos", "fragmentos"], "readwrite", async (docs, frags) => {
    docs.delete([coleccion, id]);
    await borrarPorIndice(frags, "documento", [coleccion, id]);
  });

export const borrarColeccion = (id) =>
  transaccion(["colecciones", "documentos", "fragmentos"], "readwrite", async (c, docs, frags) => {
    c.delete(id);
    await borrarPorIndice(docs, "coleccion", id);
    await borrarPorIndice(frags, "coleccion", id);
  });
