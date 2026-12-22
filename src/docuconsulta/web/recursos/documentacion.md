## Qué hace el sistema

DocuConsulta responde preguntas con la información de tus documentos:

1. Al subir un archivo, extrae su texto y lo divide en **fragmentos** cortos.
2. Al preguntar, busca los fragmentos más relacionados con tu pregunta.
3. Responde con esos fragmentos y muestra de cuál sale cada dato.

La frase resaltada es la del fragmento citado que más se parece a la respuesta. Sirve para comprobarla rápido; si algo no cuadra, lee el fragmento completo.

## Qué hay en cada sección

| Sección | Para qué sirve |
|---|---|
| Inicio | Ver qué hace el sistema y elegir una colección para preguntar |
| Conversación | Preguntar y revisar las fuentes |
| Biblioteca | Crear colecciones, subir documentos y recuperar lo eliminado |
| Evaluación | Medir qué búsqueda funciona mejor |
| Tutorial | Aprender a usar el sistema paso a paso |
| Documentación | Consultar cómo funciona cada parte |

## Versión en línea y versión instalada

| | En línea | Instalada en Windows |
|---|---|---|
| Respuestas | Copia la frase del documento que responde | Las redacta un modelo de lenguaje |
| Formas de búsqueda | Tres | Seis |
| Dónde se guardan los documentos | En este navegador | En la carpeta `datos` del programa |
| Qué necesita | Un navegador actual | Python y Ollama; `iniciar.bat` los instala |

La versión en línea descarga un buscador de unos 120 MB la primera vez y lo conserva en el navegador. Mientras tanto, o si no se puede descargar, busca por palabras exactas.

## Colecciones incluidas y papelera

El sistema trae cinco colecciones para practicar: Astronomía, Bases de datos, Cuerpo humano, Epidemiología e Historia del Perú. Son textos breves de estudio; no los uses como fuente médica ni oficial.

Al eliminar una colección, va a la **papelera** de la Biblioteca:

- **Restaurar** la devuelve con todos sus documentos. Si ya hay otra con el mismo nombre, se le añade un número.
- **Borrar para siempre** y **Vaciar papelera** no se pueden deshacer.
- La papelera no se vacía sola.

Las colecciones incluidas que elimines no reaparecen por sí solas. Para tenerlas de nuevo, pulsa **Recuperarlas** en la Biblioteca.

Los documentos sueltos que elimines de una colección no pasan por la papelera.

## Archivos admitidos

| Formato | Cómo se lee |
|---|---|
| PDF | Por páginas; la cita indica el número |
| Word (.docx) | Párrafos y tablas |
| Excel (.xlsx) | Por hojas; cada fila conserva el nombre de sus columnas |
| CSV | Cada fila conserva el nombre de sus columnas |
| HTML, Markdown y TXT | Texto completo |

No se leen imágenes: un PDF escaneado necesita pasar antes por un programa de OCR. Los archivos .doc y .xls antiguos deben guardarse como .docx o .xlsx.

## Formas de búsqueda

Se eligen con el botón de ajustes de la conversación. Las opciones con reordenamiento, expansión y HyDE solo están en la versión instalada.

| Opción | Cuándo conviene |
|---|---|
| Híbrida con reordenamiento | Casi siempre. Combina significado y palabras, y después revisa los candidatos |
| Híbrida | Si necesitas más rapidez |
| Por significado | Si preguntas con palabras distintas a las del documento |
| Por palabras | Para códigos, siglas y nombres exactos |
| Expansión de consulta | Si la pregunta es ambigua; tarda más |
| HyDE | Si la pregunta es muy corta; tarda más |

**Fragmentos por respuesta** indica cuánto contexto se usa. Súbelo si las respuestas quedan incompletas y bájalo si mezclan temas.

## Cómo interpretar la evaluación

Necesitas un archivo CSV en UTF-8 con dos columnas: `pregunta` y `documento`, el nombre del archivo que contiene la respuesta. Si son varios, sepáralos con `;`.

- **Recall:** proporción de documentos correctos que se encontraron.
- **MRR:** qué tan arriba aparece el primero correcto. Vale 1 si siempre es el primero.
- **nDCG:** calidad del orden completo.

**Puntuar una respuesta**, en la versión instalada, usa el propio modelo de lenguaje como evaluador. Tómalo como una orientación.

## Problemas frecuentes

| Qué ocurre | Qué hacer |
|---|---|
| «No hay conexión con Ollama» | Abre Ollama o cierra el sistema y ejecuta `iniciar.bat` |
| La primera respuesta tarda | Espera a que la consola muestre «Modelos listos» |
| «No contiene texto» | El PDF está escaneado: aplica OCR antes de subirlo |
| No aparecen mis documentos en línea | Se guardan por navegador y equipo. En modo privado, o al borrar los datos de navegación, se pierden |
| La respuesta no es correcta | Revisa las fuentes, haz una pregunta más concreta o cambia la forma de búsqueda |
| «La colección se indexó con otro modelo» | Crea la colección de nuevo: cambió el modelo de búsqueda en la configuración |

## Consola y API

En la versión instalada, las mismas funciones están disponibles desde la línea de comandos y desde una API REST. La referencia interactiva de la API está en la dirección del programa seguida de `/docs`.

No uses la línea de comandos para cargar documentos mientras esta página está abierta: la base de datos admite un solo proceso a la vez.

## Privacidad y seguridad

- **En línea:** tus documentos y preguntas no salen del navegador. La página solo descarga de internet el buscador y el lector de PDF.
- **Instalada:** todo se guarda en la carpeta `datos` del programa. Para hacer una copia de seguridad, ciérralo y copia esa carpeta.
- La versión instalada no tiene usuarios ni contraseñas: solo se puede entrar desde el mismo equipo. No la abras a una red sin añadir autenticación.
- Las respuestas pueden equivocarse aunque citen una fuente. Verifica los datos importantes.
