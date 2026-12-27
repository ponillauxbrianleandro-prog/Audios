import os, sys, time
os.environ["KERNEL_HOME"] = "/tmp/claude-0/s/066029360061/scratchpad/t3/home"
sys.path.insert(0, "/home/user/Audios/kernel")
from pathlib import Path
from kernel_ai.semantic import parser
from kernel_ai.server import ops
from kernel_ai.server.workspace import Workspace
ws = Workspace(); cap = ws.capsule_get("2fd62b2f59")
OUT = Path("/tmp/claude-0/s/066029360061/scratchpad/t3/concept")
JOBS = {"zona_caves": "una gema azul, una gema rosa y una gema verde en una cueva con rocas", "zona_isles": "dos nubes, un árbol y una gema sobre el campo de día"}
for k, text in JOBS.items():
    t0 = time.time()
    img, rep = ops.paint_request(ws, parser.parse(text), cap, size=640, seed=3)
    img.save(OUT / f"{k}.png"); print(k, round(time.time() - t0, 1), flush=True)
