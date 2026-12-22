# DocuConsulta

DocuConsulta responde preguntas sobre tus propios documentos e indica de qué fragmento sale cada dato. Subes archivos, los organizas en colecciones y conversas con ellos.

**Pruébalo en línea: <https://elmauriciodev.github.io/docuconsulta/>**

Hay dos versiones con la misma interfaz. En ambas, los documentos y las preguntas se quedan en tu equipo.

| | En línea | Instalada |
|---|---|---|
| Respuestas | Copia la frase del documento que responde | Las redacta un modelo de lenguaje local |
| Búsqueda | Por significado, por palabras e híbrida | Además, reordenamiento, expansión y HyDE |
| Dónde se ejecuta | En el navegador de quien la visita | En tu equipo, con API y línea de comandos |
| Requisitos | Un navegador actual | Python y Ollama, que instala `iniciar.bat` |

## De qué trata

Un modelo de lenguaje no conoce tus documentos y puede inventar datos. DocuConsulta aplica RAG (*Retrieval-Augmented Generation*): primero busca los fragmentos relevantes en una base de datos vectorial y luego pide al modelo que responda solo con ellos.

El proyecto generaliza un laboratorio de RAG que trabajaba con 12 textos de epidemiología escritos en el código. Ese corpus se conserva como una de las colecciones incluidas.

**Funciones principales**

- Carga de PDF, DOCX, XLSX, CSV, HTML, Markdown y TXT.
- Cinco colecciones incluidas para probar el sistema sin subir archivos.
- Colecciones propias e independientes, que se conservan al cerrar la aplicación.
- Papelera de reciclaje para restaurar colecciones eliminadas.
- Detección de archivos duplicados y reemplazo de versiones anteriores.
- Seis estrategias de búsqueda, que se pueden comparar con tus propias preguntas.
- Conversación con memoria: usa las tres preguntas anteriores para entender otras como «¿y en 2023?».
- Citas que apuntan al documento y, si existe, a la página u hoja.
- Resaltado de la frase del documento que respalda la respuesta.
- Tutorial y documentación dentro de la propia aplicación.
- Tema claro y oscuro, y diseño adaptado a teléfonos.

## Cómo funciona

```mermaid
flowchart LR
    A[Archivo] --> B[Extraer texto] --> C[Dividir en fragmentos] --> D[(ChromaDB)]
    P[Pregunta] --> R[Añadir preguntas anteriores] --> V[Búsqueda vectorial]
    R --> L[Búsqueda léxica BM25]
    D --> V
    D --> L
    V --> F[Fusionar resultados]
    L --> F
    F --> X[Reordenar]
    X --> M[Modelo de lenguaje] --> S[Respuesta con citas]
```

| Estrategia | Qué hace | Usa el modelo de lenguaje al buscar |
|---|---|---|
| `vectorial` | Compara el significado de la pregunta y los fragmentos | No |
| `lexica` | Busca coincidencias de palabras con BM25; útil para códigos, siglas y nombres | No |
| `hibrida` | Combina las dos anteriores con *Reciprocal Rank Fusion* | No |
| `reordenada` | Reordena los candidatos de la híbrida con un *cross-encoder*, que lee juntos la pregunta y cada fragmento. Es la opción por defecto | No |
| `expansion` | Busca también con varias reformulaciones de la pregunta | Sí |
| `hyde` | Busca también con una respuesta hipotética | Sí |

### Versión en línea

La página está formada solo por archivos estáticos en GitHub Pages. No hay un servidor que se apague por falta de uso: el navegador lee los archivos, los guarda en IndexedDB y ejecuta el modelo `multilingual-e5-small` con WebAssembly.

- La primera visita descarga unos 120 MB del modelo desde Hugging Face y los conserva. Mientras tanto, o si ese servicio falla, busca por palabras exactas.
- Los archivos se leen con librerías incluidas en la propia página.
- Las colecciones pertenecen a ese navegador. Si se borran los datos de navegación, se pierden.

Con la colección Epidemiología obtiene un MRR de 0.81 en la búsqueda híbrida y 0.86 por significado, casi igual que la versión instalada.

## Herramientas

| Herramienta | Uso en el proyecto |
|---|---|
| [Python 3.11+](https://www.python.org) | Lenguaje |
| [ChromaDB](https://www.trychroma.com) | Base de datos vectorial persistente, con índice HNSW y distancia coseno |
| [Sentence Transformers](https://sbert.net) | Embeddings (`multilingual-e5-small`) y reordenamiento (`mmarco-mMiniLMv2-L12-H384-v1`), ambos multilingües |
| [Ollama](https://ollama.com) | Ejecuta localmente el modelo de lenguaje (`llama3.2`) |
| [Preact](https://preactjs.com) y CSS | Interfaz web, sin proceso de compilación |
| [Transformers.js](https://huggingface.co/docs/transformers.js) | Modelo de búsqueda dentro del navegador |
| [PDF.js](https://mozilla.github.io/pdf.js/) y [fflate](https://github.com/101arrowz/fflate) | Lectura de PDF, Word y Excel en el navegador |
| GitHub Pages y GitHub Actions | Publicación y verificación automáticas |
| [FastAPI](https://fastapi.tiangolo.com) y Uvicorn | API REST y servidor |
| pypdf, python-docx, openpyxl, Beautiful Soup | Lectura de PDF, Word, Excel y HTML |
| NumPy | Índice BM25 y métricas |
| pydantic-settings | Configuración validada |
| pytest, Hypothesis, Playwright y Ruff | Pruebas y revisión de estilo |

La búsqueda BM25, la división de textos y la fusión de resultados están implementadas en el proyecto, sin un *framework* de RAG, para poder probarlas y medirlas por separado.

## Inicio rápido en Windows

Haz doble clic en **`iniciar.bat`**. El archivo revisa los requisitos, instala los que falten y abre la aplicación en el navegador:

1. Python 3.11, 3.12 o 3.13 y un entorno virtual propio.
2. Las librerías de `pyproject.toml`.
3. Ollama, en ejecución y con el modelo de lenguaje.
4. Los modelos de búsqueda.

La primera vez descarga varios GB y necesita internet. Después, la revisión tarda unos segundos. Para ver qué falta sin instalar nada:

```powershell
.\iniciar.bat --revisar
```

## Instalación manual

Requiere Python 3.11 a 3.13 y [Ollama](https://ollama.com/download).

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
python herramientas/preparar.py
docuconsulta servir --abrir
```

En Linux o macOS, activa el entorno con `source .venv/bin/activate` e instala Ollama antes de ejecutar `preparar.py`.

## Uso

### Interfaz web

La aplicación se abre en <http://127.0.0.1:7860>.

| Sección | Contenido |
|---|---|
| Inicio | Qué hace el sistema y acceso a las colecciones |
| Conversación | Preguntas, respuestas con citas y fuentes |
| Biblioteca | Colecciones, sus documentos y la papelera |
| Evaluación | Comparar formas de búsqueda y puntuar respuestas |
| Tutorial | Recorrido guiado con una colección incluida |
| Documentación | Formatos, opciones, métricas y problemas frecuentes |

### Línea de comandos

```powershell
docuconsulta cargar "Epidemiología" src/docuconsulta/web/recursos/epidemiologia
docuconsulta preguntar "Epidemiología" "¿Cuántos casos de dengue hubo en Loreto?"
docuconsulta buscar "Epidemiología" "resistencia a cloroquina" --estrategia lexica
docuconsulta evaluar "Epidemiología" src/docuconsulta/web/recursos/epidemiologia-preguntas.csv
docuconsulta colecciones
```

`cargar` acepta archivos y carpetas, y crea la colección si no existe. No la uses mientras el servidor está abierto: ChromaDB no admite que dos procesos escriban a la vez en la misma carpeta.

### API REST

La documentación interactiva está en <http://127.0.0.1:7860/docs>.

| Método y ruta | Acción |
|---|---|
| `GET /api/salud` | Comprueba que el servidor responde |
| `GET`, `POST /api/colecciones` | Lista o crea colecciones |
| `DELETE /api/colecciones/{id}` | Mueve una colección a la papelera |
| `GET`, `DELETE /api/papelera` | Muestra o vacía la papelera |
| `POST /api/papelera/{id}/restaurar` | Restaura una colección |
| `DELETE /api/papelera/{id}` | Borra una colección para siempre |
| `GET`, `POST /api/colecciones/{id}/documentos` | Lista o sube documentos |
| `DELETE /api/colecciones/{id}/documentos/{doc}` | Elimina un documento |
| `POST /api/colecciones/{id}/buscar` | Devuelve los fragmentos relevantes |
| `POST /api/colecciones/{id}/preguntar` | Responde con fuentes y citas; con `/flujo`, por partes |
| `POST /api/colecciones/{id}/evaluar` | Compara estrategias con un CSV de preguntas |
| `POST /api/colecciones/{id}/juzgar` | Responde y puntúa la respuesta |
| `POST /api/incluidas` | Recupera las colecciones incluidas que falten |

## Configuración

Copia `.env.example` como `.env` y cambia los valores que necesites. Los más útiles:

| Variable | Valor inicial | Descripción |
|---|---|---|
| `DOCUCONSULTA_MODELO_LLM` | `llama3.2` | Cualquier modelo descargado en Ollama |
| `DOCUCONSULTA_MODELO_EMBEDDINGS` | `intfloat/multilingual-e5-small` | Al cambiarlo hay que volver a crear las colecciones |
| `DOCUCONSULTA_TAMANO_FRAGMENTO` | `700` | Longitud máxima de cada fragmento, en caracteres |
| `DOCUCONSULTA_DIRECTORIO_DATOS` | `datos` | Carpeta de la base de datos |
| `DOCUCONSULTA_MAX_MB_ARCHIVO` | `50` | Tamaño máximo por archivo subido |

## Evaluación

Prepara un CSV con las columnas `pregunta` y `documento`, donde `documento` es el nombre del archivo que contiene la respuesta (si son varios, sepáralos con `;`). Puedes usarlo en la sección **Evaluación** o con `docuconsulta evaluar`.

- **Recall:** proporción de documentos esperados que aparecen en los resultados.
- **MRR:** qué tan arriba aparece el primer documento correcto. Vale 1 si siempre es el primero.
- **nDCG:** calidad del orden completo.

La interfaz también puede pedir al modelo de lenguaje que puntúe una respuesta. Es una referencia orientativa: un modelo pequeño no es un evaluador fiable.

### Elección de los modelos de búsqueda

12 documentos en español, 30 preguntas y 5 fragmentos por consulta:

| Estrategia | MRR con modelos en inglés | MRR con modelos multilingües | Recall multilingüe |
|---|---|---|---|
| `reordenada` | 0.794 | **0.853** | 0.967 |
| `hibrida` | 0.724 | **0.821** | 0.967 |
| `vectorial` | 0.734 | **0.858** | 0.967 |

- **En inglés:** `all-MiniLM-L6-v2` y `ms-marco-MiniLM-L-6-v2`, los del laboratorio original.
- **Multilingües:** `multilingual-e5-small` y `mmarco-mMiniLMv2-L12-H384-v1`, los que usa el sistema.

Los multilingües mejoran las tres estrategias, a cambio de tardar cerca del doble por búsqueda y ocupar 1 GB. Con ellos, `reordenada` y `vectorial` quedan prácticamente empatadas. Se mantiene `reordenada` por defecto porque también considera las palabras exactas, útil con códigos y siglas.

Son pocos datos: una sola pregunta puede mover el MRR hasta 0.033. Repite la medición con tus documentos. La comparación se puede reproducir con `herramientas/comparar_modelos.py` o desde la acción «Comparar modelos» de GitHub.

## Pruebas

```powershell
pytest                       # todas, excepto calidad
pytest tests/seguridad       # un solo tipo
pytest tests/calidad         # con los modelos reales
node --test tests/web/*.test.js
```

| Tipo | Qué comprueba |
|---|---|
| `unitarios` | Cada módulo por separado |
| `integracion` | Base de datos, API y consola trabajando juntas; que el motor del navegador calcule lo mismo que el de Python; que la documentación coincida con el sistema |
| `propiedades` | Reglas que deben cumplirse con miles de entradas generadas al azar |
| `seguridad` | Nombres de archivo maliciosos, acceso desde otras páginas, instrucciones ocultas en documentos y límites |
| `extremo_a_extremo` | Recorridos contra el servidor real, incluido un cierre forzado, y en un navegador con ambas versiones |
| `web` | Funciones propias del motor del navegador |
| `rendimiento` | Velocidad, latencia y consultas simultáneas |
| `calidad` | Que la búsqueda encuentre los documentos correctos con los modelos reales |

Salvo las de calidad, las pruebas sustituyen los modelos y no necesitan Ollama ni internet. Las del navegador usan Chrome o Edge. GitHub Actions las ejecuta todas en cada cambio, en Linux y Windows, y solo publica la página si pasan.

### Rendimiento

Valores obtenidos en el equipo de desarrollo (24 hilos, 32 GB de RAM):

| Medición | Resultado | Límite |
|---|---|---|
| División de textos | 112 MB/s | ≥ 1 |
| Indexar 10 000 fragmentos en BM25 | 0.6 s | ≤ 10 |
| Consulta BM25 en 10 000 fragmentos (p95) | 1.0 ms | ≤ 50 |
| Ingesta de 3000 fragmentos | 859 fragmentos/s | ≥ 50 |
| Búsqueda vectorial en 3000 fragmentos (p95) | 2.2 ms | ≤ 250 |
| Búsqueda híbrida en 3000 fragmentos (p95) | 3.0 ms | ≤ 250 |
| Consultas híbridas con 8 hilos | 560 por segundo | ≥ 10 |

Estas cifras no incluyen el cálculo de embeddings ni la generación de respuestas, que dependen del modelo y del equipo.

## Estructura

```text
iniciar.bat           Revisa, instala e inicia (Windows)
herramientas/
  preparar.py         Revisión e instalación de requisitos
  comparar_modelos.py Comparación de modelos de búsqueda
src/docuconsulta/
  config.py           Configuración
  tipos.py            Estructuras de datos
  cargadores.py       Lectura de archivos
  fragmentador.py     División de textos
  bm25.py             Índice léxico
  modelos.py          Embeddings, reordenador y Ollama
  almacen.py          Colecciones y documentos en ChromaDB
  recuperacion.py     Estrategias de búsqueda
  asistente.py        Respuestas con citas y memoria
  evaluacion.py       Métricas y comparación
  incluidas.py        Instalación de las colecciones incluidas
  api.py              API REST y servidor de la interfaz
  cli.py              Línea de comandos
  web/                Interfaz; también es la página publicada
    vistas/           Una por sección
    motor/            Conexión con la API y motor del navegador
    recursos/         Documentación y colecciones incluidas
    vendor/           Librerías y tipografías de terceros
tests/                Pruebas, una carpeta por tipo
.github/workflows/    Verificación y publicación automáticas
```

## Limitaciones

- La versión en línea no redacta: muestra la frase más cercana a la pregunta, que no siempre es la respuesta.
- La versión instalada no tiene usuarios ni contraseñas. Por eso el servidor solo acepta conexiones del propio equipo; no lo expongas a una red sin añadir autenticación.
- Los PDF escaneados necesitan OCR previo.
- Las colecciones que se consultan permanecen en memoria mientras el servidor está abierto.
- El modelo puede equivocarse aunque cite una fuente. Verifica los datos importantes en el fragmento citado.
