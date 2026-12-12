import base64
import json
import uuid
from datetime import timedelta

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from django.utils import timezone

from checador import instalaciones as I
from checador import pin as P
from checador import sobres
from checador.models import Checada, Instalacion, Trabajador
from plataforma.tenancy.contexto import en_empresa


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


class Dispositivo:
    """Simula la PWA: llave ECDSA P-256 de Web Crypto y firma r||s."""

    def __init__(self):
        self.llave = ec.generate_private_key(ec.SECP256R1())
        n = self.llave.public_key().public_numbers()
        self.jwk = {"kty": "EC", "crv": "P-256", "x": _b64(n.x.to_bytes(32, "big")), "y": _b64(n.y.to_bytes(32, "big"))}

    def firmar(self, evento: dict) -> str:
        r, s = decode_dss_signature(self.llave.sign(sobres.mensaje_firmado(evento), ec.ECDSA(hashes.SHA256())))
        return _b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))


@pytest.fixture
def entorno(dos_empresas, client):
    a = dos_empresas["a"]
    with en_empresa(a["empresa"].id):
        ana = Trabajador.objects.create(identificador_interno="T1", nombre="Ana", centro=a["centro"])
        beto = Trabajador.objects.create(identificador_interno="T2", nombre="Beto", centro=a["centro"])
        P.asignar_pin(ana, "4826")
        P.asignar_pin(beto, "7391")
        kiosco = Instalacion.objects.create(tipo=Instalacion.Tipo.KIOSCO, nombre="Entrada", centro=a["centro"])
        codigo = I.emitir_activacion(kiosco)
    disp = Dispositivo()
    r = client.post("/api/checador/activar/", {"activacion": codigo, "llave_publica": disp.jwk}, content_type="application/json")
    assert r.status_code == 200
    return {"a": a, "ana": ana, "beto": beto, "kiosco": kiosco, "token": r.json()["credencial"], "disp": disp,
            "codigo": codigo, "client": client}


def _post(e, ruta, datos, token=None):
    return e["client"].post(f"/api/checador/{ruta}/", datos, content_type="application/json",
                            HTTP_AUTHORIZATION=f"Instalacion {token or e['token']}")


def test_activacion_es_de_un_solo_uso(entorno):
    r = entorno["client"].post("/api/checador/activar/", {"activacion": entorno["codigo"], "llave_publica": {}},
                               content_type="application/json")
    assert r.status_code == 400


def test_sin_credencial_o_alterada_no_entra(entorno):
    assert entorno["client"].post("/api/checador/checar/", {}, content_type="application/json").status_code == 401
    alterado = entorno["token"][:-2] + "xx"
    assert _post(entorno, "checar", {"id": str(uuid.uuid4()), "pin": "4826"}, alterado).status_code == 401


def test_credencial_con_empresa_cambiada_no_entra(entorno, dos_empresas):
    _, inst, secreto = I.separar(entorno["token"])
    falso = f"{dos_empresas['b']['empresa'].id}.{inst}.{secreto}"
    assert _post(entorno, "checar", {"id": str(uuid.uuid4()), "pin": "4826"}, falso).status_code == 401


def test_identificar_muestra_nombre_y_siguiente_evento(entorno):
    r = _post(entorno, "identificar", {"pin": "4826"})
    assert r.status_code == 200
    assert r.json()["trabajador"]["nombre"] == "Ana" and r.json()["siguiente"] == "ENTRADA"


def test_checar_en_linea_confirma_con_folio_y_avanza_la_secuencia(entorno):
    r = _post(entorno, "checar", {"id": str(uuid.uuid4()), "pin": "4826"})
    assert r.status_code == 201
    cuerpo = r.json()
    assert cuerpo["nombre"] == "Ana" and cuerpo["evento"] == "ENTRADA" and cuerpo["folio"] == "C-00000001"
    assert cuerpo["sincronizacion"] == "CONFIRMADA"
    assert _post(entorno, "identificar", {"pin": "4826"}).json()["siguiente"] == "SALIDA"


def test_reintento_tecnico_no_duplica(entorno):
    datos = {"id": str(uuid.uuid4()), "pin": "4826"}
    assert _post(entorno, "checar", datos).status_code == 201
    r = _post(entorno, "checar", datos)
    assert r.status_code == 200 and r.json()["respuesta"] == "YA_EXISTIA"


def test_pin_incorrecto_y_espera(entorno):
    for _ in range(P.FALLOS_LIBRES):
        assert _post(entorno, "checar", {"id": str(uuid.uuid4()), "pin": "9157"}).status_code == 403
    r = _post(entorno, "checar", {"id": str(uuid.uuid4()), "pin": "4826"})
    assert r.status_code == 429 and r.json()["segundos"] > 0


def test_instalacion_revocada_deja_de_funcionar(entorno):
    with en_empresa(entorno["a"]["empresa"].id):
        I.revocar(Instalacion.objects.get(pk=entorno["kiosco"].pk))
    assert _post(entorno, "checar", {"id": str(uuid.uuid4()), "pin": "4826"}).status_code == 401


def _evento_offline(e, pin, tipo="ENTRADA", hace=timedelta(hours=2), contador=1):
    ev = {"id": str(uuid.uuid4()), "tipo": tipo,
          "hora_dispositivo": (timezone.now() - hace).isoformat(), "contador_local": contador,
          "folio_provisional": f"P-K1-{contador}"}
    ev["pin_cifrado"] = sobres.cifrar_pin(pin, ev["id"])
    ev["firma"] = e["disp"].firmar(ev)
    return ev


def test_sincronizacion_valida_el_pin_y_conserva_la_hora_del_dispositivo(entorno):
    ev = _evento_offline(entorno, "4826")
    r = _post(entorno, "sincronizar", {"eventos": [ev, ev]})
    resultados = r.json()["resultados"]
    assert [x["respuesta"] for x in resultados] == ["ACEPTADO", "YA_EXISTIA"]
    with en_empresa(entorno["a"]["empresa"].id):
        c = Checada.objects.get(pk=ev["id"])
        assert c.origen == "SIN_CONEXION" and c.hora == c.hora_dispositivo and c.trabajador.nombre == "Ana"


def test_pin_no_valido_al_sincronizar_se_conserva_y_avisa(entorno):
    ev = _evento_offline(entorno, "0101")
    resultado = _post(entorno, "sincronizar", {"eventos": [ev]}).json()["resultados"][0]
    assert resultado["respuesta"] == "PIN_NO_VALIDO" and resultado["folio"]
    with en_empresa(entorno["a"]["empresa"].id):
        assert Checada.objects.get(pk=ev["id"]).validacion == "PIN_NO_VALIDO"


def test_firma_alterada_se_rechaza_sin_guardar(entorno):
    ev = _evento_offline(entorno, "4826")
    ev["tipo"] = "SALIDA"  # cambiado después de firmar
    assert _post(entorno, "sincronizar", {"eventos": [ev]}).json()["resultados"][0]["motivo"] == "FIRMA_INVALIDA"
    with en_empresa(entorno["a"]["empresa"].id):
        assert not Checada.objects.filter(pk=ev["id"]).exists()


def test_sobre_de_pin_no_sirve_para_otro_evento(entorno):
    ev = _evento_offline(entorno, "4826")
    otro = _evento_offline(entorno, "4826", contador=2)
    otro["pin_cifrado"] = ev["pin_cifrado"]
    otro["firma"] = entorno["disp"].firmar(otro)
    assert _post(entorno, "sincronizar", {"eventos": [otro]}).json()["resultados"][0]["respuesta"] == "PIN_NO_VALIDO"


def test_dispositivo_personal_solo_acepta_a_su_trabajador(entorno, client):
    with en_empresa(entorno["a"]["empresa"].id):
        personal = Instalacion.objects.create(tipo=Instalacion.Tipo.PERSONAL, nombre="iPhone de Ana", trabajador=entorno["ana"])
        codigo = I.emitir_activacion(personal)
    token = client.post("/api/checador/activar/", {"activacion": codigo, "llave_publica": Dispositivo().jwk},
                        content_type="application/json").json()["credencial"]
    assert _post(entorno, "checar", {"id": str(uuid.uuid4()), "pin": "7391"}, token).status_code == 403
    r = _post(entorno, "checar", {"id": str(uuid.uuid4()), "pin": "4826", "latitud": 20.97, "longitud": -89.62}, token)
    assert r.status_code == 201 and r.json()["advertencias"] == []
    estado = client.get("/api/checador/estado/", HTTP_AUTHORIZATION=f"Instalacion {token}").json()
    assert estado["jornada"]["siguiente"] == "SALIDA"


def test_kiosco_de_otra_empresa_no_identifica_trabajadores_ajenos(entorno, dos_empresas, client):
    with en_empresa(dos_empresas["b"]["empresa"].id):
        k = Instalacion.objects.create(tipo=Instalacion.Tipo.KIOSCO, nombre="B")
        codigo = I.emitir_activacion(k)
    token = client.post("/api/checador/activar/", {"activacion": codigo, "llave_publica": {}},
                        content_type="application/json").json()["credencial"]
    assert _post(entorno, "identificar", {"pin": "4826"}, token).status_code == 403
