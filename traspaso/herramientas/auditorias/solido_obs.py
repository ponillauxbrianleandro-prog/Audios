import sys, json
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from pathlib import Path
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import observadas as O
REF = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario")
nombre, base = sys.argv[1], sys.argv[2]
usar = sys.argv[3].split(",") if len(sys.argv) > 3 else None
a = seer.see(np.asarray(Image.open(REF / nombre).convert("RGB")))
d = O.solido_observado(a, "/tmp/claude-0/s/066029360061/scratchpad/audit/solido_obs", nombre=base, usar=usar, zoom=3 if base == "vaquera" else 5)
print(json.dumps({k: v for k, v in d.items() if k not in ("notas",)}, ensure_ascii=False, default=float, indent=1)[:2600])
