from functools import wraps

from django.http import JsonResponse


def requiere_empresa(vista):
    """La vista solo corre con usuario autenticado y empresa activa validada por EmpresaMiddleware."""

    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "no_autenticado"}, status=401)
        if request.empresa_id is None:
            return JsonResponse({"error": "sin_empresa"}, status=403)
        return vista(request, *args, **kwargs)

    return envoltura
