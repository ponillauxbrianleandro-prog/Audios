"""T2 · informe: hojas lado a lado + medidas de identificación de estilo (¿cada pintura se parece más a SU referencia que a la otra?)."""
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.vision import describe as D

SP = Path("/tmp/claude-0/s/066029360061/scratchpad/t2")
FIN = SP / "final"
EV = Path("/home/user/Audios/engine/QA/evidence/kernel-t2")
REF = {"A": SP / "ref/ref_random.jpg", "B": SP / "ref2/ref_control.jpg"}
META = {"A": json.loads((SP / "ref/ref_random.json").read_text()), "B": json.loads((SP / "ref2/ref_control.json").read_text())}
CAP = {"A": "2fd62b2f59", "B": "815d09ed78"}
FONT = None
for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
    if os.path.exists(f):
        FONT = f


def font(n):
    return ImageFont.truetype(FONT, n) if FONT else ImageFont.load_default(size=n)


def fit_h(im, h):
    return im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)


def label(im, text, size=22, min_lines=1):
    """Rótulo arriba de la imagen; si el texto no entra en el ancho de la imagen, baja a una segunda línea (nunca se corta)."""
    f = font(size)
    probe = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if cur and probe.textlength(t, font=f) > im.width - 12:
            lines.append(cur)
            cur = word
        else:
            cur = t
    lines.append(cur)
    lh = size + 6
    pad = lh * max(len(lines), min_lines) + 10
    out = Image.new("RGB", (im.width, im.height + pad), (245, 242, 235))
    out.paste(im, (0, pad))
    d = ImageDraw.Draw(out)
    for i, ln in enumerate(lines):
        d.text((8, 5 + i * lh), ln, fill=(40, 36, 32), font=f)
    return out


def row(images, gap=10, bg=(245, 242, 235)):
    w = sum(i.width for i in images) + gap * (len(images) - 1)
    h = max(i.height for i in images)
    out = Image.new("RGB", (w, h), bg)
    x = 0
    for i in images:
        out.paste(i, (x, 0))
        x += i.width + gap
    return out


def col(images, gap=10, bg=(245, 242, 235)):
    w = max(i.width for i in images)
    h = sum(i.height for i in images) + gap * (len(images) - 1)
    out = Image.new("RGB", (w, h), bg)
    y = 0
    for i in images:
        out.paste(i, (0, y))
        y += i.height + gap
    return out


def main():
    EV.mkdir(parents=True, exist_ok=True)
    # ---- hoja 1: repintado de cada referencia con su estilo y con el del otro (control).
    # `kernel repaint` guarda «referencia | 8 px | repintado» en una sola imagen: se separan las dos mitades (la referencia reducida es la MISMA que se midió).
    def halves(path):
        im = ld(path)
        pw = (im.width - 8) // 2
        return im.crop((0, 0, pw, im.height)), im.crop((pw + 8, 0, im.width, im.height))

    ld = lambda p: Image.open(p).convert("RGB")
    refA_small, a_aa = halves(FIN / "repaint_refA_estiloA.png")
    _, a_ab = halves(FIN / "repaint_refA_estiloB.png")
    refB_small, b_bb = halves(FIN / "repaint_refB_estiloB.png")
    _, b_ba = halves(FIN / "repaint_refB_estiloA.png")
    HA, HB = 330, 430
    rowA = row([label(fit_h(refA_small, HA), "Referencia A (al azar): Hitchcock, 1887", 20), label(fit_h(a_aa, HA), "A repintada con el estilo A", 20),
                label(fit_h(a_ab, HA), "A repintada con el estilo B (control)", 20)])
    rowB = row([label(fit_h(refB_small, HB), "Referencia B (control): Kiyonaga, c. 1779", 20, 2), label(fit_h(b_bb, HB), "B con el estilo B", 20, 2), label(fit_h(b_ba, HB), "B con el estilo A (control)", 20, 2)])
    s1 = col([rowA, rowB])
    pad = Image.new("RGB", (max(rowA.width, rowB.width), s1.height), (245, 242, 235))
    pad.paste(s1, (0, 0))
    pad.save(EV / "T2_repintado.jpg", quality=90)
    # ---- hoja 2: el mismo texto, la misma semilla, los dos estilos
    S = 560
    cells = {}
    for pk in ("dia", "noche"):
        for k in ("A", "B"):
            cells[(pk, k)] = ld(FIN / f"nuevo_{pk}_estilo{k}.png").resize((S, S), Image.LANCZOS)
    heads = {"A": "Estilo A aprendido (Hitchcock, impresionista)", "B": "Estilo B aprendido (Kiyonaga, control)"}
    r1 = row([label(cells[("dia", "A")], "Día · " + heads["A"], 20), label(cells[("dia", "B")], "Día · " + heads["B"], 20)])
    r2 = row([label(cells[("noche", "A")], "Noche · " + heads["A"], 20), label(cells[("noche", "B")], "Noche · " + heads["B"], 20)])
    s2 = col([r1, r2])
    s2.save(EV / "T2_sujeto_nuevo.jpg", quality=90)
    # ---- identificación de estilo (aspecto por aspecto, nunca un solo puntaje)
    dref = {k: D.describe(str(p)) for k, p in REF.items()}
    aspects = {"palette_delta_e": "ΔE de paleta", "scale_spectrum_l1": "espectro de escalas (L1)", "style_vector_l1": "vector de estilo (L1)", "flat_fraction_diff": "|Δ planitud|"}
    rows, wins, total = [], 0, 0
    for pk in ("dia", "noche"):
        for k in ("A", "B"):
            dn = D.describe(str(FIN / f"nuevo_{pk}_estilo{k}.png"))
            cA, cB = D.compare(dn, dref["A"]), D.compare(dn, dref["B"])
            other = "B" if k == "A" else "A"
            res = {"escena": pk, "estilo_usado": k, "aspectos": {}}
            for a in aspects:
                own, oth = (cA if k == "A" else cB)[a], (cB if k == "A" else cA)[a]
                ok = bool(own < oth)
                wins += ok
                total += 1
                res["aspectos"][a] = {"a_su_referencia": round(float(own), 4), "a_la_otra": round(float(oth), 4), "mas_cerca_de_la_propia": ok}
            rows.append(res)
    metrics = {"identificacion": rows, "aciertos": wins, "pares": total, "azar_esperado": 0.5}
    repaint_raw = json.loads((FIN / "results_raw.json").read_text())
    def parse_meas(t):
        body = t.split(":", 1)[1] if ":" in t else t
        out = {}
        for part in body.split(","):
            k_, _, v_ = part.strip().rpartition(" ")
            out[k_] = float(v_)
        return out
    metrics["repintado"] = {k: parse_meas(v["metrics"]) for k, v in repaint_raw["repaint"].items()}
    metrics["referencias"] = {k: {kk: META[k][kk] for kk in ("title", "creator", "date", "license", "page_url", "source", "search_term", "picked_at")} for k in META}
    (EV / "T2_medidas.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=1), encoding="utf-8")
    # ---- archivos sueltos
    for n in ("nuevo_dia_estiloA", "nuevo_noche_estiloA", "nuevo_dia_estiloB", "nuevo_noche_estiloB", "repaint_refA_estiloA"):
        shutil.copy(FIN / f"{n}.png", EV / f"{n}.png")
    shutil.copy(REF["A"], EV / "referencia_A_Hitchcock_CC0.jpg")
    shutil.copy(REF["B"], EV / "referencia_B_Kiyonaga_CC0.jpg")
    print(json.dumps({"aciertos": wins, "pares": total}), flush=True)
    for r in rows:
        print(r["escena"], r["estilo_usado"], {a: (v["a_su_referencia"], v["a_la_otra"], v["mas_cerca_de_la_propia"]) for a, v in r["aspectos"].items()})


main()
