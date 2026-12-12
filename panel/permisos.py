"""Acceso al panel: sesión, empresa activa validada y rol (§74).

- PROPIETARIO y RH: lectura y escritura.
- SUPERVISOR: solo lectura (tablero, trabajadores, reportes). No cambia PIN, instalaciones ni exporta.
"""
from functools import wraps
from zoneinfo import ZoneInfo

from django.conf import settings
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.utils import timezone

from plataforma.identidad.models import Membresia
from plataforma.identidad.totp import tiene_segundo_factor

ESCRITURA = {Membresia.Rol.PROPIETARIO, Membresia.Rol.RH}
ZONA_PANEL = ZoneInfo("America/Mexico_City")


def panel(escritura: bool = False, solo_propietario: bool = False):
    def decorador(vista):
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect(f"/panel/entrar/?siguiente={request.path}")
            if request.empresa_id is None:
                return redirect("panel:elegir_empresa")
            membresia = Membresia.objects.select_related("empresa").get(
                usuario=request.user, empresa_id=request.empresa_id, activa=True
            )
            if (
                settings.EXIGIR_2FA_PROPIETARIO
                and membresia.rol == Membresia.Rol.PROPIETARIO
                and not tiene_segundo_factor(request.user)
            ):
                return redirect("panel:activar_2fa")
            if solo_propietario and membresia.rol != Membresia.Rol.PROPIETARIO:
                return HttpResponseForbidden("Solo el propietario puede hacer esto.")
            if escritura and membresia.rol not in ESCRITURA:
                return HttpResponseForbidden("Tu rol es de solo lectura.")
            request.membresia = membresia
            request.puede_escribir = membresia.rol in ESCRITURA
            timezone.activate(ZONA_PANEL)
            try:
                return vista(request, *args, **kwargs)
            finally:
                timezone.deactivate()

        return envoltura

    return decorador
