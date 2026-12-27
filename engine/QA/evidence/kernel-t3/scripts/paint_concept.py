"""Arte conceptual de «Jardín de Luz» pintado por Kernel con la cápsula aprendida en T2 (nada de IA generativa de imágenes: trazos propios)."""
import json, os, subprocess, sys, time
from pathlib import Path
SP = Path("/tmp/claude-0/s/066029360061/scratchpad/t3")
OUT = SP / "concept"
env = {**os.environ, "KERNEL_HOME": str(SP / "home"), "PYTHONPATH": "/home/user/Audios/kernel"}
CAP = "2fd62b2f59"
ITEMS = {
    "zona_meadow": "un campo con árboles, flores y rocas de día",
    "zona_caves": "una cueva con gemas, hongos y rocas",
    "zona_peaks": "una montaña nevada con pinos y rocas de día",
    "zona_isles": "una isla en el cielo con nubes, flores, gemas y un árbol",
    "bicho_zorro": "un zorro en el campo con flores de día",
    "bicho_conejo": "un conejo en el campo con flores de día",
    "bicho_gato": "un gato en el campo con flores de día",
    "bicho_pajaro": "un pájaro en el campo con flores de día",
    "bicho_gelatina": "un slime en el campo con flores de día",
}
only = sys.argv[1:]
for k, text in ITEMS.items():
    if only and k not in only:
        continue
    f = OUT / f"{k}.png"
    t0 = time.time()
    r = subprocess.run(["nice", "-n", "5", "/opt/kernel-engine/venv/bin/python", "-m", "kernel_ai.cli", "paint", text, "--capsule", CAP, "--size", "640", "--seed", "3", "--out", str(f), "--quiet"],
                       env=env, capture_output=True, text=True, cwd="/home/user/Audios/kernel")
    print(k, r.returncode, round(time.time() - t0, 1), (r.stdout + r.stderr).strip()[-160:], flush=True)
