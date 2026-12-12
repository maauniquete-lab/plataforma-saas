"""Registro de checadas: idempotente, inmutable y encadenado (§27, §28, §53–55, §79)."""
import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from plataforma.tenancy.contexto import exigir_empresa

from .models import CadenaIntegridad, Checada, Instalacion, TipoEvento, Trabajador

DESFASE_MAXIMO = timedelta(minutes=2)
CAMPOS_HASH = (
    "id", "empresa_id", "trabajador_id", "tipo", "hora", "hora_dispositivo", "hora_recepcion", "origen",
    "validacion", "instalacion_id", "centro_esperado_id", "centro_real_id", "latitud", "longitud", "precision_m",
    "contador_local", "folio_provisional", "folio", "marcas", "secuencia", "hash_anterior",
)


class ChecadaConflictiva(ValueError):
    """El mismo id llegó con contenido distinto: no se sobrescribe nada (§27)."""


@dataclass
class SolicitudChecada:
    id: uuid.UUID
    tipo: str
    trabajador: Trabajador | None
    origen: str = Checada.Origen.EN_LINEA
    instalacion: Instalacion | None = None
    hora_dispositivo: datetime | None = None
    contador_local: int | None = None
    folio_provisional: str = ""
    latitud: float | None = None
    longitud: float | None = None
    precision_m: int | None = None
    validacion: str = Checada.Validacion.VALIDA
    centro_real_id: uuid.UUID | None = None
    marcas_extra: list[str] = field(default_factory=list)


@dataclass
class Resultado:
    checada: Checada
    nueva: bool

    @property
    def respuesta(self) -> str:
        return "ACEPTADO" if self.nueva else "YA_EXISTIA"


def _canonico(valor):
    if isinstance(valor, datetime):
        return valor.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    if isinstance(valor, uuid.UUID):
        return str(valor)
    if valor is None or isinstance(valor, (str, int, bool, list)):
        return valor
    return str(valor)


def calcular_hash(checada: Checada) -> str:
    datos = {c: _canonico(getattr(checada, c)) for c in CAMPOS_HASH}
    texto = json.dumps(datos, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(texto.encode()).hexdigest()


def _mismo_contenido(existente: Checada, s: SolicitudChecada) -> bool:
    return (
        existente.tipo == s.tipo
        and existente.trabajador_id == (s.trabajador.id if s.trabajador else None)
        and existente.contador_local == s.contador_local
        and existente.instalacion_id == (s.instalacion.id if s.instalacion else None)
    )


def _marcas(s: SolicitudChecada, recepcion: datetime) -> list[str]:
    marcas = list(s.marcas_extra)
    if s.hora_dispositivo is not None:
        diferencia = s.hora_dispositivo - recepcion
        # En línea, cualquier desfase grande es sospechoso; sin conexión, solo una hora en el futuro lo es.
        if diferencia > DESFASE_MAXIMO or (s.origen == Checada.Origen.EN_LINEA and abs(diferencia) > DESFASE_MAXIMO):
            marcas.append("DESFASE_RELOJ")
        if s.origen == Checada.Origen.SIN_CONEXION and -diferencia > ANTIGUEDAD_MAXIMA_SIN_CONEXION:
            marcas.append("SINCRONIZACION_TARDIA")
    elif s.origen == Checada.Origen.SIN_CONEXION:
        marcas.append("SIN_HORA_DISPOSITIVO")
    if s.latitud is None and s.instalacion and s.instalacion.tipo == Instalacion.Tipo.PERSONAL:
        marcas.append("UBICACION_AUSENTE")
    return sorted(set(marcas))


ANTIGUEDAD_MAXIMA_SIN_CONEXION = timedelta(days=7)


def _hora_oficial(s: SolicitudChecada, recepcion: datetime) -> datetime:
    """§55: en línea manda la hora del servidor. Sin conexión, la hora del dispositivo, porque la recepción puede
    llegar horas después; si esa hora es imposible (futura o demasiado antigua) se usa la recepción y la checada
    queda marcada para revisión. Las tres horas se conservan siempre."""
    if s.origen == Checada.Origen.SIN_CONEXION and s.hora_dispositivo is not None:
        if recepcion - ANTIGUEDAD_MAXIMA_SIN_CONEXION <= s.hora_dispositivo <= recepcion + DESFASE_MAXIMO:
            return s.hora_dispositivo
    return recepcion


def registrar(s: SolicitudChecada) -> Resultado:
    if s.tipo not in TipoEvento.values:
        raise ValueError("Tipo de evento no válido")
    existente = Checada.objects.filter(pk=s.id).first()
    if existente:
        if not _mismo_contenido(existente, s):
            raise ChecadaConflictiva("El id ya existe con otro contenido")
        return Resultado(existente, nueva=False)

    recepcion = timezone.now()
    try:
        with transaction.atomic():
            cadena, _ = CadenaIntegridad.objects.select_for_update().get_or_create()
            secuencia = cadena.secuencia + 1
            checada = Checada(
                id=s.id,
                empresa_id=exigir_empresa(),
                trabajador=s.trabajador,
                tipo=s.tipo,
                hora=_hora_oficial(s, recepcion),
                hora_dispositivo=s.hora_dispositivo,
                hora_recepcion=recepcion,
                origen=s.origen,
                validacion=s.validacion,
                instalacion=s.instalacion,
                centro_esperado_id=s.trabajador.centro_id if s.trabajador else None,
                centro_real_id=s.centro_real_id or (s.instalacion.centro_id if s.instalacion else None),
                latitud=s.latitud,
                longitud=s.longitud,
                precision_m=s.precision_m,
                contador_local=s.contador_local,
                folio_provisional=s.folio_provisional,
                folio=f"C-{secuencia:08d}",
                marcas=_marcas(s, recepcion),
                secuencia=secuencia,
                hash_anterior=cadena.ultimo_hash,
            )
            checada.hash = calcular_hash(checada)
            checada.save(force_insert=True)
            cadena.secuencia, cadena.ultimo_hash = secuencia, checada.hash
            cadena.save(update_fields=["secuencia", "ultimo_hash"])
    except IntegrityError:
        # Dos envíos simultáneos del mismo id: el segundo encuentra el primero.
        existente = Checada.objects.filter(pk=s.id).first()
        if existente and _mismo_contenido(existente, s):
            return Resultado(existente, nueva=False)
        raise
    return Resultado(checada, nueva=True)


@dataclass
class Verificacion:
    integra: bool
    revisadas: int
    primer_error: int | None = None


def verificar_cadena() -> Verificacion:
    """Recalcula la cadena de la empresa activa. Cualquier alteración rompe un eslabón."""
    anterior = "0" * 64
    n = 0
    for n, checada in enumerate(Checada.objects.order_by("secuencia").iterator(), start=1):
        if checada.secuencia != n or checada.hash_anterior != anterior or calcular_hash(checada) != checada.hash:
            return Verificacion(False, n, checada.secuencia)
        anterior = checada.hash
    return Verificacion(True, n)
