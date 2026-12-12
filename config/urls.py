from django.http import JsonResponse
from django.urls import include, path


def salud(_request):
    return JsonResponse({"estado": "ok"})


urlpatterns = [
    path("salud/", salud),
    path("api/organizacion/", include("plataforma.organizacion.urls")),
    path("api/checador/", include("checador.urls")),
    path("panel/", include("panel.urls")),
]
