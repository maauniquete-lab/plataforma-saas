from django.urls import path

from . import vistas as V

app_name = "panel"

urlpatterns = [
    path("", V.tablero, name="tablero"),
    path("entrar/", V.entrar, name="entrar"),
    path("salir/", V.salir, name="salir"),
    path("verificar/", V.verificar, name="verificar"),
    path("seguridad/dos-pasos/", V.activar_2fa, name="activar_2fa"),
    path("empresa/", V.elegir_empresa, name="elegir_empresa"),
    path("trabajadores/", V.trabajadores, name="trabajadores"),
    path("trabajadores/<uuid:trabajador_id>/", V.trabajador, name="trabajador"),
    path("trabajadores/<uuid:trabajador_id>/pin/", V.restablecer_pin, name="restablecer_pin"),
    path("centros/", V.centros, name="centros"),
    path("horarios/", V.horarios, name="horarios"),
    path("instalaciones/", V.instalaciones, name="instalaciones"),
    path("instalaciones/<uuid:instalacion_id>/activacion/", V.nueva_activacion, name="nueva_activacion"),
    path("instalaciones/<uuid:instalacion_id>/revocar/", V.revocar_instalacion, name="revocar_instalacion"),
    path("auditoria/", V.auditoria, name="auditoria"),
    path("reportes/", V.reportes, name="reportes"),
    path("exportar/", V.exportar, name="exportar"),
]
