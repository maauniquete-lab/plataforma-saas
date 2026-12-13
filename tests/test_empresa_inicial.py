import pytest
from django.core.management import CommandError, call_command

from plataforma.identidad.models import Membresia, Usuario


def test_sin_variables_no_hace_nada(db, monkeypatch):
    for v in ("ASTRO_EMPRESA", "ASTRO_ADMIN_CORREO", "ASTRO_ADMIN_PASSWORD"):
        monkeypatch.delenv(v, raising=False)
    call_command("crear_empresa_inicial")
    assert not Usuario.objects.exists()


def test_crea_una_vez_y_no_cambia_la_clave(db, monkeypatch):
    monkeypatch.setenv("ASTRO_EMPRESA", "Taller Demo")
    monkeypatch.setenv("ASTRO_ADMIN_CORREO", "Dueno@Ejemplo.test")
    monkeypatch.setenv("ASTRO_ADMIN_PASSWORD", "Una-clave-larga-1")
    call_command("crear_empresa_inicial")
    monkeypatch.setenv("ASTRO_ADMIN_PASSWORD", "Otra-clave-larga-2")
    call_command("crear_empresa_inicial")
    u = Usuario.objects.get()
    assert u.email == "dueno@ejemplo.test" and u.check_password("Una-clave-larga-1")
    m = Membresia.objects.get()
    assert m.rol == "PROPIETARIO" and m.propietario_principal


def test_rechaza_clave_debil(db, monkeypatch):
    monkeypatch.setenv("ASTRO_EMPRESA", "X")
    monkeypatch.setenv("ASTRO_ADMIN_CORREO", "a@b.test")
    monkeypatch.setenv("ASTRO_ADMIN_PASSWORD", "12345678")
    with pytest.raises(CommandError):
        call_command("crear_empresa_inicial")
    assert not Usuario.objects.exists()
