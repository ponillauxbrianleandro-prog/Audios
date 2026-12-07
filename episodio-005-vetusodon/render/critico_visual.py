#!/usr/bin/env python3
"""«Ojos» automáticos sobre los planos YA renderizados (video/cache/v5/shots/shot_NNNN.mkv). Mide, no opina.

  .venv_render/bin/python critico_visual.py [--desde 0] [--hasta 999] [--json salida.json]

Mide por plano de paisaje:
  · movimiento: flujo óptico medio (px/cuadro, Farneback a 480 px) entre dos cuadros separados 0,25 s → plano «congelado» si < 0,05 px
  · parpadeo: diferencia media de brillo cuadro a cuadro en el 3.er superior (cielo/follaje) → hojas que parpadean por orden de pintor mal resuelto
  · huella perceptual (pHash propio, DCT 8×8 de 32×32): dos planos de la MISMA escena con distancia de Hamming ≤ 10 «repiten lugar»
Y sobre la gramática de cámara (planos.json + asignación determinista): tipos de plano, repetición de tipo consecutivo, altura media de cámara.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
SHOTS = AQUI.parent / "video" / "cache" / "v5" / "shots"


def _cuadros(ruta, idx, ancho=480):
    """Lee los cuadros `idx` (lista ordenada) de un .mkv con OpenCV."""
    cap = cv2.VideoCapture(str(ruta))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    out = {}
    for i in idx:
        i = min(max(i, 0), max(n - 1, 0))
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, f = cap.read()
        if ok:
            h = int(f.shape[0] * ancho / f.shape[1])
            out[i] = cv2.resize(f, (ancho, h), interpolation=cv2.INTER_AREA)
    cap.release()
    return out, n


def phash(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    d = cv2.dct(g)[:8, :8]
    med = np.median(d[1:].ravel())
    return (d > med).ravel()


def medir_plano(ruta):
    cap = cv2.VideoCapture(str(ruta))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    if n < 8:
        return None
    a = max(1, n // 3)
    cu, _ = _cuadros(ruta, [a, a + 6, a + 7, n // 2])
    ks = sorted(cu)
    if len(ks) < 3:
        return None
    g0 = cv2.cvtColor(cu[ks[0]], cv2.COLOR_BGR2GRAY)
    g1 = cv2.cvtColor(cu[ks[1]], cv2.COLOR_BGR2GRAY)
    fl = cv2.calcOpticalFlowFarneback(g0, g1, None, 0.5, 3, 15, 3, 5, 1.2, 0)
    mov = float(np.mean(np.hypot(fl[..., 0], fl[..., 1])))
    h3 = g0.shape[0] // 3
    gb = cv2.cvtColor(cu[ks[1]], cv2.COLOR_BGR2GRAY)
    gc = cv2.cvtColor(cu[ks[2]], cv2.COLOR_BGR2GRAY)
    parp = float(np.mean(np.abs(gb[:h3].astype(np.float32) - gc[:h3].astype(np.float32))))
    return dict(mov=mov, parpadeo=parp, hash=phash(cu[ks[-1]]).tolist(), n=n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde", type=int, default=0)
    ap.add_argument("--hasta", type=int, default=10 ** 6)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    P = json.loads((AQUI / "planos.json").read_text())
    res = {}
    for i, p in enumerate(P):
        if i < a.desde or i > a.hasta or p["modo"] != "paisaje":
            continue
        f = SHOTS / f"shot_{i:04d}.mkv"
        if not f.exists():
            continue
        m = medir_plano(f)
        if m:
            res[i] = dict(m, esc=p["esc"], bioma=p["bioma"], accion=p["accion"])
    # ---- agregados
    mov = np.array([v["mov"] for v in res.values()])
    parp = np.array([v["parpadeo"] for v in res.values()])
    congel = [i for i, v in res.items() if v["mov"] < 0.05]
    parpadean = [i for i, v in res.items() if v["parpadeo"] > 6.0]
    # lugares repetidos: misma escena, pHash casi igual (planos NO consecutivos, o consecutivos con otro tipo)
    rep = []
    por_esc = {}
    for i, v in res.items():
        por_esc.setdefault(v["esc"], []).append(i)
    for esc, ids in por_esc.items():
        for x in range(len(ids)):
            for y in range(x + 1, len(ids)):
                d = int(np.sum(np.array(res[ids[x]]["hash"]) != np.array(res[ids[y]]["hash"])))
                if d <= 10:
                    rep.append((ids[x], ids[y], d))
    # ---- cámara (de la asignación determinista)
    sys.path.insert(0, str(AQUI))
    tipos = {}
    consec = 0
    try:
        import tomas_nuevas as TN
        asign = TN.planificar([dict(p, _i=i) for i, p in enumerate(P)])
        prev = None
        for i, p in enumerate(P):
            if p["modo"] != "paisaje":
                prev = None
                continue
            t = asign.get(i, {}).get("tipo", "?")
            tipos[t] = tipos.get(t, 0) + 1
            if t == prev:
                consec += 1
            prev = t
    except Exception as e:  # noqa: BLE001
        tipos = {"error": str(e)}
    out = dict(planos_medidos=len(res), movimiento_medio_px=float(mov.mean()) if len(mov) else 0, planos_congelados=congel, parpadeo_medio=float(parp.mean()) if len(parp) else 0,
               planos_con_parpadeo=parpadean, pares_lugar_repetido=rep, tipos_de_plano=tipos, mismo_tipo_consecutivo=consec)
    print(json.dumps(out, indent=1, ensure_ascii=False))
    if a.json:
        Path(a.json).write_text(json.dumps(dict(resumen=out, planos=res), ensure_ascii=False))


if __name__ == "__main__":
    main()
