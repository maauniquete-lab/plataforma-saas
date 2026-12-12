"""API de checar para instalaciones autorizadas. Sin cookies: credencial `Authorization: Instalacion <token>`."""
import json
from functools import wraps

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from plataforma.tenancy.contexto import en_empresa

from . import instalaciones as I
from . import pin as P
from . import servicio as S
from . import sobres
from .checadas import ChecadaConflictiva

MAX_LOTE = 200


def _ip(request):
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR")


def _json(request) -> dict:
    try:
        datos = json.loads(request.body or b"{}")
        return datos if isinstance(datos, dict) else {}
    except ValueError:
        return {}


def requiere_instalacion(vista):
    @csrf_exempt
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        cabecera = request.headers.get("Authorization", "")
        if not cabecera.startswith("Instalacion "):
            return JsonResponse({"error": "no_autorizado"}, status=401)
        token = cabecera.removeprefix("Instalacion ").strip()
        try:
            empresa_id, _, _ = I.separar(token)
            with en_empresa(empresa_id):
                request.instalacion = I.autenticar(token)
                return vista(request, *args, **kwargs)
        except I.CredencialInvalida:
            return JsonResponse({"error": "no_autorizado"}, status=401)

    return envoltura


@csrf_exempt
@require_POST
def activar(request):
    datos = _json(request)
    try:
        empresa_id, _, _ = I.separar(datos.get("activacion", ""))
        with en_empresa(empresa_id):
            token = I.activar(datos["activacion"], json.dumps(datos.get("llave_publica") or {}))
    except (I.CredencialInvalida, KeyError):
        return JsonResponse({"error": "activacion_invalida"}, status=400)
    return JsonResponse({"credencial": token, "llave_sincronizacion": sobres.llave_publica_pem()})


@require_GET
@requiere_instalacion
def estado(request):
    inst = request.instalacion
    datos = {"instalacion": {"tipo": inst.tipo, "nombre": inst.nombre}, "llave_sincronizacion": sobres.llave_publica_pem()}
    if inst.tipo == inst.Tipo.PERSONAL:
        datos["jornada"] = S.resumen(inst.trabajador)
    return JsonResponse(datos)


def _error_pin(e):
    if isinstance(e, P.EsperaRequerida):
        return JsonResponse({"error": "espera", "segundos": e.segundos}, status=429)
    return JsonResponse({"error": "pin_incorrecto"}, status=403)


@require_POST
@requiere_instalacion
def identificar(request):
    """Paso «¿Eres tú?» (B4): nombre y línea del día antes de confirmar."""
    try:
        trabajador = S.identificar(request.instalacion, str(_json(request).get("pin", "")), _ip(request))
    except (P.PinIncorrecto, P.EsperaRequerida, S.TrabajadorNoCorresponde) as e:
        return _error_pin(e)
    return JsonResponse(S.resumen(trabajador))


@require_POST
@requiere_instalacion
def checar(request):
    datos = _json(request)
    if "id" not in datos:
        return JsonResponse({"error": "falta_id"}, status=400)
    try:
        confirmacion = S.checar_en_linea(request.instalacion, str(datos.get("pin", "")), datos, _ip(request))
    except (P.PinIncorrecto, P.EsperaRequerida, S.TrabajadorNoCorresponde) as e:
        return _error_pin(e)
    except ChecadaConflictiva:
        return JsonResponse({"error": "conflicto"}, status=409)
    except ValueError:
        return JsonResponse({"error": "datos_invalidos"}, status=400)
    return JsonResponse(confirmacion.como_dict(), status=201 if confirmacion.resultado.nueva else 200)


@require_POST
@requiere_instalacion
def sincronizar(request):
    eventos = _json(request).get("eventos") or []
    if not isinstance(eventos, list) or len(eventos) > MAX_LOTE:
        return JsonResponse({"error": "lote_invalido"}, status=400)
    resultados = []
    for evento in eventos:
        try:
            resultados.append(S.sincronizar_evento(request.instalacion, evento, _ip(request)))
        except ChecadaConflictiva:
            resultados.append({"id": str(evento.get("id")), "respuesta": "CONFLICTO"})
    return JsonResponse({"resultados": resultados})
