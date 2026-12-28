"""Adaptadores sin pérdida para PNG, BMP y WAV PCM; JPEG se rechaza explícitamente."""

from pathlib import Path


def obtener_adaptador(ruta: str | Path):
    extension = Path(ruta).suffix.lower()
    if extension in (".jpg", ".jpeg"):
        raise ValueError(
            "JPEG no es compatible: su compresión con pérdida puede destruir "
            "los bits ocultos. Usa PNG, BMP o WAV PCM."
        )
    if extension == ".png":
        from . import png

        return png
    if extension == ".bmp":
        from . import bmp

        return bmp
    if extension == ".wav":
        from . import wav

        return wav
    raise ValueError("Formato no compatible. Usa PNG, BMP o WAV PCM.")


def normalizar_ruta_salida(ruta_salida: str | Path, ruta_portadora: str | Path) -> Path:
    adaptador = obtener_adaptador(ruta_portadora)
    extension = Path(ruta_portadora).suffix.lower()
    if not hasattr(adaptador, "ocultar"):
        raise ValueError("No hay un adaptador de escritura para este formato.")
    return Path(ruta_salida).with_suffix(extension)


__all__ = ["obtener_adaptador", "normalizar_ruta_salida"]
