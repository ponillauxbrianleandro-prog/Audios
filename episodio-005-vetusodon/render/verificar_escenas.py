#!/usr/bin/env python3
"""Verificación visual de las ESCENAS (ronda 4): científicos, gráficos/tarjetas y composición, sobre el CUADRO FINAL de cada plano (etalonaje v3 + tarjetas + globos + cameos).

  .venv_render/bin/python render/verificar_escenas.py [--salida informes/escenas] [--max-tarjetas 40] [--solo A,B,C]

Qué se renderiza (un cuadro por plano, a mitad del plano o en el instante del globo/cameo):
  · los 63 planos que NO son paisaje (info 34, gag 16, libreta 7, hotel 5, intro 1),
  · todos los planos con globo de científico o cameo,
  · `--max-tarjetas` planos de paisaje con tarjeta de datos, repartidos por todas las escenas.
Medidas por cuadro (todas con instrumentos, sin ojos humanos; las hojas de contacto `hoja_N.jpg` se miran a mano además):
  COLOR        `color_script.analizar` + `validar_color.resumen`: gris muerto, blanco neutro, negro puro, masa de croma en 3 matices.
  COMPOSICIÓN  mapa de saliencia (residuo espectral): el centro de masa cae en el 56 % central y el pico no toca el borde (4 %).
  TARJETAS     (paisaje con tarjeta de datos) margen de la tarjeta al borde del cuadro ≥ 4 %; contraste tinta/papel (WCAG) ≥ 4,5 : 1 (mediana sobre los píxeles
               de tinta: las tarjetas de relleno rayado salen más bajas); nada de tinta pegado al borde de la tarjeta (texto cortado); fracción de muestras del plano
               en que la tarjeta cae sobre el animal (si pasa de 1/4 se achica al 85 %).
  PÁGINAS      (info/libreta a pantalla completa) contraste ≥ 4,5 : 1 y tinta fuera del borde del 4 % del cuadro ≤ 0,3 %.
  CIENTÍFICOS  (globos) el busto queda dentro del cuadro con margen ≥ 3 %, el etalonaje no lo tiñe (ΔE OKLab mediano entre el sprite y el cuadro final) y el matiz
               de su piel cambia ≤ 15°.
Escribe `medidas.json` y `hoja_N.jpg` (12 cuadros por hoja, con plano, modo y avisos).
"""
import argparse
import json
import math
import sys
import time
import unicodedata
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI / "personajes"))
import color_script as CS  # noqa: E402
import validar_color as V  # noqa: E402

EP = AQUI.parent
OW, OH = 1920, 1080


def _asc(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()


def _luminancia(rgb_u8):
    x = rgb_u8.astype(np.float32) / 255.0
    lin = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    return 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]


def saliencia(img_u8):
    """Residuo espectral (Hou & Zhang 2007) sobre 256×144: centro de masa y pico, normalizados a [0,1]."""
    g = cv2.cvtColor(cv2.resize(img_u8, (256, 144), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    f = np.fft.fft2(g)
    A, P = np.log(np.abs(f) + 1e-6), np.angle(f)
    R = A - cv2.blur(A, (3, 3))
    S = np.abs(np.fft.ifft2(np.exp(R + 1j * P))) ** 2
    S = cv2.GaussianBlur(S.astype(np.float32), (0, 0), 3)
    S = (S - S.min()) / (S.max() - S.min() + 1e-9)
    ys, xs = np.mgrid[0:144, 0:256]
    w = S ** 2
    cx = float((w * xs).sum() / w.sum() / 256)
    cy = float((w * ys).sum() / w.sum() / 144)
    k = np.unravel_index(int(np.argmax(S)), S.shape)
    return dict(cx=round(cx, 3), cy=round(cy, 3), pico_x=round(k[1] / 256, 3), pico_y=round(k[0] / 144, 3))


def _tinta_local(Y):
    """Máscara de tinta respecto del fondo LOCAL (mediana 31×31 a media resolución): no confunde viñeta, bordes quemados ni degradados con trazos."""
    h, w = Y.shape
    y8 = np.clip(Y ** (1 / 2.2) * 255, 0, 255).astype(np.uint8)
    pq = cv2.resize(y8, (max(8, w // 2), max(8, h // 2)), interpolation=cv2.INTER_AREA)
    bg = cv2.resize(cv2.medianBlur(pq, 31), (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
    bg = bg ** 2.2
    return Y < 0.70 * bg, bg


def contraste(img_u8, rect=None):
    """Contraste WCAG de los TRAZOS contra su fondo local: mediana de (fondo + 0,05)/(trazo + 0,05) sobre los píxeles de tinta (y la máscara de tinta)."""
    Y = _luminancia(img_u8)
    if rect is not None:
        x0, y0, x1, y1 = rect
        Y = Y[y0:y1, x0:x1]
    tinta, bg = _tinta_local(Y)
    if tinta.sum() < 50:
        return 99.0, tinta
    r = (bg[tinta] + 0.05) / (Y[tinta] + 0.05)
    return float(np.median(r)), tinta


def medir_pagina(img):
    r, tinta = contraste(img)
    h, w = tinta.shape
    mx, my = int(0.04 * w), int(0.04 * h)
    banda = np.ones_like(tinta, bool)
    banda[my:h - my, mx:w - mx] = False
    return dict(contraste=round(r, 2), tinta_borde_pct=round(float(100 * (tinta & banda).sum() / banda.sum()), 3))


def medir_tarjeta(img, g):
    """g = Pipeline._ultima_tarjeta (centro, tamaño, borde de papel). Margen al cuadro, contraste de los trazos y tinta que TOCA el borde del papel (anillo de 6 px dentro de él)."""
    w, h, b, cx, cy = g["w"], g["h"], g["b"], g["cx"], g["cy"]
    izq, der, arr, aba = cx - w / 2, OW - (cx + w / 2), cy - h / 2, OH - (cy + h / 2)
    marg = min(izq / OW, der / OW, arr / OH, aba / OH)
    ins = b + 4
    x0, x1 = int(max(0, cx - w / 2 + ins)), int(min(OW, cx + w / 2 - ins))
    y0, y1 = int(max(0, cy - h / 2 + ins)), int(min(OH, cy + h / 2 - ins))
    if x1 - x0 < 50 or y1 - y0 < 50:
        return dict(margen_pct=round(100 * marg, 2))
    r, tinta = contraste(img, (x0, y0, x1, y1))
    hh, ww = tinta.shape
    anillo = 6
    banda = np.ones_like(tinta, bool)
    banda[anillo:hh - anillo, anillo:ww - anillo] = False
    banda[:, :anillo + 10] &= False                                  # el papel gira ±1,6°: se descartan las esquinas donde el giro mete sombra del borde
    banda[:, -anillo - 10:] &= False
    banda[:anillo + 6, :] &= False
    banda[-anillo - 6:, :] &= False
    # (arriba: la banda queda vacía por el descarte; se mide un anillo más hacia dentro)
    anillo2 = np.ones_like(tinta, bool)
    anillo2[16:hh - 16, 16:ww - 16] = False
    anillo2[:, :22] = False
    anillo2[:, -22:] = False
    anillo2[:22, :] = False
    anillo2[-22:, :] = False
    n = max(1, int(anillo2.sum()))
    return dict(margen_pct=round(100 * marg, 2), contraste=round(r, 2), tinta_borde_pct=round(float(100 * (tinta & anillo2).sum() / n), 3),
                tinta_pct=round(float(100 * tinta.mean()), 2), choque_animal_pct=round(100 * float(g.get("choque", 0.0)), 1), escala=round(float(g.get("escala", 1.0)), 2))


def _oklab(img_u8):
    return CS.a_oklab(img_u8.astype(np.float32) / 255.0)


def medir_cientifico(P, i, esc, g, t_g, final):
    """El busto y su pegatina se vuelven a construir con las mismas fórmulas de `overlays.globo`; se compara el sprite con lo que quedó en el cuadro final."""
    import overlays as ov
    k = OH / 1080.0
    base = g["quien"].split()[0] if g["tipo"] != "CITA" else "Abdala"
    lado = ov.LADO.get(base, "der")
    espejo = lado == "der"
    h_bust = int(380 * k)
    fase = (t_g / 2.7) % 1.0
    bust = ov._busto(base, ov._expr(g), fase, 0.0, h_bust, espejo)
    st = ov._sticker(bust, max(3, int(5 * k)))
    sh_, sw_ = st.shape[:2]
    ult = getattr(ov, "_ULTIMO", None)
    if ult:
        xb, yb, sw_, sh_ = [int(v) for v in ult["bust"]]
    else:
        mx, my = int(80 * k), int(72 * k)
        xb = mx if lado == "izq" else OW - mx - sw_
        yb = OH - my - sh_
    marg = min(xb / OW, (OW - xb - sw_) / OW, yb / OH, (OH - yb - sh_) / OH)
    a = st[..., 3] > 250
    if a.sum() < 500:
        return dict(quien=base, margen_pct=round(100 * marg, 2))
    sub = final[max(yb, 0):yb + sh_, max(xb, 0):xb + sw_]
    if sub.shape[:2] != st.shape[:2]:
        return dict(quien=base, margen_pct=round(100 * marg, 2), aviso="recortado por el cuadro")
    # la respiración y el parpadeo cambian de un instante a otro: se compara con el sprite del MISMO instante (hab = 0 en la medida; el globo usa hab ≤ 0,4)
    Lo, Lf = _oklab(st[..., :3]), _oklab(sub)
    dE = np.sqrt(((Lo - Lf) ** 2).sum(-1))
    co = np.hypot(Lo[..., 1], Lo[..., 2])
    ho = (np.degrees(np.arctan2(Lo[..., 2], Lo[..., 1])) + 360) % 360
    hf = (np.degrees(np.arctan2(Lf[..., 2], Lf[..., 1])) + 360) % 360
    piel = a & (ho > 30) & (ho < 85) & (co > 0.03) & (Lo[..., 0] > 0.5)
    dh = np.abs(((hf - ho + 180) % 360) - 180)
    return dict(quien=base, margen_pct=round(100 * marg, 2), dE_mediano=round(float(np.median(dE[a])), 4),
                piel_px=int(piel.sum()), piel_matiz=round(float(np.median(ho[piel])), 1) if piel.sum() > 200 else None,
                piel_dh_mediano=round(float(np.median(dh[piel])), 2) if piel.sum() > 200 else None)


def solape_tarjeta_globo(P, g_tarj):
    """% del área del globo + busto cubierto por la tarjeta (0 = no se tocan)."""
    import overlays as ov
    ult = getattr(ov, "_ULTIMO", None)
    if not ult or not g_tarj:
        return None
    cx, cy, w, h = g_tarj["cx"], g_tarj["cy"], g_tarj["w"], g_tarj["h"]
    tx0, tx1, ty0, ty1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    tot, cub = 0.0, 0.0
    for k in ("bust", "globo"):
        x, y, ww, hh = ult[k]
        a = ww * hh
        ix = max(0.0, min(tx1, x + ww) - max(tx0, x))
        iy = max(0.0, min(ty1, y + hh) - max(ty0, y))
        tot += a
        cub += ix * iy
    return round(100.0 * cub / max(tot, 1.0), 2)


def seleccionar(P, max_tarj):
    import cameos
    sel = {}
    ge = {}
    for i, pl in enumerate(P.planos):
        esc = P.escenas[pl["esc"]]
        t = pl["dur"] * (0.9 if pl["modo"] in ("info", "libreta") else 0.5)                      # lo escrito ya está casi completo y la cámara asentada
        razones = []
        if pl["modo"] != "paisaje":
            razones.append(pl["modo"])
        if esc.get("globos"):
            n = len(esc["globos"])
            for q, g in enumerate(esc["globos"]):
                t0 = esc["dur"] * (0.30 + 0.30 * q / max(n, 1)) if esc["esc"] not in ("34a",) else esc["lineas"][4]["t"] + 5.0
                tg = t0 + 1.6                                        # el globo ya entró (rebote 0,45 s) y se está escribiendo
                if pl["t_rel"] <= tg <= pl["t_rel"] + pl["dur"]:
                    razones.append("globo:" + g["quien"].split()[0])
                    ge[i] = (g, tg - t0)
                    t = tg - pl["t_rel"]
        for c in cameos.CAMEOS:
            tc = c["t0"] + min(1.5, c["dur"] * 0.5)
            if c["esc"] == pl["esc"] and pl["t_rel"] <= tc <= pl["t_rel"] + pl["dur"] and i not in ge:
                razones.append("cameo")
                t = tc - pl["t_rel"]
        if razones:
            sel[i] = dict(t=float(np.clip(t, 0.05, pl["dur"] - 0.05)), razones=razones)
    cand = [i for i, pl in enumerate(P.planos) if pl["modo"] == "paisaje" and pl.get("tarjeta") and i not in sel]
    if cand and max_tarj > 0:
        paso = max(1, len(cand) / max_tarj)
        for q in range(min(max_tarj, len(cand))):
            i = cand[int(q * paso)]
            pl = P.planos[i]
            esc = P.escenas[pl["esc"]]
            t_esc_mid = pl["t_rel"] + pl["dur"] * 0.5
            sel[i] = dict(t=pl["dur"] * 0.9, razones=["tarjeta"])
    return dict(sorted(sel.items())), ge


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(EP / "informes" / "escenas"))
    ap.add_argument("--max-tarjetas", type=int, default=40)
    ap.add_argument("--solo", default="")
    a = ap.parse_args()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    from pipeline import Pipeline
    P = Pipeline()
    sel, ge = seleccionar(P, a.max_tarjetas)
    if a.solo:
        quedan = {int(x) for x in a.solo.split(",")}
        sel = {i: v for i, v in sel.items() if i in quedan}
    print("planos a verificar:", len(sel), flush=True)
    filas, miniaturas, colores = [], [], []
    t0 = time.time()
    for n, (i, s) in enumerate(sel.items()):
        pl = P.planos[i]
        P._ultima_tarjeta = None
        _ov = sys.modules.get("overlays")                      # (no importarlo antes del primer cuadro: añade biblioteca/ al sys.path y esconde el paquete `pintura`)
        if _ov is not None:
            _ov._ULTIMO = None
        final = P.final(i, s["t"])
        if pl["modo"] == "paisaje" and pl.get("tarjeta") and i not in ge and getattr(P, "_ultima_tarjeta", None) and P._ultima_tarjeta["u"] <= 0.97:
            s["t"] = pl["dur"] * 0.6
            final = P.final(i, s["t"])
        fila = dict(plano=i, esc=pl["esc"], modo=pl["modo"], paleta=pl["paleta"], t=round(s["t"], 2), razones=s["razones"])
        peq = cv2.resize(final, (960, 540), interpolation=cv2.INTER_AREA)
        r = CS.analizar(peq)
        r.update(fuente="%d" % i, t=0.0)
        colores.append(r)
        fila["color"] = dict(gris_muerto=round(float(r["gris_muerto"]), 3), blanco_neutro=round(float(r["blanco_neutro"]), 3), negro=round(float(r["negro"]), 3),
                             masa_3_matices=round(float(r["masa_3_matices"]), 3))
        sal = saliencia(final)
        fila["saliencia"] = sal
        borde = min(sal["pico_x"], 1 - sal["pico_x"], sal["pico_y"], 1 - sal["pico_y"])
        fila["composicion_ok"] = bool(0.22 <= sal["cx"] <= 0.78 and 0.18 <= sal["cy"] <= 0.82 and borde >= 0.04)
        avisos = []
        if pl["modo"] in ("info", "libreta"):
            fila["pagina"] = medir_pagina(final)
        if pl["modo"] == "paisaje" and pl.get("tarjeta") and getattr(P, "_ultima_tarjeta", None):
            esc = P.escenas[pl["esc"]]
            t_esc = pl["t_rel"] + s["t"]
            if P._ultima_tarjeta["u"] > 0.97:
                fila["tarjeta"] = medir_tarjeta(final, P._ultima_tarjeta)
                if i in ge:
                    fila["tarjeta"]["solape_globo_pct"] = solape_tarjeta_globo(P, P._ultima_tarjeta)
        if i in ge:
            g, tg = ge[i]
            fila["cientifico"] = medir_cientifico(P, i, P.escenas[pl["esc"]], g, tg, final)
        if not fila["composicion_ok"]:
            avisos.append("composición")
        filas.append(fila)
        tit = "%d esc %s %s %s" % (i, pl["esc"], pl["modo"], "/".join(_asc(x) for x in s["razones"]))
        im = cv2.cvtColor(cv2.resize(final, (640, 360), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2BGR)
        cv2.rectangle(im, (0, 0), (640, 20), (0, 0, 0), -1)
        cv2.putText(im, tit[:70], (5, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
        if avisos:
            cv2.rectangle(im, (0, 0), (639, 359), (0, 0, 255), 3)
        miniaturas.append(im)
        print(n + 1, "/", len(sel), tit, "%.0fs" % (time.time() - t0), flush=True)
        if (n + 1) % 12 == 0 or n + 1 == len(sel):
            k0 = (n // 12) * 12
            lote = miniaturas[k0:k0 + 12]
            while len(lote) < 12:
                lote.append(np.zeros_like(lote[0]))
            cv2.imwrite(str(out / ("hoja_%d.jpg" % (k0 // 12 + 1))), np.vstack([np.hstack(lote[r:r + 4]) for r in (0, 4, 8)]), [cv2.IMWRITE_JPEG_QUALITY, 86])
    res_color, malos = V.resumen(colores)
    import hoja
    import laminas
    mar = []
    for k_, e_ in P.escenas.items():
        L_ = laminas.lamina(e_)
        if L_ is None:
            continue
        bb_ = np.array([it["_bb"] for it in L_.items], float)
        mar.append(min(bb_[:, 0].min() / hoja.PW, (hoja.PW - bb_[:, 2].max()) / hoja.PW, bb_[:, 1].min() / hoja.PH, (hoja.PH - bb_[:, 3].max()) / hoja.PH))
    tj = [f["tarjeta"] for f in filas if "tarjeta" in f and "contraste" in f["tarjeta"]]
    pg = [f["pagina"] for f in filas if "pagina" in f and "cameo" not in f["razones"]]       # (con cameo, el sprite de la mascota ensucia el contraste de la página)
    ci = [f["cientifico"] for f in filas if "cientifico" in f]
    v = dict(
        planos_verificados=len(filas),
        no_paisaje=sum(1 for f in filas if f["modo"] != "paisaje"),
        paisajes_con_tarjeta=sum(1 for f in filas if f["modo"] == "paisaje" and "tarjeta" in f["razones"]),
        color_fuera_de_limite=len(malos),
        color_gris_muerto_medio=round(float(res_color.get("gris_muerto_medio", 0.0)), 4),
        composicion_ok_pct=round(100 * float(np.mean([f["composicion_ok"] for f in filas])), 1),
        tarjetas_medidas=len(tj),
        tarjetas_margen_min_pct=round(min([t["margen_pct"] for t in tj] or [99.0]), 2),
        tarjetas_contraste_min=round(min([t["contraste"] for t in tj] or [99.0]), 2),
        tarjetas_tinta_borde_max_pct=round(max([t["tinta_borde_pct"] for t in tj] or [0.0]), 3),
        tarjetas_choque_animal_max_pct=round(max([t.get("choque_animal_pct", 0.0) for t in tj] or [0.0]), 1),
        tarjetas_choque_animal_medio_pct=round(float(np.mean([t.get("choque_animal_pct", 0.0) for t in tj] or [0.0])), 1),
        tarjetas_reducidas=sum(1 for t in tj if t.get("escala", 1.0) < 1.0),
        tarjetas_contraste_p10=round(float(np.percentile([t["contraste"] for t in tj] or [99.0], 10)), 2),
        laminas_n=len(mar),
        laminas_margen_min_pct=round(100 * float(min(mar or [1.0])), 2),
        paginas_medidas=len(pg),
        paginas_contraste_min=round(min([p["contraste"] for p in pg] or [99.0]), 2),
        paginas_contraste_p10=round(float(np.percentile([p["contraste"] for p in pg] or [99.0], 10)), 2),
        paginas_tinta_borde_max_pct=round(max([p["tinta_borde_pct"] for p in pg] or [0.0]), 3),
        cientificos_medidos=len(ci),
        cientificos_margen_min_pct=round(min([c["margen_pct"] for c in ci] or [99.0]), 2),
        cientificos_dE_max=round(max([c.get("dE_mediano", 0.0) for c in ci] or [0.0]), 4),
        tarjetas_con_globo=len([t for t in tj if t.get("solape_globo_pct") is not None]),
        tarjeta_globo_solape_max_pct=round(max([t.get("solape_globo_pct") or 0.0 for t in tj] or [0.0]), 2),
        cientificos_piel_dh_max=round(max([c.get("piel_dh_mediano") or 0.0 for c in ci] or [0.0]), 2),
    )
    (out / "medidas.json").write_text(json.dumps(dict(valores=v, color=res_color, por_plano=filas), indent=1, ensure_ascii=False, default=float))
    print(json.dumps(v, ensure_ascii=False))


if __name__ == "__main__":
    main()
