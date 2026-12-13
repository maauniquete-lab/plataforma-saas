"""Guía de arranque del panel: centros → horarios → trabajadores → dispositivos.

Cada paso depende del anterior (un trabajador necesita centro y horario; un kiosco necesita centro). La guía se
muestra mientras falte alguno y desaparece sola cuando todos están completos.
"""
from django.urls import reverse

from checador.models import Horario, Instalacion, Trabajador
from plataforma.organizacion.models import Centro


def pasos() -> list[dict]:
    hechos = [
        Centro.objects.filter(activo=True).exists(),
        Horario.objects.exists(),
        Trabajador.objects.exists(),
        Instalacion.objects.filter(revocada__isnull=True).exists(),
    ]
    definicion = [
        ("Crea tu centro de trabajo", "La sucursal, oficina u obra donde se checa.", "panel:centros"),
        ("Define los horarios", "Entrada, salida, comida y tolerancia. Se asignan a cada trabajador.", "panel:horarios"),
        ("Da de alta a tus trabajadores", "Con su centro, su horario y su número de empleado.", "panel:trabajadores"),
        ("Autoriza un dispositivo", "Un kiosco en el centro o el teléfono de un trabajador.", "panel:instalaciones"),
    ]
    resultado, bloqueado = [], False
    for n, ((titulo, detalle, ruta), hecho) in enumerate(zip(definicion, hechos), start=1):
        resultado.append({
            "n": n, "titulo": titulo, "detalle": detalle, "url": reverse(ruta), "ruta": ruta,
            "hecho": hecho, "disponible": not bloqueado,
        })
        bloqueado = bloqueado or not hecho
    return resultado


def contexto(ruta_actual: str) -> dict:
    """Variables para la plantilla `_pasos.html`: vacío si ya está todo configurado."""
    p = pasos()
    if all(x["hecho"] for x in p):
        return {"pasos": None}
    siguiente = next(x for x in p if not x["hecho"])
    return {"pasos": p, "paso_siguiente": siguiente, "paso_actual": ruta_actual}
