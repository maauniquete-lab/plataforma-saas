from datetime import timedelta

import pytest
from django.db import DatabaseError, connection, transaction
from freezegun import freeze_time

from checador import pin as P
from checador.models import Instalacion, IntentoPin, PinTrabajador, Trabajador
from plataforma.tenancy.contexto import en_empresa


@pytest.fixture
def empresa_a(dos_empresas):
    a = dos_empresas["a"]
    with en_empresa(a["empresa"].id):
        yield a


def _trabajador(ident="T1", **kw):
    return Trabajador.objects.create(identificador_interno=ident, nombre=f"Trabajador {ident}", **kw)


def test_el_pin_no_se_guarda_legible(empresa_a):
    t = _trabajador()
    P.asignar_pin(t, "4826")
    registro = PinTrabajador.objects.get(trabajador=t)
    assert "4826" not in registro.hash and "4826" not in registro.huella
    assert registro.hash.startswith("$argon2id$")


@pytest.mark.parametrize("pin", ["123", "12345", "abcd", "12a4", "0000", "1234"])
def test_formato_y_pin_trivial(empresa_a, pin):
    with pytest.raises(P.PinNoValido):
        P.asignar_pin(_trabajador(), pin)


def test_pin_unico_por_empresa_con_mensaje_generico(empresa_a):
    P.asignar_pin(_trabajador("T1"), "4826")
    with pytest.raises(P.PinNoDisponible) as error:
        P.asignar_pin(_trabajador("T2"), "4826")
    assert "no está disponible" in str(error.value)


def test_el_mismo_pin_puede_existir_en_otra_empresa(dos_empresas):
    for clave in ("a", "b"):
        with en_empresa(dos_empresas[clave]["empresa"].id):
            P.asignar_pin(_trabajador(), "4826")


def test_la_huella_cambia_por_empresa(dos_empresas):
    a, b = dos_empresas["a"]["empresa"].id, dos_empresas["b"]["empresa"].id
    assert P.huella("4826", a) != P.huella("4826", b)


def test_verificar_identifica_y_registra_intento(empresa_a):
    t = _trabajador()
    P.asignar_pin(t, "4826")
    assert P.verificar_pin("4826", ip="10.0.0.1") == t
    intento = IntentoPin.objects.get()
    assert intento.exito and intento.trabajador == t


def test_pin_incorrecto_se_audita_sin_guardar_el_pin(empresa_a):
    P.asignar_pin(_trabajador(), "4826")
    with pytest.raises(P.PinIncorrecto):
        P.verificar_pin("9157", ip="10.0.0.1")
    intento = IntentoPin.objects.get()
    assert not intento.exito and intento.trabajador is None


def test_trabajador_suspendido_no_checa(empresa_a):
    t = _trabajador(estado=Trabajador.Estado.SUSPENDIDO)
    P.asignar_pin(t, "4826")
    with pytest.raises(P.PinIncorrecto):
        P.verificar_pin("4826", ip="10.0.0.1")


def test_pin_de_otra_empresa_no_identifica(dos_empresas):
    with en_empresa(dos_empresas["b"]["empresa"].id):
        P.asignar_pin(_trabajador(), "4826")
    with en_empresa(dos_empresas["a"]["empresa"].id):
        with pytest.raises(P.PinIncorrecto):
            P.verificar_pin("4826", ip="10.0.0.1")


def test_espera_progresiva_por_instalacion(empresa_a):
    kiosco = Instalacion.objects.create(tipo=Instalacion.Tipo.KIOSCO, nombre="Entrada")
    P.asignar_pin(_trabajador(), "4826")
    with freeze_time("2026-12-12 15:00:00") as reloj:
        for _ in range(P.FALLOS_LIBRES):
            with pytest.raises(P.PinIncorrecto):
                P.verificar_pin("9157", instalacion=kiosco)
        with pytest.raises(P.EsperaRequerida) as espera:
            P.verificar_pin("4826", instalacion=kiosco)
        assert espera.value.segundos == P.ESPERA_BASE_S
        reloj.tick(timedelta(seconds=P.ESPERA_BASE_S + 1))
        with pytest.raises(P.PinIncorrecto):
            P.verificar_pin("9157", instalacion=kiosco)
        with pytest.raises(P.EsperaRequerida) as espera:
            P.verificar_pin("4826", instalacion=kiosco)
        assert espera.value.segundos == 2 * P.ESPERA_BASE_S
        reloj.tick(timedelta(seconds=2 * P.ESPERA_BASE_S + 1))
        assert P.verificar_pin("4826", instalacion=kiosco).identificador_interno == "T1"


def test_bloqueo_de_una_instalacion_no_afecta_a_otra(empresa_a):
    k1 = Instalacion.objects.create(tipo=Instalacion.Tipo.KIOSCO, nombre="Entrada")
    k2 = Instalacion.objects.create(tipo=Instalacion.Tipo.KIOSCO, nombre="Bodega")
    P.asignar_pin(_trabajador(), "4826")
    for _ in range(P.FALLOS_LIBRES):
        with pytest.raises(P.PinIncorrecto):
            P.verificar_pin("9157", instalacion=k1)
    assert P.verificar_pin("4826", instalacion=k2)


def test_pin_temporal_es_valido_y_unico(empresa_a):
    t1, t2 = _trabajador("T1"), _trabajador("T2")
    p1, p2 = P.generar_pin_temporal(t1), P.generar_pin_temporal(t2)
    assert p1 != p2
    assert P.verificar_pin(p1, ip="10.0.0.1") == t1


def test_bitacora_de_intentos_es_solo_insercion(empresa_a):
    P.asignar_pin(_trabajador(), "4826")
    P.verificar_pin("4826", ip="10.0.0.1")
    for sql in ("UPDATE checador_intentopin SET exito = false", "DELETE FROM checador_intentopin"):
        with pytest.raises(DatabaseError, match="solo insercion"):
            with transaction.atomic():
                with connection.cursor() as cur:
                    cur.execute(sql)
