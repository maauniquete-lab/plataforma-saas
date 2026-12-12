"""Lectura de jornadas para el tablero y los reportes. Nunca cambia una checada: solo la interpreta (§21–25)."""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from .models import Checada, TipoEvento, Trabajador
from .nucleo import jornada as J
from .servicio import VENTANA_JORNADA_ABIERTA, horario_de, jornada_actual


@dataclass
class Jornada:
    trabajador: Trabajador
    fecha: date
    eventos: list[dict] = field(default_factory=list)
    calculo: dict | None = None

    def hora_de(self, tipo: str):
        return next((e["hora_servidor"] for e in self.eventos if e["tipo"] == tipo), None)


def _evento(c: Checada) -> dict:
    return {"id": str(c.id), "tipo": c.tipo, "hora_servidor": c.hora}


def agrupar_jornadas(trabajador: Trabajador, checadas: list[Checada]) -> list[Jornada]:
    """Una jornada empieza con una ENTRADA (o con el primer evento si la entrada se omitió) y absorbe los
    eventos de las 20 h siguientes hasta la SALIDA. Así un turno nocturno no se parte a medianoche (§16)."""
    tz = ZoneInfo(horario_de(trabajador)["zona_horaria"])
    jornadas: list[Jornada] = []
    inicio = None
    cerrada = True
    for c in sorted(checadas, key=lambda c: (c.hora, str(c.id))):
        continua = (
            jornadas and not cerrada and c.tipo != TipoEvento.ENTRADA and c.hora - inicio <= VENTANA_JORNADA_ABIERTA
        )
        if not continua:
            jornadas.append(Jornada(trabajador, c.hora.astimezone(tz).date()))
            inicio, cerrada = c.hora, False
        jornadas[-1].eventos.append(_evento(c))
        if c.tipo == TipoEvento.SALIDA:
            cerrada = True
    return jornadas


def jornadas_en_rango(desde: date, hasta: date, evaluado_en: datetime | None = None) -> list[Jornada]:
    """Jornadas de la empresa activa cuya fecha cae en [desde, hasta]. Solo checadas válidas."""
    margen_inicio = datetime.combine(desde, datetime.min.time(), tzinfo=ZoneInfo("UTC")) - timedelta(days=1)
    margen_fin = datetime.combine(hasta, datetime.min.time(), tzinfo=ZoneInfo("UTC")) + timedelta(days=2)
    trabajadores = {t.id: t for t in Trabajador.objects.select_related("horario", "centro")}
    por_trabajador: dict = defaultdict(list)
    for c in Checada.objects.filter(
        validacion=Checada.Validacion.VALIDA, hora__gte=margen_inicio, hora__lt=margen_fin
    ).order_by("hora"):
        por_trabajador[c.trabajador_id].append(c)
    evaluado_en = evaluado_en or timezone.now()
    resultado = []
    for tid, checadas in por_trabajador.items():
        t = trabajadores[tid]
        for j in agrupar_jornadas(t, checadas):
            if desde <= j.fecha <= hasta:
                j.calculo = J.calcular(horario_de(t), j.fecha, j.eventos, evaluado_en=evaluado_en)
                resultado.append(j)
    return sorted(resultado, key=lambda j: (j.fecha, j.trabajador.nombre))


@dataclass
class Tablero:
    presentes: list = field(default_factory=list)
    en_comida: list = field(default_factory=list)
    salieron: list = field(default_factory=list)
    sin_registro: list = field(default_factory=list)
    ausentes: list = field(default_factory=list)
    retardos: list = field(default_factory=list)
    salidas_anticipadas: list = field(default_factory=list)
    incompletas: list = field(default_factory=list)
    pin_no_valido: int = 0


def tablero(ahora: datetime | None = None) -> Tablero:
    """Estado del día (§82). Un trabajador sin registro cuya entrada programada + tolerancia ya pasó es ausente."""
    ahora = ahora or timezone.now()
    t = Tablero()
    for trabajador in Trabajador.objects.filter(estado=Trabajador.Estado.ACTIVO).select_related("horario", "centro"):
        fecha, eventos, horario = jornada_actual(trabajador, ahora)
        fila = {"trabajador": trabajador, "eventos": eventos}
        if not eventos:
            previstas = J.horas_programadas(horario, date.fromisoformat(fecha))
            limite = previstas.get("ENTRADA")
            if limite and ahora > limite + timedelta(minutes=horario.get("tolerancia_entrada_min", 0)):
                t.ausentes.append(fila)
            else:
                t.sin_registro.append(fila)
            continue
        calculo = J.calcular(horario, fecha, eventos)
        fila["calculo"] = calculo
        ultimo = eventos[-1]["tipo"]
        {"SALIDA_COMIDA": t.en_comida, "SALIDA": t.salieron}.get(ultimo, t.presentes).append(fila)
        tipos = {i["tipo"] for i in calculo["incidencias"]}
        if "RETARDO" in tipos:
            t.retardos.append(fila)
        if "SALIDA_ANTICIPADA" in tipos:
            t.salidas_anticipadas.append(fila)
        if tipos & {"OMISION", "EVENTO_FALTANTE"}:
            t.incompletas.append(fila)
    hace_una_semana = ahora - timedelta(days=7)
    t.pin_no_valido = Checada.objects.filter(
        validacion=Checada.Validacion.PIN_NO_VALIDO, hora_recepcion__gte=hace_una_semana
    ).count()
    return t
