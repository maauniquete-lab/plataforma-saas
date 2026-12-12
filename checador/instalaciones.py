"""Autorización de terminales y dispositivos personales (§47–51).

Las credenciales tienen la forma `<empresa_id>.<instalacion_id>.<secreto>`. La empresa del token solo sirve para
abrir el contexto de RLS donde se busca la instalación; el secreto se compara contra su hash guardado en esa
empresa. Un token alterado no encuentra nada (§98).
"""
import hashlib
import hmac
import secrets
import uuid
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .models import CredencialInstalacion, Instalacion

VIGENCIA_ACTIVACION = timedelta(hours=24)


class CredencialInvalida(Exception):
    pass


def _huella(secreto: str) -> str:
    return hashlib.sha256(secreto.encode()).hexdigest()


def _emitir(instalacion: Instalacion, uso: str, expira=None) -> str:
    secreto = secrets.token_urlsafe(32)
    CredencialInstalacion.objects.create(instalacion=instalacion, uso=uso, huella=_huella(secreto), expira=expira)
    return f"{instalacion.empresa_id}.{instalacion.id}.{secreto}"


def emitir_activacion(instalacion: Instalacion) -> str:
    """Código de un solo uso que el administrador muestra como QR o enlace en el dispositivo a autorizar."""
    return _emitir(instalacion, CredencialInstalacion.Uso.ACTIVACION, timezone.now() + VIGENCIA_ACTIVACION)


def separar(token: str) -> tuple[uuid.UUID, uuid.UUID, str]:
    try:
        empresa, instalacion, secreto = token.split(".", 2)
        return uuid.UUID(empresa), uuid.UUID(instalacion), secreto
    except (ValueError, AttributeError):
        raise CredencialInvalida() from None


def _buscar(instalacion_id, secreto, uso) -> CredencialInstalacion:
    ahora = timezone.now()
    for cred in CredencialInstalacion.objects.select_related("instalacion").filter(
        instalacion_id=instalacion_id, uso=uso, usada__isnull=True
    ):
        if hmac.compare_digest(cred.huella, _huella(secreto)) and (cred.expira is None or cred.expira > ahora):
            if cred.instalacion.revocada is None:
                return cred
    raise CredencialInvalida()


def activar(token_activacion: str, llave_publica_jwk: str) -> str:
    """Canjea el código de activación por la credencial de sesión del dispositivo y guarda su llave pública."""
    _, instalacion_id, secreto = separar(token_activacion)
    with transaction.atomic():
        cred = _buscar(instalacion_id, secreto, CredencialInstalacion.Uso.ACTIVACION)
        cred.usada = timezone.now()
        cred.save(update_fields=["usada"])
        instalacion = cred.instalacion
        instalacion.llave_publica = llave_publica_jwk
        instalacion.save(update_fields=["llave_publica"])
        return _emitir(instalacion, CredencialInstalacion.Uso.SESION)


def autenticar(token: str) -> Instalacion:
    _, instalacion_id, secreto = separar(token)
    return _buscar(instalacion_id, secreto, CredencialInstalacion.Uso.SESION).instalacion


def revocar(instalacion: Instalacion):
    """Terminal perdida o averiada (§51): deja de funcionar de inmediato."""
    instalacion.revocada = timezone.now()
    instalacion.save(update_fields=["revocada"])
