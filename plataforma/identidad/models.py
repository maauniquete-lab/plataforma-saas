"""Dominio plataforma.identidad: empresas, usuarios administrativos y membresías.

Los trabajadores que checan con PIN NO son usuarios de este modelo: el PIN nunca da acceso administrativo (§7, §73).
"""
import uuid

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q


class Empresa(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nombre = models.CharField(max_length=200)
    activa = models.BooleanField(default=True)
    creada = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nombre


class UsuarioManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("El correo es obligatorio")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra)


class Usuario(AbstractUser):
    """Administrador de una o varias empresas. Entra con correo y contraseña; 2FA llega en un PR posterior."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    email = models.EmailField("correo", unique=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []
    objects = UsuarioManager()


class Membresia(models.Model):
    class Rol(models.TextChoices):
        PROPIETARIO = "PROPIETARIO", "Propietario/Administrador"
        RH = "RH", "RH/Personal"
        SUPERVISOR = "SUPERVISOR", "Supervisor"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="membresias")
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="membresias")
    rol = models.CharField(max_length=20, choices=Rol.choices)
    propietario_principal = models.BooleanField(default=False)
    activa = models.BooleanField(default=True)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["usuario", "empresa"], name="membresia_unica"),
            # Un solo propietario principal por empresa (§74).
            models.UniqueConstraint(
                fields=["empresa"], condition=Q(propietario_principal=True), name="un_propietario_principal"
            ),
        ]


class SegundoFactor(models.Model):
    """TOTP (RFC 6238) del administrador. El secreto se guarda cifrado; nunca en claro (§73)."""

    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name="segundo_factor", primary_key=True)
    secreto_cifrado = models.TextField()
    confirmado = models.DateTimeField(null=True)
    ultimo_paso = models.BigIntegerField(default=0, help_text="Último intervalo TOTP aceptado; evita reusar un código")


class CodigoRecuperacion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="codigos_recuperacion")
    huella = models.CharField(max_length=64)
    usado = models.DateTimeField(null=True)
