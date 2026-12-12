"""Cada implementación del núcleo debe pasar los vectores compartidos (ADR-0002)."""
import json
import uuid
from pathlib import Path

import pytest

from checador import checadas as C
from checador.models import Trabajador
from checador.nucleo.jornada import calcular
from plataforma.tenancy.contexto import en_empresa

VECTORES = sorted((Path(__file__).resolve().parent.parent / "core-contract" / "vectors").glob("V*.json"))


def _cargar(ruta):
    return json.loads(ruta.read_text(encoding="utf-8"))


def test_hay_vectores():
    assert len(VECTORES) >= 8


@pytest.mark.parametrize("ruta", [v for v in VECTORES if "eventos" in _cargar(v)["entrada"]], ids=lambda p: p.stem)
def test_vector_de_jornada(ruta):
    v = _cargar(ruta)
    e = v["entrada"]
    assert calcular(e["horario"], e["fecha_jornada"], e["eventos"], e.get("evaluado_en")) == v["esperado"]


@pytest.mark.parametrize("ruta", [v for v in VECTORES if "envios" in _cargar(v)["entrada"]], ids=lambda p: p.stem)
def test_vector_de_idempotencia(ruta, dos_empresas):
    v = _cargar(ruta)
    with en_empresa(dos_empresas["a"]["empresa"].id):
        t = Trabajador.objects.create(identificador_interno="T1", nombre="Ana")
        respuestas = [
            C.registrar(C.SolicitudChecada(id=uuid.UUID(envio["id"]), tipo=envio["tipo"], trabajador=t)).respuesta
            for envio in v["entrada"]["envios"]
        ]
        assert respuestas == v["esperado"]["respuestas"]
        assert t.checadas.count() == v["esperado"]["eventos_guardados"]
