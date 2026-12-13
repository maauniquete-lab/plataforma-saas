"""Dominio plataforma.organizacion: centros, áreas y equipos (§40–42). Este PR crea Centros."""
from zoneinfo import available_timezones

from django.core.exceptions import ValidationError
from django.db import models

from plataforma.tenancy.modelos import ModeloDeEmpresa


def validar_zona_horaria(valor: str):
    if valor not in available_timezones():
        raise ValidationError("Zona horaria IANA no válida")


class Centro(ModeloDeEmpresa):
    nombre = models.CharField(max_length=120)
    zona_horaria = models.CharField(max_length=64, default="America/Mexico_City", validators=[validar_zona_horaria])
    activo = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["empresa", "nombre"], name="centro_nombre_unico")]

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        validar_zona_horaria(self.zona_horaria)
        super().save(*args, **kwargs)
