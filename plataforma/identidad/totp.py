"""Segundo factor TOTP para administradores (§73). Obligatorio para el propietario.

- El secreto se cifra con Fernet usando `TOTP_ENCRYPTION_KEY` (distinta de SECRET_KEY en producción).
- Un código aceptado no se puede reusar: se guarda el último intervalo aceptado.
- 10 códigos de recuperación de un solo uso; solo se guarda su HMAC.
"""
import base64
import hashlib
import hmac
import secrets

import pyotp
import segno
from cryptography.fernet import Fernet
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import CodigoRecuperacion, SegundoFactor, Usuario

EMISOR = "Checador"
CODIGOS_RECUPERACION = 10


def _fernet() -> Fernet:
    llave = hashlib.sha256(settings.TOTP_ENCRYPTION_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(llave))


def _secreto(sf: SegundoFactor) -> str:
    return _fernet().decrypt(sf.secreto_cifrado.encode()).decode()


def _huella(codigo: str) -> str:
    normal = codigo.replace("-", "").replace(" ", "").upper()
    return hmac.new(settings.SECRET_KEY.encode(), normal.encode(), hashlib.sha256).hexdigest()


def tiene_segundo_factor(usuario: Usuario) -> bool:
    return SegundoFactor.objects.filter(usuario=usuario, confirmado__isnull=False).exists()


def iniciar_registro(usuario: Usuario) -> tuple[str, str, str]:
    """Crea un secreto, o reusa el pendiente de confirmar para no invalidar lo que ya se escaneó.
    Devuelve secreto, URI otpauth y QR en SVG."""
    existente = SegundoFactor.objects.filter(usuario=usuario).first()
    if existente and existente.confirmado:
        raise ValueError("El segundo factor ya está activo")
    if existente:
        secreto = _secreto(existente)
    else:
        secreto = pyotp.random_base32()
        SegundoFactor.objects.create(usuario=usuario, secreto_cifrado=_fernet().encrypt(secreto.encode()).decode())
    uri = pyotp.TOTP(secreto).provisioning_uri(name=usuario.email, issuer_name=EMISOR)
    svg = segno.make(uri, error="m").svg_inline(scale=4, dark="#1c1c1a", light="#ffffff")
    return secreto, uri, svg


def _aceptar(sf: SegundoFactor, codigo: str) -> bool:
    totp = pyotp.TOTP(_secreto(sf))
    ahora = timezone.now().timestamp()
    paso_actual = int(ahora // totp.interval)
    for desfase in (-1, 0, 1):
        paso = paso_actual + desfase
        if paso > sf.ultimo_paso and hmac.compare_digest(totp.generate_otp(paso), codigo.strip()):
            sf.ultimo_paso = paso
            sf.save(update_fields=["ultimo_paso", "confirmado"])
            return True
    return False


@transaction.atomic
def confirmar_registro(usuario: Usuario, codigo: str) -> list[str] | None:
    """Confirma con un primer código válido. Devuelve los códigos de recuperación (se muestran una vez)."""
    sf = SegundoFactor.objects.select_for_update().filter(usuario=usuario, confirmado__isnull=True).first()
    if not sf:
        return None
    sf.confirmado = timezone.now()
    if not _aceptar(sf, codigo):
        return None
    usuario.codigos_recuperacion.all().delete()
    codigos = []
    for _ in range(CODIGOS_RECUPERACION):
        crudo = base64.b32encode(secrets.token_bytes(10)).decode()[:10]
        codigos.append(f"{crudo[:5]}-{crudo[5:]}")
        CodigoRecuperacion.objects.create(usuario=usuario, huella=_huella(crudo))
    return codigos


@transaction.atomic
def verificar(usuario: Usuario, codigo: str) -> str | None:
    """Acepta un código TOTP o uno de recuperación. Devuelve 'TOTP', 'RECUPERACION' o None."""
    sf = SegundoFactor.objects.select_for_update().filter(usuario=usuario, confirmado__isnull=False).first()
    if not sf:
        return None
    if codigo.strip().isdigit() and _aceptar(sf, codigo):
        return "TOTP"
    actualizados = CodigoRecuperacion.objects.filter(
        usuario=usuario, huella=_huella(codigo), usado__isnull=True
    ).update(usado=timezone.now())
    return "RECUPERACION" if actualizados else None


def desactivar(usuario: Usuario):
    """Solo soporte, tras verificar identidad por fuera (§73). Queda en la auditoría de quien lo pide."""
    SegundoFactor.objects.filter(usuario=usuario).delete()
    usuario.codigos_recuperacion.all().delete()
