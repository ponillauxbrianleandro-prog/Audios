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
UMBRAL_PARPADEO = 20.0    # residuo medio de brillo (0–255) tras compensar el movimiento. Calibrado mirando los peores planos (follaje denso con paralaje da 12–26 sin que haya parpadeo real)


def _leer(ruta, cuadro0, cuantos, ancho=480):
    """Lee `cuantos` cuadros CONSECUTIVOS y exactos desde `cuadro0` con ffmpeg (la búsqueda por cuadro de OpenCV en .mkv cae en cualquier lado y falseaba las medidas)."""
    h = int(round(ancho * 9 / 16))
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{cuadro0 / 24.0:.4f}", "-i", str(ruta), "-frames:v", str(cuantos), "-vf", f"scale={ancho}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    b = subprocess.run(cmd, capture_output=True).stdout
    n = len(b) // (ancho * h * 3)
    return [np.frombuffer(b[i * ancho * h * 3:(i + 1) * ancho * h * 3], np.uint8).reshape(h, ancho, 3) for i in range(n)]


def _n_cuadros(ruta):
    cap = cv2.VideoCapture(str(ruta))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    return n


def phash(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    d = cv2.dct(g)[:8, :8]
    med = np.median(d[1:].ravel())
    return (d > med).ravel()


def medir_plano(ruta):
    n = _n_cuadros(ruta)
    if n < 12:
        return None
    a = max(1, n // 3)
    fr = _leer(ruta, a, 8)
    if len(fr) < 8:
        return None
    g = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in fr]
    # movimiento: flujo óptico medio entre dos cuadros separados 0,25 s (6 cuadros)
    fl = cv2.calcOpticalFlowFarneback(g[0], g[6], None, 0.5, 3, 15, 3, 5, 1.2, 0)
    mov = float(np.mean(np.hypot(fl[..., 0], fl[..., 1])))
    # parpadeo: diferencia de brillo entre cuadros SEGUIDOS en el tercio superior, RESTANDO el movimiento (se compensa con el flujo): lo que queda es lo que aparece o
    # desaparece de un cuadro al siguiente sin explicación de cámara (hojas que titilan, orden de pintor inestable). `parpadeo_bruto` es la diferencia sin compensar.
    h3 = g[0].shape[0] // 3
    res, bruto = [], []
    for k in (3, 4, 5):
        f2 = cv2.calcOpticalFlowFarneback(g[k + 1], g[k], None, 0.5, 3, 15, 3, 5, 1.2, 0)     # de k+1 hacia k
        hh, ww = g[k].shape
        gx, gy = np.meshgrid(np.arange(ww, dtype=np.float32), np.arange(hh, dtype=np.float32))
        comp = cv2.remap(g[k], gx + f2[..., 0], gy + f2[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        res.append(float(np.mean(np.abs(g[k + 1][:h3].astype(np.float32) - comp[:h3].astype(np.float32)))))
        bruto.append(float(np.mean(np.abs(g[k + 1][:h3].astype(np.float32) - g[k][:h3].astype(np.float32)))))
    medio = _leer(ruta, n // 2, 1)
    if not medio:
        return None
    return dict(mov=mov, parpadeo=float(np.mean(res)), parpadeo_bruto=float(np.mean(bruto)), hash=phash(medio[0]).tolist(), n=n)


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
    parpadean = [i for i, v in res.items() if v["parpadeo"] > UMBRAL_PARPADEO]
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
        from pintura import tomas_nuevas as TN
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
