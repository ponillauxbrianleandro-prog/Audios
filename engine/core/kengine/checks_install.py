"""Comprobaciones de la instalación en dos fases (engine/bootstrap.sh + kengine/install.py), sin instalar nada real.

El script de instalación de un entorno de la nube solo entra en el caché si termina en ≈5 min, así que bootstrap.sh instala un NÚCLEO en paralelo y deja DIFERIDOS
(cargo) y pasos BLANDOS (whisper) para `engine ensure`. Acá se prueba esa lógica con pasos de mentira (KENGINE_BOOTSTRAP_TEST) en un prefijo temporal:
  · cada paso arranca recién cuando terminaron los que necesita, hay solapamiento real y nunca más de --jobs a la vez;
  · el perfil núcleo no corre lo diferido, anota los pendientes en installed.json y un paso blando que falla no rompe la instalación (con --all sí);
  · un fallo se propaga a los que dependen de ese paso; una segunda corrida no repite nada.
Controles negativos: cada regla se rompe a propósito en una copia del script (mutantes) y la comprobación tiene que detectar el daño.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import env
from .registry import check, ev

BOOT = env.ENGINE / "bootstrap.sh"
LOCK = env.ENGINE / "versions.lock.json"
CLI = env.ENGINE / "bin" / "engine"
# contrato de dependencias que el planificador tiene que respetar: paso -> pasos que deben haber TERMINADO antes de que él arranque
DEPS = {"godot": ["apt"], "ucupaint": ["apt", "blender"], "torch": ["venv"], "whisper": ["venv"], "android": ["apt"], "material-maker": ["apt", "godot", "venv"]}
CORE = ["apt", "godot", "templates", "blender", "ucupaint", "venv", "torch", "roblox", "godot-mcp", "android", "whisper", "material-maker"]

FAKE = r'''
# pasos de mentira: anotan cuándo empiezan y terminan; fallan si su nombre está en FAKE_FAIL (lista separada por comas)
fake() {
  local n="$1" d="$2"
  echo "start $n $(date +%s.%N)" >> "$FAKE_EVENTS"
  sleep "$d"
  echo "end $n $(date +%s.%N)" >> "$FAKE_EVENTS"
  [[ ",${FAKE_FAIL:-}," == *",$n,"* ]] && return 1
  return 0
}
step_apt() { fake apt 0.6; }
step_godot() { fake godot 0.5; }
step_templates() { fake templates 1.0; }
step_blender() { fake blender 0.6; }
step_ucupaint() { fake ucupaint 0.3; }
step_venv() { fake venv 0.6; }
step_torch() { fake torch 0.4; }
step_roblox() { fake roblox 1.2; }
step_cargo() { fake cargo 0.8; }
step_godot_mcp() { fake godot-mcp 0.2; }
step_android() { fake android 0.2; }
step_whisper() { fake whisper 0.4; }
step_material_maker() { fake material-maker 0.3; }
'''


def _scenario(args, *, fail=(), script: Path | str | None = None, root: Path | None = None) -> dict:
    """Corre bootstrap.sh (o una copia mutada) con pasos de mentira en un prefijo temporal y devuelve lo observado."""
    own = root is None
    root = root or Path(tempfile.mkdtemp(prefix="kboot_"))
    (root / "engine").mkdir(exist_ok=True)
    shutil.copy(LOCK, root / "engine" / "versions.lock.json")
    sc = root / "engine" / "bootstrap.sh"
    shutil.copy(script or BOOT, sc)
    (root / "fake.sh").write_text(FAKE)
    home, events = root / "home", root / "events.log"
    n_before = len(events.read_text().splitlines()) if events.exists() else 0
    e = {**os.environ, "KERNEL_ENGINE_HOME": str(home), "KENGINE_BOOTSTRAP_TEST": str(root / "fake.sh"), "FAKE_EVENTS": str(events), "FAKE_FAIL": ",".join(fail)}
    t0 = time.time()
    r = subprocess.run(["bash", str(sc), *args], env=e, capture_output=True, text=True, timeout=120)
    wall = time.time() - t0
    ev_lines = events.read_text().splitlines()[n_before:] if events.exists() else []
    steps: dict[str, dict] = {}
    for line in ev_lines:
        kind, name, ts = line.split()
        steps.setdefault(name, {})[kind] = float(ts)
    state = None
    if (home / "installed.json").exists():
        state = json.loads((home / "installed.json").read_text())
    marks = sorted(p.name.split(".")[0] for p in (home / "installed.d").glob("*")) if (home / "installed.d").exists() else []
    log = (home / "logs" / "bootstrap.log").read_text() if (home / "logs" / "bootstrap.log").exists() else ""
    out = {"rc": r.returncode, "steps": steps, "state": state, "markers": marks, "log": log, "wall": wall, "root": root, "stderr": r.stderr}
    if own:
        shutil.rmtree(root, ignore_errors=True)
    return out


def _max_concurrency(steps: dict) -> int:
    pts = [(s["start"], 1) for s in steps.values() if "start" in s] + [(s["end"], -1) for s in steps.values() if "end" in s]
    cur = best = 0
    for _, d in sorted(pts, key=lambda p: (p[0], p[1])):       # a igual instante, primero cierra (-1) y después abre (+1)
        cur += d
        best = max(best, cur)
    return best


def _order_problems(steps: dict) -> list[str]:
    bad = []
    for step, deps in DEPS.items():
        if step not in steps:
            continue
        for d in deps:
            if d in steps and steps[step]["start"] < steps[d]["end"]:
                bad.append(f"{step} arrancó {steps[d]['end'] - steps[step]['start']:.2f} s antes de que terminara {d}")
    return bad


def _core_problems(script=None) -> list[str]:
    """Perfil núcleo con whisper fallando: dependencias, paralelismo, diferidos sin correr, pendientes anotados, fallo blando tolerado."""
    r = _scenario([], fail=("whisper",), script=script)
    p = _order_problems(r["steps"])
    if r["rc"] != 0:
        p.append(f"el núcleo con un paso blando caído tendría que salir 0 y salió {r['rc']}")
    if "cargo" in r["steps"]:
        p.append("el perfil núcleo corrió cargo (diferido)")
    ran = [s for s in CORE if s in r["steps"]]
    if len(ran) != len(CORE):
        p.append(f"no corrieron todos los pasos del núcleo: faltan {sorted(set(CORE) - set(ran))}")
    conc = _max_concurrency(r["steps"])
    if not 2 <= conc <= 4:
        p.append(f"concurrencia máxima {conc} (se esperaba entre 2 y 4 con --jobs 4)")
    pend = (r["state"] or {}).get("pending")
    if pend != ["cargo", "whisper"]:
        p.append(f"installed.json.pending = {pend} (se esperaba ['cargo', 'whisper'])")
    if "whisper" in r["markers"]:
        p.append("whisper dejó marca aunque falló")
    if "apt" not in r["markers"] or "godot" not in r["markers"]:
        p.append("los pasos que anduvieron no dejaron marca")
    return p


def _all_profile_problems(script=None) -> list[str]:
    """--all: cargo corre y un paso blando caído deja de ser tolerado (sale 1 y no registra la instalación)."""
    r = _scenario(["--all"], fail=("whisper",), script=script)
    p = []
    if r["rc"] != 1:
        p.append(f"--all con whisper caído tendría que salir 1 y salió {r['rc']}")
    if "cargo" not in r["steps"]:
        p.append("--all no corrió cargo")
    if r["state"] is not None:
        p.append("registró installed.json con un paso obligatorio caído")
    return p


def _after_problems(script=None) -> list[str]:
    """`cargo` (compilar) va DESPUÉS de `roblox` (binarios de la rama) pero no depende de que ande: si `roblox` falla, `cargo` corre igual y compila lo que falte; y si `roblox` anda,
    `cargo` no arranca a la vez (compilaría lo que `roblox` está por dejar listo)."""
    r = _scenario(["--all", "--jobs", "8"], fail=("roblox",), script=script)
    p = []
    st = r["steps"]
    if r["rc"] != 0:
        p.append(f"con `roblox` caído (es opcional) la corrida tendría que salir 0 y salió {r['rc']}")
    if "cargo" not in st:
        p.append("con `roblox` caído `cargo` no corrió: se perdió el respaldo que compila las herramientas")
    elif "roblox" in st and st["cargo"]["start"] < st["roblox"]["end"]:
        p.append(f"cargo arrancó {st['roblox']['end'] - st['cargo']['start']:.2f} s antes de que terminara roblox")
    ok = _scenario(["--all", "--jobs", "8"], script=script)["steps"]
    if "cargo" in ok and "roblox" in ok and ok["cargo"]["start"] < ok["roblox"]["end"]:
        p.append("sin fallos, cargo arrancó antes de que terminara roblox")
    return p


def _dep_failure_problems(script=None) -> list[str]:
    """Si cae venv, no se intenta lo que depende de él (torch, whisper, material-maker) y la corrida falla."""
    r = _scenario([], fail=("venv",), script=script)
    p = []
    for s in ("torch", "whisper", "material-maker"):
        if s in r["steps"]:
            p.append(f"{s} corrió aunque venv había fallado")
    if r["rc"] != 1:
        p.append(f"con venv caído tendría que salir 1 y salió {r['rc']}")
    if "no se intenta: falló venv" not in r["log"]:
        p.append("el log no explica por qué no se intentó lo que dependía de venv")
    return p


def _serial_problems(script=None) -> list[str]:
    r = _scenario(["--jobs", "1"], script=script)
    p = []
    conc = _max_concurrency(r["steps"])
    if conc != 1:
        p.append(f"con --jobs 1 hubo {conc} pasos a la vez")
    if r["rc"] != 0 or (r["state"] or {}).get("pending") != ["cargo"]:
        p.append(f"corrida limpia en serie: rc={r['rc']} pending={(r['state'] or {}).get('pending')} (se esperaba 0 y ['cargo'])")
    return p


def _idempotence_problems() -> list[str]:
    """Segunda corrida: no repite nada. Después --all: corre solo cargo y el estado queda completo (pending vacío)."""
    root = Path(tempfile.mkdtemp(prefix="kboot_"))
    try:
        a = _scenario([], root=root)
        b = _scenario([], root=root)
        c = _scenario(["--all"], root=root)
        p = []
        if a["rc"] != 0 or b["rc"] != 0 or c["rc"] != 0:
            p.append(f"códigos de salida {a['rc']}/{b['rc']}/{c['rc']} (se esperaba 0/0/0)")
        if b["steps"]:
            p.append(f"la segunda corrida repitió {sorted(b['steps'])}")
        if "ya hecho" not in b["log"]:
            p.append("la segunda corrida no dijo «ya hecho»")
        if sorted(c["steps"]) != ["cargo"]:
            p.append(f"--all después del núcleo tendría que correr solo cargo y corrió {sorted(c['steps'])}")
        if (c["state"] or {}).get("pending") != []:
            p.append(f"pending tras --all = {(c['state'] or {}).get('pending')} (se esperaba [])")
        return p
    finally:
        shutil.rmtree(root, ignore_errors=True)


@check("engine-bootstrap", "planificador: dependencias, paralelismo, perfil núcleo/--all, fallos y repetición (pasos de mentira)")
def _bootstrap_scheduler():
    t0 = time.time()
    probs = {"núcleo": _core_problems(), "--all": _all_profile_problems(), "fallo de dependencia": _dep_failure_problems(),
             "--jobs 1": _serial_problems(), "repetición": _idempotence_problems(), "cargo después de roblox": _after_problems()}
    bad = {k: v for k, v in probs.items() if v}
    evd = ev("engine-bootstrap") / "scheduler.json"
    evd.write_text(json.dumps({"escenarios": {k: ("OK" if not v else v) for k, v in probs.items()}, "segundos": round(time.time() - t0, 1)}, ensure_ascii=False, indent=1) + "\n")
    return not bad, ("6 escenarios sin problemas (dependencias respetadas, solapamiento real, núcleo sin cargo, pendientes anotados, fallo blando tolerado solo en el núcleo, "
                     "fallo propagado, sin repetir, cargo después de roblox y sin depender de que ande)" if not bad else f"PROBLEMAS: {bad}"), [evd]


# mutantes: (nombre, texto exacto a reemplazar, reemplazo, escenario que tiene que delatarlo)
MUTANTS = [
    ("ignora las dependencias", "*) blocked=1 ;;", "*) ;;", "núcleo"),
    ("un paso blando caído rompe la instalación", 'soft_ok() { [[ $ALL -eq 0 && -z "$ONLY" ]] && in_list "$1" "${SOFT[*]}"; }', "soft_ok() { false; }", "núcleo"),
    ("el núcleo corre lo diferido", 'if in_list "$s" "${DEFERRED[*]}" && [[ $ALL -eq 0', 'if false && [[ $ALL -eq 0', "núcleo"),
    ("no anota los pendientes", '[[ -f "$(marker "$s" "${SECTION[$s]}")" ]] || pend+=("$s")', "true", "núcleo"),
    ("--all tolera un paso blando caído", "soft_ok() { [[ $ALL -eq 0 && -z \"$ONLY\" ]] &&", "soft_ok() { ", "--all"),
    ("el fallo no se propaga a los dependientes", 'fail) baddep="$d" ;;', "fail) ;;", "fallo de dependencia"),
    ("ignora --jobs", "(( running >= JOBS )) && continue", "true", "--jobs 1"),
    ("repite lo ya hecho", 'if done_already "$m"; then', "if false; then", "repetición"),
    ("cargo no espera a roblox", '[[ "${ST[$d]:-skip}" =~ ^(ok|skip|deferred|fail)$ ]] || blocked=1', "true", "cargo después de roblox"),
    ("cargo depende de que roblox ande", 'declare -A DEPS=([godot]="apt"', 'declare -A DEPS=([cargo]="roblox" [godot]="apt"', "cargo después de roblox"),
]
_SCEN = {"núcleo": _core_problems, "--all": _all_profile_problems, "fallo de dependencia": _dep_failure_problems, "--jobs 1": _serial_problems, "cargo después de roblox": _after_problems}


@check("engine-bootstrap", "controles negativos: 10 mutantes del script (cada regla rota a propósito) tienen que ser detectados", quick=False)
def _bootstrap_mutants():
    src = BOOT.read_text(encoding="utf-8")
    tmp = Path(tempfile.mkdtemp(prefix="kmut_"))
    res, missed = {}, []
    try:
        for i, (name, old, new, scen) in enumerate(MUTANTS):
            if src.count(old) != 1:
                return False, f"el mutante «{name}» ya no aplica: el texto a romper aparece {src.count(old)} veces en bootstrap.sh (actualizá la lista MUTANTS)", []
            m = tmp / f"mutante{i}.sh"
            m.write_text(src.replace(old, new, 1), encoding="utf-8")
            if scen == "repetición":                            # este escenario usa tres corridas con el mismo prefijo
                root = Path(tempfile.mkdtemp(prefix="kboot_"))
                try:
                    a, b = _scenario([], root=root, script=m), _scenario([], root=root, script=m)
                    probs = ["repitió"] if b["steps"] else []
                finally:
                    shutil.rmtree(root, ignore_errors=True)
            else:
                probs = _SCEN[scen](script=m)
            res[name] = {"escenario": scen, "detectado": bool(probs), "problemas": probs[:3]}
            if not probs:
                missed.append(name)
        # control positivo del propio control: el script sin mutar no da problemas en los mismos escenarios
        clean = {k: f() for k, f in _SCEN.items()}
        dirty = {k: v for k, v in clean.items() if v}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    evd = ev("engine-bootstrap") / "mutants.json"
    evd.write_text(json.dumps({"mutantes": res, "sin_mutar": {k: ("OK" if not v else v) for k, v in clean.items()}}, ensure_ascii=False, indent=1) + "\n")
    ok = not missed and not dirty
    return ok, (f"{len(MUTANTS)} mutantes detectados y el script real limpio en los {len(_SCEN)} escenarios" if ok else f"NO detectados: {missed}; script real con problemas: {dirty}"), [evd]


def _py(home: Path, code: str, *argv: str, extra_env: dict | None = None, timeout: int = 120) -> dict:
    r = subprocess.run([sys.executable, "-c", code, str(env.ENGINE / "core"), *argv], capture_output=True, text=True, timeout=timeout,
                       env={**os.environ, "KERNEL_ENGINE_HOME": str(home), "KENGINE_NO_REEXEC": "1", **(extra_env or {})})
    if r.returncode != 0:
        raise RuntimeError(f"subproceso falló ({r.returncode}): {r.stderr[-600:]}")
    return json.loads(r.stdout.strip().splitlines()[-1])


_LIB_CODE = r'''
import json, os, sys, subprocess, threading, time, fcntl
sys.path.insert(0, sys.argv[1])
from kengine import env, install
home, out = env.HOME, {}
h = install.lock_hash()
def put(d): (home / "installed.json").write_text(json.dumps(d))
def snap(): return [install.core_ready(), install.up_to_date(), install.pending()]
out["vacío"] = snap()
put({"lock_hash": h, "pending": ["cargo"]}); out["pendiente"] = snap()
(home / "installed.d").mkdir(parents=True, exist_ok=True)
_mk = subprocess.check_output(["bash", str(install.BOOT), "--marker", "cargo"], text=True).strip()
open(_mk, "w").close(); out["pendiente pero con marca"] = snap(); os.remove(_mk)
put({"lock_hash": h, "pending": []}); out["completo"] = snap()
put({"lock_hash": h}); out["vieja sin pending"] = snap()
put({"lock_hash": "0000000000000000", "pending": []}); out["lock distinto"] = snap()[:2]
(home / "installed.json").write_text("{no es json"); out["corrupto"] = snap()[:2]
(home / "installed.d").mkdir(parents=True, exist_ok=True)
mk = lambda step: subprocess.check_output(["bash", str(install.BOOT), "--marker", step], text=True).strip()
out["marca ausente"] = install.step_done("cargo")
os.environ["KENGINE_NO_AUTOINSTALL"] = "1"
try:
    install.ensure_step("cargo", echo=lambda m: None); out["sin marca y sin autoinstalar"] = "NO falló"
except install.InstallError as e:
    out["sin marca y sin autoinstalar"] = "engine ensure" in str(e)
open(mk("cargo"), "w").close()
out["marca presente"] = install.step_done("cargo")
t0 = time.time(); install.ensure_step("cargo", echo=lambda m: None); out["ensure con marca (s)"] = round(time.time() - t0, 2)
os.remove(mk("cargo"))
# otra instalación en curso (flock en otro descriptor): se la espera y, al terminar con la marca puesta, ensure_step vuelve
lockpath = home / "bootstrap.lock"
def hold(secs, then_mark):
    fh = open(lockpath, "a+"); fcntl.flock(fh, fcntl.LOCK_EX)
    time.sleep(secs)
    if then_mark: open(mk("whisper"), "w").close()
    fcntl.flock(fh, fcntl.LOCK_UN); fh.close()
th = threading.Thread(target=hold, args=(1.6, True)); th.start(); time.sleep(0.3)
out["corriendo"] = install.install_running()
t0 = time.time(); install.ensure_step("whisper", timeout=30, echo=lambda m: None); out["espera a la instalación (s)"] = round(time.time() - t0, 1); th.join()
out["libre después"] = install.install_running()
os.remove(mk("whisper"))
th = threading.Thread(target=hold, args=(4.5, False)); th.start(); time.sleep(0.3)
try:
    install.ensure_step("whisper", timeout=1, echo=lambda m: None); out["tiempo agotado"] = "NO falló"
except install.InstallError as e:
    out["tiempo agotado"] = "no terminó" in str(e)
th.join()
print(json.dumps(out, ensure_ascii=False))
'''


@check("engine-bootstrap", "install.py: estado (núcleo listo / pendientes), marcas y «instalar al usarlo» con espera y tiempo máximo")
def _install_lib():
    home = Path(tempfile.mkdtemp(prefix="kinst_"))
    try:
        o = _py(home, _LIB_CODE)
    finally:
        shutil.rmtree(home, ignore_errors=True)
    exp = {"vacío": [False, False, []], "pendiente": [True, False, ["cargo"]], "pendiente pero con marca": [True, True, []], "completo": [True, True, []], "vieja sin pending": [True, True, []],
           "lock distinto": [False, False], "corrupto": [False, False], "marca ausente": False, "sin marca y sin autoinstalar": True, "marca presente": True,
           "corriendo": True, "libre después": False, "tiempo agotado": True}
    bad = {k: (o.get(k), v) for k, v in exp.items() if o.get(k) != v}
    if o.get("ensure con marca (s)", 99) > 3:
        bad["ensure con marca (s)"] = (o.get("ensure con marca (s)"), "≤ 3")
    w = o.get("espera a la instalación (s)", 0)
    if not 1.0 <= w <= 6:
        bad["espera a la instalación (s)"] = (w, "entre 1 y 6")
    evd = ev("engine-bootstrap") / "install_lib.json"
    evd.write_text(json.dumps({"observado": o, "esperado": exp, "diferencias": bad}, ensure_ascii=False, indent=1) + "\n")
    return not bad, ("estado, marcas y espera verificados (tabla de verdad completa, incluida la instalación vieja sin «pending», el JSON corrupto y el tiempo agotado)"
                     if not bad else f"DIFERENCIAS (obtenido, esperado): {bad}"), [evd]


@check("engine-bootstrap", "CLI: `engine status` muestra núcleo/pendientes y `engine ensure` completa lo diferido con bootstrap.sh --all")
def _cli_wiring():
    root = Path(tempfile.mkdtemp(prefix="kcli_"))
    try:
        home = root / "home"
        home.mkdir()
        (root / "fake.sh").write_text(FAKE)
        lockh = json.dumps({"lock_hash": hashlib.sha256(LOCK.read_bytes()).hexdigest()[:16], "pending": ["cargo", "whisper"]})
        (home / "installed.json").write_text(lockh)
        base = {**os.environ, "KERNEL_ENGINE_HOME": str(home), "KENGINE_NO_REEXEC": "1", "KENGINE_BOOTSTRAP_TEST": str(root / "fake.sh"), "FAKE_EVENTS": str(root / "events.log")}
        s1 = subprocess.run([sys.executable, str(CLI), "status"], capture_output=True, text=True, env=base, timeout=120)
        st1 = json.loads(s1.stdout)
        e = subprocess.run([sys.executable, str(CLI), "ensure"], capture_output=True, text=True, env=base, timeout=120)
        s2 = subprocess.run([sys.executable, str(CLI), "status"], capture_output=True, text=True, env=base, timeout=120)
        st2 = json.loads(s2.stdout)
        ran = sorted({line.split()[1] for line in (root / "events.log").read_text().splitlines()}) if (root / "events.log").exists() else []
        bad = []
        if not (st1["core_ready"] is True and st1["up_to_date"] is False and st1["pending"] == ["cargo", "whisper"]):
            bad.append(f"status con pendientes: {({k: st1.get(k) for k in ('core_ready', 'up_to_date', 'pending')})}")
        if "núcleo está listo" not in s1.stderr or "cargo, whisper" not in s1.stderr:
            bad.append(f"status no avisa qué sigue pendiente (stderr: {s1.stderr[-200:]!r})")
        if e.returncode != 0:
            bad.append(f"ensure salió {e.returncode}: {e.stderr[-300:]}")
        if "cargo" not in ran or "whisper" not in ran:
            bad.append(f"ensure no completó lo pendiente con --all (corrió {ran})")
        if not (st2["up_to_date"] is True and st2["pending"] == []):
            bad.append(f"status tras ensure: up_to_date={st2['up_to_date']} pending={st2['pending']}")
        # ensure --background (lo que corre el hook de inicio de sesión): con el núcleo listo avisa qué sigue y lo completa solo; sin núcleo no dice que esté listo (control negativo)
        for nombre, con_nucleo in (("home2", True), ("home3", False)):
            h = root / nombre
            h.mkdir()
            if con_nucleo:
                (h / "installed.json").write_text(lockh)
            e2 = {**base, "KERNEL_ENGINE_HOME": str(h), "FAKE_EVENTS": str(root / f"events_{nombre}.log")}
            b = subprocess.run([sys.executable, str(CLI), "ensure", "--background"], capture_output=True, text=True, env=e2, timeout=120)
            dice_listo = "núcleo está listo" in b.stdout
            if b.returncode != 0:
                bad.append(f"ensure --background ({nombre}) salió {b.returncode}: {b.stderr[-200:]}")
            if con_nucleo and not (dice_listo and "cargo, whisper" in b.stdout):
                bad.append(f"ensure --background con el núcleo listo no avisa qué sigue (stdout: {b.stdout[-240:]!r})")
            if not con_nucleo and (dice_listo or "instalación iniciada" not in b.stdout):
                bad.append(f"ensure --background sin núcleo dice que está listo o no avisa que empezó (stdout: {b.stdout[-240:]!r})")
            fin = None
            for _ in range(90):
                st3 = json.loads(subprocess.run([sys.executable, str(CLI), "status"], capture_output=True, text=True, env=e2, timeout=120).stdout)
                if st3["up_to_date"] and not st3["install_running"]:
                    fin = st3
                    break
                time.sleep(1.0)
            if fin is None:
                bad.append(f"ensure --background ({nombre}) no dejó el motor al día en 90 s")
            # el log no repite líneas: el proceso en segundo plano no vuelca su salida sobre el mismo archivo en el que ya escribe log()
            log = h / "logs" / "bootstrap.log"
            marcas = [l for l in (log.read_text(errors="replace").splitlines() if log.exists() else []) if "✔" in l]
            if not marcas or len(marcas) != len(set(marcas)):
                bad.append(f"ensure --background ({nombre}): el log tiene {len(marcas)} líneas «✔» y {len(set(marcas))} distintas (¿duplicadas?)")
        return not bad, ("status informa núcleo/pendientes; ensure completa cargo y whisper (pasos de mentira) y deja up_to_date=true; ensure --background avisa qué sigue (y no dice «listo» sin núcleo) y termina solo" if not bad else "PROBLEMAS: " + "; ".join(bad)), []
    finally:
        shutil.rmtree(root, ignore_errors=True)
