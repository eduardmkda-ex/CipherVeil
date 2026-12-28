"""Empaquetado compatible con los marcadores PLN1/ENC1 ya usados por la app."""

from pathlib import PurePosixPath
import re
import unicodedata
import zlib

from cifrado_lsb import TAM_NONCE, TAM_SAL, cifrar_bytes, descifrar_bytes

MAGIA_PLANO = b"PLN1"
MAGIA_CIFRADO = b"ENC1"
MAGIA_PLANO_COMPRIMIDO = b"PLN2"
MAGIA_CIFRADO_COMPRIMIDO = b"ENC2"
MAGIA_ARCHIVO = b"\xffFILE1"
MAX_NOMBRE_BYTES = 0xFFFF
MAX_NOMBRE_ARCHIVO_BYTES = 180
NOMBRES_RESERVADOS_WINDOWS = {
    "CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
    *(f"COM{i}" for i in "¹²³"),
    *(f"LPT{i}" for i in "¹²³"),
}


def sanitizar_nombre_archivo(nombre: str, *, estricto: bool = False) -> str:
    nombre = unicodedata.normalize("NFC", str(nombre))
    if estricto:
        if "/" in nombre or "\\" in nombre:
            raise ValueError("El nombre de archivo no puede contener separadores de ruta.")
        if re.search(r"[\x00-\x1f\x7f<>:\"|?*]", nombre):
            raise ValueError("El nombre de archivo contiene caracteres no permitidos.")
        if nombre != nombre.strip(" ."):
            raise ValueError("El nombre de archivo no puede terminar en puntos o espacios.")
    else:
        nombre = nombre.replace("\\", "/")
        nombre = PurePosixPath(nombre).name
        nombre = re.sub(r"[\x00-\x1f\x7f<>:\"/\\|?*]", "_", nombre).strip(" .")

    if not nombre or nombre in (".", ".."):
        if estricto:
            raise ValueError("El nombre de archivo no puede estar vacío.")
        nombre = "archivo_recuperado"
    if nombre.split(".", 1)[0].rstrip(" .").upper() in NOMBRES_RESERVADOS_WINDOWS:
        raise ValueError("El nombre de archivo está reservado por Windows.")
    if len(nombre.encode("utf-8")) > MAX_NOMBRE_ARCHIVO_BYTES:
        raise ValueError(
            f"El nombre de archivo supera {MAX_NOMBRE_ARCHIVO_BYTES} bytes."
        )
    return nombre or "archivo_recuperado"


def empaquetar_archivo(nombre: str, datos: bytes) -> bytes:
    nombre_seguro = sanitizar_nombre_archivo(nombre, estricto=True).encode("utf-8")
    if len(nombre_seguro) > MAX_NOMBRE_BYTES:
        raise ValueError("El nombre del archivo es demasiado largo.")
    return (
        MAGIA_ARCHIVO
        + len(nombre_seguro).to_bytes(2, "big")
        + nombre_seguro
        + datos
    )


def calcular_longitud_payload(
    tipo: str,
    contenido: str | bytes | int,
    password: str | None = None,
    nombre_archivo: str | None = None,
    comprimir: bool = False,
) -> int:
    if tipo == "texto":
        if not isinstance(contenido, str) or not contenido:
            raise ValueError("El mensaje de texto no puede estar vacío.")
        datos_internos = contenido.encode("utf-8")
    elif tipo == "archivo":
        if isinstance(contenido, int):
            if contenido < 0:
                raise ValueError("El tamaño del archivo no puede ser negativo.")
            longitud_archivo = contenido
        elif isinstance(contenido, bytes):
            longitud_archivo = len(contenido)
        else:
            raise TypeError("El contenido de archivo debe proporcionarse como bytes o tamaño.")
        if nombre_archivo is None:
            raise ValueError("Falta el nombre original del archivo.")
        if comprimir and isinstance(contenido, int):
            raise ValueError(
                "Para calcular el tamaño comprimido se necesitan los bytes del archivo."
            )
        datos_internos = empaquetar_archivo(
            nombre_archivo,
            contenido if isinstance(contenido, bytes) else b"",
        )
        if isinstance(contenido, int):
            longitud_interna = len(datos_internos) + longitud_archivo
        else:
            longitud_interna = len(datos_internos)
    else:
        raise ValueError("El tipo de contenido debe ser 'texto' o 'archivo'.")

    if comprimir:
        longitud_interna = len(zlib.compress(datos_internos))
    elif tipo == "texto":
        longitud_interna = len(datos_internos)

    if password is None:
        return len(MAGIA_PLANO) + longitud_interna
    return (
        len(MAGIA_CIFRADO)
        + TAM_SAL
        + TAM_NONCE
        + 16
        + longitud_interna
    )


def crear_payload(
    tipo: str,
    contenido: str | bytes,
    password: str | None = None,
    nombre_archivo: str | None = None,
    comprimir: bool = False,
) -> bytes:
    if tipo == "texto":
        if not isinstance(contenido, str) or not contenido:
            raise ValueError("El mensaje de texto no puede estar vacío.")
        datos = contenido.encode("utf-8")
    elif tipo == "archivo":
        if not isinstance(contenido, bytes):
            raise TypeError("El contenido de archivo debe proporcionarse como bytes.")
        if nombre_archivo is None:
            raise ValueError("Falta el nombre original del archivo.")
        datos = empaquetar_archivo(nombre_archivo, contenido)
    else:
        raise ValueError("El tipo de contenido debe ser 'texto' o 'archivo'.")

    if comprimir:
        datos = zlib.compress(datos)
        magia_plano = MAGIA_PLANO_COMPRIMIDO
        magia_cifrado = MAGIA_CIFRADO_COMPRIMIDO
    else:
        magia_plano = MAGIA_PLANO
        magia_cifrado = MAGIA_CIFRADO

    if password is None:
        return magia_plano + datos
    return magia_cifrado + cifrar_bytes(datos, password)


def decodificar_payload(
    payload: bytes,
    password: str | None = None,
) -> tuple[str, str | bytes, str | None]:
    if len(payload) < 4:
        raise ValueError("Datos ocultos incompletos o sin formato válido.")

    magia, datos = payload[:4], payload[4:]
    comprimido = magia in (MAGIA_PLANO_COMPRIMIDO, MAGIA_CIFRADO_COMPRIMIDO)
    if magia in (MAGIA_CIFRADO, MAGIA_CIFRADO_COMPRIMIDO):
        if password is None:
            raise ValueError("El contenido está cifrado; indica la contraseña.")
        datos = descifrar_bytes(datos, password)
    elif magia in (MAGIA_PLANO, MAGIA_PLANO_COMPRIMIDO):
        if password is not None:
            raise ValueError("El contenido no está cifrado.")
    else:
        raise ValueError("No se reconoció un encabezado válido de esta herramienta.")

    if comprimido:
        try:
            descompresor = zlib.decompressobj()
            datos = descompresor.decompress(datos)
            if not descompresor.eof or descompresor.unused_data:
                raise ValueError("El contenido comprimido está incompleto o corrupto.")
        except zlib.error as exc:
            raise ValueError("No se pudo descomprimir el contenido oculto.") from exc

    if datos.startswith(MAGIA_ARCHIVO):
        if len(datos) < len(MAGIA_ARCHIVO) + 2:
            raise ValueError("La cabecera del archivo oculto está incompleta.")
        inicio = len(MAGIA_ARCHIVO)
        longitud_nombre = int.from_bytes(datos[inicio : inicio + 2], "big")
        inicio += 2
        fin_nombre = inicio + longitud_nombre
        if longitud_nombre == 0 or fin_nombre > len(datos):
            raise ValueError("El nombre del archivo oculto es inválido.")
        try:
            nombre = datos[inicio:fin_nombre].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("El nombre del archivo no es UTF-8 válido.") from exc
        return (
            "archivo",
            datos[fin_nombre:],
            sanitizar_nombre_archivo(nombre, estricto=True),
        )

    try:
        return "texto", datos.decode("utf-8"), None
    except UnicodeDecodeError as exc:
        raise ValueError("Los datos extraídos no forman texto UTF-8 válido.") from exc
