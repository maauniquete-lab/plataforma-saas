from django.urls import path

from . import views

urlpatterns = [
    path("centros/", views.centros, name="centros"),
    path("centros/<uuid:centro_id>/", views.centro, name="centro"),
]
