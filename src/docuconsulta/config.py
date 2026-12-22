"""Configuración leída de variables de entorno ``DOCUCONSULTA_*`` o de un archivo ``.env``."""

from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DOCUCONSULTA_", env_file=".env", extra="ignore")

    directorio_datos: Path = Path("datos")

    modelo_embeddings: str = "sentence-transformers/all-MiniLM-L6-v2"
    modelo_reordenador: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    modelo_llm: str = "llama3.2"
    url_ollama: str = "http://localhost:11434"
    temperatura: float = Field(0.1, ge=0, le=2)
    contexto_llm: int = Field(8192, ge=1024)

    # En caracteres. Los modelos MiniLM truncan la entrada, por eso conviene no subirlo mucho.
    tamano_fragmento: int = Field(700, ge=100)
    solape_fragmento: int = Field(120, ge=0)

    # Candidatos que se recuperan antes de fusionar o reordenar.
    candidatos: int = Field(20, ge=1)
    max_mb_archivo: int = Field(50, ge=1)

    host: str = "127.0.0.1"
    puerto: int = Field(7860, ge=1, le=65535)

    @model_validator(mode="after")
    def _validar_solape(self) -> "Config":
        if self.solape_fragmento >= self.tamano_fragmento:
            raise ValueError("El solape debe ser menor que el tamaño del fragmento.")
        return self
