from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET

from plataforma.tenancy.vistas import requiere_empresa

from .models import Centro


def _centro(c: Centro) -> dict:
    return {"id": str(c.id), "nombre": c.nombre, "zona_horaria": c.zona_horaria, "activo": c.activo}


@require_GET
@requiere_empresa
def centros(request):
    return JsonResponse({"centros": [_centro(c) for c in Centro.objects.order_by("nombre")]})


@require_GET
@requiere_empresa
def centro(request, centro_id):
    return JsonResponse(_centro(get_object_or_404(Centro.objects, pk=centro_id)))
