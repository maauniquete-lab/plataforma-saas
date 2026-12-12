"""Centro de Auditoría del cliente (§77): quién, qué, cuándo, antes, después y motivo. Solo inserción."""
from django.db import models

from plataforma.tenancy.modelos import ModeloDeEmpresa


class EventoAuditoria(ModeloDeEmpresa):
    momento = models.DateTimeField(auto_now_add=True, db_index=True)
    actor_id = models.UUIDField(null=True)
    actor_nombre = models.CharField(max_length=200)
    accion = models.CharField(max_length=60)
    objeto_tipo = models.CharField(max_length=60, blank=True)
    objeto_id = models.CharField(max_length=64, blank=True)
    antes = models.JSONField(null=True)
    despues = models.JSONField(null=True)
    motivo = models.TextField(blank=True)
    ip = models.GenericIPAddressField(null=True)


def registrar(request, accion: str, objeto=None, antes=None, despues=None, motivo: str = ""):
    usuario = getattr(request, "user", None)
    autenticado = bool(usuario and usuario.is_authenticated)
    return EventoAuditoria.objects.create(
        actor_id=usuario.id if autenticado else None,
        actor_nombre=usuario.email if autenticado else "sistema",
        accion=accion,
        objeto_tipo=type(objeto).__name__ if objeto is not None else "",
        objeto_id=str(getattr(objeto, "pk", "")) if objeto is not None else "",
        antes=antes,
        despues=despues,
        motivo=motivo,
        ip=(request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR")) if request else None,
    )
