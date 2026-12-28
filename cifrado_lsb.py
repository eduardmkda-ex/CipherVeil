import os
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

TAM_SAL = 16
TAM_NONCE = 12
ITERACIONES_PBKDF2 = 200_000


def derivar_clave_aes256(password: str, sal: bytes) -> bytes:
    """Deriva una clave de 32 bytes (AES-256) a partir de una contraseña y una sal."""
    if not password:
        raise ValueError("La contraseña no puede estar vacía.")

    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=sal,
        iterations=ITERACIONES_PBKDF2,
    )
    return kdf.derive(password.encode("utf-8"))


def cifrar_bytes(datos: bytes, password: str) -> bytes:
    """Cifra bytes y devuelve sal (16) + nonce (12) + ciphertext con tag GCM."""
    sal = os.urandom(TAM_SAL)
    nonce = os.urandom(TAM_NONCE)
    clave = derivar_clave_aes256(password, sal)

    aesgcm = AESGCM(clave)
    ciphertext = aesgcm.encrypt(nonce, datos, associated_data=None)
    return sal + nonce + ciphertext


def cifrar_mensaje(mensaje: str, password: str) -> bytes:
    """Cifra texto UTF-8 y devuelve el paquete AES-GCM."""
    return cifrar_bytes(mensaje.encode("utf-8"), password)


def descifrar_bytes(paquete: bytes, password: str) -> bytes:
    """Valida y descifra un paquete de bytes generado por cifrar_bytes."""
    minimo = TAM_SAL + TAM_NONCE + 16  # 16 bytes mínimos del tag GCM
    if len(paquete) < minimo:
        raise ValueError("El paquete cifrado está incompleto o corrupto.")

    sal = paquete[:TAM_SAL]
    nonce = paquete[TAM_SAL : TAM_SAL + TAM_NONCE]
    ciphertext = paquete[TAM_SAL + TAM_NONCE :]

    clave = derivar_clave_aes256(password, sal)
    aesgcm = AESGCM(clave)

    try:
        plano = aesgcm.decrypt(nonce, ciphertext, associated_data=None)
    except InvalidTag as exc:
        raise ValueError(
            "Contraseña incorrecta o imagen/datos alterados (falló autenticación GCM)."
        ) from exc

    return plano


def descifrar_mensaje(paquete: bytes, password: str) -> str:
    """Valida y descifra texto UTF-8 generado por cifrar_mensaje."""
    plano = descifrar_bytes(paquete, password)
    try:
        return plano.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("El contenido descifrado no es UTF-8 válido.") from exc