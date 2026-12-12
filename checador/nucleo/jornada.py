"""Motor de jornada del contrato del núcleo (docs/CHECADOR_CORE_CONTRACT.md).

Funciones puras: sin base de datos, sin red, sin reloj implícito. Reciben el horario y los eventos en el formato de
los vectores (`core-contract/vectors/`) y devuelven el cálculo. Nunca crean ni modifican eventos (§24, §25, §27):
`eventos_creados_por_sistema` es siempre 0.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

SECUENCIA_CON_COMIDA = ("ENTRADA", "SALIDA_COMIDA", "REGRESO_COMIDA", "SALIDA")
SECUENCIA_SIN_COMIDA = ("ENTRADA", "SALIDA")


@dataclass(frozen=True)
class Evento:
    id: str
    tipo: str
    hora: datetime  # UTC

    @classmethod
    def de_dict(cls, d: dict) -> Evento:
        return cls(id=d["id"], tipo=d["tipo"], hora=_utc(d["hora_servidor"]))


def _utc(valor) -> datetime:
    if isinstance(valor, datetime):
        return valor.astimezone(UTC)
    return datetime.fromisoformat(valor.replace("Z", "+00:00")).astimezone(UTC)


def _minutos(inicio: datetime, fin: datetime) -> int:
    return int((fin - inicio).total_seconds() // 60)


def tiene_comida(horario: dict) -> bool:
    if horario["tipo"] == "FLEXIBLE":
        return bool(horario.get("comida_min"))
    return bool(horario.get("comida"))


def secuencia(horario: dict) -> tuple[str, ...]:
    return SECUENCIA_CON_COMIDA if tiene_comida(horario) else SECUENCIA_SIN_COMIDA


def _local(fecha: date, hhmm: str, tz: ZoneInfo) -> datetime:
    return datetime.combine(fecha, time.fromisoformat(hhmm), tzinfo=tz).astimezone(UTC)


def horas_programadas(horario: dict, fecha: date) -> dict[str, datetime]:
    """Horas previstas en UTC para un horario FIJO. La salida que no pasa de la entrada cae al día siguiente."""
    if horario["tipo"] != "FIJO":
        return {}
    tz = ZoneInfo(horario["zona_horaria"])
    inicio = _local(fecha, horario["inicio"], tz)
    fin_fecha = fecha + timedelta(days=1) if horario["fin"] <= horario["inicio"] else fecha
    previstas = {"ENTRADA": inicio, "SALIDA": _local(fin_fecha, horario["fin"], tz)}
    if horario.get("comida"):
        for tipo, clave in (("SALIDA_COMIDA", "inicio"), ("REGRESO_COMIDA", "fin")):
            hhmm = horario["comida"][clave]
            dia = fecha + timedelta(days=1) if hhmm < horario["inicio"] else fecha
            previstas[tipo] = _local(dia, hhmm, tz)
    return previstas


def calcular(horario: dict, fecha_jornada: str | date, eventos: list[dict | Evento], evaluado_en=None) -> dict:
    fecha = date.fromisoformat(fecha_jornada) if isinstance(fecha_jornada, str) else fecha_jornada
    evs = sorted((e if isinstance(e, Evento) else Evento.de_dict(e) for e in eventos), key=lambda e: (e.hora, e.id))
    orden = secuencia(horario)

    primero: dict[str, Evento] = {}
    incidencias: list[dict] = []
    for e in evs:
        if e.tipo in primero or e.tipo not in orden:
            if e.tipo != "ESPECIAL":
                incidencias.append({"tipo": "EVENTO_REPETIDO" if e.tipo in primero else "EVENTO_NO_ESPERADO", "evento": e.tipo})
            continue
        primero[e.tipo] = e

    evaluado = _utc(evaluado_en) if evaluado_en else None
    tiene = primero.__contains__

    # Faltantes: nunca se inventa el evento; se documenta (§24, §25).
    for i, tipo in enumerate(orden):
        if tiene(tipo):
            continue
        posterior = any(tiene(t) for t in orden[i + 1 :])
        if tipo == "ENTRADA" and (posterior or evaluado):
            incidencias.append({"tipo": "OMISION", "evento": "ENTRADA"})
        elif tipo == "SALIDA" and evaluado:
            incidencias.append({"tipo": "OMISION", "evento": "SALIDA"})
        elif tipo in ("SALIDA_COMIDA", "REGRESO_COMIDA") and (posterior or (evaluado and tiene("ENTRADA"))):
            incidencias.append({"tipo": "EVENTO_FALTANTE", "evento": tipo})

    # Tiempo trabajado confirmado: solo intervalos con ambos extremos registrados.
    def intervalo(a: str, b: str) -> int:
        return _minutos(primero[a].hora, primero[b].hora) if tiene(a) and tiene(b) else 0

    if tiene_comida(horario):
        if tiene("SALIDA_COMIDA") or tiene("REGRESO_COMIDA"):
            trabajados = intervalo("ENTRADA", "SALIDA_COMIDA") + intervalo("REGRESO_COMIDA", "SALIDA")
        else:
            trabajados = intervalo("ENTRADA", "SALIDA")
        comida = intervalo("SALIDA_COMIDA", "REGRESO_COMIDA") if tiene("SALIDA_COMIDA") and tiene("REGRESO_COMIDA") else None
    else:
        trabajados, comida = intervalo("ENTRADA", "SALIDA"), 0

    # Interpretación contra el horario: la tolerancia cambia la lectura, nunca la hora (§21–23).
    previstas = horas_programadas(horario, fecha)
    if previstas and tiene("ENTRADA"):
        tarde = _minutos(previstas["ENTRADA"], primero["ENTRADA"].hora)
        if tarde > horario.get("tolerancia_entrada_min", 0):
            incidencias.append({"tipo": "RETARDO", "minutos": tarde})
    if previstas and tiene("SALIDA"):
        antes = _minutos(primero["SALIDA"].hora, previstas["SALIDA"])
        if antes > 0:
            incidencias.append({"tipo": "SALIDA_ANTICIPADA", "minutos": antes})

    faltantes = any(i["tipo"] in ("OMISION", "EVENTO_FALTANTE") for i in incidencias)
    if not primero:
        estado = "SIN_REGISTRO"
    elif faltantes:
        estado = "INCOMPLETA"
    elif tiene("SALIDA"):
        estado = "COMPLETA"
    else:
        estado = "EN_CURSO"

    return {
        "estado": estado,
        "minutos_trabajados_confirmados": trabajados,
        "minutos_comida": comida,
        "incidencias": incidencias,
        "eventos_creados_por_sistema": 0,
    }


def linea_del_dia(horario: dict, fecha_jornada: str | date, eventos: list[dict | Evento]) -> list[dict]:
    """Estado de cada evento para la pantalla secuencial (§11): completado, siguiente o en espera."""
    fecha = date.fromisoformat(fecha_jornada) if isinstance(fecha_jornada, str) else fecha_jornada
    hechos: dict[str, Evento] = {}
    for e in sorted((e if isinstance(e, Evento) else Evento.de_dict(e) for e in eventos), key=lambda e: e.hora):
        hechos.setdefault(e.tipo, e)
    previstas = horas_programadas(horario, fecha)
    orden = secuencia(horario)
    ultimo = max((i for i, t in enumerate(orden) if t in hechos), default=-1)
    linea = []
    for i, tipo in enumerate(orden):
        if tipo in hechos:
            estado, hora = "COMPLETADO", hechos[tipo].hora
        elif i == ultimo + 1:
            estado, hora = "SIGUIENTE", previstas.get(tipo)
        elif i <= ultimo:
            estado, hora = "OMITIDO", previstas.get(tipo)
        else:
            estado, hora = "EN_ESPERA", previstas.get(tipo)
        linea.append({"tipo": tipo, "estado": estado, "hora": hora})
    return linea


def siguiente_evento(horario: dict, fecha_jornada, eventos) -> str | None:
    return next((p["tipo"] for p in linea_del_dia(horario, fecha_jornada, eventos) if p["estado"] == "SIGUIENTE"), None)
