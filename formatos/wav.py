"""Adaptador WAV para audio PCM mono/estéreo de 8 o 16 bits."""

from pathlib import Path
import wave

from .base import capacidad_util_bytes, extraer_de_buffer, ocultar_en_buffer


def _leer(ruta: str | Path):
    ruta = Path(ruta)
    if ruta.suffix.lower() != ".wav":
        raise ValueError("El adaptador de audio requiere un archivo .wav.")
    try:
        with wave.open(str(ruta), "rb") as archivo:
            parametros = archivo.getparams()
            muestras = archivo.readframes(parametros.nframes)
    except (wave.Error, EOFError) as exc:
        raise ValueError(f"'{ruta}' no es un WAV PCM válido.") from exc

    if parametros.comptype != "NONE":
        raise ValueError("Solo se admite WAV PCM sin compresión.")
    if parametros.sampwidth not in (1, 2):
        raise ValueError("Solo se admite WAV PCM de 8 o 16 bits.")
    if parametros.nchannels < 1:
        raise ValueError("El WAV debe tener al menos un canal.")
    return parametros, muestras


def capacidad(ruta: str | Path) -> int:
    parametros, muestras = _leer(ruta)
    unidades = len(muestras) // parametros.sampwidth
    return capacidad_util_bytes(unidades)


def informacion(ruta: str | Path) -> dict[str, int | str]:
    parametros, muestras = _leer(ruta)
    unidades = len(muestras) // parametros.sampwidth
    return {
        "formato": "WAV PCM",
        "dimensiones": (
            f"{parametros.nchannels} canales, {parametros.nframes} cuadros, "
            f"{parametros.framerate} Hz, {parametros.sampwidth * 8} bits"
        ),
        "unidades": unidades,
        "capacidad": capacidad_util_bytes(unidades),
    }


def ocultar(
    ruta_entrada: str | Path,
    ruta_salida: str | Path,
    payload: bytes,
    password: str | None = None,
    disperso: bool = False,
) -> None:
    if disperso:
        raise ValueError("La dispersión RGB solo está disponible para PNG y BMP.")
    parametros, muestras = _leer(ruta_entrada)
    salida = ocultar_en_buffer(muestras, payload, parametros.sampwidth)
    try:
        with wave.open(str(ruta_salida), "wb") as archivo:
            archivo.setparams(parametros)
            archivo.writeframes(salida)
    except (wave.Error, OSError) as exc:
        raise ValueError(f"No se pudo guardar el WAV de salida: {exc}") from exc


def extraer(
    ruta: str | Path,
    password: str | None = None,
    disperso: bool = False,
) -> bytes:
    if disperso:
        raise ValueError("La dispersión RGB solo está disponible para PNG y BMP.")
    parametros, muestras = _leer(ruta)
    return extraer_de_buffer(muestras, parametros.sampwidth)
