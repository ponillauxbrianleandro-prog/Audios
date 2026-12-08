#!/usr/bin/env python3
"""Hoja de contacto ANTES (v2) / DESPUÉS (v3) del etalonaje por composición, una fila por cada combinación paleta · luz · clima de los planos de paisaje,
más tres medidas (ronda 2: el autor pidió verlo escena por escena).

  .venv_render/bin/python render/hoja_color_v3.py [--salida informes/color_v3] [--filas 5]

Cada fila: CRUDO (sin etalonar) | v2 (`grade_v2`, fuerza 0,90) | v3 (`grade`, fuerza `CS.FUERZA`), cuadro del medio del plano, con la misma exposición fija del plano.
Escribe `hoja_N.jpg` y `medidas.json`:
  · validador de color (`validar_color.resumen`): gris muerto, masa de croma en 3 matices, luz teñida, blanco neutro — v2 y v3 pasan los dos: NO distinguen lo pedido;
  · retención del matiz propio: fracción de los píxeles coloridos del crudo (croma ≥ 0,04, sin el 30 % superior = cielo/atmósfera) cuyo matiz queda a ≤ 35° tras el etalonaje;
  · croma del cielo (franja alta): el cielo SÍ debe tomar el color guía.
Ronda 2: v3 conserva más matiz que v2 en 21 de 25 escenas (0,600 vs 0,544; desvío mediano 35,8° vs 42,5°); mejora modesta en números, visible en cielo/luz y en el animal.
"""
import argparse
import json
import sys
import time
import unicodedata
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import color_script as CS  # noqa: E402
import validar_color as V  # noqa: E402

EP = AQUI.parent


def _asc(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def _lch(rgb01):
    lab = CS.a_oklab(rgb01.astype(np.float32))
    c = np.hypot(lab[..., 1], lab[..., 2])
    h = (np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) + 360) % 360
    return lab[..., 0], c, h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(EP / "informes" / "color_v3"))
    ap.add_argument("--filas", type=int, default=5)
    a = ap.parse_args()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    from pipeline import Pipeline
    P = Pipeline()
    elegidos = {}
    for i, pl in enumerate(P.planos):
        if pl["modo"] == "paisaje":
            elegidos.setdefault((pl["paleta"], pl["luz"], pl["clima"]), i)
    t0 = time.time()
    filas_hoja, med = [], dict(raw=[], v2=[], v3=[])
    ret, cielo = [], []
    for n, ((pal, luz, clima), i) in enumerate(sorted(elegidos.items(), key=lambda kv: kv[1])):
        pl = P.planos[i]
        t = pl["dur"] * 0.5
        raw = P._crudo(pl, t)
        norm = P._norma(i)
        v2 = CS.grade_v2(raw, pal, luz, clima, t=pl["t0"] + t, fuerza=0.90, norm=norm)
        v3 = CS.grade(raw, pal, luz, clima, t=pl["t0"] + t, fuerza=CS.FUERZA, norm=norm)
        imgs = {k: cv2.resize((np.clip(v, 0, 1) * 255 + 0.5).astype(np.uint8), (960, 540), interpolation=cv2.INTER_AREA) for k, v in (("raw", raw), ("v2", v2), ("v3", v3))}
        for k, im in imgs.items():
            r = CS.analizar(im)
            r.update(fuente="%d_%s" % (i, k), t=0.0)
            med[k].append(r)
        Lr, cr, hr = _lch(imgs["raw"] / 255.0)
        H = Lr.shape[0]
        zona = np.zeros_like(cr, bool)
        zona[int(H * 0.30):] = True
        col = (cr >= 0.04) & zona
        fila = dict(plano=i, paleta=pal, luz=luz, clima=clima, pix_colorido=round(float(col.mean()), 3))
        for k in ("v2", "v3"):
            _, c, h = _lch(imgs[k] / 255.0)
            dh = np.abs(((h - hr + 180) % 360) - 180)
            fila[k + "_matiz_conservado"] = round(float((dh[col] < 35).mean()), 3) if col.sum() > 200 else None
            fila[k + "_dh_mediana"] = round(float(np.median(dh[col])), 1) if col.sum() > 200 else None
        for k in ("raw", "v2", "v3"):
            fila[k + "_cielo_croma"] = round(float(_lch(imgs[k] / 255.0)[1][: int(H * 0.12)].mean()), 3)
        ret.append(fila)
        tit = "%s | %s | %s (plano %d)" % (_asc(pal), _asc(luz), _asc(clima), i)
        cols = []
        for k, rot in (("raw", "CRUDO  " + tit), ("v2", "ANTES v2"), ("v3", "DESPUES v3")):
            im = cv2.cvtColor(cv2.resize(imgs[k], (560, 315), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2BGR)
            cv2.rectangle(im, (0, 0), (560, 22), (0, 0, 0), -1)
            cv2.putText(im, rot, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            cols.append(im)
        filas_hoja.append(np.hstack(cols))
        print(n, tit, "%.0fs" % (time.time() - t0), flush=True)
    for h0 in range(0, len(filas_hoja), a.filas):
        cv2.imwrite(str(out / ("hoja_%d.jpg" % (h0 // a.filas + 1))), np.vstack(filas_hoja[h0: h0 + a.filas]), [cv2.IMWRITE_JPEG_QUALITY, 88])
    res = {}
    for k in ("raw", "v2", "v3"):
        r, malos = V.resumen(med[k])
        res[k] = dict(resumen=r, fuera_de_limite=[f["fuente"] for f in malos])
    v = [f for f in ret if f["v3_matiz_conservado"] is not None]
    res["retencion"] = dict(escenas=len(v), v2_matiz_conservado=round(float(np.mean([f["v2_matiz_conservado"] for f in v])), 3), v3_matiz_conservado=round(float(np.mean([f["v3_matiz_conservado"] for f in v])), 3),
                            v2_dh_mediana=round(float(np.mean([f["v2_dh_mediana"] for f in v])), 1), v3_dh_mediana=round(float(np.mean([f["v3_dh_mediana"] for f in v])), 1),
                            v3_mejor_que_v2_en=int(sum(f["v3_matiz_conservado"] > f["v2_matiz_conservado"] for f in v)),
                            cielo_croma={k: round(float(np.mean([f[k + "_cielo_croma"] for f in ret])), 3) for k in ("raw", "v2", "v3")}, por_escena=ret)
    (out / "medidas.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float))
    r = res["retencion"]
    print("v3 ok=%s · retención matiz v2 %.3f → v3 %.3f (mejor en %d de %d) · croma cielo crudo/v2/v3 %s" % (res["v3"]["resumen"]["ok"], r["v2_matiz_conservado"], r["v3_matiz_conservado"], r["v3_mejor_que_v2_en"], r["escenas"], r["cielo_croma"]))


if __name__ == "__main__":
    main()
