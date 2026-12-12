"""Capa HTTP: ninguna ruta debe entregar un recurso de otra empresa (§98, §188)."""
import uuid

import pytest
from django.urls import URLPattern, URLResolver, get_resolver, reverse

# Cada ruta con un id de recurso en la URL debe estar aquí, con la forma de obtener un recurso de OTRA empresa.
# Una ruta nueva sin entrada hace fallar `test_toda_ruta_con_id_esta_cubierta`.
COBERTURA = {
    "centro": lambda otra: {"centro_id": otra["centro"].id},
    "panel:trabajador": lambda otra: {"trabajador_id": otra["trabajador"].id},
    "panel:restablecer_pin": lambda otra: {"trabajador_id": otra["trabajador"].id},
    "panel:nueva_activacion": lambda otra: {"instalacion_id": otra["instalacion"].id},
    "panel:revocar_instalacion": lambda otra: {"instalacion_id": otra["instalacion"].id},
}
# Rutas que solo aceptan POST: la prueba de acceso cruzado las llama con POST.
SOLO_POST = {"panel:restablecer_pin", "panel:nueva_activacion", "panel:revocar_instalacion"}


def _rutas_con_uuid(resolver=None, espacio=""):
    resolver = resolver or get_resolver()
    for p in resolver.url_patterns:
        if isinstance(p, URLResolver):
            yield from _rutas_con_uuid(p, f"{espacio}{p.namespace}:" if p.namespace else espacio)
        elif isinstance(p, URLPattern) and "<uuid:" in str(p.pattern):
            yield espacio + p.name


def test_toda_ruta_con_id_esta_cubierta():
    faltantes = {n for n in _rutas_con_uuid()} - set(COBERTURA)
    assert not faltantes, f"Rutas sin prueba de acceso cruzado: {faltantes}"


@pytest.mark.parametrize("nombre", sorted(COBERTURA))
def test_ruta_no_entrega_recursos_de_otra_empresa(nombre, dos_empresas_con_datos, cliente_de):
    cliente = cliente_de(dos_empresas_con_datos["a"])
    url = reverse(nombre, kwargs=COBERTURA[nombre](dos_empresas_con_datos["b"]))
    respuesta = cliente.post(url, {"motivo": "prueba"}) if nombre in SOLO_POST else cliente.get(url)
    assert respuesta.status_code == 404


def test_ruta_entrega_recursos_propios(dos_empresas, cliente_de):
    a = dos_empresas["a"]
    respuesta = cliente_de(a).get(reverse("centro", kwargs={"centro_id": a["centro"].id}))
    assert respuesta.status_code == 200
    assert respuesta.json()["id"] == str(a["centro"].id)


def test_listado_solo_muestra_la_empresa_activa(dos_empresas, cliente_de):
    respuesta = cliente_de(dos_empresas["a"]).get(reverse("centros"))
    assert [c["nombre"] for c in respuesta.json()["centros"]] == ["Centro A"]


def test_cambiar_la_empresa_en_la_sesion_no_da_acceso(dos_empresas, client):
    """Simula una sesión manipulada: el usuario de A apunta a la empresa B."""
    client.force_login(dos_empresas["a"]["usuario"])
    sesion = client.session
    sesion["empresa_id"] = str(dos_empresas["b"]["empresa"].id)
    sesion.save()
    assert client.get(reverse("centros")).status_code == 403
    assert "empresa_id" not in client.session


def test_empresa_inexistente_en_la_sesion_no_da_acceso(dos_empresas, client):
    client.force_login(dos_empresas["a"]["usuario"])
    sesion = client.session
    sesion["empresa_id"] = str(uuid.uuid4())
    sesion.save()
    assert client.get(reverse("centros")).status_code == 403


def test_sin_sesion_no_hay_acceso(dos_empresas, client):
    assert client.get(reverse("centros")).status_code == 401


def test_membresia_desactivada_corta_el_acceso(dos_empresas, cliente_de):
    a = dos_empresas["a"]
    cliente = cliente_de(a)
    a["usuario"].membresias.update(activa=False)
    assert cliente.get(reverse("centros")).status_code == 403
