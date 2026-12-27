"""packaging/apk_check.py: la revisión por dentro del APK. Se prueba con APK sintéticos (zips con la misma estructura que arma Chaquopy: lib/<abi>/, assets/chaquopy/*.imy que son
zips de zips): uno bueno que pasa, y UNO POR CADA cosa que puede faltar o sobrar, que tiene que hacer fallar la revisión (controles negativos: una revisión que no puede fallar no prueba nada)."""
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "packaging" / "apk_check.py"
TRIPLE = {"arm64-v8a": "aarch64-linux-android", "x86_64": "x86_64-linux-android"}
COMUN = ["starlette/applications.pyc", "uvicorn/main.pyc", "kernel_ai/android.py", "kernel_ai/server/app.py", "kernel_ai/ui/index.html", "kernel_ai/ui/js/app.js", "kernel_ai/ui/js/lang/es.js",
         "kernel_ai/game/templates/godot_game/scripts/game.gd", "kernel_ai/game/templates/roblox_collector/src/Main.luau", "kernel_ai/data/examples/pintura.jpg",
         "kernel_ai/models/u2netp.npz", "kernel_ai/models/movenet_lightning.npz", "kernel_ai/data/build.json"]


def _zip(entries: dict[str, bytes]) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in entries.items():
            z.writestr(n, d)
    return b.getvalue()


def nativos(abi, sin=()):
    t = TRIPLE[abi]
    todo = {"numpy/core/_multiarray_umath": "numpy", "numpy/linalg/_umath_linalg": "numpy", "scipy/ndimage/_nd_image": "scipy-ndimage", "scipy/optimize/_lsap_module": "scipy-opt",
            "scipy/spatial/_qhull": "scipy-spatial", "PIL/_imaging": "pillow"}
    return {f"{base}.cpython-310-{t}.so": b"\x7fELF" for base, clave in todo.items() if clave not in sin}


def make_apk(path: Path, *, abis=("arm64-v8a", "x86_64"), sin_lib=(), sin_nativos=None, sin_comun=(), notices=True, pycache="", extra_abi=None, imy_roto=False, cruzado=False,
             con_pruebas=None) -> Path:
    sin_nativos = sin_nativos or {}
    files = {"AndroidManifest.xml": b"x", "classes.dex": b"x", "resources.arsc": b"x"}
    for a in abis:
        if a not in sin_lib:
            files[f"lib/{a}/libchaquopy_java.so"] = b"\x7fELF"
            files[f"lib/{a}/libpython3.10.so"] = b"\x7fELF"
    if extra_abi:
        files[f"lib/{extra_abi}/libchaquopy_java.so"] = b"\x7fELF"
    comun = {n: b"x" for n in COMUN if n not in sin_comun}
    if pycache:                                              # etiqueta de versión del bytecode: "310" es el de la app, cualquier otra es un cache ajeno
        comun[f"kernel_ai/__pycache__/app.cpython-{pycache}.pyc"] = b"x"
    if con_pruebas:                                          # una carpeta de pruebas (o las capturas de terceros) que se coló en el código de la app
        comun[con_pruebas] = b"x"
    files["assets/chaquopy/app.imy"] = b"esto no es un zip" if imy_roto else _zip(comun)
    for a in abis:
        n = nativos(a, sin_nativos.get(a, ()))
        if cruzado and a == "x86_64":
            n = nativos("arm64-v8a")                          # el contenedor de x86_64 trae las bibliotecas de arm64: ¡no vale!
        files[f"assets/chaquopy/requirements-{a}.imy"] = _zip(n)
    files["assets/chaquopy/requirements-common.imy"] = _zip({"numpy/__init__.py": b"x"})
    if notices:
        files["assets/THIRD_PARTY_NOTICES.txt"] = b"avisos"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        for n, d in files.items():
            z.writestr(n, d)
    return path


def revisar(apk, *extra, min_mb="0"):
    p = subprocess.run([sys.executable, str(SCRIPT), str(apk), "--min-size-mb", min_mb, *extra], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    return p.returncode, p.stdout + p.stderr


def test_un_apk_completo_pasa(tmp_path):
    rc, out = revisar(make_apk(tmp_path / "bueno.apk"), "--json-out", str(tmp_path / "r.json"))
    assert rc == 0, out
    r = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert r["ok"] == r["total"] >= 25 and not r["bad"]


def test_el_bytecode_de_python_3_10_que_arma_chaquopy_no_es_un_cache_ajeno(tmp_path):
    rc, out = revisar(make_apk(tmp_path / "bueno.apk", pycache="310"))
    assert rc == 0, out


@pytest.mark.parametrize("variante, esperado", [
    (dict(sin_lib=("arm64-v8a",)), "[arm64-v8a] el motor de Python"),
    (dict(sin_lib=("x86_64",)), "[x86_64] el motor de Python"),
    (dict(sin_nativos={"arm64-v8a": ("scipy-ndimage",)}), "[arm64-v8a] SciPy ndimage"),
    (dict(sin_nativos={"x86_64": ("scipy-opt",)}), "[x86_64] SciPy optimize"),
    (dict(sin_nativos={"x86_64": ("scipy-spatial",)}), "[x86_64] SciPy spatial"),
    (dict(sin_nativos={"arm64-v8a": ("numpy",)}), "[arm64-v8a] NumPy: biblioteca nativa"),
    (dict(sin_nativos={"x86_64": ("pillow",)}), "[x86_64] Pillow"),
    (dict(cruzado=True), "[x86_64] NumPy: biblioteca nativa"),
    (dict(sin_comun=("kernel_ai/ui/index.html",)), "la interfaz web (index.html)"),
    (dict(sin_comun=("kernel_ai/ui/js/lang/es.js",)), "la interfaz web (idiomas)"),
    (dict(sin_comun=("kernel_ai/android.py",)), "Kernel (arranque de la app)"),
    (dict(sin_comun=("kernel_ai/game/templates/godot_game/scripts/game.gd",)), "las plantillas del juego de Godot"),
    (dict(sin_comun=("kernel_ai/game/templates/roblox_collector/src/Main.luau",)), "las plantillas del juego de Roblox"),
    (dict(sin_comun=("kernel_ai/data/examples/pintura.jpg",)), "las imágenes de ejemplo"),
    (dict(sin_comun=("uvicorn/main.pyc",)), "trae uvicorn"),
    (dict(sin_comun=("kernel_ai/models/u2netp.npz",)), "la red de recorte"),
    (dict(sin_comun=("kernel_ai/data/build.json",)), "el sello de compilación"),
    (dict(sin_comun=("kernel_ai/models/movenet_lightning.npz",)), "la red del esqueleto"),
    (dict(notices=False), "avisos de licencias"),
    (dict(pycache="313"), "no lleva bytecode de otra versión"),
    (dict(con_pruebas="tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg"), "no lleva la carpeta de pruebas ni las referencias de terceros"),
    (dict(con_pruebas="kernel_ai/data/refs_usuario/img2_realista_revolver.jpg"), "no lleva la carpeta de pruebas ni las referencias de terceros"),
    (dict(con_pruebas="tests/test_algo.py"), "no lleva la carpeta de pruebas ni las referencias de terceros"),
    (dict(extra_abi="armeabi-v7a"), "no sobran ABIs"),
    (dict(imy_roto=True), "se pueden abrir"),
])
def test_cada_cosa_que_falta_o_sobra_hace_fallar_la_revision(tmp_path, variante, esperado):
    rc, out = revisar(make_apk(tmp_path / "malo.apk", **variante))
    assert rc == 1, out
    assert any(l.startswith("MAL") and esperado in l for l in out.splitlines()), f"tenía que fallar «{esperado}»:\n{out}"


def test_una_sola_abi_si_se_la_pide_asi(tmp_path):
    apk = make_apk(tmp_path / "x86.apk", abis=("x86_64",))
    assert revisar(apk, "--abis", "x86_64")[0] == 0
    rc, out = revisar(apk)                                         # el valor por defecto exige las dos
    assert rc == 1 and "[arm64-v8a]" in out


def test_el_tamano_minimo_atrapa_un_apk_sin_las_bibliotecas_grandes(tmp_path):
    rc, out = revisar(make_apk(tmp_path / "chico.apk"), min_mb="40")
    assert rc == 1 and any(l.startswith("MAL") and "pesa lo esperable" in l for l in out.splitlines()), out


def test_un_archivo_que_no_es_un_zip_ni_existe_falla(tmp_path):
    rota = tmp_path / "rota.apk"
    rota.write_bytes(b"no soy un zip")
    rc, out = revisar(rota)
    assert rc == 1 and "MAL  el APK es un zip válido" in out
    rc, out = revisar(tmp_path / "no-existe.apk")
    assert rc == 1 and "MAL  el APK existe" in out


# ───────────────────────────────────────────────────────────── lo que dicen aapt2 y apksigner (se leen sus salidas; CI corre las herramientas de verdad)
def _modulo():
    spec = importlib.util.spec_from_file_location("apk_check", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


BADGING = """package: name='local.kernel.app' versionCode='4100123' versionName='0.1.0+abc1234' platformBuildVersionName='15' compileSdkVersion='35' compileSdkVersionCodename='15'
sdkVersion:'29'
targetSdkVersion:'34'
uses-permission: name='android.permission.INTERNET'
uses-permission: name='android.permission.FOREGROUND_SERVICE'
uses-permission: name='android.permission.FOREGROUND_SERVICE_SPECIAL_USE'
uses-permission: name='android.permission.POST_NOTIFICATIONS'
uses-permission: name='android.permission.WAKE_LOCK'
application-label:'Kernel'
launchable-activity: name='local.kernel.app.MainActivity'  label='Kernel' icon=''
feature-group: label=''
  uses-feature: name='android.hardware.faketouch'
supports-screens: 'small' 'normal' 'large' 'xlarge'
native-code: 'arm64-v8a' 'x86_64'
"""

APKSIGNER = """Verifies
Verified using v1 scheme (JAR signing): false
Verified using v2 scheme (APK Signature Scheme v2): false
Verified using v3 scheme (APK Signature Scheme v3): true
Verified using v3.1 scheme (APK Signature Scheme v3.1): false
Verified using v4 scheme (APK Signature Scheme v4): false
Verified for SourceStamp: false
Number of signers: 1
Signer #1 certificate DN: CN=Kernel public debug key, O=Kernel, C=AR
Signer #1 certificate SHA-256 digest: d37036aed9af612ed59db75c1358e1049a8d80371f0314429d172fba545bfa70
Signer #1 certificate SHA-1 digest: 0000000000000000000000000000000000000000
"""


def test_se_lee_lo_que_dice_aapt2():
    m = _modulo()
    b = m.parse_badging(BADGING)
    assert b == {"package": "local.kernel.app", "version_name": "0.1.0+abc1234", "version_code": "4100123", "min_sdk": "29", "target_sdk": "34", "abis": ["arm64-v8a", "x86_64"],
                 "permissions": sorted(m.PERMISOS), "launchable": "local.kernel.app.MainActivity"}
    sobra = m.parse_badging(BADGING + "uses-permission: name='android.permission.READ_EXTERNAL_STORAGE'\n")
    assert set(sobra["permissions"]) - m.PERMISOS == {"android.permission.READ_EXTERNAL_STORAGE"}, "un permiso de más se ve (y la revisión lo rechaza)"
    assert m.parse_badging("basura")["package"] is None


def _manifiesto_y_revision(permisos_extra: list):
    """Corre `check_manifest` con un `aapt2` de mentira que devuelve BADGING (más los permisos pedidos) y devuelve las comprobaciones que fallaron."""
    m = _modulo()
    badging = BADGING + "".join(f"uses-permission: name='{p}'\n" for p in permisos_extra)
    xml = 'E: action (line=1)\n A: android:name="android.intent.action.SEND"\n A: android:name="android.intent.action.SEND_MULTIPLE"\n image/*\n text/plain\n com.chaquo.python.android.PyApplication\n'

    def falso(cmd, *a, **k):
        return (0, badging) if "badging" in cmd else (0, xml)
    m.run = falso
    m.RESULTS.clear()
    m.check_manifest(Path("kernel.apk"), "aapt2", ["arm64-v8a", "x86_64"])
    return [n for ok, n in m.RESULTS if not ok]


def test_el_apk_sin_permisos_de_riesgo_pasa_la_revision_de_permisos():
    mal = _manifiesto_y_revision([])
    assert not any("permiso" in n for n in mal), mal


@pytest.mark.parametrize("permiso", ["android.permission.REQUEST_INSTALL_PACKAGES", "android.permission.QUERY_ALL_PACKAGES", "android.permission.SYSTEM_ALERT_WINDOW",
                                     "android.permission.READ_SMS", "android.permission.MANAGE_EXTERNAL_STORAGE"])
def test_si_vuelve_un_permiso_de_riesgo_la_revision_falla_control_negativo(permiso):
    mal = _manifiesto_y_revision([permiso])
    assert any("los permisos son exactamente los de diseño" in n for n in mal), "es un permiso de más: tiene que fallar la lista exacta"
    assert any("ningún permiso que los escáneres de seguridad" in n for n in mal), f"y también la lista de permisos de riesgo: {mal}"


def test_el_manifiesto_de_la_app_no_declara_instalar_aplicaciones_ni_tiene_el_instalador_interno():
    manifiesto = (ROOT / "android" / "app" / "src" / "main" / "AndroidManifest.xml").read_text(encoding="utf-8")
    assert "REQUEST_INSTALL_PACKAGES" not in manifiesto.replace("A propósito NO se pide REQUEST_INSTALL_PACKAGES", ""), "el manifiesto vuelve a pedir instalar aplicaciones"
    assert "InstallReceiver" not in manifiesto
    java = ROOT / "android" / "app" / "src" / "main" / "java" / "local" / "kernel" / "app"
    assert not (java / "Updater.java").exists() and not (java / "InstallReceiver.java").exists()
    for f in java.glob("*.java"):
        txt = f.read_text(encoding="utf-8")
        assert "PackageInstaller" not in txt and "canRequestPackageInstalls" not in txt and "MANAGE_UNKNOWN_APP_SOURCES" not in txt, f.name


def test_se_lee_lo_que_dice_apksigner():
    m = _modulo()
    s = m.parse_signer(APKSIGNER)
    assert s == {"verifies": True, "v2": False, "v3": True, "signers": 1, "cert_sha256": "d37036aed9af612ed59db75c1358e1049a8d80371f0314429d172fba545bfa70"}
    sin = m.parse_signer(APKSIGNER.replace("Verifies\n", "DOES NOT VERIFY\n").replace("v3): true", "v3): false"))
    assert not sin["verifies"] and not sin["v3"]


def test_la_huella_documentada_es_la_de_la_llave_del_repositorio(tmp_path):
    """El README de la llave publica su huella: tiene que ser la del keystore que está en el repositorio (si no, quien compara contra el README se confundiría)."""
    if not shutil.which("keytool"):
        pytest.skip("hace falta keytool (JDK) para leer la huella del keystore")
    import base64
    ks = tmp_path / "k.p12"
    ks.write_bytes(base64.b64decode((ROOT / "android" / "signing" / "kernel-debug.p12.b64").read_text(encoding="ascii")))
    out = subprocess.run(["keytool", "-list", "-v", "-keystore", str(ks), "-storetype", "PKCS12", "-storepass", "kernel-debug"], capture_output=True, text=True, timeout=60).stdout
    real = next(l.split("SHA256:")[1].strip().replace(":", "").lower() for l in out.splitlines() if "SHA256:" in l)
    readme = (ROOT / "android" / "signing" / "README.md").read_text(encoding="utf-8").lower()
    assert real in readme, "la huella SHA-256 del certificado tiene que figurar (sin dos puntos) en kernel/android/signing/README.md"
