"""Geheimnisse in der Datenbank verschlüsseln (z. B. API-Schlüssel der KI-Anbieter je App).

Fernet (AES-128-CBC mit HMAC-SHA256) aus „cryptography“. Der Schlüssel wird mit HKDF aus
KI_SCHLUESSEL_KEY abgeleitet, ohne diese Einstellung aus SECRET_KEY. Wer ihn ändert, kann die
gespeicherten Werte nicht mehr lesen: entschluesseln() gibt dann None zurück, und die Oberfläche
bittet darum, den Schlüssel neu einzugeben.
"""
import base64

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings


def _fernet():
    material = str(settings.BAUKASTEN_KI_SCHLUESSEL_KEY).encode()
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"baukasten-geheim",
               info=b"ki-api-schluessel").derive(material)
    return Fernet(base64.urlsafe_b64encode(key))


def verschluesseln(text):
    return _fernet().encrypt(str(text).encode()).decode() if text else ""


def entschluesseln(token):
    """Klartext oder None, wenn der Wert fehlt oder mit einem anderen Schlüssel verschlüsselt wurde."""
    if not token:
        return None
    try:
        return _fernet().decrypt(str(token).encode()).decode()
    except (InvalidToken, ValueError):
        return None
