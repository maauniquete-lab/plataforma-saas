import uuid

from django.db import models

from .contexto import exigir_empresa


class EmpresaManager(models.Manager):
    """Manager por defecto de todo modelo de cliente: solo ve la empresa activa."""

    def get_queryset(self):
        return super().get_queryset().filter(empresa_id=exigir_empresa())


class ModeloDeEmpresa(models.Model):
    """Base de todo dato que pertenece a una empresa cliente.

    - `objects` filtra por la empresa activa (capa de aplicación).
    - `sin_filtro` no filtra en la aplicación; la base sigue aplicando RLS. Úsalo solo en código de sistema.
    - Al guardar sin empresa, toma la activa; nunca la recibe del navegador.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    empresa = models.ForeignKey("identidad.Empresa", on_delete=models.PROTECT, related_name="+", editable=False)

    objects = EmpresaManager()
    sin_filtro = models.Manager()

    class Meta:
        abstract = True
        base_manager_name = "sin_filtro"

    def save(self, *args, **kwargs):
        activa = exigir_empresa()
        if self.empresa_id is None:
            self.empresa_id = activa
        elif self.empresa_id != activa:
            raise PermissionError("No se puede guardar un registro de otra empresa")
        super().save(*args, **kwargs)
