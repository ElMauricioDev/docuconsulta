"""DocuConsulta: respuestas con citas a partir de documentos propios y modelos locales."""

import os

# Los modelos son públicos: así un token caducado de Hugging Face no impide descargarlos.
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")

__version__ = "1.0.0"
