"""Errores con mensajes aptos para mostrar al usuario."""


class ErrorAplicacion(Exception):
    """Base de los errores previstos por la aplicación."""


class ErrorDocumento(ErrorAplicacion):
    """El archivo no se puede leer o no contiene texto."""


class NoEncontrado(ErrorAplicacion):
    """La colección o el documento no existe."""


class ErrorModelo(ErrorAplicacion):
    """El modelo de lenguaje no está disponible o respondió mal."""
