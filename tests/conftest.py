import pytest

from plataforma.identidad.models import Empresa, Membresia, Usuario
from plataforma.organizacion.models import Centro
from plataforma.tenancy.contexto import en_empresa


@pytest.fixture
def dos_empresas(db):
    """Dos empresas con un propietario y un centro cada una."""
    datos = {}
    for clave in ("a", "b"):
        empresa = Empresa.objects.create(nombre=f"Empresa {clave.upper()}")
        usuario = Usuario.objects.create_user(f"dueno-{clave}@ejemplo.test", "Contrasena-de-prueba-1")
        Membresia.objects.create(
            usuario=usuario, empresa=empresa, rol=Membresia.Rol.PROPIETARIO, propietario_principal=True
        )
        with en_empresa(empresa.id):
            centro = Centro.objects.create(nombre=f"Centro {clave.upper()}")
        datos[clave] = {"empresa": empresa, "usuario": usuario, "centro": centro}
    return datos


@pytest.fixture
def cliente_de(client):
    def _login(datos):
        client.force_login(datos["usuario"])
        sesion = client.session
        sesion["empresa_id"] = str(datos["empresa"].id)
        sesion.save()
        return client

    return _login
