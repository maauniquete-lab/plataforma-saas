"""Casos de uso de checar: en línea y sincronización sin conexión (§11–13, §47–55)."""
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from . import checadas as C
from . import pin as P
from . import sobres
from .models import Checada, Instalacion, TipoEvento, Trabajador
from .nucleo import jornada as J

VENTANA_JORNADA_ABIERTA = timedelta(hours=20)


def horario_de(trabajador: Trabajador) -> dict:
    if trabajador.horario_id:
        return trabajador.horario.definicion
    zona = trabajador.centro.zona_horaria if trabajador.centro_id else "America/Mexico_City"
    return {"tipo": "FLEXIBLE", "zona_horaria": zona, "duracion_esperada_min": 480, "comida_min": 0}


def _evento(c: Checada) -> dict:
    return {"id": str(c.id), "tipo": c.tipo, "hora_servidor": c.hora}


def jornada_actual(trabajador: Trabajador, ahora: datetime | None = None) -> tuple[str, list[dict], dict]:
    """La jornada abierta (entrada sin salida en las últimas 20 h) o la del día local. Un turno nocturno sigue
    siendo la misma jornada después de medianoche (§16)."""
    ahora = ahora or timezone.now()
    horario = horario_de(trabajador)
    tz = ZoneInfo(horario["zona_horaria"])
    validas = trabajador.checadas.filter(validacion=Checada.Validacion.VALIDA)
    entrada = validas.filter(tipo=TipoEvento.ENTRADA, hora__gte=ahora - VENTANA_JORNADA_ABIERTA).order_by("-hora").first()
    if entrada and not validas.filter(tipo=TipoEvento.SALIDA, hora__gte=entrada.hora).exists():
        eventos = [_evento(c) for c in validas.filter(hora__gte=entrada.hora, hora__lte=ahora).order_by("hora")]
        return entrada.hora.astimezone(tz).date().isoformat(), eventos, horario
    hoy = ahora.astimezone(tz).date()
    inicio = datetime.combine(hoy, datetime.min.time(), tzinfo=tz)
    eventos = [_evento(c) for c in validas.filter(hora__gte=inicio, hora__lt=inicio + timedelta(days=1)).order_by("hora")]
    return hoy.isoformat(), eventos, horario


def resumen(trabajador: Trabajador, ahora=None) -> dict:
    fecha, eventos, horario = jornada_actual(trabajador, ahora)
    return {
        "trabajador": {"id": str(trabajador.id), "nombre": trabajador.nombre},
        "fecha_jornada": fecha,
        "linea": [
            {"tipo": p["tipo"], "estado": p["estado"], "hora": p["hora"].isoformat() if p["hora"] else None}
            for p in J.linea_del_dia(horario, fecha, eventos)
        ],
        "siguiente": J.siguiente_evento(horario, fecha, eventos),
    }


class TrabajadorNoCorresponde(Exception):
    """En un dispositivo personal, el PIN pertenece a otra persona."""


def identificar(instalacion: Instalacion, pin: str, ip=None) -> Trabajador:
    trabajador = P.verificar_pin(pin, instalacion=instalacion, ip=ip)
    if instalacion.tipo == Instalacion.Tipo.PERSONAL and trabajador.id != instalacion.trabajador_id:
        raise TrabajadorNoCorresponde()
    return trabajador


@dataclass
class Confirmacion:
    resultado: C.Resultado
    trabajador: Trabajador

    def como_dict(self) -> dict:
        c = self.resultado.checada
        return {
            "respuesta": self.resultado.respuesta,
            "nombre": self.trabajador.nombre,
            "evento": c.tipo,
            "hora": c.hora.isoformat(),
            "folio": c.folio,
            "folio_provisional": c.folio_provisional,
            "sincronizacion": "CONFIRMADA",
            "advertencias": c.marcas,
        }


def checar_en_linea(instalacion: Instalacion, pin: str, datos: dict, ip=None) -> Confirmacion:
    trabajador = identificar(instalacion, pin, ip)
    # Un reintento técnico conserva el tipo original aunque la secuencia ya haya avanzado (§28).
    previa = Checada.objects.filter(pk=str(datos["id"]), trabajador=trabajador).first()
    tipo = datos.get("tipo") or (previa.tipo if previa else None) or resumen(trabajador)["siguiente"] or TipoEvento.ESPECIAL
    resultado = C.registrar(
        C.SolicitudChecada(
            id=uuid.UUID(str(datos["id"])),
            tipo=tipo,
            trabajador=trabajador,
            origen=Checada.Origen.EN_LINEA,
            instalacion=instalacion,
            hora_dispositivo=_fecha(datos.get("hora_dispositivo")),
            contador_local=datos.get("contador_local"),
            folio_provisional=datos.get("folio_provisional", "")[:40],
            latitud=datos.get("latitud"),
            longitud=datos.get("longitud"),
            precision_m=datos.get("precision_m"),
        )
    )
    return Confirmacion(resultado, trabajador)


def _fecha(valor):
    if not valor:
        return None
    return datetime.fromisoformat(str(valor).replace("Z", "+00:00"))


def sincronizar_evento(instalacion: Instalacion, evento: dict, ip=None) -> dict:
    """Un evento guardado sin conexión. Nunca se descarta en silencio: si el PIN no corresponde, queda auditado."""
    evento_id = str(evento.get("id", ""))
    try:
        uuid.UUID(evento_id)
    except ValueError:
        return {"id": evento_id, "respuesta": "RECHAZADO", "motivo": "ID_INVALIDO"}
    if not sobres.verificar_firma(instalacion.llave_publica, evento, evento.get("firma", "")):
        return {"id": evento_id, "respuesta": "RECHAZADO", "motivo": "FIRMA_INVALIDA"}
    existente = Checada.objects.filter(pk=evento_id).first()
    if existente:
        return {"id": evento_id, "respuesta": "YA_EXISTIA", "folio": existente.folio}

    trabajador, validacion = None, Checada.Validacion.VALIDA
    try:
        pin = sobres.descifrar_pin(evento.get("pin_cifrado", ""), evento_id)
        trabajador = identificar(instalacion, pin, ip)
    except (sobres.SobreInvalido, P.PinIncorrecto, TrabajadorNoCorresponde, P.EsperaRequerida):
        validacion = Checada.Validacion.PIN_NO_VALIDO
    tipo = evento.get("tipo") if evento.get("tipo") in TipoEvento.values else TipoEvento.ESPECIAL
    resultado = C.registrar(
        C.SolicitudChecada(
            id=uuid.UUID(evento_id),
            tipo=tipo,
            trabajador=trabajador,
            origen=Checada.Origen.SIN_CONEXION,
            instalacion=instalacion,
            hora_dispositivo=_fecha(evento.get("hora_dispositivo")),
            contador_local=evento.get("contador_local"),
            folio_provisional=str(evento.get("folio_provisional", ""))[:40],
            latitud=evento.get("latitud"),
            longitud=evento.get("longitud"),
            precision_m=evento.get("precision_m"),
            validacion=validacion,
        )
    )
    c = resultado.checada
    return {
        "id": evento_id,
        "respuesta": resultado.respuesta if validacion == Checada.Validacion.VALIDA else "PIN_NO_VALIDO",
        "folio": c.folio,
        "nombre": trabajador.nombre if trabajador else None,
        "advertencias": c.marcas,
    }
