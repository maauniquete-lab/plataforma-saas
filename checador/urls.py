from django.urls import path

from . import api

urlpatterns = [
    path("activar/", api.activar, name="checador-activar"),
    path("estado/", api.estado, name="checador-estado"),
    path("identificar/", api.identificar, name="checador-identificar"),
    path("checar/", api.checar, name="checador-checar"),
    path("sincronizar/", api.sincronizar, name="checador-sincronizar"),
]
