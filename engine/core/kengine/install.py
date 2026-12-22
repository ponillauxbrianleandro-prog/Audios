"""Estado de la instalación del motor y «instalar al usarlo» para los pasos diferidos (cargo, whisper) y los de respaldo (roblox).

Lo que `engine/bootstrap.sh` deja en $KERNEL_ENGINE_HOME:
  installed.json                         {lock_hash, finished, prefix, pending: [pasos diferidos o blandos sin hacer]}  → núcleo registrado
  installed.d/<paso>.<hash de su sección>  marca de cada paso hecho (la ruta exacta la calcula `bootstrap.sh --marker PASO`: una sola fuente de verdad)
  bootstrap.lock                         flock mientras una instalación corre

Por qué hay «pendientes»: el script de instalación de un entorno de la nube solo entra en el caché si termina en ≈5 min, así que el perfil por defecto de bootstrap.sh es el
núcleo y lo demás (el modelo de voz si la red de esa fase no llega; compilar rojo/lune/stylua/selene solo si no se pudieron extraer los que vienen ya compilados en la rama) lo completa
`engine ensure` ya dentro de la sesión. Quien necesita un
paso diferido llama a `ensure_step(paso)`: espera la instalación en curso o la hace en primer plano, con los mismos SHA-256 fijados.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from . import env

BOOT = env.ENGINE / "bootstrap.sh"
LOCK = env.ENGINE / "versions.lock.json"
STATE = env.HOME / "installed.json"
LOG = env.HOME / "logs" / "bootstrap.log"
CARGO_TOOLS = ("rojo", "lune", "stylua", "selene")      # los deja el paso `roblox` (binarios de la rama, en el núcleo) o, de respaldo, el diferido `cargo` (los compila)


class InstallError(RuntimeError):
    pass


def lock_hash() -> str | None:
    return hashlib.sha256(LOCK.read_bytes()).hexdigest()[:16] if LOCK.exists() else None


def state() -> dict | None:
    try:
        d = json.loads(STATE.read_text())
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def core_ready() -> bool:
    """El núcleo (todo lo que entra en el caché del entorno) está instalado con el lock actual."""
    want, st = lock_hash(), state()
    return bool(want and st and st.get("lock_hash") == want)


def pending() -> list[str]:
    """Pasos diferidos o blandos que faltan. `installed.json` solo se reescribe cuando una corrida termina bien, así que la lista que guarda puede estar vieja
    (p. ej. cargo terminó pero whisper falló): las marcas de los pasos son la verdad y se consultan solo cuando la lista no está vacía (el caso común sigue siendo instantáneo)."""
    st = state()
    listed = [str(p) for p in st.get("pending", [])] if st else []
    return [p for p in listed if not step_done(p)]


def up_to_date() -> bool:
    """Núcleo con el lock actual y ningún paso diferido o blando pendiente."""
    return core_ready() and not pending()


def install_running() -> bool:
    """True si un bootstrap.sh tiene tomado el cerrojo de instalación (flock sobre $HOME/bootstrap.lock)."""
    path = env.HOME / "bootstrap.lock"
    if not path.exists():
        return False
    with open(path, "a+") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
        fcntl.flock(fh, fcntl.LOCK_UN)
    return False


def last_log_line() -> str:
    try:
        lines = LOG.read_text(errors="replace").splitlines()
        return lines[-1] if lines else ""
    except OSError:
        return ""


def _bootstrap_env() -> dict:
    return {**os.environ, "KERNEL_ENGINE_HOME": str(env.HOME)}


def step_done(step: str) -> bool:
    """¿Tiene el paso su marca con el hash actual de su sección del lock?"""
    r = subprocess.run(["bash", str(BOOT), "--marker", step], capture_output=True, text=True, env=_bootstrap_env())
    return r.returncode == 0 and bool(r.stdout.strip()) and Path(r.stdout.strip()).is_file()


def wait_install(timeout: float, echo=None, poll: float = 2.0) -> bool:
    """Espera a que termine la instalación en curso (False si se agotó el tiempo). `echo(línea)` muestra el avance cuando cambia."""
    t0, last = time.time(), None
    while install_running():
        if time.time() - t0 > timeout:
            return False
        line = last_log_line()
        if echo and line != last:
            echo(line)
            last = line
        time.sleep(poll)
    return True


def run_bootstrap(args: list[str], *, background: bool = False) -> int:
    """Lanza bootstrap.sh. En primer plano devuelve su código de salida; en segundo plano lo suelta (nohup, sesión propia) y devuelve 0."""
    cmd = ["bash", str(BOOT), *args]
    if background:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        # El log() del script ya escribe cada línea en LOG (y la repite por stderr): si el proceso también redirigiera su salida a LOG, cada línea quedaría DOS veces.
        # Lo que salga por stdout/stderr (p. ej. los errores de curl) va a bootstrap.out.
        subprocess.Popen(["nohup", *cmd], stdout=open(LOG.with_name("bootstrap.out"), "ab"), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True, env=_bootstrap_env())
        return 0
    return subprocess.call(cmd, stdout=sys.stderr, env=_bootstrap_env())      # los mensajes del bootstrap van a stderr: stdout queda libre para JSON


def ensure_step(step: str, *, timeout: int = 3600, echo=None) -> None:
    """Deja hecho un paso (normalmente uno diferido: cargo, whisper) antes de usarlo.

    Si ya está hecho, vuelve al instante. Si hay una instalación en curso, la espera. Si no, lo instala en primer plano con `bootstrap.sh --only PASO,finalize`
    (mismos SHA-256 fijados; `finalize` deja `installed.json` al día). Lanza InstallError si no se pudo. KENGINE_NO_AUTOINSTALL=1 lo desactiva (solo espera)."""
    say = echo or (lambda m: print(m, file=sys.stderr, flush=True))
    for _ in range(3):                                   # otra instalación puede arrancar justo entre la consulta y el lanzamiento
        if step_done(step):
            return
        if install_running():
            say(f"engine: hay una instalación en curso y hace falta «{step}»; espero. Avance: {last_log_line()}")
            if not wait_install(timeout, echo=lambda l: say(f"engine: {l}"), poll=1.0):
                raise InstallError(f"la instalación en curso no terminó en {timeout} s (log: {LOG})")
            continue
        if os.environ.get("KENGINE_NO_AUTOINSTALL"):
            raise InstallError(f"falta el paso «{step}» del motor y KENGINE_NO_AUTOINSTALL está activo: corré `engine ensure --wait`")
        say(f"engine: instalando «{step}» ahora (queda en {env.HOME}; `engine ensure` completa el resto)")
        rc = run_bootstrap(["--only", f"{step},finalize"])
        if rc != 0 and not step_done(step):
            raise InstallError(f"no se pudo instalar «{step}» (bootstrap.sh salió con {rc}; log: {LOG})")
    if not step_done(step):
        raise InstallError(f"«{step}» sigue sin instalarse (log: {LOG})")
