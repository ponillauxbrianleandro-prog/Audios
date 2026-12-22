"""T2 · paso 1: elegir AL AZAR un estilo de arte abierto (Pinterest no permite acceso automático: robots.txt) y bajar esa imagen a la carpeta de referencias."""
import json
import secrets
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.research import sources
from kernel_ai.research.http import Polite

OUT = Path(sys.argv[1])
TERMS = ["impressionist landscape", "post-impressionist painting", "japanese woodblock print", "fauvism painting", "art nouveau", "symbolist painting",
         "pointillism", "expressionist painting", "romantic seascape", "rococo painting", "realist landscape", "nabis painting", "cubist painting", "tonalist landscape"]
term = TERMS[secrets.randbelow(len(TERMS))]
client = Polite()
cands, errors = sources.search(client, term, sources=("artic", "cleveland"), n=12)
cands = [c for c in cands if (c.width or 0) >= 500 and (c.height or 0) >= 500] or cands
print("término:", term, "· candidatos:", len(cands), "· errores:", errors)
c = cands[secrets.randbelow(len(cands))]
data = client.get(c.image_url, accept=("image/",), max_bytes=12_000_000).body
ext = ".jpg" if data[:3] == b"\xff\xd8\xff" else ".png"
f = OUT / f"ref_random{ext}"
f.write_bytes(data)
meta = {**c.provenance(), "search_term": term, "bytes": len(data), "picked_at": time.strftime("%Y-%m-%d %H:%M:%S")}
(OUT / "ref_random.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(meta, ensure_ascii=False, indent=1))
