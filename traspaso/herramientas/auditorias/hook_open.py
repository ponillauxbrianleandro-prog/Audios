"""Repinta desde el modelo en un proceso aparte con un gancho de auditoría de Python y lista TODO archivo que se abre: ¿alguna imagen?"""
import gzip, json, sys, os, time
log = []
def hook(ev, args):
    if ev == "open":
        p = args[0]
        if isinstance(p, (str, bytes, os.PathLike)):
            log.append(os.fsdecode(p))
    elif ev in ("socket.connect", "subprocess.Popen", "os.system", "ctypes.dlopen"):
        log.append(f"<<{ev}>> {args!r}"[:200])
sys.addaudithook(hook)
sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.character.replica import paint, model as MM
M = MM.expand(json.load(gzip.open("/home/user/Audios/demo/replica/img2_realista.replica.json.gz", "rt", encoding="utf-8")))
n0 = len(log); t = time.time(); img = paint.repaint(M)
dur = time.time() - t
during = log[n0:]
imgs = [p for p in during if p.lower().endswith((".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tif", ".tiff"))]
print(f"repintado: {dur:.0f} s | archivos abiertos DURANTE el repintado: {len(during)} | de imagen: {len(imgs)} {imgs[:5]}")
print("abiertos (únicos):", sorted(set(during))[:12])
import hashlib; print("sha256 del resultado:", hashlib.sha256(img.tobytes()).hexdigest()[:16])
