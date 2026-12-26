"""`godot_project._run`: al vencer el plazo se detiene el GRUPO de procesos, no solo el envoltorio.

Importa porque delante de Godot suele ir `xvfb-run`, que lanza un servidor Xvfb aparte: matar solo al envoltorio lo dejaba huérfano para siempre."""
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from kernel_ai.game import godot_project

pytestmark = pytest.mark.skipif(os.name != "posix", reason="grupos de procesos POSIX")

# «Envoltorio» que lanza un nieto de larga vida (como xvfb-run lanza a Xvfb) y anota su pid.
_ENVOLTORIO = "import subprocess, sys, time; g = subprocess.Popen(['sleep', '60']); open(sys.argv[1], 'w').write(str(g.pid)); time.sleep(60)"


def _vivo(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"      # un zombi ya está muerto
    except OSError:
        return True


def _esperar_muerte(pid: int, maximo: float = 5.0) -> bool:
    t0 = time.time()
    while _vivo(pid) and time.time() - t0 < maximo:
        time.sleep(0.1)
    return not _vivo(pid)


def _pid_del_nieto(marca: Path) -> int:
    for _ in range(50):
        if marca.exists() and marca.read_text().strip():
            return int(marca.read_text())
        time.sleep(0.1)
    raise AssertionError("el envoltorio no llegó a lanzar al nieto")


def test_plazo_vencido_detiene_tambien_al_nieto(tmp_path):
    marca = tmp_path / "nieto.pid"
    r = godot_project._run([sys.executable, "-c", _ENVOLTORIO, str(marca)], tmp_path, 2)
    assert r["timeout"] is True and r["rc"] is None and r["err"] == "timeout"
    assert _esperar_muerte(_pid_del_nieto(marca)), "el nieto sigue vivo: solo se mató al envoltorio"


def test_control_negativo_subprocess_run_deja_al_nieto_vivo(tmp_path):
    """Sin esto la prueba de arriba no probaría nada: el método anterior (subprocess.run con plazo) SÍ deja al nieto vivo."""
    marca = tmp_path / "nieto.pid"
    with pytest.raises(subprocess.TimeoutExpired):
        subprocess.run([sys.executable, "-c", _ENVOLTORIO, str(marca)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=2)
    pid = _pid_del_nieto(marca)
    try:
        assert _vivo(pid), "la medición no distingue: el método anterior ya no deja al nieto vivo"
    finally:
        os.kill(pid, signal.SIGKILL)                   # se limpia lo que dejó la propia demostración
        _esperar_muerte(pid)


def test_salida_normal_devuelve_rc_y_salidas(tmp_path):
    r = godot_project._run([sys.executable, "-c", "import sys; print('hola'); print('chau', file=sys.stderr); sys.exit(3)"], tmp_path, 30)
    assert (r["rc"], r["out"].strip(), r["err"].strip(), r["timeout"]) == (3, "hola", "chau", False)


def test_la_salida_parcial_se_conserva_al_vencer_el_plazo(tmp_path):
    r = godot_project._run([sys.executable, "-u", "-c", "import time; print('antes', flush=True); time.sleep(60)"], tmp_path, 2)
    assert r["timeout"] is True and "antes" in r["out"]


def _xvfb_vivos(marca: str) -> list[int]:
    pids = []
    for e in os.scandir("/proc"):
        if e.name.isdigit():
            try:
                argv = Path(e.path, "cmdline").read_bytes().split(b"\0")
            except OSError:
                continue
            if argv and Path(argv[0].decode(errors="replace")).name == "Xvfb" and any(marca.encode() in a for a in argv):
                pids.append(int(e.name))
    return pids


def _candados_muertos() -> set[str]:
    muertos = set()
    for lock in Path("/tmp").glob(".X*-lock"):
        try:
            if not _vivo(int(lock.read_text().strip())):          # un zombi (Xvfb matado y todavía sin recoger) cuenta como muerto
                muertos.add(lock.name)
        except (OSError, ValueError):
            pass
    return muertos


@pytest.mark.skipif(not shutil.which("xvfb-run"), reason="hace falta xvfb-run")
def test_con_xvfb_run_no_queda_servidor_ni_candado(tmp_path):
    """El caso real que motivó el cambio: plazo vencido con `xvfb-run` delante. Ni servidor Xvfb huérfano ni candado /tmp/.X<n>-lock de un servidor muerto."""
    marca = "313x207x24"
    antes, dirs_antes = _candados_muertos(), set(Path("/tmp").glob("xvfb-run.*"))
    r = godot_project._run(["xvfb-run", "-a", "-s", f"-screen 0 {marca}", "sleep", "60"], tmp_path, 2)
    assert r["timeout"] is True
    t0 = time.time()
    while _xvfb_vivos(marca) and time.time() - t0 < 6:
        time.sleep(0.2)
    assert _xvfb_vivos(marca) == [], "quedó un servidor Xvfb huérfano"
    assert _candados_muertos() - antes == set(), "quedó el candado de un servidor muerto (se lo mató con SIGKILL sin dejarlo cerrar)"
    assert set(Path("/tmp").glob("xvfb-run.*")) - dirs_antes == set(), "quedó la carpeta temporal de xvfb-run"
