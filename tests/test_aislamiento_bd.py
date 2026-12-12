"""Capa de base de datos: RLS debe aislar aunque la aplicación olvide filtrar (§98, docs/MULTITENANCY.md)."""
import pytest
from django.apps import apps
from django.db import DatabaseError, connection, transaction

from plataforma.organizacion.models import Centro
from plataforma.tenancy.contexto import SinEmpresaActiva, en_empresa
from plataforma.tenancy.modelos import ModeloDeEmpresa


def _contar_centros_sql():
    with connection.cursor() as cur:
        cur.execute("SELECT count(*) FROM organizacion_centro")
        return cur.fetchone()[0]


def test_sin_empresa_la_base_no_devuelve_filas(dos_empresas):
    assert _contar_centros_sql() == 0


def test_sin_empresa_la_aplicacion_falla_en_vez_de_mostrar_todo(dos_empresas):
    with pytest.raises(SinEmpresaActiva):
        list(Centro.objects.all())


def test_query_sin_filtro_solo_ve_la_empresa_activa(dos_empresas):
    a, b = dos_empresas["a"], dos_empresas["b"]
    with en_empresa(a["empresa"].id):
        ids = set(Centro.sin_filtro.values_list("id", flat=True))
        assert ids == {a["centro"].id}
        assert _contar_centros_sql() == 1
    with en_empresa(b["empresa"].id):
        assert set(Centro.sin_filtro.values_list("id", flat=True)) == {b["centro"].id}


def test_la_empresa_no_se_filtra_fuera_del_bloque(dos_empresas):
    with en_empresa(dos_empresas["a"]["empresa"].id):
        pass
    assert _contar_centros_sql() == 0


def test_la_base_rechaza_insertar_en_otra_empresa(dos_empresas):
    a, b = dos_empresas["a"], dos_empresas["b"]
    with en_empresa(a["empresa"].id):
        with pytest.raises(DatabaseError, match="row-level security"):
            with transaction.atomic():
                with connection.cursor() as cur:
                    cur.execute(
                        "INSERT INTO organizacion_centro (id, empresa_id, nombre, zona_horaria, activo, creado) "
                        "VALUES (gen_random_uuid(), %s, 'Intruso', 'America/Mexico_City', true, now())",
                        [str(b["empresa"].id)],
                    )


def test_la_base_rechaza_mover_un_registro_a_otra_empresa(dos_empresas):
    a, b = dos_empresas["a"], dos_empresas["b"]
    with en_empresa(a["empresa"].id):
        with pytest.raises(DatabaseError, match="row-level security"):
            with transaction.atomic():
                with connection.cursor() as cur:
                    cur.execute("UPDATE organizacion_centro SET empresa_id = %s", [str(b["empresa"].id)])


def test_la_aplicacion_rechaza_guardar_registro_de_otra_empresa(dos_empresas):
    a, b = dos_empresas["a"], dos_empresas["b"]
    with en_empresa(a["empresa"].id):
        intruso = Centro(nombre="Intruso")
        intruso.empresa_id = b["empresa"].id
        with pytest.raises(PermissionError):
            intruso.save()


@pytest.mark.django_db
def test_toda_tabla_de_empresa_tiene_rls_forzada():
    """Guardia: un modelo nuevo de cliente sin `activar_rls` en su migración rompe esta prueba."""
    tablas = [m._meta.db_table for m in apps.get_models() if issubclass(m, ModeloDeEmpresa)]
    assert tablas, "No hay modelos de empresa registrados"
    with connection.cursor() as cur:
        cur.execute(
            "SELECT relname FROM pg_class WHERE relname = ANY(%s) AND relrowsecurity AND relforcerowsecurity",
            [tablas],
        )
        con_rls = {fila[0] for fila in cur.fetchall()}
    assert set(tablas) == con_rls, f"Tablas sin RLS forzada: {set(tablas) - con_rls}"


@pytest.mark.django_db
def test_la_aplicacion_no_corre_con_un_rol_que_ignore_rls():
    with connection.cursor() as cur:
        cur.execute("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
        superusuario, ignora_rls = cur.fetchone()
    assert not superusuario and not ignora_rls, "El rol de la aplicación no debe ser superusuario ni tener BYPASSRLS"
