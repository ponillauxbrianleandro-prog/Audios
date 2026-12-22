import os, sys, time
os.environ["KERNEL_HOME"] = "/tmp/claude-0/s/066029360061/scratchpad/t3/home"
sys.path.insert(0, "/home/user/Audios/kernel")
from pathlib import Path
from kernel_ai.semantic import parser
from kernel_ai.server import ops
from kernel_ai.server.workspace import Workspace
ws = Workspace(); cap = ws.capsule_get("2fd62b2f59")
OUT = Path("/tmp/claude-0/s/066029360061/scratchpad/t3/concept")
tries = {"cave_a": "una cueva con tres gemas y rocas", "cave_b": "una gema azul, una gema rosa y una gema verde en una cueva con rocas",
         "isla_a": "dos nubes, un árbol y una gema sobre el campo de día", "peaks_a": "un campo nevado con tres pinos y rocas de día"}
for k, text in tries.items():
    rq = parser.parse(text)
    print(k, rq.env.biome if rq.env else None, [(a.name, a.count) for a in rq.assets], flush=True)
    t0 = time.time()
    img, rep = ops.paint_request(ws, rq, cap, size=512, seed=3)
    img.save(OUT / f"try_{k}.png"); print("  ", round(time.time() - t0, 1), flush=True)
