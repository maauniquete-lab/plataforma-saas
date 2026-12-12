"""Invariantes del motor de jornada con datos generados (Hypothesis)."""
import random
from datetime import UTC, datetime, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

from checador.nucleo.jornada import calcular, linea_del_dia, siguiente_evento

FIJO = {"tipo": "FIJO", "zona_horaria": "America/Mexico_City", "inicio": "09:00", "fin": "18:00",
        "comida": {"inicio": "14:00", "fin": "15:00"}, "tolerancia_entrada_min": 10}
TIPOS = ["ENTRADA", "SALIDA_COMIDA", "REGRESO_COMIDA", "SALIDA"]
BASE = datetime(2026, 3, 10, 14, 0, tzinfo=UTC)


@st.composite
def jornadas(draw):
    presentes = draw(st.lists(st.sampled_from(TIPOS), unique=True))
    minutos = sorted(draw(st.lists(st.integers(0, 16 * 60), min_size=len(presentes), max_size=len(presentes), unique=True)))
    orden = [t for t in TIPOS if t in presentes]
    return [
        {"id": f"e{i}", "tipo": t, "hora_servidor": (BASE + timedelta(minutes=m)).isoformat().replace("+00:00", "Z")}
        for i, (t, m) in enumerate(zip(orden, minutos))
    ]


@settings(max_examples=300, deadline=None)
@given(jornadas(), st.booleans())
def test_invariantes(eventos, evaluado):
    r = calcular(FIJO, "2026-03-10", eventos, "2026-03-11T06:00:00Z" if evaluado else None)
    assert r["minutos_trabajados_confirmados"] >= 0
    assert r["minutos_comida"] is None or r["minutos_comida"] >= 0
    assert r["eventos_creados_por_sistema"] == 0
    # El orden de llegada no cambia el resultado (sincronización desordenada).
    barajados = eventos[:]
    random.Random(len(eventos)).shuffle(barajados)
    assert calcular(FIJO, "2026-03-10", barajados, "2026-03-11T06:00:00Z" if evaluado else None) == r
    if r["estado"] == "COMPLETA":
        assert {e["tipo"] for e in eventos} == set(TIPOS)


def test_linea_secuencial_del_ejemplo_del_documento():
    """§11: Entrada 07:58 completada, salida a comer disponible, el resto en espera."""
    horario = dict(FIJO, inicio="08:00", fin="17:00", comida={"inicio": "13:00", "fin": "14:00"})
    linea = linea_del_dia(horario, "2026-03-10", [{"id": "1", "tipo": "ENTRADA", "hora_servidor": "2026-03-10T13:58:00Z"}])
    assert [p["estado"] for p in linea] == ["COMPLETADO", "SIGUIENTE", "EN_ESPERA", "EN_ESPERA"]
    assert linea[1]["hora"].isoformat() == "2026-03-10T19:00:00+00:00"  # 13:00 en Ciudad de México
    assert siguiente_evento(horario, "2026-03-10", []) == "ENTRADA"


def test_salida_sin_regreso_permite_cerrar_y_marca_omitido():
    eventos = [{"id": "1", "tipo": "ENTRADA", "hora_servidor": "2026-03-10T15:00:00Z"},
               {"id": "2", "tipo": "SALIDA_COMIDA", "hora_servidor": "2026-03-10T20:00:00Z"},
               {"id": "3", "tipo": "SALIDA", "hora_servidor": "2026-03-11T00:00:00Z"}]
    estados = [p["estado"] for p in linea_del_dia(FIJO, "2026-03-10", eventos)]
    assert estados == ["COMPLETADO", "COMPLETADO", "OMITIDO", "COMPLETADO"]


def test_salida_anticipada():
    eventos = [{"id": "1", "tipo": "ENTRADA", "hora_servidor": "2026-03-10T15:00:00Z"},
               {"id": "2", "tipo": "SALIDA_COMIDA", "hora_servidor": "2026-03-10T20:00:00Z"},
               {"id": "3", "tipo": "REGRESO_COMIDA", "hora_servidor": "2026-03-10T21:00:00Z"},
               {"id": "4", "tipo": "SALIDA", "hora_servidor": "2026-03-10T23:30:00Z"}]
    r = calcular(FIJO, "2026-03-10", eventos)
    assert {"tipo": "SALIDA_ANTICIPADA", "minutos": 30} in r["incidencias"]
