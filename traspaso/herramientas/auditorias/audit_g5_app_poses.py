"""Lo que la APP deja ver como «Poses y animación» de la réplica pintada (a73ff13): extras.poses con su amplitud por defecto (18°)."""
import sys, json, time
sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.character.replica import extras
t0 = time.time()
doc = extras.poses("/home/user/Audios/demo/replica/img2_realista.replica.json.gz", "/tmp/claude-0/s/066029360061/scratchpad/audit/app_poses_realista")
print(f"[{time.time()-t0:.0f}s]", json.dumps({k: v for k, v in doc.items() if k != "angulos_del_ciclo"}, ensure_ascii=False, default=float)[:1500])
print("ciclo (cuadros 2 y 6):", json.dumps({i: doc["angulos_del_ciclo"][i] for i in (2, 6)}, ensure_ascii=False)[:600])
