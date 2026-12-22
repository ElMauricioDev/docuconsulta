## Qué hace el sistema

DocuConsulta responde preguntas con la información de tus documentos:

1. Al subir un archivo, extrae su texto y lo divide en **fragmentos** cortos.
2. Al preguntar, busca los fragmentos más relacionados con tu pregunta.
3. Un modelo de lenguaje redacta la respuesta usando solo esos fragmentos y los cita.

Todo ocurre en tu equipo. Tus documentos y preguntas no se envían a otros servicios.

## Qué hay en cada pestaña

| Pestaña | Para qué sirve |
|---|---|
| Conversación | Preguntar y revisar las fuentes |
| Colecciones | Crear o eliminar grupos de documentos |
| Documentos | Subir, ver y eliminar archivos de la colección elegida |
| Evaluación | Medir qué búsqueda funciona mejor y puntuar respuestas |
| Tutorial | Aprender a usar el sistema paso a paso |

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

Se eligen en **Opciones de búsqueda**, dentro de la conversación.

| Opción | Cuándo conviene |
|---|---|
| Híbrida con reordenamiento | Casi siempre. Combina significado y palabras, y después revisa los candidatos |
| Híbrida | Si necesitas más rapidez |
| Vectorial | Si preguntas con palabras distintas a las del documento |
| Léxica | Para códigos, siglas y nombres exactos |
| Expansión de consulta | Si la pregunta es ambigua; tarda más |
| HyDE | Si la pregunta es muy corta; tarda más |

**Fragmentos por respuesta** indica cuánto contexto recibe el modelo. Súbelo si las respuestas quedan incompletas y bájalo si mezclan temas.

## Cómo interpretar la evaluación

Necesitas un archivo CSV en UTF-8 con dos columnas: `pregunta` y `documento`, el nombre del archivo que contiene la respuesta. Si son varios, sepáralos con `;`.

- **Recall:** proporción de documentos correctos que se encontraron.
- **MRR:** qué tan arriba aparece el primero correcto. Vale 1 si siempre es el primero.
- **nDCG:** calidad del orden completo.

**Puntuar una respuesta** usa el propio modelo de lenguaje como evaluador. Tómalo como una orientación.

## Problemas frecuentes

| Qué ocurre | Qué hacer |
|---|---|
| «No hay conexión con Ollama» | Abre Ollama o cierra el sistema y ejecuta `iniciar.bat` |
| La primera respuesta tarda | Espera a que la consola muestre «Modelos listos» |
| «No contiene texto» | El PDF está escaneado: aplica OCR antes de subirlo |
| La respuesta no es correcta | Revisa las fuentes, haz una pregunta más concreta o cambia la forma de búsqueda |
| «La colección se indexó con otro modelo» | Crea la colección de nuevo: cambió el modelo de búsqueda en la configuración |

## Consola y API

Las mismas funciones están disponibles desde la línea de comandos y desde una API REST. La referencia interactiva de la API está en [/docs](/docs).

No uses la línea de comandos para cargar documentos mientras esta página está abierta: la base de datos admite un solo proceso a la vez.

## Privacidad y seguridad

- La base de datos se guarda en la carpeta `datos` del proyecto. Para hacer una copia de seguridad, cierra el sistema y copia esa carpeta.
- No hay usuarios ni contraseñas: solo se puede entrar desde este equipo. No lo abras a una red sin añadir autenticación.
- El modelo puede equivocarse aunque cite una fuente. Verifica los datos importantes.
