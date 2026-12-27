"""Los sellos «repetido sin la imagen» donde NO se puede lanzar otro Python (Android: `sys.executable` es `app_process`; ejecutable congelado: es la propia aplicación).

Antes de `aislado.py` los tres sellos lanzaban `[sys.executable, "-I", "-c", …]`: en el APK dejaban `ok: false` con tres «ERROR» (medido con una simulación en la PC: `sys.executable = "/bin/false"`) y el
lanzador congelado contesta «argument orden: invalid choice» (código 2). Ahora corren en este proceso, con el gancho de auditoría por hilo, y el informe lo dice (`modo`).
Cada comprobación tiene su control negativo: una comprobación que no puede fallar no prueba nada."""
from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai import aislado
from kernel_ai.character.replica import report, seer, verify
from kernel_ai.style import resultado2_filas as RF
from kernel_ai.style import vestir as V

REFS = Path(__file__).parent / "fixtures" / "refs_usuario"
VAQUERA, SOLDADO = REFS / "img1_pixel_vaquera.jpg", REFS / "img3_pixel_soldado_logo.jpg"


def _ver(p):
    return seer.see(np.asarray(Image.open(p).convert("RGB")))


@pytest.fixture
def en_proceso(monkeypatch):
    """Fuerza el modo de Android en la PC (la variable que existe para esto)."""
    monkeypatch.setenv("KERNEL_SELLO_EN_PROCESO", "1")


@pytest.fixture
def como_android(monkeypatch, tmp_path):
    """Lo que se midió en el APK: el Python de Chaquopy tiene `sys.getandroidapilevel` y `sys.executable` no es un Python (`app_process64`)."""
    falso = tmp_path / "app_process64"
    falso.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    falso.chmod(0o755)
    monkeypatch.setattr(sys, "executable", str(falso))
    monkeypatch.setattr(sys, "getandroidapilevel", lambda: 34, raising=False)


@pytest.fixture(scope="module")
def vaquera_modelo(tmp_path_factory):
    d = tmp_path_factory.mktemp("rep_aislado")
    report.replicate(VAQUERA, d, name="v")
    return json.loads((d / "v.replica.json").read_text(encoding="utf-8"))


# ───────────────────────────────────────────── cómo se decide el modo
def test_en_una_pc_normal_se_lanza_otro_python():
    assert aislado.hay_python_aparte() is True and aislado.modo() == aislado.MODO_APARTE


def test_se_corre_en_este_proceso_en_android_en_el_ejecutable_congelado_y_si_se_fuerza(monkeypatch, tmp_path):
    for nombre, poner in (
        ("forzado", lambda: monkeypatch.setenv("KERNEL_SELLO_EN_PROCESO", "1")),
        ("android", lambda: monkeypatch.setattr(sys, "getandroidapilevel", lambda: 34, raising=False)),
        ("congelado", lambda: monkeypatch.setattr(sys, "frozen", True, raising=False)),
        ("sin ejecutable", lambda: monkeypatch.setattr(sys, "executable", "")),
        ("ejecutable que no existe", lambda: monkeypatch.setattr(sys, "executable", str(tmp_path / "no_esta"))),
    ):
        assert aislado.hay_python_aparte() is True, "el control negativo: sin tocar nada se lanza otro Python"
        poner()
        assert aislado.hay_python_aparte() is False and aislado.modo() == aislado.MODO_EN_PROCESO, nombre
        monkeypatch.undo()


def test_el_nombre_del_ejecutable_tiene_que_ser_el_de_un_python(monkeypatch, tmp_path):
    """`sys.executable` = `app_process64` (Android) o el programa que incrusta a Python: es un archivo ejecutable, pero lanzarlo con `-I -c …` no corre ningún Python."""
    def ejecutable(nombre):
        f = tmp_path / nombre
        f.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        f.chmod(0o755)
        return str(f)

    for bueno in ("python", "python3.12", "Python3", "pypy3"):                  # el control negativo: con nombre de Python y permiso, se lanza otro
        monkeypatch.setattr(sys, "executable", ejecutable(bueno))
        assert aislado.hay_python_aparte() is True, bueno
    for malo in ("app_process64", "app_process", "kernel", "blender", "uwsgi"):
        monkeypatch.setattr(sys, "executable", ejecutable(malo))
        assert aislado.hay_python_aparte() is False, malo


@pytest.mark.skipif(sys.platform == "win32", reason="Windows no tiene bit de ejecución: os.access(X_OK) da True para cualquier archivo que exista")
def test_un_ejecutable_sin_permiso_de_ejecucion_no_cuenta(monkeypatch, tmp_path):
    f = tmp_path / "python_sin_x"
    f.write_text("x", encoding="utf-8")
    f.chmod(0o644)
    monkeypatch.setattr(sys, "executable", str(f))
    assert aislado.hay_python_aparte() is False


# ───────────────────────────────────────────── el gancho de auditoría por hilo
def test_el_gancho_anota_lo_que_abre_este_hilo_y_no_lo_de_los_otros(tmp_path):
    mio, ajeno = tmp_path / "mio.txt", tmp_path / "ajeno.txt"
    mio.write_text("x", encoding="utf-8")
    ajeno.write_text("y", encoding="utf-8")
    parar, listo, veces = threading.Event(), threading.Event(), [0]

    def otro_hilo():                                                  # el servidor abre sus propios archivos mientras el sello corre
        listo.set()
        while not parar.is_set():
            ajeno.read_text(encoding="utf-8")
            veces[0] += 1

    t = threading.Thread(target=otro_hilo, daemon=True)
    t.start()
    listo.wait(5)
    with aislado.auditar_aperturas() as abiertas:
        antes = veces[0]
        mio.read_text(encoding="utf-8")
        threading.Event().wait(0.1)
        durante = veces[0] - antes
    parar.set()
    t.join(5)
    assert durante > 0, "el otro hilo tiene que haber abierto su archivo mientras se auditaba (si no, la prueba no prueba nada)"
    nombres = {Path(p).name for p in abiertas}
    assert "mio.txt" in nombres and "ajeno.txt" not in nombres, nombres
    n = len(abiertas)
    mio.read_text(encoding="utf-8")                                   # fuera del bloque no se anota nada más
    assert len(abiertas) == n


def test_el_gancho_ve_la_imagen_aunque_la_abra_otro_hilo(tmp_path):
    copia = tmp_path / "ref_x.png"
    copia.write_bytes(b"x")
    with aislado.auditar_aperturas(vigiladas=[copia]) as abiertas:
        t = threading.Thread(target=lambda: copia.read_bytes())
        t.start()
        t.join(5)
    assert [Path(p).name for p in abiertas] == ["ref_x.png"]
    with aislado.auditar_aperturas() as sin_vigilar:                    # control negativo: sin vigilarla, un hilo ajeno no se ve
        t = threading.Thread(target=lambda: copia.read_bytes())
        t.start()
        t.join(5)
    assert sin_vigilar == []


def test_el_gancho_no_se_confunde_con_descriptores(tmp_path):
    f = tmp_path / "x.bin"
    f.write_bytes(b"x")
    with aislado.auditar_aperturas() as abiertas:
        fd = os.open(f, os.O_RDONLY)
        with open(fd, "rb") as g:                                       # `open(fd)`: el evento trae un entero en vez de una ruta
            g.read()
    assert abiertas and all(isinstance(p, str) for p in abiertas), abiertas
    assert [Path(p).name for p in abiertas] == ["x.bin"]


# ───────────────────────────────────────────── repetir_sin_la_imagen: el honesto pasa y los tramposos no
def _repetir(tmp_path, correr):
    img = tmp_path / "referencia.png"
    Image.fromarray(np.zeros((8, 8, 3), np.uint8)).save(img)
    return aislado.repetir_sin_la_imagen(img, tmp_path / "trabajo", correr), tmp_path / "trabajo" / "ref_referencia.png"


def test_el_honesto_da_lo_mismo_con_la_imagen_presente_borrada_o_basura_y_no_abre_nada(tmp_path):
    (res, abiertos), copia = _repetir(tmp_path, lambda: "firma-fija")
    assert res == {"presente": "firma-fija", "borrada": "firma-fija", "basura": "firma-fija"} and abiertos == []
    assert not copia.exists(), "la copia de la imagen se borra al terminar"


def test_el_que_depende_de_la_imagen_se_nota_en_las_firmas_y_en_el_gancho(tmp_path):
    copia = tmp_path / "trabajo" / "ref_referencia.png"
    (res, abiertos), _ = _repetir(tmp_path, lambda: str(copia.stat().st_size) if copia.exists() else "no hay")
    assert len(set(res.values())) == 3, res                              # presente / borrada / basura dan tres cosas distintas: lo ven las firmas
    assert abiertos == []                                                 # (mirar el tamaño no abre el archivo: ahí no hay nada para el gancho)
    (res2, abiertos2), _ = _repetir(tmp_path, lambda: str(len(copia.read_bytes())) if copia.exists() else "no hay")
    assert len(set(res2.values())) == 3 and abiertos2, (res2, abiertos2)           # el que SÍ la lee: las firmas y el gancho


def test_el_que_abre_la_imagen_y_la_tira_pasa_la_comparacion_pero_lo_ve_el_gancho(tmp_path):
    copia = tmp_path / "trabajo" / "ref_referencia.png"

    def abre_y_tira():
        try:
            np.loadtxt(str(copia), max_rows=1)
        except Exception:
            pass
        return "firma-fija"

    (res, abiertos), _ = _repetir(tmp_path, abre_y_tira)
    assert len(set(res.values())) == 1, res                               # las tres firmas coinciden…
    assert abiertos and all(Path(p).name == "ref_referencia.png" for p in abiertos), abiertos      # …y aun así se ve que abrió la imagen


def test_una_falla_del_vestidor_se_informa_en_la_firma_en_vez_de_romper(tmp_path):
    def rompe():
        raise RuntimeError("explotó")

    (res, abiertos), _ = _repetir(tmp_path, rompe)
    assert all(v.startswith("error: ") for v in res.values()) and abiertos == []


def test_el_calentamiento_no_ve_la_imagen_porque_todavia_no_esta(tmp_path):
    vistas = []
    copia = tmp_path / "trabajo" / "ref_referencia.png"
    (res, _), _ = _repetir(tmp_path, lambda: vistas.append(copia.exists()) or "x")
    assert vistas[0] is False and vistas[1:] == [True, False, True], vistas        # calentamiento sin copia; después presente, borrada, basura


# ───────────────────────────────────────────── los tres sellos, en este proceso
def test_r1_verify_en_este_proceso_da_las_mismas_firmas_que_en_otro_proceso(vaquera_modelo, monkeypatch):
    aparte = verify.verify(vaquera_modelo, VAQUERA)
    assert aparte["ok"] and aparte["modo"] == aislado.MODO_APARTE
    monkeypatch.setenv("KERNEL_SELLO_EN_PROCESO", "1")
    adentro = verify.verify(vaquera_modelo, VAQUERA)
    assert adentro["ok"] and adentro["modo"] == aislado.MODO_EN_PROCESO and adentro["archivos_ajenos_abiertos"] == []
    assert adentro["runs"] == aparte["runs"] and adentro["normal"] == aparte["normal"]           # los mismos bytes, en los dos modos
    assert set(adentro["runs"]) == {"presente", "borrada", "basura"}


def test_r1_verify_en_este_proceso_rechaza_a_los_tramposos(vaquera_modelo, en_proceso):
    src = (verify.HERE / "paint.py").read_text(encoding="utf-8")
    for nombre, fuente in (("lee con PIL", verify.CHEAT_LEE_ARCHIVO), ("lee con io", verify.CHEAT_SIN_IMPORTS_PROHIBIDOS)):
        malo = verify.verify(vaquera_modelo, VAQUERA, sources={"paint.py": fuente})
        assert not malo["ok"] and malo["scan"], nombre
    solo_gancho = verify.verify(vaquera_modelo, VAQUERA, sources={"paint.py": verify.cheat_abre_y_tira_con_ruta(src)})
    assert not solo_gancho["scan"] and solo_gancho["same"], solo_gancho                              # pasa el escaneo y las tres firmas coinciden…
    assert not solo_gancho["ok"] and any(p.endswith(".jpg") for p in solo_gancho["archivos_ajenos_abiertos"]), solo_gancho    # …pero el gancho lo ve


def test_la_ruta_de_la_copia_entra_escapada_al_codigo_del_tramposo():
    """Falló en Windows (CI de c7eef50): la ruta real, con barras invertidas («C:\\Users\\RUNNER~1\\…»), se pegaba tal cual dentro de un literal y el tramposo no compilaba («\\U» incompleto): el control negativo
    «abre y tira con ruta» fallaba por un error de sintaxis y no por abrir la imagen. Se prueba con una ruta de Windows en cualquier sistema, y con el reemplazo ingenuo como control (tiene que NO compilar)."""
    ruta = "C:\\Users\\RUNNER~1\\AppData\\Local\\Temp\\tmpcw12\\ref.png"
    texto = verify.cheat_abre_y_tira_con_ruta("x = 1\n")
    bien = verify._con_la_ruta(texto, ruta)
    compile(bien, "tramposo", "exec")
    import ast
    literales = [n.value for n in ast.walk(ast.parse(bien)) if isinstance(n, ast.Constant) and isinstance(n.value, str) and "RUNNER" in n.value]
    assert literales == [ruta], literales                                           # y el literal vale EXACTAMENTE la ruta, no una con escapes interpretados
    with pytest.raises(SyntaxError):                                                # el control: lo que se hacía antes
        compile(texto.replace(verify.RUTA_DE_LA_COPIA, ruta), "tramposo", "exec")


def test_r1_verify_en_este_proceso_acepta_leer_datos_de_las_carpetas_de_modulos_y_marca_el_resto(vaquera_modelo, en_proceso, monkeypatch, tmp_path):
    """En Android las carpetas de módulos de Chaquopy no cuelgan de `sys.prefix`: un archivo que NO es imagen y está en una carpeta de `sys.path` no es una trampa. Fuera de ellas, sí se marca."""
    datos = tmp_path / "carpeta_de_modulos"
    datos.mkdir()
    txt = datos / "dato.txt"
    txt.write_text("1 2 3\n", encoding="utf-8")
    lee = (verify.HERE / "paint.py").read_text(encoding="utf-8") + f"\n\n_real = repaint\ndef repaint(*a, **k):\n    np.loadtxt({str(txt)!r}, max_rows=1)\n    return _real(*a, **k)\n"
    fuera = verify.verify(vaquera_modelo, VAQUERA, sources={"paint.py": lee})
    assert not fuera["ok"] and [Path(p).name for p in fuera["archivos_ajenos_abiertos"]] == ["dato.txt"], fuera["archivos_ajenos_abiertos"]
    monkeypatch.syspath_prepend(str(datos))
    dentro = verify.verify(vaquera_modelo, VAQUERA, sources={"paint.py": lee})
    assert dentro["ok"] and dentro["archivos_ajenos_abiertos"] == [], dentro["archivos_ajenos_abiertos"]


def test_r1_verify_no_deja_rastros_en_el_proceso(vaquera_modelo, en_proceso):
    antes_path, antes_mods = list(sys.path), {k for k in sys.modules if k == "rp" or k.startswith("rp.")}
    ref_antes = os.environ.get("KERNEL_REF")
    assert verify.verify(vaquera_modelo, VAQUERA)["ok"]
    assert sys.path == antes_path and {k for k in sys.modules if k == "rp" or k.startswith("rp.")} == antes_mods and os.environ.get("KERNEL_REF") == ref_antes


def test_android_simulado_antes_fallaba_y_ahora_anda(vaquera_modelo, como_android, monkeypatch):
    """EL CONTROL NEGATIVO DEL ARREGLO: con `sys.executable` = `app_process` el sello viejo (lanzar otro Python) da `ok: false` con tres ERROR; el de este proceso anda."""
    ahora = verify.verify(vaquera_modelo, VAQUERA)
    assert ahora["ok"] and ahora["modo"] == aislado.MODO_EN_PROCESO
    monkeypatch.setattr(aislado, "hay_python_aparte", lambda: True)                # lo que hacía el código antes: asumir que `sys.executable` es un Python
    if sys.platform == "win32":                                                    # lanzar un archivo que no es un ejecutable tira OSError ([WinError 193]) en vez de dar un código distinto de cero: la misma falla
        with pytest.raises(OSError):
            verify.verify(vaquera_modelo, VAQUERA)
        return
    antes = verify.verify(vaquera_modelo, VAQUERA)
    assert not antes["ok"] and all(v.startswith("ERROR") for v in antes["runs"].values()), antes["runs"]


@pytest.fixture(scope="module")
def vaquera_y_soldado():
    return _ver(VAQUERA), _ver(SOLDADO)


def test_el_sello_del_chat_replica_en_este_proceso_es_igual_al_de_otro_proceso(vaquera_y_soldado, tmp_path, monkeypatch):
    a, s = vaquera_y_soldado
    aparte = V.sellar(a, VAQUERA, tmp_path / "a")
    aparte_otro = V.sellar(s, SOLDADO, tmp_path / "ao", otro_cuerpo=True)
    monkeypatch.setenv("KERNEL_SELLO_EN_PROCESO", "1")
    adentro = V.sellar(a, VAQUERA, tmp_path / "b")
    adentro_otro = V.sellar(s, SOLDADO, tmp_path / "bo", otro_cuerpo=True)
    for x, y in ((aparte, adentro), (aparte_otro, adentro_otro)):
        assert x["ok"] and y["ok"] and y["modo"] == aislado.MODO_EN_PROCESO and x["modo"] == aislado.MODO_APARTE
        assert y["firmas"] == x["firmas"] and not y["archivos_de_imagen_abiertos"] and not y["hallazgos_ast"]
    assert set(adentro["firmas"].values()) != set(adentro_otro["firmas"].values())               # control: no es una firma fija


def test_el_sello_del_chat_replica_en_este_proceso_atrapa_al_tramposo(vaquera_y_soldado, tmp_path, en_proceso):
    a, _ = vaquera_y_soldado
    abre = "def _t():\n    return open('ref_x.jpg', 'rb').read()\n"
    assert V.sellar(a, VAQUERA, tmp_path / "ast", fuente_extra=abre)["hallazgos_ast"]
    copia = (tmp_path / "hook" / ("ref_" + VAQUERA.name)).resolve()
    lee = "_o = vestir\ndef vestir(a, *, semilla=7):\n    import numpy as _n\n    try:\n        _n.loadtxt(" + repr(str(copia)) + ", max_rows=1)\n    except Exception:\n        pass\n    return _o(a, semilla=semilla)\n"
    r = V.sellar(a, VAQUERA, tmp_path / "hook", fuente_extra=lee)
    assert not r["ok"] and r["archivos_de_imagen_abiertos"] and r["igual_en_las_tres"], r             # mismas firmas, pero abrió la imagen


@pytest.mark.parametrize("sello", [{}, RF.SELLO_ARMADURA], ids=["filas", "armadura"])
def test_mi_sello_por_filas_en_este_proceso_es_igual_al_de_otro_proceso_y_sus_controles_andan(vaquera_y_soldado, tmp_path, monkeypatch, sello):
    a, s = vaquera_y_soldado
    quien, ref = (a, VAQUERA) if sello else (s, SOLDADO)
    aparte = RF.sellar_filas(quien, ref, tmp_path / "a", **sello)
    monkeypatch.setenv("KERNEL_SELLO_EN_PROCESO", "1")
    adentro = RF.sellar_filas(quien, ref, tmp_path / "b", **sello)
    assert aparte["ok"] and adentro["ok"] and adentro["firmas"] == aparte["firmas"] and adentro["modo"] == aislado.MODO_EN_PROCESO
    c = RF.controles_del_sello(quien, ref, tmp_path / "c", **{k: v for k, v in sello.items() if k != "fuente_extra"})
    assert c["ok"] and c["abre_un_archivo"]["marcado_por_el_arbol"] and c["lee_la_imagen_al_ejecutar"]["imagenes_abiertas"], c
    assert not c["abre_un_archivo"]["ok_del_sello"] and not c["lee_la_imagen_al_ejecutar"]["ok_del_sello"]


def test_los_sellos_en_android_simulado_no_lanzan_ningun_proceso(vaquera_y_soldado, tmp_path, como_android, monkeypatch):
    """Con `sys.executable` = un script que sale con error, lanzar un proceso rompe: no tiene que haber ninguna llamada a `subprocess`."""
    a, s = vaquera_y_soldado

    def prohibido(*args, **kw):
        raise AssertionError("el sello lanzó un proceso")

    import subprocess
    monkeypatch.setattr(subprocess, "run", prohibido)
    monkeypatch.setattr(subprocess, "Popen", prohibido)
    assert V.sellar(a, VAQUERA, tmp_path / "1")["ok"]
    assert RF.sellar_filas(s, SOLDADO, tmp_path / "2")["ok"]
    assert RF.sellar_filas(a, VAQUERA, tmp_path / "3", **RF.SELLO_ARMADURA)["ok"]
