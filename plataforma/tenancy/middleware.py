import uuid

from django.http import HttpResponseForbidden

from .contexto import en_empresa

CLAVE_SESION = "empresa_id"


class EmpresaMiddleware:
    """Fija la empresa activa desde la sesión del servidor.

    La empresa guardada en la sesión se vuelve a validar contra las membresías activas del usuario en cada
    petición. Si el usuario perdió el acceso, la sesión deja de servir para esa empresa.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.empresa_id = None
        user = getattr(request, "user", None)
        empresa_id = request.session.get(CLAVE_SESION) if hasattr(request, "session") else None
        if not (user and user.is_authenticated and empresa_id):
            return self.get_response(request)
        from plataforma.identidad.models import Membresia

        try:
            empresa_uuid = uuid.UUID(str(empresa_id))
        except ValueError:
            request.session.pop(CLAVE_SESION, None)
            return HttpResponseForbidden()
        if not Membresia.objects.filter(usuario=user, empresa_id=empresa_uuid, activa=True, empresa__activa=True).exists():
            request.session.pop(CLAVE_SESION, None)
            return HttpResponseForbidden()
        request.empresa_id = empresa_uuid
        with en_empresa(empresa_uuid):
            return self.get_response(request)
