import io
import uuid

import pytest
from django.core.management import CommandError, call_command
from django.db import connection

from checador import checadas as C
from checador.models import Trabajador
from plataforma.tenancy.contexto import en_empresa


def test_salud_revisa_la_base(client, db):
    r = client.get("/salud/")
    assert r.status_code == 200 and r.json() == {"estado": "ok"}


def test_verificar_cadenas_pasa_y_detecta_alteracion(dos_empresas):
    a = dos_empresas["a"]
    with en_empresa(a["empresa"].id):
        t = Trabajador.objects.create(identificador_interno="T1", nombre="Ana")
        c = C.registrar(C.SolicitudChecada(id=uuid.uuid4(), tipo="ENTRADA", trabajador=t)).checada
    salida = io.StringIO()
    call_command("verificar_cadenas", stdout=salida)
    assert '"rotas": 0' in salida.getvalue()
    with connection.cursor() as cur:
        cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cur.execute("ALTER TABLE checador_checada DISABLE TRIGGER USER")
        cur.execute("SELECT set_config('app.empresa_id', %s, false)", [str(a["empresa"].id)])
        cur.execute("UPDATE checador_checada SET tipo = 'SALIDA' WHERE id = %s", [c.id])
        cur.execute("ALTER TABLE checador_checada ENABLE TRIGGER USER")
        cur.execute("SELECT set_config('app.empresa_id', '', false)")
    with pytest.raises(CommandError, match="1 empresa"):
        call_command("verificar_cadenas", stdout=io.StringIO())
