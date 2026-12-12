"""La PWA (TypeScript) y el servidor (Python) deben entender el mismo formato de firma y de sobre de PIN."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from checador import sobres

PWA = Path(__file__).resolve().parent.parent / "pwa"


@pytest.mark.skipif(not shutil.which("node"), reason="Node no disponible")
def test_firma_y_sobre_generados_por_la_pwa_se_verifican_en_el_servidor():
    salida = subprocess.run(
        ["node", "--experimental-strip-types", "--no-warnings", "scripts/vector_cripto.ts", sobres.llave_publica_pem()],
        cwd=PWA, capture_output=True, text=True, check=True, timeout=60,
    )
    datos = json.loads(salida.stdout)
    evento = datos["evento"]
    assert sobres.verificar_firma(json.dumps(datos["jwk"]), evento, evento["firma"])
    assert sobres.descifrar_pin(evento["pin_cifrado"], evento["id"]) == "4826"
    evento["tipo"] = "SALIDA"
    assert not sobres.verificar_firma(json.dumps(datos["jwk"]), evento, evento["firma"])


@pytest.mark.skipif(not (Path(__file__).resolve().parent.parent / "web" / "checar" / "index.html").exists(),
                    reason="PWA sin compilar (npm run build en pwa/)")
def test_django_sirve_la_pwa(client):
    r = client.get("/checar/")
    assert r.status_code == 200 and b'id="app"' in b"".join(r.streaming_content)
