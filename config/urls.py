from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.urls import include, path


def salud(_request):
    """Chequeo de Railway: el proceso responde y la base acepta consultas. No expone datos ni versiones."""
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"estado": "sin_base"}, status=503)
    return JsonResponse({"estado": "ok"})


urlpatterns = [
    path("salud/", salud),
    path("api/organizacion/", include("plataforma.organizacion.urls")),
    path("api/checador/", include("checador.urls")),
    path("panel/", include("panel.urls")),
]
