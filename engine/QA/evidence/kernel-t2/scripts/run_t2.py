"""T2 completo y reproducible, con el CLI real de Kernel: dos referencias abiertas elegidas al azar (una es el estilo a aprender y la otra el CONTROL),
aprender cada estilo, repintar cada referencia con los dos estilos, pintar el mismo sujeto nuevo con los dos y medir si cada pintura se parece más a SU estilo."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

SP = Path("/tmp/claude-0/s/066029360061/scratchpad/t2")
OUT = SP / "final"
HOME = SP / "final_home"
PY = "/opt/kernel-engine/venv/bin/python"
sys.path.insert(0, "/home/user/Audios/kernel")
env = {**os.environ, "KERNEL_HOME": str(HOME), "PYTHONPATH": "/home/user/Audios/kernel"}


def cli(*args, check=True):
    r = subprocess.run(["nice", "-n", "5", PY, "-m", "kernel_ai.cli", *args], env=env, capture_output=True, text=True, cwd="/home/user/Audios/kernel")
    if check and r.returncode != 0:
        raise SystemExit(f"falló: {args}\n{r.stdout}\n{r.stderr}")
    return r.stdout


def main():
    if HOME.exists():
        shutil.rmtree(HOME)
    OUT.mkdir(parents=True, exist_ok=True)
    refs = {
        "A": {"file": SP / "ref/ref_random.jpg", "meta": SP / "ref/ref_random.json", "dataset": "estilo-a", "name": "Hitchcock (al azar)"},
        "B": {"file": SP / "ref2/ref_control.jpg", "meta": SP / "ref2/ref_control.json", "dataset": "estilo-b", "name": "Kiyonaga (control)"},
    }
    t0 = time.time()
    for k, r in refs.items():
        m = json.loads(r["meta"].read_text())
        cli("add", str(r["file"]), "--dataset", r["dataset"], "--license", m["license"], "--origin", m["source"],
            "--note", f"{m['creator']}, {m['title']} ({m['date']}); {m['page_url']}", "--tag", "t2")
        out = cli("fit", "--dataset", r["dataset"], "--name", r["name"], "--refine", "--quiet")
        r["capsule_id"] = out.split("id ")[1].split()[0]
        print(k, out.strip().splitlines()[0][:150], flush=True)
    results = {"refs": {k: {"id": r["capsule_id"], "name": r["name"]} for k, r in refs.items()}, "repaint": {}, "paint": {}}
    from kernel_ai.artistic import capsule as C
    from kernel_ai.core import paths
    os.environ["KERNEL_HOME"] = str(HOME)
    # repintar cada referencia con cada estilo (el estilo propio y el del otro)
    for ref_k, r in refs.items():
        for cap_k, c in refs.items():
            f = OUT / f"repaint_ref{ref_k}_estilo{cap_k}.png"
            txt = cli("repaint", "1", "--dataset", r["dataset"], "--capsule", c["capsule_id"], "--size", "512", "--seconds", "240", "--out", str(f), "--quiet")
            meas = [l for l in txt.splitlines() if l.startswith("Medidas")]
            results["repaint"][f"ref{ref_k}_estilo{cap_k}"] = {"file": f.name, "log": txt.strip().splitlines()[0][:200], "metrics": meas[0] if meas else ""}
            print("repaint", ref_k, cap_k, meas[:1], flush=True)
    prompts = {
        "dia": "una princesa con vestido azul y un zorro en el campo con árboles y flores de día",
        "noche": "un caballero con armadura y capa roja y un zorro en el bosque de noche",
    }
    for pk, text in prompts.items():
        for cap_k, c in refs.items():
            f = OUT / f"nuevo_{pk}_estilo{cap_k}.png"
            cli("paint", text, "--dataset", "estilo-a", "--capsule", c["capsule_id"], "--size", "640", "--seed", "1", "--out", str(f), "--quiet")
            results["paint"][f"{pk}_estilo{cap_k}"] = {"file": f.name, "text": text}
            print("paint", pk, cap_k, flush=True)
    results["seconds"] = round(time.time() - t0, 1)
    (OUT / "results_raw.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print("listo en", results["seconds"], "s")


if __name__ == "__main__":
    main()
