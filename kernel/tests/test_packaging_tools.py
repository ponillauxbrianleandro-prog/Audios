"""Las herramientas de empaquetado (packaging/make_archive.py y packaging/release_notes.py) deciden qué archivo se publica como descarga: se prueban con
controles negativos (un archivo sin permiso de ejecución, adulterado, con comprobaciones fallidas o faltante NO se adjunta)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "packaging"


def cargar(nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, PKG / f"{nombre}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ───────────────────────────── make_archive.py
posix = pytest.mark.skipif(os.name == "nt", reason="el programa de prueba es un script de shell")


def programa_falso(carpeta: Path, ejecutable: bool = True, version: str = "0.0.1") -> Path:
    carpeta.mkdir(parents=True)
    exe = carpeta / "kernel"
    exe.write_text(f"#!/bin/sh\necho {version}\n", encoding="utf-8")
    exe.chmod(0o755 if ejecutable else 0o644)
    (carpeta / "_internal").mkdir()
    (carpeta / "_internal" / "dato.txt").write_text("hola", encoding="utf-8")
    return carpeta


def correr(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(PKG / "make_archive.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)


@posix
@pytest.mark.parametrize("ext", [".tar.gz", ".zip"])
def test_el_archivo_se_extrae_y_el_programa_corre_desde_ahi(tmp_path, ext):
    dist = programa_falso(tmp_path / "dist" / "kernel")
    leeme = tmp_path / "LEEME.txt"
    leeme.write_text("hola", encoding="utf-8")
    out = tmp_path / f"salida{ext}"
    r = correr(dist, out, "--readme", leeme, "--json-out", tmp_path / "a.json")
    assert r.returncode == 0, r.stdout + r.stderr
    info = json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))
    assert info["runs_after_extract"] is True and info["version"] == "0.0.1"
    assert info["sha256"] == hashlib.sha256(out.read_bytes()).hexdigest() and info["bytes"] == out.stat().st_size
    if ext == ".zip":
        names = zipfile.ZipFile(out).namelist()
    else:
        names = tarfile.open(out).getnames()
    assert "LEEME_PRIMERO.txt" in names and "kernel/kernel" in names and "kernel/_internal/dato.txt" in names, names
    assert not any("\\" in n for n in names), "los nombres llevan barras normales"


@posix
@pytest.mark.parametrize("ext", [".tar.gz", ".zip"])
def test_un_programa_sin_permiso_de_ejecucion_se_detecta(tmp_path, ext):
    """Control negativo: la verificación tiene que poder fallar (si no, no prueba nada)."""
    dist = programa_falso(tmp_path / "dist" / "kernel", ejecutable=False)
    r = correr(dist, tmp_path / f"salida{ext}", "--json-out", tmp_path / "a.json")
    assert r.returncode == 1 and "MAL" in r.stdout, r.stdout + r.stderr
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))["runs_after_extract"] is False


@posix
def test_una_carpeta_sin_el_programa_falla(tmp_path):
    (tmp_path / "vacia").mkdir()
    r = correr(tmp_path / "vacia", tmp_path / "x.zip")
    assert r.returncode == 1 and "no está" in r.stderr


@posix
def test_un_programa_que_no_arranca_se_detecta(tmp_path):
    dist = programa_falso(tmp_path / "dist" / "kernel")
    (dist / "kernel").write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")
    (dist / "kernel").chmod(0o755)
    r = correr(dist, tmp_path / "x.tar.gz")
    assert r.returncode == 1 and "no corrió" in r.stdout


# ───────────────────────────── release_notes.py
def archivo(carpeta: Path, nombre: str, contenido: bytes) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    p = carpeta / nombre
    p.write_bytes(contenido)
    return p


def estado(art: Path, so: str, nombre: str, *, sha: str | None = None, corre=True, smoke=(30, 30), ui=(12, 12), problemas=0, contenido=b"contenido") -> Path:
    f = archivo(art / f"kernel-{so}", nombre, contenido)
    doc = {"os": so, "runner": f"runner-{so}",
           "archive": {"archive": nombre, "bytes": len(contenido), "sha256": sha or hashlib.sha256(contenido).hexdigest(), "runs_after_extract": corre, "version": "0.1.0"},
           "smoke": {"version": "0.1.0", "ok": smoke[0], "total": smoke[1], "bad": [] if smoke[0] == smoke[1] else ["repintar en pixel"], "seconds": 1, "platform": so, "compare_source": True},
           "ui": {"ok": ui[0], "total": ui[1], "failed": [] if ui[0] == ui[1] else ["Producir todo"], "problems": problemas, "platform": so}}
    (art / f"kernel-{so}" / f"estado-{so}.json").write_text(json.dumps(doc), encoding="utf-8")
    return f


def android(art: Path, *, contenido=b"apk", sha=None, revision=(40, 40), corre=True, why="", instr=(10, 10), api=(33, 33), ui=(12, 12), omitidas=()):
    """Lo que deja android.yml: el APK, la revisión por dentro, el emulador, las pruebas instrumentadas, la prueba de humo por API y la interfaz."""
    d = art / "kernel-Android"
    archivo(d, "kernel-android.apk", contenido)
    archivo(d, "android-apk-check.json", json.dumps({"ok": revision[0], "total": revision[1], "bad": [] if revision[0] == revision[1] else ["[arm64-v8a] SciPy ndimage"], "apk": "kernel-android.apk",
                                                     "size_bytes": len(contenido), "sha256": sha or hashlib.sha256(contenido).hexdigest(), "version_code": "515000", "version_name": "0.2.0+0123456"}).encode())
    archivo(d, "android-emulator.json", json.dumps({"ran": corre, "why": why, "api": 34, "release": "14", "abi": "x86_64"}).encode())
    if corre:
        archivo(d, "android-instrument.json", json.dumps({"ok": instr[0], "total": instr[1], "failed": [] if instr[0] == instr[1] else ["t05_compartir"], "omitted": list(omitidas),
                                                          "problems": [] if instr[0] == instr[1] else ["1 prueba(s) fallaron: t05_compartir"]}).encode())
        archivo(d, "android-smoke-api.json", json.dumps({"version": "0.1.0", "ok": api[0], "total": api[1], "bad": [] if api[0] == api[1] else ["repintar «pixel»"], "seconds": 90,
                                                        "platform": "Linux · Python 3.10"}).encode())
        archivo(d, "android-ui-smoke.json", json.dumps({"okSteps": ui[0], "totalSteps": ui[1], "steps": [{"name": "Producir todo", "ok": ui[0] == ui[1]}], "problems": {}, "platform": "linux-x64"}).encode())


def armar(tmp_path: Path, **kw):
    rn = cargar("release_notes")
    art = tmp_path / "artifacts"
    if kw.get("android", {}) is not None:
        android(art, **kw.get("android", {}))
    estado(art, "Windows", "kernel-windows-x64.zip", **kw.get("Windows", {}))
    estado(art, "Linux", "kernel-linux-x64.tar.gz", **kw.get("Linux", {}))
    if "macOS" not in kw or kw["macOS"] is not None:
        estado(art, "macOS", "kernel-macos-arm64.tar.gz", **kw.get("macOS", {}))
    archivo(art / "kernel-rueda", "kernel_ai-0.1.0-py3-none-any.whl", b"rueda")
    archivo(art / "kernel-rueda", "install-termux.sh", b"#!/bin/bash\n")
    if kw.get("termux"):
        archivo(art / "estado-termux", "estado-termux.json", json.dumps(kw["termux"]).encode())
    if kw.get("junit"):
        archivo(art / "pruebas-windows", "pruebas-windows.xml", kw["junit"].encode())
    out = tmp_path / "out"
    out.mkdir()
    sys.argv = ["x", "notes", "--artifacts", str(art), "--notes", str(out / "n.md"), "--sums", str(out / "S.txt"), "--publish", str(out / "p.txt"),
                "--run-url", "https://ejemplo/run/1", "--sha", "0123456789abcdef", "--branch", "rama", "--repo", "alguien/kernel", "--latest-out", str(out / "kernel-latest.json")]
    assert rn.main() == 0
    publicados = [Path(x).name for x in (out / "p.txt").read_text(encoding="utf-8").split("\n") if x]
    return publicados, (out / "n.md").read_text(encoding="utf-8"), (out / "S.txt").read_text(encoding="utf-8")


def test_con_todo_en_verde_se_adjuntan_los_tres_sistemas_la_rueda_y_el_instalador(tmp_path, capsys):
    pub, notas, sums = armar(tmp_path, termux={"installed": True, "smoke": {"ok": 20, "total": 20, "bad": []}})
    assert sorted(pub) == sorted(["kernel-windows-x64.zip", "kernel-linux-x64.tar.gz", "kernel-macos-arm64.tar.gz", "kernel-android.apk", "kernel_ai-0.1.0-py3-none-any.whl", "install-termux.sh", "S.txt",
                                  "kernel-latest.json"])
    # lo que lee «Buscar actualización» (la app de Android y la PC): el mismo formato que entiende kernel_ai.server.updates
    ultima = (tmp_path / "out" / "kernel-latest.json").read_bytes()
    info = json.loads(ultima)
    from kernel_ai.server import updates
    assert updates.parse(ultima)["commit"] == "0123456789abcdef" and info["android"] == {
        "apk": "kernel-android.apk", "sha256": hashlib.sha256(b"apk").hexdigest(), "size": 3, "version_code": 515000, "version_name": "0.2.0+0123456"}
    for linea in sums.strip().split("\n"):
        h, nombre = linea.split("  ")
        assert len(h) == 64 and nombre in pub
    assert hashlib.sha256(b"rueda").hexdigest() + "  kernel_ai-0.1.0-py3-none-any.whl" in sums
    assert "No probado en un teléfono real".lower() in notas.lower() and "0123456" in notas and "https://ejemplo/run/1" in notas
    assert "no disponible" not in notas


def test_si_falla_una_comprobacion_de_humo_ese_sistema_no_se_adjunta(tmp_path, capsys):
    pub, notas, sums = armar(tmp_path, Windows={"smoke": (29, 30)})
    assert "kernel-windows-x64.zip" not in pub and "kernel-linux-x64.tar.gz" in pub
    assert "no disponible en esta compilación" in notas and "29/30" in notas and "repintar en pixel" in notas
    assert "kernel-windows-x64.zip" not in sums


def test_un_archivo_adulterado_despues_de_armarlo_no_se_adjunta(tmp_path, capsys):
    """Control negativo: la huella de la compilación tiene que poder no coincidir."""
    pub, notas, _ = armar(tmp_path, Linux={"sha": "0" * 64})
    assert "kernel-linux-x64.tar.gz" not in pub and "la huella no coincide" in notas


def test_un_archivo_que_no_corre_tras_extraerlo_no_se_adjunta(tmp_path, capsys):
    pub, notas, _ = armar(tmp_path, macOS={"corre": False})
    assert "kernel-macos-arm64.tar.gz" not in pub and "macOS" in notas and "NO está verificado" in notas


def test_un_sistema_sin_resultados_figura_como_no_armado(tmp_path, capsys):
    pub, notas, _ = armar(tmp_path, macOS=None)
    assert "kernel-macos-arm64.tar.gz" not in pub
    assert "no se armó o no terminó" in notas


def test_la_interfaz_en_rojo_se_informa_pero_no_impide_adjuntar(tmp_path, capsys):
    pub, notas, _ = armar(tmp_path, Windows={"ui": (10, 12), "problemas": 2})
    assert "kernel-windows-x64.zip" in pub
    assert "10/12 pasos" in notas and "Producir todo" in notas and "2 problemas" in notas


def junit(tests: int, failures: int = 0, errors: int = 0, skipped: int = 0) -> str:
    return f'<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" errors="{errors}" failures="{failures}" skipped="{skipped}" tests="{tests}" time="1.0"></testsuite></testsuites>'


def test_las_pruebas_unitarias_de_windows_figuran_con_sus_numeros_reales(tmp_path, capsys):
    _, notas, _ = armar(tmp_path, junit=junit(621, skipped=16))
    assert "✅ 621 pruebas, 0 con falla, 16 omitidas" in notas and "no frena la publicación" in notas


def test_las_pruebas_unitarias_de_windows_en_rojo_se_ven_en_rojo_y_no_impiden_adjuntar(tmp_path, capsys):
    """Control negativo: con fallas el texto no puede decir que está bien."""
    pub, notas, _ = armar(tmp_path, junit=junit(621, failures=2, errors=1))
    assert "❌ 621 pruebas, 3 con falla" in notas and "kernel-windows-x64.zip" in pub


def test_sin_resultado_de_las_pruebas_unitarias_de_windows_se_dice_que_no_corrieron(tmp_path, capsys):
    _, notas, _ = armar(tmp_path)
    assert "unitarias del código en Windows" in notas and "❌ no corrieron" in notas


def test_un_resultado_ilegible_o_vacio_de_las_pruebas_unitarias_no_cuenta_como_bueno(tmp_path, capsys):
    assert "no se pudo leer" in armar(tmp_path / "a", junit="<esto no es xml")[1]
    assert "❌ 0 pruebas" in armar(tmp_path / "b", junit=junit(0))[1]


def test_sin_resultado_de_termux_se_dice_que_no_corrio(tmp_path, capsys):
    _, notas, _ = armar(tmp_path)
    assert "Termux" in notas and "no corrió" in notas


def test_el_estado_de_un_sistema_junta_lo_que_dejaron_los_pasos(tmp_path):
    rn = cargar("release_notes")
    (tmp_path / "a.json").write_text(json.dumps({"archive": "x.zip", "bytes": 5, "sha256": "ab", "runs_after_extract": True}), encoding="utf-8")
    (tmp_path / "s.json").write_text(json.dumps({"version": "1", "ok": 3, "total": 4, "bad": ["m"], "seconds": 9, "platform": "p", "compare_source": True, "otro": 1}), encoding="utf-8")
    (tmp_path / "u.json").write_text(json.dumps({"okSteps": 5, "totalSteps": 6, "steps": [{"name": "a", "ok": True}, {"name": "b", "ok": False}], "problems": {"console": ["x"], "http": ["y", "z"]}, "platform": "win32-x64"}), encoding="utf-8")
    sys.argv = ["x", "status", "--os", "Windows", "--runner", "r", "--archive", str(tmp_path / "a.json"), "--smoke", str(tmp_path / "s.json"), "--ui", str(tmp_path / "u.json"), "--out", str(tmp_path / "o.json")]
    assert rn.main() == 0
    doc = json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))
    assert doc["smoke"] == {"version": "1", "ok": 3, "total": 4, "bad": ["m"], "seconds": 9, "platform": "p", "compare_source": True}
    assert doc["ui"] == {"ok": 5, "total": 6, "failed": ["b"], "problems": 3, "platform": "win32-x64"}
    # lo que no corrió queda vacío (no se inventa)
    sys.argv = ["x", "status", "--os", "Linux", "--out", str(tmp_path / "o2.json")]
    assert rn.main() == 0
    doc = json.loads((tmp_path / "o2.json").read_text(encoding="utf-8"))
    assert doc["archive"] is None and doc["smoke"] is None and doc["ui"] is None


# ───────────────────────────── scripts de PowerShell
def lineas_no_ascii(raw: bytes) -> list[int]:
    """Números de línea con bytes fuera de ASCII (vacío si el archivo empieza con BOM UTF-8: ahí PowerShell lo lee bien)."""
    if raw.startswith(b"\xef\xbb\xbf"):
        return []
    return [n for n, linea in enumerate(raw.split(b"\n"), 1) if not linea.isascii()]


def test_los_scripts_de_powershell_son_ascii_puro():
    """Windows PowerShell 5.1 lee un .ps1 sin BOM con la página de códigos ANSI (cp1252): una «Ó» en UTF-8 acaba en una comilla tipográfica que cierra la cadena y rompe el script
    («The string is missing the terminator»). Pasó en la primera corrida real de Windows."""
    scripts = sorted(PKG.rglob("*.ps1"))
    assert scripts, "no se encontró ningún .ps1"
    for f in scripts:
        malas = lineas_no_ascii(f.read_bytes())
        assert not malas, f"{f.name} tiene caracteres que no son ASCII en las líneas {malas[:5]}: PowerShell 5.1 los lee como cp1252 y se rompe"


def test_el_detector_de_no_ascii_puede_fallar():
    """Control negativo: el texto que rompió el flujo de Windows tiene que ser detectado, y con BOM ya no importa."""
    roto = 'Write-Host "FALLÓ (código 1)"\n'.encode("utf-8")
    assert lineas_no_ascii(roto) == [1]
    assert lineas_no_ascii(b"\xef\xbb\xbf" + roto) == []
    assert lineas_no_ascii(b"Write-Host 'ok'\n") == []


# ───────────────────────────── el APK de Android en las notas y en lo que se publica
def test_el_apk_con_todo_en_verde_se_adjunta_y_la_tabla_dice_lo_que_se_probo(tmp_path, capsys):
    pub, notas, sums = armar(tmp_path)
    assert "kernel-android.apk" in pub and hashlib.sha256(b"apk").hexdigest() + "  kernel-android.apk" in sums
    assert "40/40" in notas and "10/10 pruebas instrumentadas" in notas and "33/33" in notas and "12/12 pasos" in notas
    assert "emulador Android 14 (API 34, x86_64)" in notas and "no probado en un teléfono real" in notas
    assert "Probado solo en ese emulador" in notas and "llave de depuración pública" in notas and "fuera de soporte" in notas
    assert "no hay un APK" not in notas and "no disponible" not in notas


def test_si_falla_una_prueba_instrumentada_el_apk_no_se_adjunta(tmp_path, capsys):
    pub, notas, sums = armar(tmp_path, android={"instr": (9, 10)})
    assert "kernel-android.apk" not in pub and "kernel-android.apk" not in sums
    assert "9/10 pruebas instrumentadas" in notas and "t05_compartir" in notas and "no hay un APK en esta compilación" in notas
    assert "Android (APK)" in notas.split("## Qué se probó")[0] and "no disponible en esta compilación" in notas, "la tabla de descargas dice que el APK no está"


def test_si_falla_la_prueba_de_humo_por_api_el_apk_no_se_adjunta(tmp_path, capsys):
    pub, notas, _ = armar(tmp_path, android={"api": (31, 33)})
    assert "kernel-android.apk" not in pub and "31/33" in notas and "repintar «pixel»" in notas


def test_si_la_revision_por_dentro_falla_el_apk_no_se_adjunta(tmp_path, capsys):
    pub, notas, _ = armar(tmp_path, android={"revision": (39, 40)})
    assert "kernel-android.apk" not in pub and "❌ armado y revisado por dentro (39/40" in notas


def test_un_apk_adulterado_despues_de_armarlo_no_se_adjunta(tmp_path, capsys):
    """Control negativo: la huella de la compilación tiene que poder no coincidir."""
    pub, notas, _ = armar(tmp_path, android={"sha": "0" * 64})
    assert "kernel-android.apk" not in pub and "la huella no coincide" in notas


def test_la_interfaz_en_rojo_del_apk_se_informa_pero_no_impide_adjuntarlo(tmp_path, capsys):
    pub, notas, _ = armar(tmp_path, android={"ui": (10, 12)})
    assert "kernel-android.apk" in pub and "10/12 pasos" in notas and "Producir todo" in notas


def test_sin_emulador_el_apk_se_adjunta_pero_dice_que_no_tuvo_prueba_de_ejecucion(tmp_path, capsys):
    pub, notas, _ = armar(tmp_path, android={"corre": False, "why": "esta máquina de GitHub no tiene KVM"})
    assert "kernel-android.apk" in pub
    assert "sin prueba de ejecución: esta máquina de GitHub no tiene KVM" in notas and "nadie lo abrió" in notas and "no probado en un teléfono real ni en un emulador" in notas


def test_sin_resultados_de_android_figura_como_no_armado_y_no_se_adjunta(tmp_path, capsys):
    pub, notas, _ = armar(tmp_path, android=None)
    assert "kernel-android.apk" not in pub and "Android (APK, Chaquopy) | ❌ no se armó o no terminó" in notas and "no hay un APK en esta compilación" in notas


def test_un_apk_sin_su_revision_no_se_adjunta(tmp_path, capsys):
    """Control negativo: el archivo está, pero nadie lo revisó por dentro."""
    art = tmp_path / "artifacts"
    android(art)
    (art / "kernel-Android" / "android-apk-check.json").unlink()
    rn = cargar("release_notes")
    find = lambda name: next(iter(sorted(art.rglob(name))), None)
    st = rn.android_state(find)
    assert st["apk"] is not None and not st["publish"] and not st["check_ok"]
