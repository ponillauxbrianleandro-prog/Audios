"""Auditoría independiente del Resultado 2 pixel (re-vestido).  Uso (desde /home/user/Audios, con el python del motor y -I):
    python -I audit_r2.py RUTA_MODELO_R2.json [--png RUTA_R2.png] [--sin-estilo]
Mide con funciones propias (r2lib.py): silueta (IoU con y sin alinear), paleta compartida (ΔE OKLab×100 < 2), novedad por parte, controles negativos
(A recoloreada, A corrida, A idéntica) y, si no se pide --sin-estilo, descriptores de estilo del R2 re-visto como imagen (mis controles de audit_estilo)."""
import copy
import gzip
import json
import sys
from pathlib import Path

HERE = "/tmp/claude-0/s/066029360061/scratchpad/audit"
sys.path.insert(0, "/home/user/Audios/kernel")
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import r2lib as L
from kernel_ai.character.replica import paint, vector

REPO = Path("/home/user/Audios")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def leer(path):
    p = Path(path)
    return json.loads((gzip.open(p, "rt", encoding="utf-8") if p.suffix == ".gz" else open(p, encoding="utf-8")).read())


def capa(M, nombre="personaje"):
    return next(c for c in M["layers"] if c["name"] == nombre)


def solo_personaje(M):
    """repinta SOLO la capa del personaje sobre un fondo centinela; devuelve (rgb, máscara de personaje)"""
    M2 = copy.deepcopy(M)
    M2["strokes"] = [s for s in M["strokes"] if s["l"] == "personaje"]
    M2["bg"] = "#ff00ff"
    img = np.asarray(paint.repaint(M2))[..., :3]
    return img, np.any(img != np.array([255, 0, 255], np.uint8), axis=-1)


def partes(M):
    """máscaras por parte, en celdas de la capa (polígonos de la etapa «partes»)"""
    c = capa(M)
    cell = c.get("cell", 1)
    ox, oy = c.get("offset", [0, 0])
    gw, gh = -(-(M["size"][0] - ox) // cell), -(-(M["size"][1] - oy) // cell)
    out = {}
    for s in M["strokes"]:
        if s["l"] == "personaje" and s["st"] == "partes":
            out[s["p"]] = out.get(s["p"], np.zeros((gh, gw), bool)) | vector.fill_rings(s["r"], gw, gh)
    return out, cell, (ox, oy)


def tabla_paleta(nombre, img_x, m_x, img_y, m_y):
    cx, nx = L.colores(img_x, m_x)
    cy, _ = L.colores(img_y, m_y)
    return L.paleta_compartida(cx, nx, cy)


def hoja(titulo, trios, ruta, zoom=3):
    fnt = ImageFont.truetype(FONT, 15)
    ims = []
    for nom, arr in trios:
        im = Image.fromarray(arr).convert("RGB")
        ims.append((nom, im.resize((im.width * zoom, im.height * zoom), Image.NEAREST)))
    W = sum(i.width for _, i in ims) + 12 * (len(ims) + 1)
    H = max(i.height for _, i in ims) + 56
    sh = Image.new("RGB", (W, H), (240, 240, 240))
    d = ImageDraw.Draw(sh)
    d.text((10, 6), titulo, fill=(0, 0, 0), font=fnt)
    x = 12
    for nom, im in ims:
        d.text((x, 30), nom, fill=(0, 0, 0), font=fnt)
        sh.paste(im, (x, 52))
        x += im.width + 12
    sh.save(ruta)


def main():
    args = sys.argv[1:]
    sin_estilo = "--sin-estilo" in args
    args = [a for a in args if a != "--sin-estilo"]
    ruta_r2 = args[0]
    MA = leer(REPO / "demo/replica/img1_vaquera.replica.json")
    MS = leer(REPO / "demo/replica/img3_soldado.replica.json")
    MR = leer(ruta_r2)
    iA, mA = solo_personaje(MA)
    iS, mS = solo_personaje(MS)
    iR, mR = solo_personaje(MR)
    print(f"R2: lienzo {MR['size']} | capa personaje cell {capa(MR).get('cell')} offset {capa(MR).get('offset')} | píxeles {int(mR.sum())} (A {int(mA.sum())}, S {int(mS.sum())})")
    res = {}

    # 1) silueta
    sin = L.iou(mA, mR) if mA.shape == mR.shape else None
    res["iou_con_A_sin_alinear"] = sin
    res["iou_con_A_alineada"] = L.iou_alineada(mA, mR)
    res["iou_con_S_alineada"] = L.iou_alineada(mS, mR)
    print(f"silueta: IoU con A sin alinear {sin if sin is None else round(sin, 3)} | alineada (misma altura, base y centro) {res['iou_con_A_alineada']:.3f} | con S alineada {res['iou_con_S_alineada']:.3f}   (límite del plan ≤ 0,85)")

    # 2) paleta
    pA = tabla_paleta("R2→A", iR, mR, iA, mA)
    pS = tabla_paleta("R2→S", iR, mR, iS, mS)
    res["paleta_R2_en_A"], res["paleta_R2_en_S"] = pA, pS
    print(f"paleta R2: {pA['n_colores']} colores | compartida con A: {pA['por_colores']:.2f} por colores, {pA['por_pixeles']:.2f} por píxeles | con S: {pS['por_colores']:.2f} / {pS['por_pixeles']:.2f}")

    # 3) novedad por parte (A vs R2) — mismas celdas
    pa, ca, _ = partes(MA)
    pr, cr, _ = partes(MR)
    print("partes (IoU de la parte en R2 con la de A; 1,00 = idéntica; solo mismo lienzo y celda):")
    res["partes_iou"] = {}
    if pa and pr and ca == cr:
        for n in sorted(set(pa) | set(pr)):
            a_, r_ = pa.get(n), pr.get(n)
            if a_ is None or r_ is None or a_.shape != r_.shape:
                print(f"   {n:8s} falta en {'A' if a_ is None else 'R2'}")
                continue
            res["partes_iou"][n] = L.iou(a_, r_)
            print(f"   {n:8s} IoU {res['partes_iou'][n]:.3f}   (áreas A {int(a_.sum())}, R2 {int(r_.sum())})")

    # 4) controles negativos propios sobre A
    print("controles negativos (deben FALLAR la guarda que corresponde):")
    bgc = np.array([[[255, 0, 255]]], np.uint8)
    Ar = L.recolorear_tono(iA, 120)
    mAr = np.any(Ar != L.recolorear_tono(bgc, 120)[0, 0], axis=-1)
    cr_, nr_ = L.colores(Ar, mAr)
    cA, _ = L.colores(iA, mA)
    pr_ = L.paleta_compartida(cr_, nr_, cA)
    print(f"   A recoloreada (tono +120°): IoU silueta con A {L.iou(mA, mAr):.3f} (debe fallar ≤0,85) | paleta compartida {pr_['por_colores']:.2f} por colores (los grises no cambian de tono)")
    print(f"   A corrida 3 celdas: IoU {L.iou(mA, np.roll(mA, 3, 1)):.3f}  → una silueta casi igual pero corrida igual falla la guarda")
    res["control_recolor_iou"] = L.iou(mA, mAr)

    # 5) imágenes
    hoja("A (vaquera, R1) | Resultado 2 | S (soldado, R1) — solo la capa del personaje", [("A", iA), ("R2", iR), ("S", iS)], f"{HERE}/hoja_r2.png", zoom=2)
    # zonas ampliadas de R2 (cara y brazo), ×8, para ver el granulado
    ys, xs = np.nonzero(mR)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    alto = y1 - y0
    cara = iR[y0: y0 + int(0.42 * alto), x0: x1]
    hoja("R2: cabeza ×6", [("R2 cabeza", cara)], f"{HERE}/r2_cabeza.png", zoom=6)
    (Path(HERE) / "r2_resultados.json").write_text(json.dumps(res, indent=1, default=float))

    if not sin_estilo:
        # 6) estilo: descriptores del R2 re-visto como imagen (el motor lo ajusta de cero) frente a A y S, con mis controles
        from kernel_ai.character.replica import build, seer, train
        from kernel_ai.style import descriptores as D
        sys.path.insert(0, HERE)
        import audit_estilo as E

        def seen_de(u8):
            _, _, seen = train.fit(u8, seer.see(u8))
            return seen

        # todo pasa por el MISMO camino (repintar el modelo -> ver la imagen -> descriptores) para que la comparación sea justa;
        # el «piso» de ruido de ese camino es la distancia entre A vista desde el JPEG original y A vista desde su propia réplica
        full_A = np.asarray(Image.open(REPO / "kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg").convert("RGB"))
        rend = lambda M: np.asarray(paint.repaint(M))[..., :3]
        SAj = seen_de(full_A)
        SA, SS = seen_de(rend(MA)), seen_de(rend(MS))
        r2_png = args[args.index("--png") + 1] if "--png" in args else None
        u8R = np.asarray(Image.open(r2_png).convert("RGB")) if r2_png else rend(MR)
        SR = seen_de(u8R)
        dAj, rAj = E.desc_pix(SAj, None), E.reservados(SAj)
        dA, dS, dR = E.desc_pix(SA, None), E.desc_pix(SS, None), E.desc_pix(SR, None)
        rA, rS, rR = E.reservados(SA), E.reservados(SS), E.reservados(SR)
        print(f"piso de ruido del camino (A del JPEG vs A de su réplica): descriptores {D.distancia(dAj, dA, D.PIXEL_KEYS):.3f} | reservados {E.dist_res(rAj, rA):.3f}")
        print("estilo (distancia media de descriptores; menor = más parecido):")
        for nombre, (d1, r1), (d2, r2) in (("R2↔A", (dR, rR), (dA, rA)), ("R2↔S", (dR, rR), (dS, rS)), ("A↔S", (dA, rA), (dS, rS))):
            print(f"   {nombre}: descriptores {D.distancia(d1, d2, D.PIXEL_KEYS):.3f} | reservados espaciales {E.dist_res(r1, r2):.3f}")
        for k in D.PIXEL_KEYS:
            print(f"      {k:22s} A {dA[k]:8.2f} | R2 {dR[k]:8.2f} | S {dS[k]:8.2f}")
        for k in E.ESC_RES:
            print(f"      {k:22s} A {rA[k]:8.2f} | R2 {rR[k]:8.2f} | S {rS[k]:8.2f}   (reservado)")


if __name__ == "__main__":
    main()
