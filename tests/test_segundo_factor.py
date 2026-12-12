"""Verificación en dos pasos del panel (§73)."""
import pyotp
import pytest
from django.urls import reverse
from freezegun import freeze_time

from plataforma.identidad import totp as T
from plataforma.identidad.models import Membresia, SegundoFactor, Usuario
from plataforma.auditoria.models import EventoAuditoria
from plataforma.tenancy.contexto import en_empresa

CONTRASENA = "Contrasena-de-prueba-1"


@pytest.fixture(autouse=True)
def _exigir(settings):
    settings.EXIGIR_2FA_PROPIETARIO = True


@pytest.fixture
def a(dos_empresas):
    return dos_empresas["a"]


def _entrar(client, correo="dueno-a@ejemplo.test"):
    return client.post(reverse("panel:entrar"), {"correo": correo, "contrasena": CONTRASENA})


def _activar(usuario) -> tuple[str, list[str]]:
    secreto, _, _ = T.iniciar_registro(usuario)
    codigos = T.confirmar_registro(usuario, pyotp.TOTP(secreto).now())
    return secreto, codigos


def test_propietario_sin_2fa_debe_activarlo(a, client):
    _entrar(client)
    r = client.get(reverse("panel:tablero"))
    assert r.status_code == 302 and r["Location"] == reverse("panel:activar_2fa")


def test_activar_muestra_qr_confirma_y_entrega_codigos(a, client):
    _entrar(client)
    r = client.get(reverse("panel:activar_2fa"))
    assert "<svg" in r.content.decode() and r["Cache-Control"] == "no-store"
    secreto = r.context["secreto"]
    # Un código fallido no cambia el secreto ya escaneado.
    client.post(reverse("panel:activar_2fa"), {"codigo": "000000"})
    r = client.post(reverse("panel:activar_2fa"), {"codigo": pyotp.TOTP(secreto).now()})
    assert len(r.context["codigos"]) == 10
    assert client.get(reverse("panel:tablero")).status_code == 200
    sf = SegundoFactor.objects.get(usuario=a["usuario"])
    assert secreto not in sf.secreto_cifrado
    with en_empresa(a["empresa"].id):
        assert EventoAuditoria.objects.filter(accion="SEGUNDO_FACTOR_ACTIVADO").exists()


def test_contrasena_sola_no_abre_sesion(a, client):
    _activar(a["usuario"])
    r = _entrar(client)
    assert r["Location"] == reverse("panel:verificar")
    assert "_auth_user_id" not in client.session
    assert client.get(reverse("panel:tablero")).status_code == 302


def test_codigo_totp_abre_sesion_y_no_se_reusa(a, client):
    secreto, _ = _activar(a["usuario"])
    with freeze_time("2026-12-14 15:00:10"):
        _entrar(client)
        codigo = pyotp.TOTP(secreto).now()
        r = client.post(reverse("panel:verificar"), {"codigo": codigo})
        assert r.status_code == 302 and client.session["empresa_id"] == str(a["empresa"].id)
        client.post(reverse("panel:salir"))
        _entrar(client)
        r = client.post(reverse("panel:verificar"), {"codigo": codigo})
        assert "incorrecto" in r.content.decode()


def test_codigo_de_recuperacion_sirve_una_vez(a, client):
    _, codigos = _activar(a["usuario"])
    _entrar(client)
    assert client.post(reverse("panel:verificar"), {"codigo": codigos[0].lower()}).status_code == 302
    client.post(reverse("panel:salir"))
    _entrar(client)
    assert "incorrecto" in client.post(reverse("panel:verificar"), {"codigo": codigos[0]}).content.decode()


def test_intentos_de_codigo_limitados(a, client):
    _activar(a["usuario"])
    _entrar(client)
    for _ in range(5):
        client.post(reverse("panel:verificar"), {"codigo": "123456"})
    r = client.post(reverse("panel:verificar"), {"codigo": "000000"})
    assert "Demasiados intentos" in r.content.decode()


def test_pendiente_vence(a, client):
    _activar(a["usuario"])
    with freeze_time("2026-12-14 15:00:00"):
        _entrar(client)
    with freeze_time("2026-12-14 15:06:00"):
        r = client.get(reverse("panel:verificar"))
    assert r["Location"] == reverse("panel:entrar")


def test_rh_no_esta_obligado(a, client):
    rh = Usuario.objects.create_user("rh@ejemplo.test", CONTRASENA)
    Membresia.objects.create(usuario=rh, empresa=a["empresa"], rol=Membresia.Rol.RH)
    _entrar(client, "rh@ejemplo.test")
    assert client.get(reverse("panel:tablero")).status_code == 200


def test_contrasenas_con_argon2id_y_parametros_owasp(a):
    """OWASP pide como mínimo Argon2id con 19 MiB, 2 pasadas y paralelismo 1."""
    _, variante, _, parametros, *_ = a["usuario"].password.split("$")
    p = dict(kv.split("=") for kv in parametros.split(","))
    assert variante == "argon2id"
    assert int(p["m"]) >= 19 * 1024 and int(p["t"]) >= 2 and int(p["p"]) >= 1
