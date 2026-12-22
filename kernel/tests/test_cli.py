"""Línea de comandos de Kernel: operaciones, mensajes de error, copias de seguridad, actualización sin perder datos, arranque automático y modo segundo plano REAL."""
import json
import os
import shlex
import socket
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from conftest import make_scene
from kernel_ai import cli, service

ROOT = Path(__file__).resolve().parent.parent


def run(*argv, capsys):
    """Corre `kernel …` en este proceso. -> (código, salida, errores)"""
    capsys.readouterr()
    try:
        code = cli.main([str(a) for a in argv])
    except SystemExit as e:                       # argparse sale con 2 ante un uso incorrecto
        code = e.code
    cap = capsys.readouterr()
    return code, cap.out, cap.err


@pytest.fixture
def imgs(tmp_path):
    base = make_scene(112)
    out = []
    for i, arr in enumerate((base, base[::-1, :, [2, 0, 1]])):          # la segunda: otra composición y otros colores (no es un duplicado de la primera)
        p = tmp_path / f"ref{i}.png"
        Image.fromarray((np.ascontiguousarray(arr) * 255).astype(np.uint8)).save(p)
        out.append(p)
    return out


@pytest.fixture
def estilo(imgs, capsys):
    run("add", *imgs, "--license", "CC0", capsys=capsys)
    code, out, err = run("fit", "--name", "Estilo CLI", "--quiet", capsys=capsys)
    assert code == 0, err
    cid = next(l.split("id ")[1].strip() for l in out.splitlines() if " id " in l)
    return cid


def test_diagnostico_es_json_valido_y_dice_la_verdad(capsys):
    code, out, _ = run("doctor", "--json", capsys=capsys)
    d = json.loads(out)
    assert code == 0 and d["kernel"] and d["modules"]["numpy"] is True and d["capabilities"]["pintar"] is True and d["capabilities"]["proyecto_godot"] is True
    assert d["capabilities"]["verificar_godot"] is bool(d["godot"]), "verificar con Godot depende de que el motor esté, no de que Kernel sepa escribir el proyecto"
    code, out, _ = run("doctor", capsys=capsys)
    assert "Módulos:" in out and "Qué puede hacer acá" in out and str(os.environ["KERNEL_HOME"]) in out


def test_referencias_se_numeran_y_los_duplicados_conservan_su_numero(imgs, capsys):
    code, out, _ = run("add", imgs[0], imgs[1], imgs[0], "--license", "CC0", capsys=capsys)
    assert code == 0 and out.count("imagen 1") == 2 and "imagen 2" in out and "ya estaba: conserva su número" in out
    code, out, _ = run("items", "--json", capsys=capsys)
    assert [i["seq"] for i in json.loads(out)] == [1, 2] and json.loads(out)[0]["license"] == "CC0"
    code, out, err = run("add", "/no/existe.png", capsys=capsys)
    assert code == 1 and "existe" in err.lower()
    bad = imgs[0].parent / "no_es_imagen.png"
    bad.write_bytes(b"hola, esto no es una imagen")
    code, out, err = run("add", bad, capsys=capsys)
    assert code == 1 and "imagen" in err.lower()


def test_aprender_pintar_repintar_y_mostrar_medidas(estilo, tmp_path, capsys):
    png = tmp_path / "salida" / "pintura.png"
    code, out, err = run("paint", "un caballero con capa roja y un zorro en un bosque de noche", "--capsule", estilo, "--size", 160, "--seed", 3, "--out", png, "--quiet", capsys=capsys)
    assert code == 0, err
    assert Image.open(png).size == (160, 160) and np.asarray(Image.open(png).convert("RGB"), np.float32).std() > 5
    again = tmp_path / "otra.png"
    run("paint", "un caballero con capa roja y un zorro en un bosque de noche", "--capsule", estilo, "--size", 160, "--seed", 3, "--out", again, "--quiet", capsys=capsys)
    assert png.read_bytes() == again.read_bytes(), "misma semilla = mismo resultado"
    side = tmp_path / "lado.png"
    code, out, err = run("repaint", 1, "--capsule", estilo, "--size", 128, "--seconds", 10, "--out", side, "--quiet", capsys=capsys)
    assert code == 0 and "ssim" in out and "psnr_db" in out and Image.open(side).size == (2 * 112 + 8, 112)


def test_errores_claros_en_vez_de_trazas(estilo, capsys):
    code, out, err = run("paint", "un caballero", "--quiet", capsys=capsys)
    assert code == 1 and "estilo" in err.lower() and "Traceback" not in err
    code, out, err = run("paint", "un caballero con el estilo de la imagen 9", "--capsule", estilo, "--quiet", capsys=capsys)
    assert code == 1 and "9" in err
    code, out, err = run("fit", "--seqs", "1,99", "--quiet", capsys=capsys)
    assert code == 1 and "99" in err
    code, out, err = run("fit", "--seqs", "uno", "--quiet", capsys=capsys)
    assert code == 1 and "--seqs" in err
    for argv in (["paint"], ["capsule", "export"], ["capsule", "blend", "a"], ["project", "new"], ["research", "images"], ["plan"], ["nada"]):
        code, out, err = run(*argv, capsys=capsys)
        assert code == 2, argv


def test_exportar_importar_y_mezclar_estilos(estilo, tmp_path, capsys):
    f = tmp_path / "estilo.txt"
    code, out, _ = run("capsule", "export", estilo, "--out", f, capsys=capsys)
    assert code == 0 and f.read_text(encoding="utf-8").startswith("-----BEGIN KERNEL STYLE")
    code, out, _ = run("capsule", "import", f, capsys=capsys)
    assert code == 0 and estilo in out, "importar el mismo bloque da el mismo estilo (misma identidad por contenido)"
    code, out, err = run("capsule", "import", tmp_path / "nada.txt", capsys=capsys)
    assert code == 1 and "No such file" in err
    f.write_text("esto no es un estilo", encoding="utf-8")
    code, out, err = run("capsule", "import", f, capsys=capsys)
    assert code == 1 and "estilo" in err.lower()
    code, out, err = run("fit", "--name", "Otro", "--seqs", "2", "--quiet", capsys=capsys)
    otro = next(l.split("id ")[1].strip() for l in out.splitlines() if " id " in l)
    code, out, err = run("capsule", "blend", f"{estilo}:3", otro, "--name", "Mezcla", capsys=capsys)
    assert code == 0 and "Mezcla" in out
    code, out, err = run("capsule", "blend", f"{estilo}:mucho", otro, capsys=capsys)
    assert code == 1 and "peso" in err
    code, out, _ = run("capsule", "list", "--json", capsys=capsys)
    assert {c["name"] for c in json.loads(out)} == {"Estilo CLI", "Otro", "Mezcla"}
    code, out, _ = run("capsule", "delete", otro, capsys=capsys)
    assert "backups" in out and not [c for c in json.loads(run("capsule", "list", "--json", capsys=capsys)[1]) if c["id"] == otro]


def test_proyecto_y_juego_de_roblox_desde_la_linea_de_comandos(estilo, tmp_path, capsys):
    code, out, _ = run("project", "new", "Mi juego", "--capsule", estilo, "--platform", "roblox", capsys=capsys)
    assert code == 0
    pid = json.loads(run("project", "list", "--json", capsys=capsys)[1])[0]["id"]
    assert json.loads(run("project", "list", "--json", capsys=capsys)[1])[0]["platform"] == "roblox"
    z = tmp_path / "juego.zip"
    code, out, err = run("game", "--project", pid, "--no-verify", "--out", z, "--quiet", capsys=capsys)
    assert code == 0 and "Sin verificar" in out, "sin verificar se dice «sin verificar», no «verificado»"
    assert any(n.endswith("tests/run.luau") for n in zipfile.ZipFile(z).namelist())
    code, out, _ = run("project", "show", pid, capsys=capsys)
    assert json.loads(out)["outputs"][0]["name"].endswith("-rojo.zip")
    code, out, _ = run("project", "delete", pid, capsys=capsys)
    assert "backups" in out and json.loads(run("project", "list", "--json", capsys=capsys)[1]) == []


def test_cuestionario_de_plataforma_por_consola(capsys):
    code, out, _ = run("plan", "--platform", "roblox", capsys=capsys)
    assert code == 0 and "roblox_rojo" in out and "verified" in out and "Te toca a vos" in out
    code, out, _ = run("plan", "--platform", "play_store", "--dimension", "hybrid", "--has-account", "no", "--json", capsys=capsys)
    p = json.loads(out)
    assert p["targets"] == ["android_aab"] and any("SDK" in x for x in p["you_do"])
    code, out, err = run("plan", "--platform", "other", "--dimension", "2d", capsys=capsys)
    assert code == 1 and err.strip(), "falta el formato de salida: se pregunta, no se inventa"


# ───────────────────────────────────────────────────────────── datos del usuario: copia, restauración, migración y actualización
def test_copia_y_restauracion_no_pisan_nada_ni_llevan_la_clave(estilo, tmp_path, capsys, monkeypatch):
    run("token", capsys=capsys)                                  # crea la clave de red local
    home = Path(os.environ["KERNEL_HOME"])
    assert (home / "token").is_file()
    for rel in ("cache/miniatura.bin", "logs/server.out", "backups/copia-vieja.zip", "projects/p_x/checkpoints/ckpt_0001.npz"):   # cosas que NO tienen que viajar (hay que ponerlas: sin ellas el control no puede fallar)
        (home / rel).parent.mkdir(parents=True, exist_ok=True)
        (home / rel).write_bytes(b"x" * 64)
    z = tmp_path / "copia.zip"
    code, out, _ = run("backup", "--out", z, capsys=capsys)
    names = zipfile.ZipFile(z).namelist()
    assert code == 0 and "BACKUP.json" in names and any(n.startswith("capsules/") for n in names) and any(n.startswith("datasets/default/") for n in names)
    assert "token" not in names and not any(n.startswith(("cache/", "backups/", "logs/")) or "checkpoints" in n for n in names), "la clave, la caché, los registros y las copias viejas no viajan en la copia"
    assert any(n.startswith("capsules/") for n in names), "y lo que sí importa (los estilos) viaja"
    # restaurar en una instalación NUEVA devuelve los estilos y las referencias
    new_home = tmp_path / "nueva"
    monkeypatch.setenv("KERNEL_HOME", str(new_home))
    code, out, _ = run("restore", z, capsys=capsys)
    assert code == 0 and "Restaurados" in out
    assert [c["id"] for c in json.loads(run("capsule", "list", "--json", capsys=capsys)[1])] == [estilo]
    assert len(json.loads(run("items", "--json", capsys=capsys)[1])) == 2
    # restaurar otra vez NO pisa lo que ya existe
    mark = next((new_home / "capsules").glob("*.json"))
    mark.write_text(mark.read_text(encoding="utf-8").replace('"Estilo CLI"', '"Cambiado a mano"'), encoding="utf-8")
    code, out, _ = run("restore", z, capsys=capsys)
    assert "se conservaron" in out and "Cambiado a mano" in mark.read_text(encoding="utf-8")


def test_restaurar_rechaza_rutas_peligrosas_y_datos_de_una_version_futura(tmp_path, capsys):
    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("BACKUP.json", json.dumps({"kernel": "0", "schema_version": 1}))
        z.writestr("../afuera.txt", "no debe salir de la carpeta de datos")
    code, out, err = run("restore", evil, capsys=capsys)
    assert code == 1 and "ruta no permitida" in err and not (tmp_path / "afuera.txt").exists()
    future = tmp_path / "futuro.zip"
    with zipfile.ZipFile(future, "w") as z:
        z.writestr("BACKUP.json", json.dumps({"kernel": "9", "schema_version": 99}))
    code, out, err = run("restore", future, capsys=capsys)
    assert code == 1 and "más nuevos" in err
    nobackup = tmp_path / "otro.zip"
    with zipfile.ZipFile(nobackup, "w") as z:
        z.writestr("hola.txt", "x")
    assert run("restore", nobackup, capsys=capsys)[0] == 1


def test_migrar_es_idempotente_y_actualizar_sin_git_no_toca_los_datos(estilo, capsys):
    before = sorted(p.name for p in Path(os.environ["KERNEL_HOME"]).iterdir())
    for _ in range(2):
        code, out, _ = run("migrate", capsys=capsys)
        assert code == 0 and "al día" in out
    assert sorted(p.name for p in Path(os.environ["KERNEL_HOME"]).iterdir()) == before


def _git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)


@pytest.mark.skipif(subprocess.run(["git", "--version"], capture_output=True).returncode != 0, reason="no hay git")
def test_actualizar_el_codigo_con_git_hace_copia_trae_lo_nuevo_y_conserva_los_datos(estilo, tmp_path, capsys, monkeypatch):
    origin, work, dev = tmp_path / "origin.git", tmp_path / "work", tmp_path / "dev"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(origin)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(origin), str(work)], check=True, capture_output=True)
    (work / "kernel").mkdir()
    (work / "kernel" / "pyproject.toml").write_text("[project]\nname='x'\n")
    _git(work, "add", "."); _git(work, "commit", "-m", "uno"); _git(work, "push", "origin", "HEAD:main"); _git(work, "branch", "--set-upstream-to=origin/main")
    subprocess.run(["git", "clone", str(origin), str(dev)], check=True, capture_output=True)
    (dev / "nuevo.txt").write_text("lo nuevo")
    _git(dev, "add", "."); _git(dev, "commit", "-m", "dos"); _git(dev, "push", "origin", "HEAD:main")
    monkeypatch.setattr(cli, "_repo_root", lambda: work)
    code, out, _ = run("update", capsys=capsys)
    assert code == 0 and "kernel update --pull" in out and not (work / "nuevo.txt").exists(), "sin --pull no cambia nada"
    (work / "kernel" / "pyproject.toml").write_text("[project]\nname='cambiado'\n")          # cambios locales sin guardar: no se actualiza encima
    code, out, err = run("update", "--pull", capsys=capsys)
    assert code == 1 and "cambios locales" in err and not (work / "nuevo.txt").exists()
    _git(work, "checkout", "--", "kernel/pyproject.toml")
    code, out, err = run("update", "--pull", capsys=capsys)
    assert code == 0, err
    assert (work / "nuevo.txt").read_text() == "lo nuevo" and "Copia previa de tus datos" in out
    bk = Path(next(l for l in out.splitlines() if "Copia previa" in l).split(": ", 1)[1])
    assert bk.is_file() and any(n.startswith("capsules/") for n in zipfile.ZipFile(bk).namelist())
    assert [c["id"] for c in json.loads(run("capsule", "list", "--json", capsys=capsys)[1])] == [estilo], "los datos siguen ahí"
    # historias que se separaron (un cambio local ya guardado + otro nuevo en el remoto): NO se fusiona solo ni se pisa nada
    (work / "mio.txt").write_text("mi cambio local")
    _git(work, "add", "."); _git(work, "commit", "-m", "mio")
    (dev / "otro.txt").write_text("otro cambio remoto")
    _git(dev, "add", "."); _git(dev, "commit", "-m", "tres"); _git(dev, "push", "origin", "HEAD:main")
    head = _git(work, "rev-parse", "HEAD").stdout
    code, out, err = run("update", "--pull", capsys=capsys)
    assert code == 1 and "No se pudo actualizar" in err, (out, err)
    assert _git(work, "rev-parse", "HEAD").stdout == head and not (work / "otro.txt").exists() and _git(work, "log", "--merges", "--oneline").stdout.strip() == "", "no se creó ninguna fusión"
    assert (work / "mio.txt").read_text() == "mi cambio local"


# ───────────────────────────────────────────────────────────── arranque automático
def test_arranque_automatico_genera_el_texto_de_cada_sistema(monkeypatch, capsys):
    import plistlib
    unit = service.systemd_unit(port=8800)
    assert "[Unit]" in unit and "[Service]" in unit and "[Install]" in unit and "WantedBy=default.target" in unit and "kernel_ai.cli serve --port 8800" in unit and "Restart=on-failure" in unit
    assert "--lan" not in unit and "--lan" in service.systemd_unit(lan=True), "el acceso por red local solo si se pide"
    pl = plistlib.loads(service.launchd_plist().encode())
    assert pl["Label"] == service.LABEL and pl["RunAtLoad"] is True and pl["ProgramArguments"][-1] == "serve"
    cmd = service.windows_task_command(port=9000)
    assert cmd[:3] == ["schtasks", "/Create", "/TN"] and "ONLOGON" in cmd and "kernel_ai.cli serve --port 9000" in cmd[cmd.index("/TR") + 1]
    tb = service.termux_boot_script()
    assert tb.startswith("#!/data/data/com.termux") and "termux-wake-lock" in tb and "--daemon" in tb
    for t in ("linux", "macos", "windows", "termux"):
        code, out, _ = run("service", "print", "--target", t, capsys=capsys)
        assert code == 0 and t in out and ("sin probar" in out or "validado" in out), "dice qué verificó y qué no"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert service.command()[1:] == ["serve"], "empaquetado: el ejecutable ya es la CLI"


def test_instalar_el_arranque_automatico_escribe_el_archivo_y_se_puede_quitar(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    code, out, _ = run("service", "install", "--target", "linux", capsys=capsys)
    f = tmp_path / ".config" / "systemd" / "user" / "kernel.service"
    assert code == 0 and f.is_file() and "Para activarlo ahora agregá --enable" in out, "escribir no activa nada"
    verify = subprocess.run(["systemd-analyze", "verify", "--user", str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace") if __import__("shutil").which("systemd-analyze") else None
    if verify is not None:
        assert "kernel.service" not in verify.stderr or "Failed" not in verify.stderr, verify.stderr
    code, out, _ = run("service", "uninstall", "--target", "linux", capsys=capsys)
    assert code == 0 and not f.exists()
    code, out, _ = run("service", "install", "--target", "termux", capsys=capsys)
    if os.name != "nt":                                              # el bit de ejecución no existe en Windows (y Termux es Android)
        assert (tmp_path / ".termux" / "boot" / "kernel-ai").stat().st_mode & 0o111, "el script de Termux:Boot es ejecutable"


# ───────────────────────────────────────────────────────────── segundo plano de verdad
def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _pid_vivo(pid: int) -> bool:
    """¿Existe el proceso? `os.kill(pid, 0)` solo vale en POSIX: en Windows la señal 0 es CTRL_C_EVENT y falla con «parámetro incorrecto»."""
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
    import ctypes
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = ctypes.c_void_p
    h = k32.OpenProcess(0x1000, False, pid)                        # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        code = ctypes.c_ulong()
        return bool(k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))) and code.value == 259      # STILL_ACTIVE
    finally:
        k32.CloseHandle(ctypes.c_void_p(h))


def _cli(*args, env, timeout=90):
    return subprocess.run([sys.executable, "-m", "kernel_ai.cli", *map(str, args)], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def test_modo_segundo_plano_arranca_responde_no_se_duplica_y_se_cierra(tmp_path):
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    port = _free_port()
    info = Path(os.environ["KERNEL_HOME"]) / "server.json"
    try:
        r = _cli("serve", "--daemon", "--port", port, env=env)
        assert r.returncode == 0 and f"127.0.0.1:{port}" in r.stdout, r.stdout + r.stderr
        meta = json.loads(info.read_text())
        assert meta["port"] == port and meta["pid"] != os.getpid()
        assert _pid_vivo(meta["pid"])                                     # el proceso existe y NO es hijo bloqueante de esta prueba
        st = _cli("status", env=env)
        assert st.returncode == 0 and "corriendo" in st.stdout and "no está corriendo" not in st.stdout
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request("GET", "/api/status")
        body = json.loads(c.getresponse().read())
        assert body["app"] == "kernel" and body["lan_active"] is False
        c.request("GET", "/", headers={"Host": "evil.example.com"})
        assert c.getresponse().status == 403
        c.close()
        again = _cli("serve", "--daemon", "--port", port, env=env)
        assert again.returncode == 0 and "ya está corriendo" in again.stdout and json.loads(info.read_text())["pid"] == meta["pid"], "no se arranca una segunda copia"
        stop = _cli("stop", env=env)
        assert stop.returncode == 0 and "se cerró" in stop.stdout, stop.stdout + stop.stderr
        assert not info.exists()
        for _ in range(50):                                               # el proceso termina de salir
            if not _pid_vivo(meta["pid"]):
                break
            time.sleep(0.1)
        assert not _pid_vivo(meta["pid"]), "el proceso sigue vivo después de `kernel stop`"
        after = _cli("status", env=env)
        assert "no está corriendo" in after.stdout
        assert _cli("stop", env=env).stdout.startswith("Kernel no está corriendo")
    finally:
        _cli("stop", env=env)


def test_sin_ordenes_arranca_la_aplicacion_y_abre_el_navegador(tmp_path):
    """Doble clic en el ejecutable = `kernel` sin argumentos: arranca el servidor y abre el navegador. Antes mostraba un error de uso y la ventana se cerraba sola.
    El navegador se simula con la variable BROWSER (el módulo webbrowser corre ese comando con la dirección)."""
    import http.client
    home = Path(os.environ["KERNEL_HOME"])
    home.mkdir(parents=True, exist_ok=True)
    port = _free_port()
    (home / "settings.json").write_text(json.dumps({"port": port}), encoding="utf-8")
    visitas = tmp_path / "visitas.txt"
    falso = tmp_path / "navegador.py"
    falso.write_text("import sys\nopen(sys.argv[1], 'a', encoding='utf-8').write(sys.argv[2] + '\\n')\n", encoding="utf-8")
    # el módulo webbrowser separa BROWSER con shlex (modo POSIX): una ruta de Windows con barras invertidas se rompe, así que van con barras normales y entre comillas
    env = {**os.environ, "PYTHONPATH": str(ROOT), "BROWSER": " ".join(shlex.quote(Path(x).as_posix()) for x in (sys.executable, falso, visitas)) + " %s"}
    p = subprocess.Popen([sys.executable, "-m", "kernel_ai.cli"], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
    try:
        arriba = False
        for _ in range(150):
            try:
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                c.request("GET", "/api/status")
                arriba = c.getresponse().status == 200
                c.close()
            except OSError:
                pass
            if arriba or p.poll() is not None:
                break
            time.sleep(0.2)
        assert arriba, f"`kernel` a secas no arrancó el servidor (salió con {p.poll()})"
        for _ in range(50):
            if visitas.is_file() and visitas.read_text(encoding="utf-8").strip():
                break
            time.sleep(0.1)
        assert visitas.read_text(encoding="utf-8").split() == [f"http://127.0.0.1:{port}/"], "no abrió el navegador en la dirección de la aplicación"
        otra = subprocess.run([sys.executable, "-m", "kernel_ai.cli"], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert otra.returncode == 0 and "ya está corriendo" in otra.stdout, "un segundo doble clic no abre otra copia"
        assert visitas.read_text(encoding="utf-8").split() == [f"http://127.0.0.1:{port}/"] * 2, "pero sí vuelve a mostrar la aplicación en el navegador"
        stop = _cli("stop", env=env)
        assert stop.returncode == 0 and "se cerró" in stop.stdout, stop.stdout + stop.stderr
        assert p.wait(timeout=30) == 0
    finally:
        if p.poll() is None:
            p.kill()
        p.communicate(timeout=10)
        _cli("stop", env=env)


def test_la_salida_va_en_utf8_aunque_la_consola_sea_de_otra_pagina_de_codigos():
    """La consola de Windows suele ser cp1252/cp850: sin esto, imprimir «→» o «✔» tira UnicodeEncodeError y el programa se cae."""
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    code = "from kernel_ai import cli\ncli._utf8_streams()\ncli.say('listo → ✔ ñandú «ok»')"
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, timeout=60)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert r.stdout.decode("utf-8").strip() == "listo → ✔ ñandú «ok»"
    # control negativo: sin la corrección, la misma salida revienta en cp1252 (si no, esta prueba no probaría nada)
    sin = subprocess.run([sys.executable, "-c", "print('listo → ✔')"], cwd=ROOT, env=env, capture_output=True, timeout=60)
    assert sin.returncode != 0 and b"UnicodeEncodeError" in sin.stderr


def test_add_con_ejemplos_enlaces_invalidos_y_sin_nada_que_agregar():
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    r = _cli("add", env=env)
    assert r.returncode != 0 and "--examples" in (r.stdout + r.stderr), "sin nada que agregar tiene que decir cómo se usa"
    r = _cli("add", "--examples", env=env)
    assert r.returncode == 0 and r.stdout.count("←") == 4 and "pixel art" in r.stdout, r.stdout + r.stderr
    r = _cli("add", "--examples", env=env)
    assert r.returncode == 0 and r.stdout.count("ya estaba") == 4, "repetirlo no duplica"
    items = json.loads(_cli("items", "--json", env=env).stdout)
    assert [(i["seq"], i["origin"], i["license"]) for i in items] == [(1, "ejemplo", "CC0"), (2, "ejemplo", "CC0"), (3, "ejemplo", "CC0"), (4, "ejemplo", "CC0")]
    r = _cli("add", "--url", "http://127.0.0.1:1/x.png", "--url", "ftp://x.org/a.png", env=env)             # redes internas y esquemas raros: se rechazan, con motivo y código de error
    assert r.returncode != 0 and "Por seguridad" in r.stderr + r.stdout and "http o https" in r.stderr + r.stdout, r.stdout + r.stderr
    assert len(json.loads(_cli("items", "--json", env=env).stdout)) == 4


# ───────────────────────────────────────────────────────────── juego de Godot por la línea de comandos
def _falso_godot(monkeypatch, tmp_path, *, verifica=True, ejecutable_ok=True):
    """Doble del generador y del motor (la parte real se prueba en test_godot_game.py, test_godot_3d.py y test_server.py::slow)."""
    from kernel_ai.game import godot, godot_project
    llamadas = []

    def export_project(spec, cap, out_dir, *, mode, dimension, quick=False, progress=None, research=None, art_from=None):
        out = Path(out_dir)
        (out / "data").mkdir(parents=True)
        (out / "project.godot").write_text("config_version=5\n")
        (out / "data" / "game.json").write_text(json.dumps({"slug": "falso"}))
        llamadas.append({"mode": mode, "dimension": dimension, "quick": quick})
        return {"title": spec.name, "files": 2, "levels": 4}

    def verify(pd, *, progress=None, levels_arg=None, **kw):
        if not verifica:
            return {"godot": None, "steps": {"godot": {"status": "omitido", "why": "No hay Godot en esta máquina"}}, "ok": None}
        return {"godot": "4.8.falso", "steps": {"import": {"status": "pasó"}, "selftest": {"status": "pasó", "report": {"summary": {"levels": 4, "levels_won": 4}}}}, "ok": True}

    def export(pd, platform, **kw):
        f = Path(pd) / "build" / platform / "falso.bin"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x" * 2_000_000)
        return {"status": "pasó", "bytes": 2_000_000, "seconds": 0.1}

    monkeypatch.setattr(godot_project, "export_project", export_project)
    monkeypatch.setattr(godot_project, "verify", verify)
    monkeypatch.setattr(godot_project, "export", export)
    monkeypatch.setattr(godot_project, "selftest_build", lambda *a, **k: {"status": "pasó" if ejecutable_ok else "falló", "levels": "1"})
    monkeypatch.setattr(godot, "find", lambda: "/falso/godot")
    return llamadas


def test_game_arma_el_proyecto_de_godot_y_cuenta_lo_que_se_verifico(capsys, monkeypatch, tmp_path):
    llamadas = _falso_godot(monkeypatch, tmp_path)
    destino = tmp_path / "salida" / "juego.zip"
    code, out, err = run("game", "--platform", "steam", "--dimension", "3d", "--name", "Mi Isla", "--exports", "linux", "--quick", "--out", destino, "--quiet", capsys=capsys)
    assert code == 0, err
    assert llamadas == [{"mode": "explore3d", "dimension": "3d", "quick": True}]
    assert destino.is_file() and zipfile.ZipFile(destino).testzip() is None
    assert "3D" in out and "El robot ganó 4/4 niveles" in out and "✔ todo bien" in out
    assert "Linux: exportado" in out and "el ejecutable corrió y el robot ganó" in out and "placa de video" in out, "dice lo que NO se probó"
    code, out, err = run("project", "list", "--json", capsys=capsys)
    proyecto = json.loads(out)[0]
    assert proyecto["platform"] == "steam"


def test_game_de_godot_no_inventa_la_dimension_ni_esconde_lo_que_fallo(capsys, monkeypatch, tmp_path):
    _falso_godot(monkeypatch, tmp_path)
    code, out, err = run("game", "--platform", "steam", "--no-verify", capsys=capsys)
    assert code == 1 and "2D, 3D" in err
    code, out, err = run("game", "--platform", "other", "--dimension", "2d", "--no-verify", capsys=capsys)
    assert code == 1 and "--target" in err
    code, out, err = run("game", "--platform", "steam", "--dimension", "2d", "--exports", "xbox", "--no-verify", "--quiet", capsys=capsys)
    assert code == 1 and "formato desconocido" in err
    code, out, err = run("game", "--platform", "steam", "--dimension", "2d", "--no-verify", "--exports", "none", "--quiet", capsys=capsys)
    assert code == 0 and "Sin verificar (pediste --no-verify)" in out, "pedir no verificar no cuenta como verificado"
    _falso_godot(monkeypatch, tmp_path, ejecutable_ok=False)
    code, out, err = run("game", "--platform", "steam", "--dimension", "2d", "--exports", "linux", "--quiet", capsys=capsys)
    assert code == 1 and "NO pasó la prueba" in out, "un ejecutable que no pasa la prueba hace fallar el comando"
    _falso_godot(monkeypatch, tmp_path, verifica=False)
    code, out, err = run("game", "--platform", "play_store", "--dimension", "hybrid", "--exports", "none", "--quiet", capsys=capsys)
    assert code == 0 and "Sin verificar: No hay Godot" in out


def test_game_usa_la_plataforma_y_la_dimension_del_proyecto(capsys, monkeypatch, tmp_path):
    llamadas = _falso_godot(monkeypatch, tmp_path)
    code, out, err = run("project", "new", "Desde proyecto", "--platform", "steam", capsys=capsys)
    pid = out.split("id ")[1].strip()
    code, out, err = run("game", "--project", pid, "--exports", "none", "--quiet", capsys=capsys)
    assert code == 1 and "2D, 3D" in err, "el proyecto no tiene dimensión: no se inventa"
    code, out, err = run("game", "--project", pid, "--dimension", "2d", "--exports", "none", "--quiet", capsys=capsys)
    assert code == 0 and llamadas[-1]["mode"] == "platformer2d"

