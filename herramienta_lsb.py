from getpass import getpass
from pathlib import Path
import tkinter as tk
from tkinter import filedialog
from PIL import Image, UnidentifiedImageError

from cifrado_lsb import cifrar_mensaje, descifrar_mensaje
from dispersion_lsb import generar_orden_canales
from formatos import normalizar_ruta_salida, obtener_adaptador
from formatos.base import extraer_de_buffer, ocultar_en_buffer
from formatos.contenido import (
    MAGIA_CIFRADO,
    MAGIA_CIFRADO_COMPRIMIDO,
    MAGIA_PLANO,
    MAGIA_PLANO_COMPRIMIDO,
    calcular_longitud_payload,
    crear_payload,
    decodificar_payload,
    sanitizar_nombre_archivo,
)


def seleccionar_imagen_ventana(titulo: str = "Selecciona una imagen PNG") -> str:
    """Abre el cuadro de diálogo del sistema para elegir un archivo PNG."""
    raiz = tk.Tk()
    raiz.withdraw()
    raiz.attributes("-topmost", True)
    ruta = filedialog.askopenfilename(
        title=titulo,
        filetypes=[("Imágenes PNG", "*.png"), ("Todos los archivos", "*.*")],
    )
    raiz.destroy()
    return ruta


def cargar_imagen_png(ruta_str: str) -> Image.Image:
    """Valida que el archivo exista, sea PNG y devuelve una copia en RGB."""
    ruta = Path(ruta_str.strip().strip('"'))

    if not ruta.exists() or not ruta.is_file():
        raise FileNotFoundError(f"No se encontró el archivo: {ruta}")

    if ruta.suffix.lower() != ".png":
        raise ValueError(
            f"'{ruta.name}' tiene extensión '{ruta.suffix}'. "
            "Selecciona un archivo .png para conservar los bits ocultos."
        )

    try:
        with Image.open(ruta) as img:
            return img.convert("RGB")
    except UnidentifiedImageError as exc:
        raise ValueError(f"'{ruta}' no es una imagen válida.") from exc


def asegurar_ruta_png(ruta_salida_str: str) -> Path:
    """Normaliza la ruta de salida para guardar siempre en formato .png."""
    ruta = Path(ruta_salida_str.strip().strip('"'))
    if ruta.suffix.lower() != ".png":
        return ruta.with_suffix(".png")
    return ruta


def confirmar_sobrescritura(ruta: Path) -> bool:
    """Solicita permiso antes de reemplazar un archivo existente."""
    if not ruta.exists():
        return True

    respuesta = input(f"'{ruta}' ya existe. ¿Deseas sobrescribirlo? (s/n): ").strip().lower()
    if respuesta == "s":
        return True

    print("Operación cancelada; no se sobrescribió el archivo.")
    return False


def capacidad_util_bytes(imagen: Image.Image) -> int:
    """Calcula la capacidad útil en bytes descontando la cabecera de 32 bits."""
    ancho, alto = imagen.size
    total_bits = ancho * alto * 3
    return max(0, (total_bits - 32) // 8)


def solicitar_imagen_png(titulo: str = "Selecciona una imagen PNG") -> Image.Image | None:
    """Permite elegir una imagen PNG por ventana o por ruta y devuelve la imagen RGB."""
    print("\n--- Seleccionar imagen PNG ---")
    print("1. Elegir desde ventana")
    print("2. Escribir ruta o nombre de archivo")
    opcion = input("Opción (1/2): ").strip()

    if opcion == "1":
        ruta_str = seleccionar_imagen_ventana(titulo)
    elif opcion == "2":
        ruta_str = input("Ruta del archivo PNG (ej. prueba.png): ")
    else:
        print("Opción no válida.")
        return None

    if not ruta_str:
        print("No se seleccionó ningún archivo.")
        return None

    imagen = cargar_imagen_png(ruta_str)
    ancho, alto = imagen.size
    cap = capacidad_util_bytes(imagen)
    print(f"Imagen lista: {ancho}x{alto} ({imagen.mode}) | Capacidad útil: {cap} bytes.")
    return imagen


def ocultar_bytes_lsb(imagen: Image.Image, payload: bytes) -> tuple[Image.Image, int]:
    """Oculta bytes arbitrarios con cabecera de 32 bits en los LSB de RGB."""
    if imagen.mode != "RGB":
        raise ValueError("El motor LSB requiere una imagen RGB.")
    salida = ocultar_en_buffer(imagen.tobytes(), payload)
    return Image.frombytes("RGB", imagen.size, salida), len(payload)


def extraer_bytes_lsb(imagen: Image.Image) -> bytes:
    """Extrae el payload completo usando la cabecera de 32 bits."""
    if imagen.mode != "RGB":
        raise ValueError("El motor LSB requiere una imagen RGB.")
    return extraer_de_buffer(imagen.tobytes())


def ocultar_mensaje_lsb(
    imagen: Image.Image,
    mensaje: str,
    password: str | None = None,
) -> tuple[Image.Image, int]:
    """Oculta un mensaje en texto plano o cifrado con AES-256-GCM."""
    if not mensaje:
        raise ValueError("El mensaje no puede estar vacío.")

    if password is not None:
        paquete = cifrar_mensaje(mensaje, password)
        payload = MAGIA_CIFRADO + paquete
    else:
        payload = MAGIA_PLANO + mensaje.encode("utf-8")

    return ocultar_bytes_lsb(imagen, payload)


def extraer_mensaje_lsb(imagen: Image.Image, password: str | None = None) -> str:
    """Extrae y decodifica un mensaje plano o cifrado según su prefijo."""
    payload = extraer_bytes_lsb(imagen)

    if len(payload) < 4:
        raise ValueError("Datos ocultos incompletos o sin formato válido.")

    magia, contenido = payload[:4], payload[4:]

    if magia == MAGIA_CIFRADO:
        if password is None:
            raise ValueError("Este PNG contiene un mensaje cifrado; indica la contraseña.")
        return descifrar_mensaje(contenido, password)

    if magia == MAGIA_PLANO:
        if password is not None:
            raise ValueError("Este PNG no está cifrado (es texto plano).")
        try:
            return contenido.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Los datos extraídos no forman texto UTF-8 válido.") from exc

    raise ValueError("No se reconoció un encabezado válido de esta herramienta.")


def _obtener_pixeles_rgb(imagen: Image.Image) -> list[tuple[int, int, int]]:
    """Obtiene los píxeles RGB con una API compatible con distintas versiones de Pillow."""
    get_flattened_data = getattr(imagen, "get_flattened_data", None)
    if get_flattened_data is not None:
        return list(get_flattened_data())

    datos = imagen.tobytes()
    return [tuple(datos[i : i + 3]) for i in range(0, len(datos), 3)]


def ocultar_bytes_lsb_disperso(
    imagen: Image.Image,
    payload: bytes,
    password: str,
) -> tuple[Image.Image, int]:
    """Oculta cabecera (32 bits) + payload en canales RGB dispersos por contraseña."""
    if not payload:
        raise ValueError("El payload no puede estar vacío.")

    longitud_bytes = len(payload)
    capacidad = capacidad_util_bytes(imagen)
    if longitud_bytes > capacidad:
        raise ValueError(
            f"Los datos pesan {longitud_bytes} bytes y superan la capacidad útil "
            f"({capacidad} bytes)."
        )

    bits = format(longitud_bytes, "032b") + "".join(format(b, "08b") for b in payload)
    total_bits = len(bits)

    copia = imagen.copy()
    pixeles = _obtener_pixeles_rgb(copia)
    total_canales = len(pixeles) * 3

    orden = generar_orden_canales(total_canales, password, total_bits)

    for pos_bit, idx_canal in enumerate(orden):
        idx_pixel = idx_canal // 3
        canal = idx_canal % 3
        r, g, b = pixeles[idx_pixel]
        canales = [r, g, b]
        bit = int(bits[pos_bit])
        canales[canal] = (canales[canal] & 254) | bit
        pixeles[idx_pixel] = tuple(canales)

    copia.putdata(pixeles)
    return copia, longitud_bytes


def extraer_bytes_lsb_disperso(imagen: Image.Image, password: str) -> bytes:
    """Extrae cabecera (32 bits) y payload desde canales RGB dispersos."""
    pixeles = _obtener_pixeles_rgb(imagen)
    total_canales = len(pixeles) * 3

    if total_canales < 32:
        raise ValueError("La imagen es demasiado pequeña para contener una cabecera.")

    # 1. Leer cabecera de 32 bits en el orden derivado de la contraseña
    orden_cabecera = generar_orden_canales(total_canales, password, 32)
    bits_cabecera = "".join(
        str(pixeles[idx // 3][idx % 3] & 1) for idx in orden_cabecera
    )

    longitud_bytes = int(bits_cabecera, 2)
    capacidad_util = capacidad_util_bytes(imagen)
    if longitud_bytes <= 0 or longitud_bytes > capacidad_util:
        raise ValueError(
            "Cabecera inválida o contraseña incorrecta "
            f"({longitud_bytes} bytes; máximo útil: {capacidad_util})."
        )

    # 2. Regenerar orden completo para cabecera + cuerpo y leer el cuerpo
    total_bits = 32 + (longitud_bytes * 8)
    orden_completo = generar_orden_canales(total_canales, password, total_bits)
    cuerpo_bits = "".join(
        str(pixeles[idx // 3][idx % 3] & 1) for idx in orden_completo[32:]
    )

    return bytes(int(cuerpo_bits[i : i + 8], 2) for i in range(0, len(cuerpo_bits), 8))


def ocultar_mensaje_lsb_disperso(
    imagen: Image.Image,
    mensaje: str,
    password: str,
) -> tuple[Image.Image, int]:
    """Cifra con AES-256-GCM y oculta con dispersión LSB."""
    if not mensaje:
        raise ValueError("El mensaje no puede estar vacío.")
    payload = MAGIA_CIFRADO + cifrar_mensaje(mensaje, password)
    return ocultar_bytes_lsb_disperso(imagen, payload, password)


def extraer_mensaje_lsb_disperso(imagen: Image.Image, password: str) -> str:
    """Extrae con dispersión LSB y descifra con AES-256-GCM."""
    payload = extraer_bytes_lsb_disperso(imagen, password)
    if len(payload) < 4 or payload[:4] != MAGIA_CIFRADO:
        raise ValueError("No se encontró un paquete cifrado válido o la clave no coincide.")
    return descifrar_mensaje(payload[4:], password)


def capacidad_formato(ruta_portadora: str | Path) -> int:
    """Devuelve la capacidad útil del portador PNG, BMP o WAV PCM."""
    adaptador = obtener_adaptador(ruta_portadora)
    return adaptador.capacidad(ruta_portadora)


def informacion_formato(ruta_portadora: str | Path) -> dict[str, int | str]:
    """Devuelve capacidad y metadatos básicos del portador."""
    adaptador = obtener_adaptador(ruta_portadora)
    return adaptador.informacion(ruta_portadora)


def diagnosticar_capacidad(
    ruta_portadora: str | Path,
) -> dict[str, int | str | bool]:
    """Lee formato, capacidad útil y firma LSB sin modificar el portador."""
    adaptador = obtener_adaptador(ruta_portadora)
    informacion = adaptador.informacion(ruta_portadora)
    firma: bytes | None = None
    try:
        payload = adaptador.extraer(ruta_portadora)
    except ValueError:
        pass
    else:
        firma = payload[:4]

    return {
        **informacion,
        "firma": (
            firma.decode("ascii")
            if firma in (
                MAGIA_PLANO,
                MAGIA_CIFRADO,
                MAGIA_PLANO_COMPRIMIDO,
                MAGIA_CIFRADO_COMPRIMIDO,
            )
            else "ninguna"
        ),
        "porta_pln1": firma == MAGIA_PLANO,
        "porta_enc1": firma == MAGIA_CIFRADO,
    }


def longitud_payload_contenido(
    tipo: str,
    contenido: str | bytes | int,
    password: str | None = None,
    nombre_archivo: str | None = None,
    comprimir: bool = False,
) -> int:
    """Calcula el tamaño final del payload, incluidos encabezados y cifrado."""
    return calcular_longitud_payload(
        tipo,
        contenido,
        password,
        nombre_archivo,
        comprimir,
    )


def ocultar_contenido(
    ruta_portadora: str | Path,
    ruta_salida: str | Path,
    tipo: str,
    contenido: str | bytes,
    password: str | None = None,
    nombre_archivo: str | None = None,
    disperso: bool = False,
    comprimir: bool = False,
) -> tuple[int, int, Path]:
    """Empaqueta texto/archivo, valida capacidad y guarda el portador con el payload."""
    adaptador = obtener_adaptador(ruta_portadora)
    salida = normalizar_ruta_salida(ruta_salida, ruta_portadora)
    payload = crear_payload(
        tipo,
        contenido,
        password,
        nombre_archivo,
        comprimir,
    )
    capacidad = adaptador.capacidad(ruta_portadora)
    if len(payload) > capacidad:
        raise ValueError(
            f"El payload requiere {len(payload):,} bytes y el portador admite "
            f"{capacidad:,} bytes útiles."
        )
    adaptador.ocultar(
        ruta_portadora,
        salida,
        payload,
        password=password,
        disperso=disperso,
    )
    return len(payload), capacidad, salida


def extraer_contenido(
    ruta_portadora: str | Path,
    password: str | None = None,
    disperso: bool = False,
) -> tuple[str, str | bytes, str | None]:
    """Extrae y desempaqueta un texto heredado o un archivo empaquetado."""
    adaptador = obtener_adaptador(ruta_portadora)
    payload = adaptador.extraer(
        ruta_portadora,
        password=password,
        disperso=disperso,
    )
    return decodificar_payload(payload, password)


def _cli_ocultar_contenido() -> None:
    ruta_portadora = input("Ruta del portador PNG/BMP/WAV: ").strip().strip('"')
    if not ruta_portadora:
        print("Operación cancelada: no seleccionaste un portador.")
        return

    tipo_opcion = input("Contenido: 1) Texto  2) Archivo: ").strip()
    if tipo_opcion == "1":
        tipo = "texto"
        contenido: str | bytes | int = input("Escribe el mensaje: ")
        contenido_para_ocultar: str | bytes = contenido
        nombre_archivo = None
        ruta_archivo = None
    elif tipo_opcion == "2":
        tipo = "archivo"
        ruta_archivo = Path(input("Ruta del archivo que deseas ocultar: ").strip().strip('"'))
        if not ruta_archivo.is_file():
            raise FileNotFoundError(f"No se encontró el archivo: {ruta_archivo}")
        contenido = ruta_archivo.stat().st_size
        contenido_para_ocultar = b""
        nombre_archivo = sanitizar_nombre_archivo(ruta_archivo.name)
    else:
        raise ValueError("Elige Texto (1) o Archivo (2).")

    modo = input(
        "Modo: 1) Plano  2) AES-256-GCM  3) AES-256-GCM + Disperso: "
    ).strip()
    if modo not in ("1", "2", "3"):
        raise ValueError("El modo seleccionado no es válido.")

    password = None
    if modo in ("2", "3"):
        password = getpass("Contraseña: ")
        confirmacion = getpass("Confirma la contraseña: ")
        if password != confirmacion:
            print("Las contraseñas no coinciden.")
            return

    requerido = longitud_payload_contenido(
        tipo, contenido, password, nombre_archivo
    )
    capacidad = capacidad_formato(ruta_portadora)
    if requerido > capacidad:
        raise ValueError(
            f"El contenido requiere {requerido:,} bytes y el portador admite "
            f"{capacidad:,} bytes útiles."
        )

    ruta_salida_texto = input(
        "Ruta de salida (se conserva la extensión del portador): "
    ).strip().strip('"')
    if not ruta_salida_texto:
        print("Operación cancelada: no indicaste una ruta de salida.")
        return
    ruta_salida = normalizar_ruta_salida(ruta_salida_texto, ruta_portadora)
    if not confirmar_sobrescritura(ruta_salida):
        return

    if tipo == "archivo":
        contenido_para_ocultar = ruta_archivo.read_bytes()
    usados, capacidad, ruta = ocultar_contenido(
        ruta_portadora,
        ruta_salida,
        tipo,
        contenido_para_ocultar,
        password=password,
        nombre_archivo=nombre_archivo,
        disperso=modo == "3",
        comprimir=False,
    )
    porcentaje = 100 * usados / capacidad if capacidad else 0
    print(
        f"Listo: {usados:,}/{capacidad:,} bytes "
        f"({porcentaje:.1f}%) guardados en '{ruta}'."
    )


def _cli_extraer_contenido() -> None:
    ruta_portadora = input("Ruta del portador PNG/BMP/WAV: ").strip().strip('"')
    if not ruta_portadora:
        print("Operación cancelada: no seleccionaste un portador.")
        return

    modo = input("Modo de extracción: 1) Plano  2) AES-256-GCM  3) + Disperso: ").strip()
    if modo not in ("1", "2", "3"):
        raise ValueError("El modo seleccionado no es válido.")
    password = getpass("Contraseña: ") if modo in ("2", "3") else None
    tipo, contenido, nombre = extraer_contenido(
        ruta_portadora,
        password=password,
        disperso=modo == "3",
    )
    if tipo == "texto":
        print(f"\nMensaje recuperado:\n{contenido}")
        return

    nombre_seguro = sanitizar_nombre_archivo(nombre or "archivo_recuperado")
    ruta_texto = input(
        f"Ruta para guardar el archivo [Enter = {nombre_seguro}]: "
    ).strip().strip('"')
    destino = Path(ruta_texto) if ruta_texto else Path(nombre_seguro)
    if destino.exists() and destino.is_dir():
        destino = destino / nombre_seguro
    if not confirmar_sobrescritura(destino):
        return
    destino.write_bytes(contenido)
    print(f"Archivo recuperado ({len(contenido):,} bytes): '{destino}'.")


def main() -> None:
    while True:
        print("\n=== Herramienta de Esteganografía LSB (PNG/BMP/WAV PCM) ===")
        print("1. Consultar capacidad útil de PNG/BMP/WAV")
        print("2. Ocultar mensaje (texto plano)")
        print("3. Extraer mensaje (texto plano)")
        print("4. Ocultar mensaje CIFRADO (AES-256-GCM)")
        print("5. Extraer mensaje CIFRADO (AES-256-GCM)")
        print("6. Ocultar mensaje CIFRADO + DISPERSO (AES-256-GCM)")
        print("7. Extraer mensaje CIFRADO + DISPERSO (AES-256-GCM)")
        print("9. Ocultar contenido (Texto o Archivo; PNG/BMP/WAV)")
        print("10. Extraer contenido (Texto o Archivo; PNG/BMP/WAV)")
        print("8. Salir")
        opcion = input("Elige una opción: ").strip()

        try:
            if opcion == "1":
                ruta = input("Ruta del portador PNG/BMP/WAV: ").strip().strip('"')
                if ruta:
                    info = informacion_formato(ruta)
                    pixeles = (
                        f" | {info['pixeles']:,} píxeles"
                        if "pixeles" in info
                        else ""
                    )
                    print(
                        f"{info['formato']} | {info['dimensiones']}{pixeles} | "
                        f"{info['capacidad']:,} bytes útiles."
                    )
                else:
                    print("Operación cancelada: no seleccionaste un portador.")

            elif opcion in ("2", "4"):
                cifrado = opcion == "4"
                titulo = (
                    "Selecciona PNG portadora (cifrado)"
                    if cifrado
                    else "Selecciona PNG portadora"
                )
                imagen = solicitar_imagen_png(titulo)
                if imagen is None:
                    continue

                mensaje = input("Escribe el mensaje a ocultar: ")
                password = None
                if cifrado:
                    password = getpass("Contraseña (no se mostrará en pantalla): ")
                    confirmacion = getpass("Confirma la contraseña: ")
                    if password != confirmacion:
                        print("Las contraseñas no coinciden.")
                        continue

                imagen_salida, n_bytes = ocultar_mensaje_lsb(imagen, mensaje, password)

                ruta_salida_raw = input(
                    "Nombre o ruta de salida (ej. secreta_enc.png): "
                ).strip()
                if not ruta_salida_raw:
                    print("Operación cancelada: no indicaste archivo de salida.")
                    continue

                ruta_salida = asegurar_ruta_png(ruta_salida_raw)
                if not confirmar_sobrescritura(ruta_salida):
                    continue
                imagen_salida.save(ruta_salida, format="PNG")
                modo = "cifrado" if cifrado else "plano"
                print(f"Listo: se ocultaron {n_bytes} bytes ({modo}) en '{ruta_salida}'.")

            elif opcion in ("3", "5"):
                cifrado = opcion == "5"
                titulo = (
                    "Selecciona PNG con mensaje cifrado"
                    if cifrado
                    else "Selecciona PNG con mensaje"
                )
                imagen = solicitar_imagen_png(titulo)
                if imagen is None:
                    continue

                password = getpass("Contraseña: ") if cifrado else None
                mensaje = extraer_mensaje_lsb(imagen, password)
                print(f"\nMensaje recuperado:\n{mensaje}")

            elif opcion == "6":
                imagen = solicitar_imagen_png("Selecciona PNG portadora (disperso)")
                if imagen is None:
                    continue

                mensaje = input("Escribe el mensaje a ocultar: ")
                password = getpass("Contraseña (no se mostrará en pantalla): ")
                confirmacion = getpass("Confirma la contraseña: ")
                if password != confirmacion:
                    print("Las contraseñas no coinciden.")
                    continue

                imagen_salida, n_bytes = ocultar_mensaje_lsb_disperso(
                    imagen, mensaje, password
                )
                ruta_salida_raw = input(
                    "Nombre o ruta de salida (ej. secreta_disp.png): "
                ).strip()
                if not ruta_salida_raw:
                    print("Operación cancelada: no indicaste archivo de salida.")
                    continue

                ruta_salida = asegurar_ruta_png(ruta_salida_raw)
                if not confirmar_sobrescritura(ruta_salida):
                    continue
                imagen_salida.save(ruta_salida, format="PNG")
                print(
                    f"Listo: se ocultaron {n_bytes} bytes (cifrado + disperso) "
                    f"en '{ruta_salida}'."
                )

            elif opcion == "7":
                imagen = solicitar_imagen_png("Selecciona PNG con mensaje disperso")
                if imagen is None:
                    continue

                password = getpass("Contraseña: ")
                mensaje = extraer_mensaje_lsb_disperso(imagen, password)
                print(f"\nMensaje recuperado:\n{mensaje}")

            elif opcion == "9":
                _cli_ocultar_contenido()

            elif opcion == "10":
                _cli_extraer_contenido()

            elif opcion == "8":
                print("Cerrando herramienta.")
                break

            else:
                print("Opción no válida. Intenta de nuevo.")

        except Exception as err:
            print(f"\nError: {err}")


if __name__ == "__main__":
    main()