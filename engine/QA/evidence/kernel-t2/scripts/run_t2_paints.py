"""Repinta solo los sujetos nuevos de T2 con el código actual (mismas cápsulas ya aprendidas en final_home)."""
import json, os, subprocess, sys
from pathlib import Path
SP = Path("/tmp/claude-0/s/066029360061/scratchpad/t2")
OUT = SP / "final"
env = {**os.environ, "KERNEL_HOME": str(SP / "final_home"), "PYTHONPATH": "/home/user/Audios/kernel"}
caps = {"A": "2fd62b2f59", "B": "815d09ed78"}
prompts = {"dia": "una princesa con vestido azul y un zorro en el campo con árboles y flores de día",
           "noche": "un caballero con armadura y capa roja y un zorro en el bosque de noche"}
for pk, text in prompts.items():
    for k, cid in caps.items():
        f = OUT / f"nuevo_{pk}_estilo{k}.png"
        r = subprocess.run(["nice", "-n", "5", "/opt/kernel-engine/venv/bin/python", "-m", "kernel_ai.cli", "paint", text, "--dataset", "estilo-a", "--capsule", cid, "--size", "640", "--seed", "1", "--out", str(f), "--quiet"],
                           env=env, capture_output=True, text=True, cwd="/home/user/Audios/kernel")
        print(pk, k, r.returncode, flush=True)
