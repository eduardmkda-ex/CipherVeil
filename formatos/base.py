"""Operaciones LSB compartidas por adaptadores que exponen bytes de muestras."""


def capacidad_util_bytes(total_unidades: int) -> int:
    if total_unidades < 0:
        raise ValueError("La cantidad de unidades no puede ser negativa.")
    return max(0, (total_unidades - 32) // 8)


def ocultar_en_buffer(
    buffer: bytes | bytearray,
    payload: bytes,
    paso: int = 1,
) -> bytes:
    if paso <= 0:
        raise ValueError("El paso entre unidades debe ser positivo.")
    if not payload:
        raise ValueError("El payload no puede estar vacío.")
    if len(payload) > 0xFFFFFFFF:
        raise ValueError("El payload supera el límite de la cabecera de 32 bits.")

    unidades = len(buffer) // paso
    capacidad = capacidad_util_bytes(unidades)
    if len(payload) > capacidad:
        raise ValueError(
            f"Los datos pesan {len(payload)} bytes y superan la capacidad útil "
            f"({capacidad} bytes)."
        )

    salida = bytearray(buffer)
    longitud = len(payload)
    total_bits = 32 + longitud * 8
    for indice_bit in range(total_bits):
        if indice_bit < 32:
            bit = (longitud >> (31 - indice_bit)) & 1
        else:
            indice_payload = indice_bit - 32
            bit = (
                payload[indice_payload // 8]
                >> (7 - indice_payload % 8)
            ) & 1
        indice_buffer = indice_bit * paso
        salida[indice_buffer] = (salida[indice_buffer] & 0xFE) | bit
    return bytes(salida)


def extraer_de_buffer(
    buffer: bytes | bytearray,
    paso: int = 1,
) -> bytes:
    if paso <= 0:
        raise ValueError("El paso entre unidades debe ser positivo.")

    unidades = len(buffer) // paso
    if unidades < 32:
        raise ValueError("El portador es demasiado pequeño para la cabecera.")

    longitud = 0
    for indice_bit in range(32):
        longitud = (longitud << 1) | (buffer[indice_bit * paso] & 1)

    capacidad = capacidad_util_bytes(unidades)
    if longitud <= 0 or longitud > capacidad:
        raise ValueError(
            "Cabecera inválida o corrupta: longitud fuera de rango "
            f"({longitud} bytes; máximo útil: {capacidad})."
        )

    payload = bytearray(longitud)
    for indice_bit in range(longitud * 8):
        bit = buffer[(32 + indice_bit) * paso] & 1
        payload[indice_bit // 8] |= bit << (7 - indice_bit % 8)
    return bytes(payload)
