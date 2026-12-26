"""Las cuatro zonas del juego pintadas con pedidos explícitos (sin pasar por el analizador de texto, que no sabe de cuevas con gemas ni de islas)."""
import os, sys, time
os.environ["KERNEL_HOME"] = "/tmp/claude-0/s/066029360061/scratchpad/t3/home"
sys.path.insert(0, "/home/user/Audios/kernel")
from pathlib import Path
from kernel_ai.semantic.parser import Request, EnvSpec
from kernel_ai.server import ops
from kernel_ai.server.workspace import Workspace
ws = Workspace()
cap = ws.capsule_get("2fd62b2f59")
OUT = Path("/tmp/claude-0/s/066029360061/scratchpad/t3/concept")
ZONES = {
    "zona_meadow": EnvSpec(biome="meadow", props=["tree", "flower", "tree", "rock", "flower", "bush", "flower"]),
    "zona_caves": EnvSpec(biome="cave", props=["gem", "rock", "gem", "gem", "rock", "gem"]),
    "zona_peaks": EnvSpec(biome="snow", props=["pine", "pine", "rock", "pine", "gem", "pine"]),
    "zona_isles": EnvSpec(biome="", colors={"sky": "#8fd0ee"}, props=["cloud", "cloud", "tree", "flower", "gem", "flower", "cloud"]),
}
only = sys.argv[1:]
for k, env in ZONES.items():
    if only and k not in only:
        continue
    t0 = time.time()
    img, rep = ops.paint_request(ws, Request(env=env), cap, size=640, seed=3)
    img.save(OUT / f"{k}.png")
    print(k, round(time.time() - t0, 1), rep.get("env_strokes"), flush=True)
