"""Hoja de arte conceptual: 4 zonas + 5 compañeros pintados por Kernel con la cápsula aprendida."""
import os, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
SP = Path("/tmp/claude-0/s/066029360061/scratchpad/t3")
src = SP / "concept"
out = Path(sys.argv[1]) if len(sys.argv) > 1 else SP / "hoja_arte_conceptual.jpg"
f = next(p for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf") if os.path.exists(p))
font = lambda n: ImageFont.truetype(f, n)
bg = (245, 242, 235)
W = 1600
zones = [("zona_meadow", "Prado Brillante"), ("zona_caves", "Cuevas de Cristal"), ("zona_peaks", "Cumbres Heladas"), ("zona_isles", "Islas del Cielo")]
bichos = [("bicho_zorro", "zorro"), ("bicho_conejo", "conejo"), ("bicho_gato", "gato"), ("bicho_pajaro", "pájaro"), ("bicho_gelatina", "gelatina (slime)")]
def tile(name, label, w):
    im = Image.open(src / f"{name}.png").convert("RGB")
    im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    t = Image.new("RGB", (w, im.height + 30), bg)
    t.paste(im, (0, 30))
    ImageDraw.Draw(t).text((4, 4), label, fill=(40, 36, 32), font=font(19))
    return t
def row(items, gap=10):
    w = (W - gap * (len(items) - 1)) // len(items)
    ts = [tile(n, l, w) for n, l in items]
    r = Image.new("RGB", (W, max(t.height for t in ts)), bg)
    x = 0
    for t in ts:
        r.paste(t, (x, 0)); x += t.width + gap
    return r
rows = [row(zones[:2]), row(zones[2:]), row(bichos)]
head = Image.new("RGB", (W, 92), bg)
d = ImageDraw.Draw(head)
d.text((6, 6), "«Jardín de Luz» — arte conceptual pintado por Kernel", fill=(30, 28, 26), font=font(30))
d.text((6, 46), "Trazos propios de Kernel con la cápsula aprendida en T2 (paleta, pincelada y luz de «Flower Girl in Holland», Hitchcock 1887, CC0). Sin IA generativa de imágenes.", fill=(110, 100, 90), font=font(15))
d.text((6, 68), "NO es una captura de Roblox. Faltan en este arte las especies dragón, redondo y estrella (Kernel todavía no tiene constructor para ellas): el juego sí las trae.", fill=(150, 90, 60), font=font(15))
sheet = Image.new("RGB", (W, head.height + sum(r.height for r in rows) + 10 * len(rows)), bg)
sheet.paste(head, (0, 0))
y = head.height
for r in rows:
    sheet.paste(r, (0, y)); y += r.height + 10
sheet.save(out, quality=90)
print(out, sheet.size)
