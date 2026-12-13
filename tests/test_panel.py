"""Panel administrativo: sesión, roles, PIN, dispositivos, tablero, reportes y exportación."""
import csv
import hashlib
import io
import json
import uuid
import zipfile
from datetime import date

import pytest
from django.db import DatabaseError, connection, transaction
from django.urls import reverse
from freezegun import freeze_time

from checador import checadas as C
from checador import pin as P
from checador.models import Horario, Instalacion, PinTrabajador, Trabajador
from checador.reportes import agrupar_jornadas, tablero
from panel.exportar import celda
from plataforma.auditoria.models import EventoAuditoria
from plataforma.identidad.models import Empresa, Membresia, Usuario
from plataforma.tenancy.contexto import en_empresa

CONTRASENA = "Contrasena-de-prueba-1"
FIJO = {
    "tipo": "FIJO", "zona_horaria": "America/Mexico_City", "inicio": "09:00", "fin": "18:00",
    "comida": {"inicio": "14:00", "fin": "15:00"}, "tolerancia_entrada_min": 10,
}


@pytest.fixture
def a(dos_empresas_con_datos):
    return dos_empresas_con_datos["a"]


def _usuario_con_rol(datos, rol):
    u = Usuario.objects.create_user(f"{rol.lower()}-{uuid.uuid4().hex[:6]}@ejemplo.test", CONTRASENA)
    Membresia.objects.create(usuario=u, empresa=datos["empresa"], rol=rol)
    return u


def _cliente(client, datos, usuario=None):
    client.force_login(usuario or datos["usuario"])
    s = client.session
    s["empresa_id"] = str(datos["empresa"].id)
    s.save()
    return client


def _checar(trabajador, tipo, cuando):
    with freeze_time(cuando):
        return C.registrar(C.SolicitudChecada(id=uuid.uuid4(), tipo=tipo, trabajador=trabajador)).checada


# --- Sesión ---------------------------------------------------------------------------------------------------


def test_entrar_con_una_empresa_la_fija_y_audita(a, client):
    r = client.post(reverse("panel:entrar"), {"correo": "dueno-a@ejemplo.test", "contrasena": CONTRASENA})
    assert r.status_code == 302 and r["Location"] == "/panel/"
    assert client.session["empresa_id"] == str(a["empresa"].id)
    with en_empresa(a["empresa"].id):
        assert EventoAuditoria.objects.filter(accion="SESION_INICIADA").count() == 1


def test_entrar_con_varias_empresas_pide_elegir_y_no_deja_elegir_ajena(dos_empresas_con_datos, client):
    a, b = dos_empresas_con_datos["a"], dos_empresas_con_datos["b"]
    otra = Empresa.objects.create(nombre="Otra")
    Membresia.objects.create(usuario=a["usuario"], empresa=otra, rol=Membresia.Rol.RH)
    r = client.post(reverse("panel:entrar"), {"correo": "dueno-a@ejemplo.test", "contrasena": CONTRASENA})
    assert r["Location"] == reverse("panel:elegir_empresa")
    client.post(reverse("panel:elegir_empresa"), {"empresa": str(b["empresa"].id)})
    assert "empresa_id" not in client.session
    client.post(reverse("panel:elegir_empresa"), {"empresa": str(otra.id)})
    assert client.session["empresa_id"] == str(otra.id)


def test_contrasena_incorrecta_y_bloqueo_temporal(a, client):
    url = reverse("panel:entrar")
    for _ in range(5):
        r = client.post(url, {"correo": "dueno-a@ejemplo.test", "contrasena": "mala"})
        assert "incorrectos" in r.content.decode()
    r = client.post(url, {"correo": "dueno-a@ejemplo.test", "contrasena": CONTRASENA})
    assert "Demasiados intentos" in r.content.decode()
    assert "_auth_user_id" not in client.session


def test_no_redirige_a_otro_sitio(a, client):
    r = client.post(
        reverse("panel:entrar") + "?siguiente=https://malo.example/",
        {"correo": "dueno-a@ejemplo.test", "contrasena": CONTRASENA},
    )
    assert r["Location"] == "/panel/"


def test_sin_sesion_manda_a_entrar(client, db):
    r = client.get(reverse("panel:tablero"))
    assert r.status_code == 302 and r["Location"].startswith("/panel/entrar/")


# --- Roles ------------------------------------------------------------------------------------------------------


def test_supervisor_ve_pero_no_cambia(a, client):
    sup = _usuario_con_rol(a, Membresia.Rol.SUPERVISOR)
    c = _cliente(client, a, sup)
    assert c.get(reverse("panel:tablero")).status_code == 200
    assert c.get(reverse("panel:trabajadores")).status_code == 200
    assert c.post(reverse("panel:trabajadores"), {"identificador_interno": "X", "nombre": "X", "estado": "ACTIVO"}).status_code == 403
    assert c.post(reverse("panel:restablecer_pin", args=[a["trabajador"].id]), {"motivo": "x"}).status_code == 403
    assert c.post(reverse("panel:revocar_instalacion", args=[a["instalacion"].id]), {"motivo": "x"}).status_code == 403
    assert c.get(reverse("panel:auditoria")).status_code == 403
    assert c.get(reverse("panel:exportar")).status_code == 403


def test_rh_no_exporta_todo(a, client):
    rh = _usuario_con_rol(a, Membresia.Rol.RH)
    c = _cliente(client, a, rh)
    assert c.get(reverse("panel:auditoria")).status_code == 200
    assert c.post(reverse("panel:exportar")).status_code == 403


# --- Trabajadores y PIN ---------------------------------------------------------------------------------------


@pytest.fixture
def horario_a(a):
    with en_empresa(a["empresa"].id):
        return Horario.objects.create(nombre="Oficina", definicion=FIJO)


def _alta(datos, horario, **extra):
    return {"nombre": "Beto", "estado": "ACTIVO", "centro": datos["centro"].id, "horario": horario.id,
            "numeracion": "existente", **extra}


def test_crear_y_editar_trabajador_queda_auditado(a, horario_a, client):
    c = _cliente(client, a)
    r = c.post(reverse("panel:trabajadores"), _alta(a, horario_a, identificador_interno="T2"))
    assert r.status_code == 302
    with en_empresa(a["empresa"].id):
        t = Trabajador.objects.get(identificador_interno="T2")
    c.post(reverse("panel:trabajador", args=[t.id]), {"identificador_interno": "T2", "nombre": "Alberto", "estado": "ACTIVO"})
    with en_empresa(a["empresa"].id):
        e = EventoAuditoria.objects.get(accion="TRABAJADOR_MODIFICADO")
    assert e.antes["nombre"] == "Beto" and e.despues["nombre"] == "Alberto"


def test_identificador_duplicado_se_rechaza(a, horario_a, client):
    r = _cliente(client, a).post(reverse("panel:trabajadores"), _alta(a, horario_a, identificador_interno="T1"))
    assert r.status_code == 200 and "Ya existe" in r.content.decode()


def test_centro_de_otra_empresa_no_se_puede_asignar(dos_empresas_con_datos, horario_a, client):
    a, b = dos_empresas_con_datos["a"], dos_empresas_con_datos["b"]
    r = _cliente(client, a).post(
        reverse("panel:trabajadores"), _alta(a, horario_a, identificador_interno="T9", centro=b["centro"].id)
    )
    assert r.status_code == 200
    with en_empresa(a["empresa"].id):
        assert not Trabajador.objects.filter(identificador_interno="T9").exists()


def test_pin_temporal_se_muestra_una_vez_funciona_y_se_audita_sin_el_pin(a, client):
    c = _cliente(client, a)
    r = c.post(reverse("panel:restablecer_pin", args=[a["trabajador"].id]), {"motivo": "lo olvidó"})
    assert r.status_code == 200 and r["Cache-Control"] == "no-store"
    pin = r.context["pin"]
    with en_empresa(a["empresa"].id):
        assert P.verificar_pin(pin) == a["trabajador"]
        evento = EventoAuditoria.objects.get(accion="PIN_RESTABLECIDO")
        assert evento.motivo == "lo olvidó"
        assert pin not in json.dumps([evento.antes, evento.despues, evento.motivo])
    assert pin not in c.get(reverse("panel:trabajador", args=[a["trabajador"].id])).content.decode()


def test_restablecer_pin_exige_motivo(a, client):
    _cliente(client, a).post(reverse("panel:restablecer_pin", args=[a["trabajador"].id]), {"motivo": ""})
    with en_empresa(a["empresa"].id):
        assert not PinTrabajador.objects.exists()


# --- Dispositivos -------------------------------------------------------------------------------------------------


def test_autorizar_dispositivo_entrega_enlace_de_activacion_en_el_fragmento(a, client):
    r = _cliente(client, a).post(reverse("panel:instalaciones"), {"tipo": "KIOSCO", "nombre": "Recepción", "centro": a["centro"].id})
    assert r.status_code == 200 and r["Cache-Control"] == "no-store"
    enlace = r.context["enlace"]
    assert "/checar/#activar=" in enlace and "?" not in enlace
    token = enlace.split("#activar=")[1]
    with en_empresa(a["empresa"].id):
        i = Instalacion.objects.get(nombre="Recepción")
    assert token.split(".")[1] == str(i.id)


def test_dispositivo_personal_exige_trabajador(a, client):
    r = _cliente(client, a).post(reverse("panel:instalaciones"), {"tipo": "PERSONAL", "nombre": "Cel"})
    assert r.status_code == 200
    with en_empresa(a["empresa"].id):
        assert not Instalacion.objects.filter(nombre="Cel").exists()


def test_revocar_dispositivo_con_motivo(a, client):
    _cliente(client, a).post(reverse("panel:revocar_instalacion", args=[a["instalacion"].id]), {"motivo": "robado"})
    with en_empresa(a["empresa"].id):
        assert Instalacion.objects.get(pk=a["instalacion"].id).revocada is not None
        assert EventoAuditoria.objects.get(accion="INSTALACION_REVOCADA").motivo == "robado"


# --- Auditoría ----------------------------------------------------------------------------------------------------


def test_auditoria_es_de_solo_insercion(a, client):
    _cliente(client, a).post(reverse("panel:revocar_instalacion", args=[a["instalacion"].id]), {"motivo": "x"})
    with en_empresa(a["empresa"].id):
        evento = EventoAuditoria.objects.get()
        with pytest.raises(DatabaseError), transaction.atomic():
            EventoAuditoria.objects.filter(pk=evento.pk).update(motivo="otro")
        with pytest.raises(DatabaseError), transaction.atomic():
            with connection.cursor() as cur:
                cur.execute("DELETE FROM auditoria_eventoauditoria")


# --- Tablero y reportes -----------------------------------------------------------------------------------------


def test_tablero_del_dia(a):
    with en_empresa(a["empresa"].id):
        h = Horario.objects.create(nombre="Oficina", definicion=FIJO)
        puntual = a["trabajador"]
        puntual.horario = h
        puntual.save()
        tarde = Trabajador.objects.create(identificador_interno="T2", nombre="Beto", horario=h)
        comiendo = Trabajador.objects.create(identificador_interno="T3", nombre="Caro", horario=h)
        Trabajador.objects.create(identificador_interno="T4", nombre="Dani", horario=h)  # ausente
        # 09:00 en Ciudad de México = 15:00 UTC.
        _checar(puntual, "ENTRADA", "2026-12-14 14:58:00")
        _checar(tarde, "ENTRADA", "2026-12-14 15:25:00")
        _checar(comiendo, "ENTRADA", "2026-12-14 15:00:00")
        _checar(comiendo, "SALIDA_COMIDA", "2026-12-14 19:00:00")
        t = tablero(ahora=__import__("datetime").datetime.fromisoformat("2026-12-14T19:30:00+00:00"))
    assert {f["trabajador"].nombre for f in t.presentes} == {"Ana", "Beto"}
    assert [f["trabajador"].nombre for f in t.en_comida] == ["Caro"]
    assert [f["trabajador"].nombre for f in t.retardos] == ["Beto"]
    assert [f["trabajador"].nombre for f in t.ausentes] == ["Dani"]


def test_jornada_nocturna_no_se_parte_a_medianoche(a):
    with en_empresa(a["empresa"].id):
        t = a["trabajador"]
        c1 = _checar(t, "ENTRADA", "2026-12-15 04:00:00")  # 22:00 del 14 en CDMX
        c2 = _checar(t, "SALIDA", "2026-12-15 12:00:00")  # 06:00 del 15
        c3 = _checar(t, "ENTRADA", "2026-12-16 04:00:00")
        jornadas = agrupar_jornadas(t, [c1, c2, c3])
    assert [(j.fecha, len(j.eventos)) for j in jornadas] == [(date(2026, 12, 14), 2), (date(2026, 12, 15), 1)]


def test_reporte_csv(a, client):
    with en_empresa(a["empresa"].id):
        t = a["trabajador"]
        t.nombre = "=HYPERLINK(\"http://malo\")"
        t.save()
        _checar(t, "ENTRADA", "2026-12-14 15:00:00")
        _checar(t, "SALIDA", "2026-12-14 23:00:00")
    r = _cliente(client, a).get(reverse("panel:reportes"), {"desde": "2026-12-14", "hasta": "2026-12-14", "formato": "csv"})
    assert r["Content-Type"].startswith("text/csv")
    filas = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert len(filas) == 1
    f = filas[0]
    assert f["nombre"].startswith("'=")
    assert (f["entrada"], f["salida"], f["minutos_trabajados_confirmados"]) == ("09:00", "17:00", "480")


def test_rango_de_reporte_limitado(a, client):
    r = _cliente(client, a).get(reverse("panel:reportes"), {"desde": "2026-01-01", "hasta": "2026-12-31"})
    assert "93 días" in r.content.decode()


def test_celda_neutraliza_formulas():
    assert celda("=1+1") == "'=1+1" and celda("-3") == "'-3" and celda("Ana") == "Ana" and celda(-3) == "-3"


# --- Exportación ----------------------------------------------------------------------------------------------


def test_exportacion_completa_verificable_y_sin_secretos(dos_empresas_con_datos, client):
    a, b = dos_empresas_con_datos["a"], dos_empresas_con_datos["b"]
    with en_empresa(a["empresa"].id):
        P.asignar_pin(a["trabajador"], "4827")
        _checar(a["trabajador"], "ENTRADA", "2026-12-14 15:00:00")
        hash_pin = PinTrabajador.objects.get().hash
    with en_empresa(b["empresa"].id):
        b["trabajador"].nombre = "Solo de B"
        b["trabajador"].save()
    r = _cliente(client, a).post(reverse("panel:exportar"))
    assert r["Content-Type"] == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    manifiesto = json.loads(z.read("manifest.json"))
    assert manifiesto["cadena_de_integridad"]["integra"] is True
    assert manifiesto["cadena_de_integridad"]["checadas_revisadas"] == 1
    for nombre, meta in manifiesto["archivos"].items():
        assert hashlib.sha256(z.read(nombre)).hexdigest() == meta["sha256"]
    todo = b"".join(z.read(n) for n in z.namelist()).decode("utf-8")
    assert "Solo de B" not in todo
    assert hash_pin not in todo and "huella" not in todo.split("checadas.csv")[0]
    with en_empresa(a["empresa"].id):
        assert EventoAuditoria.objects.filter(accion="EXPORTACION_COMPLETA").exists()


def test_crear_horario_fijo_con_comida(a, client):
    r = _cliente(client, a).post(reverse("panel:horarios"), {
        "nombre": "Oficina", "tipo": "FIJO", "zona_horaria": "America/Mexico_City", "inicio": "09:00", "fin": "18:00",
        "comida_inicio": "14:00", "comida_fin": "15:00", "tolerancia_entrada_min": "10",
    })
    assert r.status_code == 302
    with en_empresa(a["empresa"].id):
        h = Horario.objects.get(nombre="Oficina")
    assert h.definicion == FIJO


def test_horario_flexible(a, client):
    _cliente(client, a).post(reverse("panel:horarios"), {
        "nombre": "Libre", "tipo": "FLEXIBLE", "zona_horaria": "America/Monterrey", "duracion_esperada_min": "480",
        "comida_min": "30",
    })
    with en_empresa(a["empresa"].id):
        assert Horario.objects.get(nombre="Libre").definicion == {
            "tipo": "FLEXIBLE", "zona_horaria": "America/Monterrey", "duracion_esperada_min": 480, "comida_min": 30,
        }


@pytest.mark.parametrize("ruta", ["tablero", "trabajadores", "centros", "horarios", "instalaciones", "auditoria", "reportes", "exportar"])
def test_cada_pagina_carga_para_el_propietario(a, client, ruta):
    with en_empresa(a["empresa"].id):
        _checar(a["trabajador"], "ENTRADA", "2026-12-14 15:00:00")
    c = _cliente(client, a)
    r = c.get(reverse(f"panel:{ruta}"))
    assert r.status_code == 200
    assert "Empresa A" in r.content.decode()
    assert c.get(reverse("panel:trabajador", args=[a["trabajador"].id])).status_code == 200


# --- Primeros pasos y número de empleado ------------------------------------------------------------------------


@pytest.fixture
def empresa_nueva(dos_empresas):
    """Empresa recién creada: sin centros activos, horarios, trabajadores ni dispositivos."""
    datos = dos_empresas["a"]
    with en_empresa(datos["empresa"].id):
        Centro = type(datos["centro"])
        Centro.objects.update(activo=False)
    return datos


def test_empresa_nueva_guia_centro_horario_trabajadores(empresa_nueva, client):
    c = _cliente(client, empresa_nueva)
    tablero_html = c.get(reverse("panel:tablero")).content.decode()
    assert "Primeros pasos" in tablero_html
    assert tablero_html.index("Crea tu centro") < tablero_html.index("Define los horarios") < tablero_html.index("Da de alta")
    assert "Continuar: crea tu centro de trabajo" in tablero_html

    # Sin centro no se ofrece el alta de trabajadores, sino ir a crear el centro.
    html = c.get(reverse("panel:trabajadores")).content.decode()
    assert "Agregar trabajador" not in html and "Crear centro de trabajo" in html
    r = c.post(reverse("panel:trabajadores"), {"nombre": "X", "estado": "ACTIVO", "numeracion": "consecutivo"})
    assert r.status_code == 200
    with en_empresa(empresa_nueva["empresa"].id):
        assert not Trabajador.objects.exists()

    c.post(reverse("panel:centros"), {"nombre": "Matriz", "zona_horaria": "America/Mexico_City"})
    html = c.get(reverse("panel:trabajadores")).content.decode()
    assert "Agregar trabajador" not in html and "Definir horarios" in html
    assert "Continuar: define los horarios" in c.get(reverse("panel:centros")).content.decode()

    c.post(reverse("panel:horarios"), {"nombre": "Oficina", "tipo": "FLEXIBLE", "zona_horaria": "America/Mexico_City",
                                       "duracion_esperada_min": 480, "comida_min": 30})
    html = c.get(reverse("panel:trabajadores")).content.decode()
    assert "Agregar trabajador" in html and "Asignar el siguiente consecutivo (1)" in html


def test_alta_exige_centro_y_horario(a, horario_a, client):
    r = _cliente(client, a).post(reverse("panel:trabajadores"), {"nombre": "X", "estado": "ACTIVO", "numeracion": "consecutivo"})
    html = r.content.decode()
    assert r.status_code == 200 and "Elige el centro de trabajo." in html and "Elige el horario." in html


def test_consecutivo_respeta_el_ancho_y_el_numero_existente_se_conserva(a, horario_a, client):
    c = _cliente(client, a)
    with en_empresa(a["empresa"].id):
        Trabajador.objects.create(identificador_interno="0041", nombre="Previo")
    assert c.post(reverse("panel:trabajadores"), _alta(a, horario_a, numeracion="consecutivo", identificador_interno="ignorado")).status_code == 302
    assert c.post(reverse("panel:trabajadores"), _alta(a, horario_a, nombre="Caro", identificador_interno="N-7")).status_code == 302
    r = c.post(reverse("panel:trabajadores"), _alta(a, horario_a, nombre="Sin número"))
    assert r.status_code == 200 and "Escribe el número que ya tiene" in r.content.decode()
    with en_empresa(a["empresa"].id):
        assert Trabajador.objects.get(nombre="Beto").identificador_interno == "0042"
        assert Trabajador.objects.get(nombre="Caro").identificador_interno == "N-7"
        assert not Trabajador.objects.filter(identificador_interno="ignorado").exists()


def test_guia_desaparece_con_todo_configurado(a, horario_a, client):
    html = _cliente(client, a).get(reverse("panel:tablero")).content.decode()
    assert "Primeros pasos" not in html


def test_supervisor_no_ve_la_guia(empresa_nueva, client):
    c = _cliente(client, empresa_nueva, _usuario_con_rol(empresa_nueva, "SUPERVISOR"))
    assert "Primeros pasos" not in c.get(reverse("panel:tablero")).content.decode()
