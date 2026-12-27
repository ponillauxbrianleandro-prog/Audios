import sys, json, copy
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi
from kernel_ai.character.replica import paint, pose
REPO = "/home/user/Audios"; SPD = "/tmp/claude-0/s/066029360061/scratchpad/audit"
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
def solo_pers_mask(M):
    M2 = copy.deepcopy(M); M2["strokes"] = [s for s in M["strokes"] if s["l"] == "personaje"]; M2["bg"] = "#ff00ff"
    img = np.asarray(paint.repaint(M2))[..., :3]
    return np.any(img != np.array([255, 0, 255], np.uint8), axis=-1)
filas = []
for nombre, z in (("img1_vaquera", 3), ("img3_soldado", 2)):
    M = json.load(open(f"{REPO}/demo/replica/{nombre}.replica.json"))
    base = np.asarray(paint.repaint(M))[..., :3]
    rig = pose.auto_rig(M)
    P = pose.posar(M, {n: 1e-6 for n in rig})                  # geométricamente NADA cambia, pero se recorre todo el camino de posar()
    img = np.asarray(paint.repaint(P))[..., :3]
    dif = (img != base).any(axis=2)
    m0 = solo_pers_mask(M)
    huecos0 = ndi.binary_fill_holes(m0) & ~m0                # fondo que se ve a través del personaje en la imagen original
    en_huecos = int((dif & huecos0).sum())
    print(f"{nombre}: píxeles distintos {int(dif.sum())} | de ellos dentro de los huecos reales del original (fondo visto a través del personaje) {en_huecos} ({100*en_huecos/max(1,int(dif.sum())):.0f} %) | huecos del original {int(huecos0.sum())} celdas")
    # panel: original | «pose cero» forzada | diferencia
    d = np.zeros_like(base); d[dif] = (255, 0, 255)
    ys, xs = np.nonzero(m0); y0, y1, x0, x1 = max(0, ys.min()-4), ys.max()+5, max(0, xs.min()-4), xs.max()+5
    tri = [Image.fromarray(a[y0:y1, x0:x1]).resize(((x1-x0)*z, (y1-y0)*z), Image.NEAREST) for a in (base, img, d)]
    w, h = tri[0].size
    im = Image.new("RGB", (3*w + 24, h + 28), (235,235,235))
    for i, t in enumerate(tri): im.paste(t, (i*(w+12), 28))
    dr = ImageDraw.Draw(im)
    for i, tx in enumerate(("original (pose cero, el modelo tal cual)", "posar() con 1e-6° en cada parte", "píxeles que cambian (magenta)")): dr.text((i*(w+12)+2, 6), tx, fill=(0,0,0), font=f)
    filas.append(im)
W = max(i.size[0] for i in filas); H = sum(i.size[1] for i in filas) + 10
sh = Image.new("RGB", (W, H), (235,235,235)); y = 0
for i in filas: sh.paste(i, (0, y)); y += i.size[1] + 10
sh.save(f"{SPD}/g5_pose_cero_forzada.png"); print(sh.size)
