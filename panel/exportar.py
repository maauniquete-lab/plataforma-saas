"""Exportación del cliente (§5, §118): sus datos completos, verificables y sin secretos.

Nunca incluye hashes ni huellas de PIN, credenciales de instalaciones ni datos de otra empresa.
"""
import csv
import hashlib
import io
import json
import zipfile

from django.conf import settings
from django.utils import timezone

from checador.checadas import verificar_cadena
from checador.models import Checada, Horario, Instalacion, Trabajador
from plataforma.auditoria.models import EventoAuditoria
from plataforma.organizacion.models import Centro

PELIGROSOS = ("=", "+", "-", "@", "\t", "\r")


def celda(valor) -> str:
    """Evita inyección de fórmulas al abrir el CSV en una hoja de cálculo."""
    if valor is None:
        return ""
    texto = valor.isoformat() if hasattr(valor, "isoformat") else str(valor)
    if isinstance(valor, str) and texto.startswith(PELIGROSOS):
        return "'" + texto
    return texto


def a_csv(encabezados: list[str], filas) -> bytes:
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(encabezados)
    for fila in filas:
        escritor.writerow([celda(v) for v in fila])
    return ("﻿" + salida.getvalue()).encode("utf-8")


def _json(v) -> str:
    return json.dumps(v, ensure_ascii=False, sort_keys=True) if v is not None else ""


def archivos_de_exportacion() -> dict[str, bytes]:
    return {
        "centros.csv": a_csv(
            ["id", "nombre", "zona_horaria", "activo"],
            ((c.id, c.nombre, c.zona_horaria, c.activo) for c in Centro.objects.order_by("nombre")),
        ),
        "horarios.csv": a_csv(
            ["id", "nombre", "definicion"],
            ((h.id, h.nombre, _json(h.definicion)) for h in Horario.objects.order_by("nombre")),
        ),
        "trabajadores.csv": a_csv(
            ["id", "identificador_interno", "nombre", "estado", "centro_id", "horario_id", "correo", "telefono", "creado"],
            (
                (t.id, t.identificador_interno, t.nombre, t.estado, t.centro_id, t.horario_id, t.correo, t.telefono, t.creado)
                for t in Trabajador.objects.order_by("identificador_interno")
            ),
        ),
        "instalaciones.csv": a_csv(
            ["id", "tipo", "nombre", "centro_id", "trabajador_id", "creada", "revocada"],
            (
                (i.id, i.tipo, i.nombre, i.centro_id, i.trabajador_id, i.creada, i.revocada)
                for i in Instalacion.objects.order_by("creada")
            ),
        ),
        "checadas.csv": a_csv(
            [
                "secuencia", "folio", "id", "trabajador_id", "tipo", "hora", "hora_dispositivo", "hora_recepcion",
                "origen", "validacion", "instalacion_id", "centro_esperado_id", "centro_real_id", "latitud", "longitud",
                "precision_m", "contador_local", "folio_provisional", "marcas", "hash_anterior", "hash",
            ],
            (
                (
                    c.secuencia, c.folio, c.id, c.trabajador_id, c.tipo, c.hora, c.hora_dispositivo, c.hora_recepcion,
                    c.origen, c.validacion, c.instalacion_id, c.centro_esperado_id, c.centro_real_id, c.latitud,
                    c.longitud, c.precision_m, c.contador_local, c.folio_provisional, _json(c.marcas),
                    c.hash_anterior, c.hash,
                )
                for c in Checada.objects.order_by("secuencia").iterator()
            ),
        ),
        "auditoria.csv": a_csv(
            ["momento", "actor_id", "actor_nombre", "accion", "objeto_tipo", "objeto_id", "antes", "despues", "motivo", "ip"],
            (
                (e.momento, e.actor_id, e.actor_nombre, e.accion, e.objeto_tipo, e.objeto_id, _json(e.antes),
                 _json(e.despues), e.motivo, e.ip)
                for e in EventoAuditoria.objects.order_by("momento").iterator()
            ),
        ),
    }


def generar_zip(empresa) -> bytes:
    archivos = archivos_de_exportacion()
    cadena = verificar_cadena()
    manifiesto = {
        "empresa": {"id": str(empresa.id), "nombre": empresa.nombre},
        "generado": timezone.now().isoformat(),
        "version_contrato": getattr(settings, "VERSION_CONTRATO_NUCLEO", ""),
        "cadena_de_integridad": {
            "integra": cadena.integra,
            "checadas_revisadas": cadena.revisadas,
            "primer_error_en_secuencia": cadena.primer_error,
            "algoritmo": "SHA-256 encadenado; ver docs/CHECADOR_CORE_CONTRACT.md",
        },
        "archivos": {n: {"sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b)} for n, b in archivos.items()},
        "aviso": "Copia de los registros tal como están en la plataforma. No es una certificación oficial.",
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, contenido in archivos.items():
            z.writestr(nombre, contenido)
        z.writestr("manifest.json", json.dumps(manifiesto, ensure_ascii=False, indent=2))
    return buffer.getvalue()
