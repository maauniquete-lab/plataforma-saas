"""Alta manual de la primera empresa y su propietario (beta con aprobación manual, ADR-0006).

Lee ASTRO_EMPRESA, ASTRO_ADMIN_CORREO y ASTRO_ADMIN_PASSWORD. Si falta alguna, no hace nada. Es idempotente: si el
correo ya existe no cambia su contraseña. La contraseña la escribe el propietario en las variables de Railway; nunca
se imprime.
"""
import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from plataforma.identidad.models import Empresa, Membresia, Usuario


class Command(BaseCommand):
    help = "Crea la empresa inicial y su propietario a partir de variables de entorno."

    def handle(self, *args, **opciones):
        nombre = os.environ.get("ASTRO_EMPRESA", "").strip()
        correo = os.environ.get("ASTRO_ADMIN_CORREO", "").strip().lower()
        clave = os.environ.get("ASTRO_ADMIN_PASSWORD", "")
        if not (nombre and correo and clave):
            self.stdout.write("crear_empresa_inicial: sin variables, no se hace nada")
            return
        if Usuario.objects.filter(email=correo).exists():
            self.stdout.write("crear_empresa_inicial: el propietario ya existe")
            return
        try:
            validate_password(clave)
        except ValidationError as e:
            raise CommandError("ASTRO_ADMIN_PASSWORD no cumple la política: " + " ".join(e.messages)) from None
        with transaction.atomic():
            empresa = Empresa.objects.create(nombre=nombre)
            usuario = Usuario.objects.create_user(correo, clave)
            Membresia.objects.create(
                usuario=usuario, empresa=empresa, rol=Membresia.Rol.PROPIETARIO, propietario_principal=True
            )
        self.stdout.write("crear_empresa_inicial: empresa y propietario creados")
