"""Asignación y verificación de PIN (§7, §8, docs/SECURITY.md)."""
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from plataforma.tenancy.contexto import exigir_empresa

from .models import Instalacion, IntentoPin, PinTrabajador, Trabajador

_hasher = PasswordHasher(**settings.PIN_ARGON2)

# PIN triviales que no se permiten (secuencias y repeticiones).
TRIVIALES = {"0000", "1111", "2222", "3333", "4444", "5555", "6666", "7777", "8888", "9999", "1234", "4321", "0123"}

# Espera progresiva por instalación (o IP si no hay instalación).
FALLOS_LIBRES = 5
VENTANA = timedelta(minutes=15)
ESPERA_BASE_S = 30
ESPERA_MAX_S = 15 * 60


class PinNoValido(ValueError):
    """Formato inválido o PIN trivial."""


class PinNoDisponible(ValueError):
    """Mensaje genérico: nunca revela que otro trabajador usa ese PIN."""


class PinIncorrecto(Exception):
    pass


@dataclass
class EsperaRequerida(Exception):
    segundos: int


def _llave_empresa(empresa_id) -> bytes:
    secreto = settings.PIN_HMAC_SECRET.encode()
    return hmac.new(secreto, f"pin:{empresa_id}".encode(), hashlib.sha256).digest()


def huella(pin: str, empresa_id=None) -> str:
    empresa_id = empresa_id or exigir_empresa()
    return hmac.new(_llave_empresa(empresa_id), pin.encode(), hashlib.sha256).hexdigest()


def validar_formato(pin: str):
    if not (isinstance(pin, str) and len(pin) == 4 and pin.isdigit()):
        raise PinNoValido("El PIN debe tener 4 dígitos")
    if pin in TRIVIALES:
        raise PinNoValido("Ese PIN es demasiado fácil de adivinar")


def asignar_pin(trabajador: Trabajador, pin: str):
    """Asigna o cambia el PIN. Si ya existe en la empresa, responde con un error genérico."""
    validar_formato(pin)
    try:
        with transaction.atomic():
            PinTrabajador.objects.update_or_create(
                trabajador=trabajador, defaults={"hash": _hasher.hash(pin), "huella": huella(pin)}
            )
    except IntegrityError:
        raise PinNoDisponible("Ese PIN no está disponible") from None


def generar_pin_temporal(trabajador: Trabajador, intentos: int = 50) -> str:
    """Restablecimiento asistido (§8): genera un PIN nuevo que se muestra una sola vez.

    El administrador nunca conoce el PIN anterior porque no se guarda.
    """
    for _ in range(intentos):
        pin = f"{secrets.randbelow(10_000):04d}"
        try:
            asignar_pin(trabajador, pin)
            return pin
        except (PinNoValido, PinNoDisponible):
            continue
    raise PinNoDisponible("No hay PIN disponibles; contacta a soporte")


def _espera_pendiente(instalacion: Instalacion | None, ip: str | None) -> int:
    ahora = timezone.now()
    filtro = {"instalacion": instalacion} if instalacion else {"instalacion__isnull": True, "ip": ip}
    recientes = list(
        IntentoPin.objects.filter(momento__gte=ahora - VENTANA, **filtro).order_by("-momento").values("exito", "momento")
    )
    fallos = 0
    for intento in recientes:
        if intento["exito"]:
            break
        fallos += 1
    if fallos < FALLOS_LIBRES:
        return 0
    espera = min(ESPERA_BASE_S * 2 ** (fallos - FALLOS_LIBRES), ESPERA_MAX_S)
    transcurrido = (ahora - recientes[0]["momento"]).total_seconds()
    return max(0, int(espera - transcurrido))


def verificar_pin(pin: str, instalacion: Instalacion | None = None, ip: str | None = None) -> Trabajador:
    """Identifica al trabajador por su PIN. Registra cada intento sin guardar el PIN."""
    espera = _espera_pendiente(instalacion, ip)
    if espera:
        raise EsperaRequerida(espera)
    trabajador = None
    if isinstance(pin, str) and len(pin) == 4 and pin.isdigit():
        registro = (
            PinTrabajador.objects.select_related("trabajador")
            .filter(huella=huella(pin), trabajador__estado=Trabajador.Estado.ACTIVO)
            .first()
        )
        if registro:
            try:
                _hasher.verify(registro.hash, pin)
                trabajador = registro.trabajador
            except VerificationError:
                trabajador = None
    IntentoPin.objects.create(instalacion=instalacion, ip=ip, exito=trabajador is not None, trabajador=trabajador)
    if trabajador is None:
        raise PinIncorrecto()
    return trabajador
