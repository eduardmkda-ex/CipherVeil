import hashlib
import random


def generar_orden_canales(total_canales: int, password: str, cantidad: int) -> list[int]:
    """Devuelve 'cantidad' índices únicos de canal en orden pseudoaleatorio."""
    if not password:
        raise ValueError("La contraseña no puede estar vacía.")
    if cantidad < 0:
        raise ValueError("La cantidad de canales no puede ser negativa.")
    if cantidad > total_canales:
        raise ValueError("La imagen no tiene suficientes canales para dispersar los datos.")

    # Semilla determinista de 256 bits derivada de la contraseña
    digest = hashlib.sha256(password.encode("utf-8")).digest()
    semilla = int.from_bytes(digest, "big")
    rng = random.Random(semilla)

    # Muestreo sin reemplazo usando un rango perezoso vía Fisher-Yates parcial
    indices = list(range(total_canales))
    for i in range(cantidad):
        j = rng.randrange(i, total_canales)
        indices[i], indices[j] = indices[j], indices[i]

    return indices[:cantidad]