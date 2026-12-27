import sys
sys.path.insert(0, "/tmp/claude-0/s/066029360061/scratchpad/audit")
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import audit_estilo as E
from kernel_ai.style import descriptores as D, transferir as T

V, mv, uv = E.cargar("img1_pixel_vaquera.jpg")
S, ms, us = E.cargar("img3_pixel_soldado_logo.jpg")
full_vs, info_vs = T.restilar(V, S)
full_sv, info_sv = T.restilar(S, V)
print("info v→s:", {k: info_vs[k] for k in ("colores_cambiados", "contorno", "niveles")})
print("info s→v:", {k: info_sv[k] for k in ("colores_cambiados", "contorno", "niveles")})
imV, imV2 = E.render(V), E.render(full_vs)
imS, imS2 = E.render(S), E.render(full_sv)
# colores NUEVOS que aparecen en la restilada y no están en A ni cerca de nada de A: listar los 6 más alejados de la paleta de A (ΔE en OKLab×100)
for nombre, A, A2 in (("vaquera→soldado", V, full_vs), ("soldado→vaquera", S, full_sv)):
    LA, L2 = D._layer(A), D._layer(A2)
    labA = D._hex_lab(A.palette); lab2 = D._hex_lab(A2.palette)
    usedA = np.unique(LA.idx[LA.idx >= 0]); used2 = np.unique(L2.idx[L2.idx >= 0])
    cnt2 = {int(c): int((L2.idx == c).sum()) for c in used2}
    print(f"\n{nombre}: colores de la restilada y su distancia al color de A más parecido (OKLab×100):")
    for c in used2:
        d = np.sqrt(((labA[usedA] - lab2[c]) ** 2).sum(1)).min()
        print(f"   {A2.palette[c]}  celdas={cnt2[int(c)]:4d}  dist_a_paleta_A={d:5.1f}  L={lab2[c,0]:.0f}  croma={np.hypot(lab2[c,1], lab2[c,2]):.1f}")
# recortes ×8: cara de la vaquera
def crop(arr, box, z):
    x0, y0, x1, y1 = box
    im = Image.fromarray(arr[y0:y1, x0:x1]).resize(((x1 - x0) * z, (y1 - y0) * z), Image.NEAREST)
    return im
ys, xs = np.nonzero(V.char_mask)
print("bbox vaquera", xs.min(), ys.min(), xs.max(), ys.max())
cara = (xs.min() + 28, ys.min() + 12, xs.min() + 70, ys.min() + 55)
a, b = crop(imV, cara, 8), crop(imV2, cara, 8)
ys2, xs2 = np.nonzero(S.char_mask)
print("bbox soldado", xs2.min(), ys2.min(), xs2.max(), ys2.max())
hueco = (xs2.min() + 70, ys2.max() - 85, xs2.min() + 200, ys2.max() + 2)
c, d = crop(imS, hueco, 4), crop(imS2, hueco, 4)
fnt = ImageFont.truetype(E.FONT, 15)
W = a.width * 2 + c.width * 2 + 60
Hh = max(a.height, c.height) + 60
sh = Image.new("RGB", (W, Hh), (240, 240, 240))
dr = ImageDraw.Draw(sh)
dr.text((8, 4), "Detalle de los artefactos de la transferencia (zoom): cara de la vaquera (A | restilada al soldado) y hueco entre las piernas del soldado (A | restilado a la vaquera)", fill=(0, 0, 0), font=fnt)
x = 10
for nom, im in (("vaquera A", a), ("vaquera → estilo soldado", b), ("soldado A", c), ("soldado → estilo vaquera", d)):
    dr.text((x, 30), nom, fill=(0, 0, 0), font=fnt)
    sh.paste(im, (x, 52)); x += im.width + 14
sh.save(E.OUT / "artefactos_zoom.png")
print("guardado")
