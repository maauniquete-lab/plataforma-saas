"""Criptografía para el modo sin conexión (ADR-0003).

- El kiosco cifra el PIN con la llave pública de sincronización del servidor (RSA-OAEP SHA-256). La tableta no
  puede descifrarlo, así que robarla no revela ningún PIN. El servidor lo descifra al sincronizar.
- Cada instalación firma sus eventos con su llave Web Crypto (ECDSA P-256, SHA-256) creada al activarse.
"""
import base64
import json
from functools import lru_cache

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from django.conf import settings


class SobreInvalido(Exception):
    pass


def _b64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


@lru_cache(maxsize=1)
def _llave_privada() -> rsa.RSAPrivateKey:
    return serialization.load_pem_private_key(settings.SYNC_RSA_PRIVATE_KEY_PEM.encode(), password=None)


def llave_publica_pem() -> str:
    return _llave_privada().public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()


def _oaep():
    return padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def cifrar_pin(pin: str, evento_id: str) -> str:
    """Lo usa el cliente; aquí existe para pruebas y para documentar el formato."""
    datos = json.dumps({"pin": pin, "id": evento_id}).encode()
    return base64.urlsafe_b64encode(_llave_privada().public_key().encrypt(datos, _oaep())).decode()


def descifrar_pin(sobre: str, evento_id: str) -> str:
    """Devuelve el PIN solo si el sobre fue hecho para este evento (no se puede reutilizar en otro)."""
    try:
        datos = json.loads(_llave_privada().decrypt(_b64(sobre), _oaep()))
    except Exception:
        raise SobreInvalido() from None
    if datos.get("id") != evento_id:
        raise SobreInvalido()
    return str(datos.get("pin", ""))


def mensaje_firmado(evento: dict) -> bytes:
    campos = ("id", "tipo", "hora_dispositivo", "contador_local", "folio_provisional")
    return "|".join(str(evento.get(c) or "") for c in campos).encode()


def verificar_firma(llave_publica_jwk: str, evento: dict, firma_b64: str) -> bool:
    """Firma ECDSA P-256 en formato Web Crypto (r||s, 64 bytes)."""
    try:
        jwk = json.loads(llave_publica_jwk)
        numeros = ec.EllipticCurvePublicNumbers(
            int.from_bytes(_b64(jwk["x"]), "big"), int.from_bytes(_b64(jwk["y"]), "big"), ec.SECP256R1()
        )
        firma = _b64(firma_b64)
        if len(firma) != 64:
            return False
        der = encode_dss_signature(int.from_bytes(firma[:32], "big"), int.from_bytes(firma[32:], "big"))
        numeros.public_key().verify(der, mensaje_firmado(evento), ec.ECDSA(hashes.SHA256()))
        return True
    except (InvalidSignature, KeyError, ValueError, TypeError):
        return False
