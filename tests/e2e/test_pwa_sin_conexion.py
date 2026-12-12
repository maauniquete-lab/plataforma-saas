"""Punta a punta en un navegador real: activar un kiosco, checar en línea, checar sin conexión y sincronizar.

Usa Chrome instalado (CHROME_PATH o /usr/bin/google-chrome) y la PWA compilada en web/checar. Si falta alguno,
la prueba se omite con el motivo; en CI ambos existen.
"""
import os
import shutil
import time
from pathlib import Path

import pytest
from django.conf import settings
from django.db.models.signals import post_migrate

from checador import instalaciones as I
from checador import pin as P
from checador.models import Checada, Instalacion, Trabajador
from plataforma.identidad.models import Empresa
from plataforma.organizacion.models import Centro
from plataforma.tenancy.contexto import en_empresa

# Playwright síncrono corre un bucle asyncio en este hilo; el ORM de las pruebas sigue siendo síncrono.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

CHROME = os.environ.get("CHROME_PATH") or shutil.which("google-chrome") or shutil.which("chromium")
PWA = Path(settings.WHITENOISE_ROOT) / "checar" / "index.html"
playwright = pytest.importorskip("playwright.sync_api")

pytestmark = [
    pytest.mark.skipif(not CHROME, reason="No hay Chrome instalado"),
    pytest.mark.skipif(not PWA.exists(), reason="Falta compilar la PWA (cd pwa && npx vite build)"),
]
ESPERA_MS = 15_000


TABLAS_SOLO_INSERCION_SQL = """
    SELECT DISTINCT c.relname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
    WHERE t.tgname = 'solo_insercion_truncate'
"""


def _disparadores(accion):
    """Las tablas de solo inserción rechazan TRUNCATE, también el que usa pytest para limpiar una prueba
    transaccional. En la base de PRUEBA (donde el rol es dueño) se apagan solo durante esa limpieza."""
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(TABLAS_SOLO_INSERCION_SQL)
        for (tabla,) in cur.fetchall():
            cur.execute(f'ALTER TABLE "{tabla}" {accion} TRIGGER USER')


def _encender_tras_limpieza(sender, **kwargs):
    # La limpieza de una prueba transaccional emite post_migrate al terminar: ahí se vuelven a encender, antes de
    # que corra cualquier otra prueba.
    post_migrate.disconnect(_encender_tras_limpieza)
    _disparadores("ENABLE")


@pytest.fixture
def kiosco(transactional_db):
    empresa = Empresa.objects.create(nombre="Taller")
    with en_empresa(empresa.id):
        centro = Centro.objects.create(nombre="Matriz")
        ana = Trabajador.objects.create(identificador_interno="T1", nombre="Ana López", centro=centro)
        P.asignar_pin(ana, "4826")
        instalacion = Instalacion.objects.create(tipo=Instalacion.Tipo.KIOSCO, nombre="Entrada", centro=centro)
        codigo = I.emitir_activacion(instalacion)
    yield {"empresa": empresa, "ana": ana, "instalacion": instalacion, "codigo": codigo}
    post_migrate.connect(_encender_tras_limpieza, weak=False)
    _disparadores("DISABLE")


@pytest.fixture
def pagina(live_server):
    with playwright.sync_playwright() as p:
        navegador = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
        contexto = navegador.new_context(locale="es-MX", viewport={"width": 390, "height": 844}, has_touch=True)
        pagina = contexto.new_page()
        errores = []
        pagina.on("pageerror", lambda e: errores.append(str(e)))
        yield pagina, contexto, live_server.url, errores
        navegador.close()


def _teclear(pagina, pin):
    for d in pin:
        pagina.get_by_role("button", name=d, exact=True).dispatch_event("pointerdown")


def _checadas(empresa):
    with en_empresa(empresa.id):
        return list(Checada.objects.order_by("secuencia").values("tipo", "origen", "validacion", "folio"))


def _esperar(condicion, segundos=15):
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if condicion():
            return True
        time.sleep(0.3)
    return False


def test_activar_checar_en_linea_y_sin_conexion(kiosco, pagina):
    p, contexto, url, errores = pagina
    p.set_default_timeout(ESPERA_MS)

    # 1. Activación con el enlace que entrega el panel (código en el fragmento, que se borra de la barra).
    p.goto(f"{url}/checar/#activar={kiosco['codigo']}")
    p.get_by_role("heading", name="Ingresa tu PIN").wait_for()
    assert "activar" not in p.url

    # 2. En línea: PIN → ¿eres tú? → registrar entrada → folio definitivo.
    _teclear(p, "4826")
    p.get_by_role("heading", name="¿Eres Ana López?").wait_for()
    p.get_by_role("button", name="Registrar entrada").click()
    p.get_by_role("heading", name="Listo, Ana López").wait_for()
    assert p.get_by_text("Folio C-00000001").is_visible()
    assert _checadas(kiosco["empresa"]) == [
        {"tipo": "ENTRADA", "origen": "EN_LINEA", "validacion": "VALIDA", "folio": "C-00000001"}
    ]

    # 3. Sin conexión: el kiosco no puede identificar; se elige el evento y queda en la cola firmada.
    p.get_by_role("button", name="Listo").click()
    contexto.set_offline(True)
    p.get_by_role("heading", name="Ingresa tu PIN").wait_for()
    _teclear(p, "4826")
    p.get_by_role("heading", name="Sin conexión").wait_for()
    p.get_by_role("button", name="Salida a comer").click()
    p.get_by_role("heading", name="Registrada, pendiente de confirmar").wait_for()
    assert p.get_by_text("Folio provisional").is_visible()
    assert len(_checadas(kiosco["empresa"])) == 1, "Nada llega al servidor mientras no hay conexión"

    # 4. Vuelve el internet: la cola se sincroniza sola y el servidor valida el PIN y conserva la hora.
    contexto.set_offline(False)
    assert _esperar(lambda: len(_checadas(kiosco["empresa"])) == 2), "La cola no se sincronizó al volver el internet"
    segunda = _checadas(kiosco["empresa"])[1]
    assert segunda["tipo"] == "SALIDA_COMIDA" and segunda["origen"] == "SIN_CONEXION" and segunda["validacion"] == "VALIDA"
    p.locator(".estado", has_text="En línea").wait_for()
    assert p.locator(".estado", has_text="por sincronizar").count() == 0
    assert errores == []


def test_pin_incorrecto_sin_conexion_se_guarda_y_marca_al_sincronizar(kiosco, pagina):
    p, contexto, url, errores = pagina
    p.set_default_timeout(ESPERA_MS)
    p.goto(f"{url}/checar/#activar={kiosco['codigo']}")
    p.get_by_role("heading", name="Ingresa tu PIN").wait_for()
    contexto.set_offline(True)
    _teclear(p, "9137")
    p.get_by_role("heading", name="Sin conexión").wait_for()
    p.get_by_role("button", name="Entrada").click()
    p.get_by_role("heading", name="Registrada, pendiente de confirmar").wait_for()
    contexto.set_offline(False)
    assert _esperar(lambda: len(_checadas(kiosco["empresa"])) == 1)
    assert _checadas(kiosco["empresa"])[0]["validacion"] == "PIN_NO_VALIDO"
    assert errores == []


def test_codigo_de_activacion_no_se_reusa(kiosco, pagina):
    p, _, url, _ = pagina
    p.set_default_timeout(ESPERA_MS)
    p.goto(f"{url}/checar/#activar={kiosco['codigo']}")
    p.get_by_role("heading", name="Ingresa tu PIN").wait_for()
    # Otro navegador (contexto limpio) intenta usar el mismo enlace.
    otra = p.context.browser.new_context().new_page()
    otra.goto(f"{url}/checar/#activar={kiosco['codigo']}")
    otra.get_by_text("El código no es válido o ya se usó").wait_for(timeout=ESPERA_MS)


def test_disparadores_quedan_encendidos_tras_las_pruebas_de_navegador(db):
    """Corre después de las anteriores: la limpieza no debe dejar sin protección las tablas de solo inserción."""
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM pg_trigger WHERE tgname LIKE 'solo_insercion%%' AND tgenabled = 'D'"
        )
        assert cur.fetchone()[0] == 0
