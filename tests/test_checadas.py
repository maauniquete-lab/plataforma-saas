import uuid
from datetime import timedelta

import pytest
from django.db import DatabaseError, connection, transaction
from django.utils import timezone
from freezegun import freeze_time

from checador import checadas as C
from checador.models import Checada, Instalacion, Trabajador
from plataforma.tenancy.contexto import en_empresa


@pytest.fixture
def ctx(dos_empresas):
    a = dos_empresas["a"]
    with en_empresa(a["empresa"].id):
        trabajador = Trabajador.objects.create(identificador_interno="T1", nombre="Ana", centro=a["centro"])
        kiosco = Instalacion.objects.create(tipo=Instalacion.Tipo.KIOSCO, nombre="Entrada", centro=a["centro"])
        yield {"t": trabajador, "k": kiosco, "centro": a["centro"]}


def _sol(ctx, tipo="ENTRADA", **kw):
    return C.SolicitudChecada(id=kw.pop("id", uuid.uuid4()), tipo=tipo, trabajador=ctx["t"], instalacion=ctx["k"], **kw)


def test_registra_con_hora_del_servidor_folio_y_hash(ctx):
    with freeze_time("2026-12-12 15:00:00"):
        r = C.registrar(_sol(ctx, hora_dispositivo=timezone.now() - timedelta(seconds=30)))
    c = r.checada
    assert r.respuesta == "ACEPTADO"
    assert c.hora.isoformat() == "2026-12-12T15:00:00+00:00"
    assert c.folio == "C-00000001" and c.secuencia == 1
    assert c.hash_anterior == "0" * 64 and len(c.hash) == 64
    assert c.centro_esperado_id == c.centro_real_id == ctx["centro"].id
    assert c.marcas == []


def test_idempotencia_mismo_id_no_duplica(ctx):
    s = _sol(ctx)
    assert C.registrar(s).respuesta == "ACEPTADO"
    assert C.registrar(s).respuesta == "YA_EXISTIA"
    assert Checada.objects.count() == 1


def test_mismo_id_con_otro_contenido_es_conflicto(ctx):
    s = _sol(ctx)
    C.registrar(s)
    s.tipo = "SALIDA"
    with pytest.raises(C.ChecadaConflictiva):
        C.registrar(s)
    assert Checada.objects.get().tipo == "ENTRADA"


def test_desfase_de_reloj_en_linea_se_marca_sin_cambiar_la_hora(ctx):
    with freeze_time("2026-12-12 15:00:00"):
        c = C.registrar(_sol(ctx, hora_dispositivo=timezone.now() - timedelta(minutes=40))).checada
    assert "DESFASE_RELOJ" in c.marcas
    assert c.hora.isoformat() == "2026-12-12T15:00:00+00:00"


def test_sin_conexion_usa_la_hora_del_dispositivo_si_es_plausible(ctx):
    with freeze_time("2026-12-12 18:00:00"):
        dispositivo = timezone.now() - timedelta(hours=3)
        c = C.registrar(_sol(ctx, origen=Checada.Origen.SIN_CONEXION, hora_dispositivo=dispositivo)).checada
    assert c.hora == dispositivo
    assert c.hora_recepcion.isoformat() == "2026-12-12T18:00:00+00:00"
    assert c.marcas == []


def test_sin_conexion_con_hora_futura_usa_recepcion_y_marca(ctx):
    with freeze_time("2026-12-12 18:00:00"):
        futuro = timezone.now() + timedelta(hours=2)
        c = C.registrar(_sol(ctx, origen=Checada.Origen.SIN_CONEXION, hora_dispositivo=futuro)).checada
    assert c.hora == c.hora_recepcion and c.hora_dispositivo == futuro
    assert "DESFASE_RELOJ" in c.marcas


def test_pin_no_valido_al_sincronizar_se_conserva_sin_trabajador(ctx):
    s = _sol(ctx, origen=Checada.Origen.SIN_CONEXION, hora_dispositivo=timezone.now(),
             validacion=Checada.Validacion.PIN_NO_VALIDO)
    s.trabajador = None
    c = C.registrar(s).checada
    assert c.validacion == "PIN_NO_VALIDO" and c.trabajador is None


def test_checada_valida_exige_trabajador(ctx):
    s = _sol(ctx)
    s.trabajador = None
    with pytest.raises(Exception):
        with transaction.atomic():
            C.registrar(s)


def test_personal_sin_ubicacion_se_marca(ctx):
    personal = Instalacion.objects.create(tipo=Instalacion.Tipo.PERSONAL, nombre="iPhone", trabajador=ctx["t"])
    c = C.registrar(C.SolicitudChecada(id=uuid.uuid4(), tipo="ENTRADA", trabajador=ctx["t"], instalacion=personal)).checada
    assert "UBICACION_AUSENTE" in c.marcas


def test_la_base_impide_editar_o_borrar_checadas(ctx):
    C.registrar(_sol(ctx))
    for sql in ("UPDATE checador_checada SET tipo = 'SALIDA'", "DELETE FROM checador_checada"):
        with pytest.raises(DatabaseError, match="solo insercion"):
            with transaction.atomic():
                with connection.cursor() as cur:
                    cur.execute(sql)


def test_cadena_integra_y_detecta_alteracion(ctx):
    for tipo in ("ENTRADA", "SALIDA_COMIDA", "REGRESO_COMIDA", "SALIDA"):
        C.registrar(_sol(ctx, tipo=tipo))
    assert C.verificar_cadena() == C.Verificacion(True, 4)
    # Simula una alteración con privilegios de dueño: se quita el trigger solo dentro de esta transacción de prueba.
    with connection.cursor() as cur:
        cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cur.execute("ALTER TABLE checador_checada DISABLE TRIGGER solo_insercion")
        cur.execute("UPDATE checador_checada SET tipo = 'SALIDA' WHERE secuencia = 2")
        cur.execute("ALTER TABLE checador_checada ENABLE TRIGGER solo_insercion")
    v = C.verificar_cadena()
    assert not v.integra and v.primer_error == 2


def test_cadenas_y_folios_son_independientes_por_empresa(dos_empresas):
    for clave in ("a", "b"):
        with en_empresa(dos_empresas[clave]["empresa"].id):
            t = Trabajador.objects.create(identificador_interno="T1", nombre="X")
            c = C.registrar(C.SolicitudChecada(id=uuid.uuid4(), tipo="ENTRADA", trabajador=t)).checada
            assert c.folio == "C-00000001"
            assert C.verificar_cadena().integra


def test_otra_empresa_no_ve_las_checadas(dos_empresas, ctx):
    C.registrar(_sol(ctx))
    with en_empresa(dos_empresas["b"]["empresa"].id):
        assert Checada.objects.count() == 0 and Checada.sin_filtro.count() == 0
