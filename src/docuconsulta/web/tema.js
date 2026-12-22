// Se ejecuta antes de dibujar la página para que no parpadee al cargar.
document.documentElement.dataset.tema =
  localStorage.getItem("tema") ??
  (matchMedia("(prefers-color-scheme: dark)").matches ? "oscuro" : "claro");
