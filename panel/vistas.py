"""Panel administrativo mínimo (§74–83). HTML del servidor, sin JavaScript obligatorio."""
from datetime import timedelta

from django.contrib.auth import authenticate, login, logout
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from checador import instalaciones as I
from checador import pin as P
from checador import reportes as R
from checador.models import Checada, Horario, Instalacion, Trabajador
from plataforma.auditoria.models import EventoAuditoria, registrar
from plataforma.identidad import totp as T
from plataforma.identidad.models import Membresia, Usuario
from plataforma.organizacion.models import Centro
from plataforma.tenancy.contexto import en_empresa
from plataforma.tenancy.middleware import CLAVE_SESION

from . import exportar as X
from . import formularios as F
from . import primeros_pasos as PP
from .permisos import panel

FALLOS_LOGIN = 5
VENTANA_LOGIN = 15 * 60
PENDIENTE_2FA = "pendiente_2fa"
VIGENCIA_PENDIENTE = 5 * 60


def _ip(request):
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR")


def _clave_login(correo, request):
    return f"login-fallos:{correo.lower()}:{_ip(request)}"


def _membresias(usuario):
    return Membresia.objects.filter(usuario=usuario, activa=True, empresa__activa=True).select_related("empresa")


def _fijar_empresa(request, membresia, segundo_factor=None):
    request.session[CLAVE_SESION] = str(membresia.empresa_id)
    with en_empresa(membresia.empresa_id):
        registrar(request, "SESION_INICIADA", despues={"segundo_factor": segundo_factor})


# --- Sesión -----------------------------------------------------------------------------------------------------


@require_http_methods(["GET", "POST"])
def entrar(request):
    siguiente = request.GET.get("siguiente") or request.POST.get("siguiente") or "/panel/"
    if not url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}):
        siguiente = "/panel/"
    form = F.Entrar(request.POST or None)
    error = None
    if request.method == "POST" and form.is_valid():
        correo = form.cleaned_data["correo"]
        clave = _clave_login(correo, request)
        if cache.get(clave, 0) >= FALLOS_LOGIN:
            error = "Demasiados intentos. Espera unos minutos."
        else:
            usuario = authenticate(request, username=correo, password=form.cleaned_data["contrasena"])
            if usuario is None or not _membresias(usuario).exists():
                cache.set(clave, cache.get(clave, 0) + 1, VENTANA_LOGIN)
                error = "Correo o contraseña incorrectos."
            else:
                cache.delete(clave)
                if T.tiene_segundo_factor(usuario):
                    # La contraseña sola no abre sesión: queda pendiente del código.
                    request.session.cycle_key()
                    request.session[PENDIENTE_2FA] = {
                        "usuario": str(usuario.id), "desde": timezone.now().timestamp(), "siguiente": siguiente,
                    }
                    return redirect("panel:verificar")
                return _completar_entrada(request, usuario, siguiente)
    return render(request, "panel/entrar.html", {"form": form, "error": error, "siguiente": siguiente})


def _completar_entrada(request, usuario, siguiente, segundo_factor=None):
    login(request, usuario)
    membresias = list(_membresias(usuario))
    if len(membresias) == 1:
        _fijar_empresa(request, membresias[0], segundo_factor)
        return redirect(siguiente)
    return redirect("panel:elegir_empresa")


@require_http_methods(["GET", "POST"])
def verificar(request):
    pendiente = request.session.get(PENDIENTE_2FA)
    if not pendiente or timezone.now().timestamp() - pendiente["desde"] > VIGENCIA_PENDIENTE:
        request.session.pop(PENDIENTE_2FA, None)
        return redirect("panel:entrar")
    error = None
    if request.method == "POST":
        clave = f"2fa-fallos:{pendiente['usuario']}"
        if cache.get(clave, 0) >= FALLOS_LOGIN:
            error = "Demasiados intentos. Espera unos minutos."
        else:
            usuario = Usuario.objects.get(pk=pendiente["usuario"], is_active=True)
            metodo = T.verificar(usuario, request.POST.get("codigo", ""))
            if metodo:
                cache.delete(clave)
                request.session.pop(PENDIENTE_2FA, None)
                return _completar_entrada(request, usuario, pendiente["siguiente"], metodo)
            cache.set(clave, cache.get(clave, 0) + 1, VENTANA_LOGIN)
            error = "Código incorrecto."
    return render(request, "panel/verificar.html", {"error": error})


@require_POST
def salir(request):
    logout(request)
    return redirect("panel:entrar")


@require_http_methods(["GET", "POST"])
def elegir_empresa(request):
    if not request.user.is_authenticated:
        return redirect("panel:entrar")
    membresias = _membresias(request.user).order_by("empresa__nombre")
    if request.method == "POST":
        elegida = membresias.filter(empresa_id=request.POST.get("empresa")).first()
        if elegida:
            _fijar_empresa(request, elegida)
            return redirect("panel:tablero")
    return render(request, "panel/elegir_empresa.html", {"membresias": membresias})


@require_http_methods(["GET", "POST"])
def activar_2fa(request):
    """Registro del segundo factor. Lo exige el panel a todo propietario que no lo tenga."""
    if not request.user.is_authenticated:
        return redirect("panel:entrar")
    if T.tiene_segundo_factor(request.user):
        return redirect("panel:tablero")
    error = None
    if request.method == "POST" and "codigo" in request.POST:
        codigos = T.confirmar_registro(request.user, request.POST["codigo"])
        if codigos:
            if request.empresa_id:
                registrar(request, "SEGUNDO_FACTOR_ACTIVADO", request.user)
            respuesta = render(request, "panel/codigos_recuperacion.html", {"codigos": codigos})
            respuesta["Cache-Control"] = "no-store"
            return respuesta
        error = "El código no coincide. Revisa la hora de tu teléfono e inténtalo con el siguiente."
    secreto, uri, svg = T.iniciar_registro(request.user)
    respuesta = render(request, "panel/activar_2fa.html", {"secreto": secreto, "qr": svg, "error": error})
    respuesta["Cache-Control"] = "no-store"
    return respuesta


# --- Tablero ----------------------------------------------------------------------------------------------------


@panel()
def tablero(request):
    return render(request, "panel/tablero.html", {"t": R.tablero(), "ahora": timezone.now(), **PP.contexto("panel:tablero")})


# --- Trabajadores ---------------------------------------------------------------------------------------------


def _foto_trabajador(t: Trabajador) -> dict:
    return {
        "identificador_interno": t.identificador_interno, "nombre": t.nombre, "estado": t.estado,
        "centro": str(t.centro_id or ""), "horario": str(t.horario_id or ""), "correo": t.correo, "telefono": t.telefono,
    }


@panel()
def trabajadores(request):
    # Sin centro u horario no se puede dar de alta a nadie: primero se configuran (ver primeros_pasos).
    falta = None
    if not Centro.objects.filter(activo=True).exists():
        falta = "centro"
    elif not Horario.objects.exists():
        falta = "horario"
    form = F.TrabajadorNuevoForm(request.POST or None) if request.puede_escribir and not falta else None
    if request.method == "POST":
        if not request.puede_escribir:
            return HttpResponse("Tu rol es de solo lectura.", status=403)
        if form is not None and form.is_valid():
            try:
                with transaction.atomic():
                    t = form.save()
                    registrar(request, "TRABAJADOR_CREADO", t, despues=_foto_trabajador(t))
            except IntegrityError:
                # Otra persona tomó el mismo número al mismo tiempo; se recalcula el consecutivo.
                form = F.TrabajadorNuevoForm(request.POST)
                form.is_valid()
                form.add_error(None, "Ese número de empleado se acaba de ocupar. Revisa y vuelve a guardar.")
            else:
                return redirect("panel:trabajador", trabajador_id=t.id)
    lista = Trabajador.objects.select_related("centro", "horario").order_by("nombre")
    q = request.GET.get("q", "").strip()
    if q:
        lista = lista.filter(nombre__icontains=q) | lista.filter(identificador_interno__icontains=q)
    pagina = Paginator(lista, 50).get_page(request.GET.get("p"))
    return render(
        request, "panel/trabajadores.html",
        {"pagina": pagina, "form": form, "q": q, "falta": falta, **PP.contexto("panel:trabajadores")},
    )


@panel()
def trabajador(request, trabajador_id):
    t = get_object_or_404(Trabajador.objects.select_related("centro", "horario"), pk=trabajador_id)
    form = F.TrabajadorForm(request.POST or None, instance=t) if request.puede_escribir else None
    if request.method == "POST":
        if not request.puede_escribir:
            return HttpResponse("Tu rol es de solo lectura.", status=403)
        antes = _foto_trabajador(Trabajador.objects.get(pk=t.pk))
        if form.is_valid():
            with transaction.atomic():
                t = form.save()
                registrar(request, "TRABAJADOR_MODIFICADO", t, antes=antes, despues=_foto_trabajador(t))
            return redirect("panel:trabajador", trabajador_id=t.id)
    checadas = Checada.objects.filter(trabajador=t).order_by("-hora")[:30]
    return render(
        request,
        "panel/trabajador.html",
        {"t": t, "form": form, "checadas": checadas, "tiene_pin": hasattr(t, "pin"), "motivo": F.Motivo()},
    )


@require_POST
@panel(escritura=True)
def restablecer_pin(request, trabajador_id):
    t = get_object_or_404(Trabajador, pk=trabajador_id)
    form = F.Motivo(request.POST)
    if not form.is_valid():
        return redirect("panel:trabajador", trabajador_id=t.id)
    with transaction.atomic():
        temporal = P.generar_pin_temporal(t)
        registrar(request, "PIN_RESTABLECIDO", t, motivo=form.cleaned_data["motivo"])
    respuesta = render(request, "panel/pin_temporal.html", {"t": t, "pin": temporal})
    respuesta["Cache-Control"] = "no-store"
    return respuesta


# --- Centros -----------------------------------------------------------------------------------------------------


@panel()
def centros(request):
    form = F.CentroForm(request.POST or None) if request.puede_escribir else None
    if request.method == "POST":
        if not request.puede_escribir:
            return HttpResponse("Tu rol es de solo lectura.", status=403)
        if form.is_valid():
            with transaction.atomic():
                c = form.save()
                registrar(request, "CENTRO_CREADO", c, despues={"nombre": c.nombre, "zona_horaria": c.zona_horaria})
            return redirect("panel:centros")
    return render(
        request, "panel/centros.html",
        {"centros": Centro.objects.order_by("nombre"), "form": form, **PP.contexto("panel:centros")},
    )


# --- Horarios ----------------------------------------------------------------------------------------------------


@panel()
def horarios(request):
    form = F.HorarioForm(request.POST or None) if request.puede_escribir else None
    if request.method == "POST":
        if not request.puede_escribir:
            return HttpResponse("Tu rol es de solo lectura.", status=403)
        if form.is_valid():
            with transaction.atomic():
                h = Horario.objects.create(nombre=form.cleaned_data["nombre"], definicion=form.cleaned_data["definicion"])
                registrar(request, "HORARIO_CREADO", h, despues=h.definicion)
            return redirect("panel:horarios")
    return render(
        request, "panel/horarios.html",
        {"horarios": Horario.objects.order_by("nombre"), "form": form, **PP.contexto("panel:horarios")},
    )


# --- Instalaciones -------------------------------------------------------------------------------------------


def _mostrar_activacion(request, instalacion, token):
    enlace = request.build_absolute_uri(f"/checar/#activar={token}")
    respuesta = render(request, "panel/activacion.html", {"i": instalacion, "enlace": enlace, "vigencia": I.VIGENCIA_ACTIVACION})
    respuesta["Cache-Control"] = "no-store"
    return respuesta


@panel()
def instalaciones(request):
    form = F.InstalacionForm(request.POST or None) if request.puede_escribir else None
    if request.method == "POST":
        if not request.puede_escribir:
            return HttpResponse("Tu rol es de solo lectura.", status=403)
        if form.is_valid():
            with transaction.atomic():
                i = form.save()
                token = I.emitir_activacion(i)
                registrar(request, "INSTALACION_CREADA", i, despues={"tipo": i.tipo, "nombre": i.nombre})
            return _mostrar_activacion(request, i, token)
    lista = Instalacion.objects.select_related("centro", "trabajador").order_by("revocada", "-creada")
    return render(
        request, "panel/instalaciones.html",
        {"instalaciones": lista, "form": form, "motivo": F.Motivo(), **PP.contexto("panel:instalaciones")},
    )


@require_POST
@panel(escritura=True)
def nueva_activacion(request, instalacion_id):
    i = get_object_or_404(Instalacion, pk=instalacion_id, revocada__isnull=True)
    with transaction.atomic():
        token = I.emitir_activacion(i)
        registrar(request, "ACTIVACION_EMITIDA", i)
    return _mostrar_activacion(request, i, token)


@require_POST
@panel(escritura=True)
def revocar_instalacion(request, instalacion_id):
    i = get_object_or_404(Instalacion, pk=instalacion_id)
    form = F.Motivo(request.POST)
    if form.is_valid() and i.activa:
        with transaction.atomic():
            I.revocar(i)
            registrar(request, "INSTALACION_REVOCADA", i, motivo=form.cleaned_data["motivo"])
    return redirect("panel:instalaciones")


# --- Auditoría, reportes y exportación ---------------------------------------------------------------------------


@panel(escritura=True)
def auditoria(request):
    pagina = Paginator(EventoAuditoria.objects.order_by("-momento"), 100).get_page(request.GET.get("p"))
    return render(request, "panel/auditoria.html", {"pagina": pagina})


@panel()
def reportes(request):
    hoy = timezone.localdate()
    form = F.Rango(request.GET or {"desde": hoy - timedelta(days=6), "hasta": hoy})
    jornadas = R.jornadas_en_rango(form.cleaned_data["desde"], form.cleaned_data["hasta"]) if form.is_valid() else []
    if form.is_valid() and request.GET.get("formato") == "csv":
        registrar(request, "REPORTE_DESCARGADO", despues={k: str(v) for k, v in form.cleaned_data.items()})
        respuesta = HttpResponse(_csv_jornadas(jornadas), content_type="text/csv; charset=utf-8")
        nombre = f"asistencia_{form.cleaned_data['desde']}_{form.cleaned_data['hasta']}.csv"
        respuesta["Content-Disposition"] = f'attachment; filename="{nombre}"'
        return respuesta
    return render(request, "panel/reportes.html", {"form": form, "jornadas": jornadas})


def _hora_local(j: R.Jornada, tipo: str) -> str:
    h = j.hora_de(tipo)
    return timezone.localtime(h).strftime("%H:%M") if h else ""


def _csv_jornadas(jornadas) -> bytes:
    return X.a_csv(
        ["fecha", "identificador", "nombre", "entrada", "salida_comida", "regreso_comida", "salida",
         "minutos_trabajados_confirmados", "minutos_comida", "estado", "incidencias"],
        (
            (
                j.fecha, j.trabajador.identificador_interno, j.trabajador.nombre,
                _hora_local(j, "ENTRADA"), _hora_local(j, "SALIDA_COMIDA"), _hora_local(j, "REGRESO_COMIDA"),
                _hora_local(j, "SALIDA"), j.calculo["minutos_trabajados_confirmados"], j.calculo["minutos_comida"],
                j.calculo["estado"],
                "; ".join(i["tipo"] + (f" {i['minutos']} min" if "minutos" in i else "") for i in j.calculo["incidencias"]),
            )
            for j in jornadas
        ),
    )


@require_http_methods(["GET", "POST"])
@panel(solo_propietario=True)
def exportar(request):
    if request.method == "GET":
        return render(request, "panel/exportar.html")
    empresa = request.membresia.empresa
    registrar(request, "EXPORTACION_COMPLETA")
    contenido = X.generar_zip(empresa)
    respuesta = HttpResponse(contenido, content_type="application/zip")
    fecha = timezone.localdate().isoformat()
    respuesta["Content-Disposition"] = f'attachment; filename="exportacion_{fecha}.zip"'
    respuesta["Cache-Control"] = "no-store"
    return respuesta
