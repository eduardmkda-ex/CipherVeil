"""Adaptador PNG que reutiliza el motor LSB y la dispersión RGB existentes."""

from pathlib import Path

from PIL import Image


def _cargar(ruta: str | Path) -> Image.Image:
    from herramienta_lsb import cargar_imagen_png

    return cargar_imagen_png(str(ruta))


def capacidad(ruta: str | Path) -> int:
    from herramienta_lsb import capacidad_util_bytes

    return capacidad_util_bytes(_cargar(ruta))


def informacion(ruta: str | Path) -> dict[str, int | str]:
    from herramienta_lsb import capacidad_util_bytes

    imagen = _cargar(ruta)
    ancho, alto = imagen.size
    return {
        "formato": "PNG",
        "dimensiones": f"{ancho} × {alto}",
        "pixeles": ancho * alto,
        "unidades": ancho * alto * 3,
        "capacidad": capacidad_util_bytes(imagen),
    }


def ocultar(
    ruta_entrada: str | Path,
    ruta_salida: str | Path,
    payload: bytes,
    password: str | None = None,
    disperso: bool = False,
) -> None:
    from herramienta_lsb import ocultar_bytes_lsb, ocultar_bytes_lsb_disperso

    imagen = _cargar(ruta_entrada)
    if disperso:
        if not password:
            raise ValueError("La dispersión requiere una contraseña.")
        resultado, _ = ocultar_bytes_lsb_disperso(imagen, payload, password)
    else:
        resultado, _ = ocultar_bytes_lsb(imagen, payload)
    resultado.save(ruta_salida, format="PNG")


def extraer(
    ruta: str | Path,
    password: str | None = None,
    disperso: bool = False,
) -> bytes:
    from herramienta_lsb import extraer_bytes_lsb, extraer_bytes_lsb_disperso

    imagen = _cargar(ruta)
    if disperso:
        if not password:
            raise ValueError("La dispersión requiere una contraseña.")
        return extraer_bytes_lsb_disperso(imagen, password)
    return extraer_bytes_lsb(imagen)
