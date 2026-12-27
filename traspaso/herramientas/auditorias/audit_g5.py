"""Auditoría de G5 (poses): ¿la «pose cero exacta» prueba algo? Fuerzo el camino completo de posar() con ángulos diminutos (no son la identidad para la comparación atol=1e-12)
y comparo los bytes repintados con el original. También: huecos y fragmentos sueltos en los cuadros del ciclo, medidos por mí."""
import sys, json, copy, time
sys.path.insert(0, "/home/user/Audios/kernel"); sys.path.insert(0, "/tmp/claude-0/s/066029360061/scratchpad/audit")
import numpy as np
from scipy import ndimage as ndi
from kernel_ai.character.replica import paint, pose
REPO = "/home/user/Audios"
def solo_pers(M, bg="#ff00ff"):
    M2 = copy.deepcopy(M); M2["strokes"] = [s for s in M["strokes"] if s["l"] == "personaje"]; M2["bg"] = bg
    img = np.asarray(paint.repaint(M2))[..., :3]
    return img, np.any(img != np.array([255, 0, 255], np.uint8), axis=-1)
for nombre in ("img1_vaquera", "img3_soldado"):
    M = json.load(open(f"{REPO}/demo/replica/{nombre}.replica.json"))
    base = np.asarray(paint.repaint(M))
    rig = pose.auto_rig(M)
    print(f"\n=== {nombre}: partes del rig {list(rig)}")
    for eps in (1e-6, 1e-3, 0.05):
        P = pose.posar(M, {n: eps for n in rig})
        img = np.asarray(paint.repaint(P))
        dif = int((img != base).any(axis=2).sum())
        print(f"  todas las partes giradas {eps:g}° (camino completo): celdas/píxeles distintos del original = {dif}")
    # un solo miembro, ángulo diminuto
    brazo = next(n for n in rig if n.startswith("arm"))
    P = pose.posar(M, {brazo: 1e-6}); dif = int((np.asarray(paint.repaint(P)) != base).any(axis=2).sum())
    print(f"  solo {brazo} 1e-6°: distintos = {dif}")
    # ciclo: huecos y fragmentos sueltos en cada cuadro (mis medidas, sobre la capa del personaje)
    _, m0 = solo_pers(M)
    print(f"  ciclo de 8 cuadros (amplitud 18°): huecos internos / fragmentos sueltos (<30 celdas fuera del cuerpo principal) / celdas del personaje vs pose cero ({int(m0.sum())})")
    for i, ang in enumerate(pose.ciclo(rig, 8)):
        P = pose.posar(M, ang)
        _, m = solo_pers(P)
        lab, n = ndi.label(m); sizes = ndi.sum(m, lab, range(1, n + 1)) if n else []
        grande = max(sizes) if n else 0
        sueltos = int(sum(1 for s in sizes if s < 30)); sueltas_celdas = int(sum(s for s in sizes if s < 30))
        huecos = int((ndi.binary_fill_holes(m) & ~m).sum())
        # huecos «pequeños» = bg encerrado por personaje (rendijas)
        print(f"    cuadro {i}: celdas {int(m.sum()):6d} | componentes {n} (mayor {int(grande)}) | fragmentos sueltos {sueltos} ({sueltas_celdas} celdas) | huecos internos {huecos} celdas")
