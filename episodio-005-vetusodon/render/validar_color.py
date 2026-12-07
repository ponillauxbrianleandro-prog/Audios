#!/usr/bin/env python3
"""Validador de color del documental (la regla del autor: «no existe gris, no existe blanco, no existe negro»).

  python validar_color.py [--shots video/cache/v5/shots] [--cada 1.0] [--salida video/cache/v5/validacion_color.json] [--hoja hoja.jpg]
  python validar_color.py --video parte1.mp4 --cada 1.0          (también acepta un video completo)

Por cada fotograma muestreado mide (con `color_script.analizar`, OKLab, mitad de resolución):
  gris     fracción de píxeles con croma < 0,018           límite medio ≤ 0,02 · límite por cuadro ≤ 0,08
  blanco   fracción con min(R,G,B) > 0,93                   límite por cuadro ≤ 0,004
  negro    fracción con max(R,G,B) < 0,06                   límite por cuadro ≤ 0,004
  matiz    matiz dominante y su fracción del croma          informativo: media ≥ 0,55 (escenas «de un color»); los cuadros con collage (info/gag) pueden bajar
Sale con código 1 si algún límite medio se incumple o si más del 3 % de los cuadros pasan el límite por cuadro.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import color_script as CS  # noqa: E402

EP = AQUI.parent
LIM = dict(gris_medio=0.02, gris_cuadro=0.08, blanco_cuadro=0.004, negro_cuadro=0.004, dominante_medio=0.55,
           # v3 (ronda 2: composición de 1–3 colores guía, luz blanca teñida permitida; declarados ANTES de medir)
           gris_muerto_medio=0.01, blanco_neutro_cuadro=0.004, masa_3_matices_medio=0.80, luz_tenida_medio=0.50, salto_matiz_max=45.0)


def cuadros(ruta, cada):
    cap = cv2.VideoCapture(str(ruta))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    paso = max(1, int(round(cada * fps)))
    for f in range(paso // 2, max(n, 1), paso):
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, im = cap.read()
        if not ok:
            break
        yield f / fps, cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
    cap.release()


def medir(entradas, cada, hoja=None):
    filas, miniaturas = [], []
    for nombre, ruta in entradas:
        for t, im in cuadros(ruta, cada):
            r = CS.analizar(im)
            r.update(fuente=nombre, t=round(t, 2))
            filas.append(r)
            if hoja is not None and len(filas) % 6 == 0:
                miniaturas.append(cv2.resize(im, (240, 135), interpolation=cv2.INTER_AREA))
    return filas, miniaturas


def resumen(filas):
    g = np.array([f["gris"] for f in filas]); b = np.array([f["blanco"] for f in filas]); n = np.array([f["negro"] for f in filas])
    dom = np.array([f["fraccion_dominante"] for f in filas])
    v3 = "masa_3_matices" in filas[0]
    if v3:       # el blanco teñido está permitido: «blanco» = neutro; «gris» = muerto (croma < 0,012)
        malos = [f for f in filas if f["gris_muerto"] > LIM["gris_cuadro"] or f["blanco_neutro"] > LIM["blanco_neutro_cuadro"] or f["negro"] > LIM["negro_cuadro"]]
    else:
        malos = [f for f in filas if f["gris"] > LIM["gris_cuadro"] or f["blanco"] > LIM["blanco_cuadro"] or f["negro"] > LIM["negro_cuadro"]]
    out = dict(cuadros=len(filas), gris_medio=float(g.mean()), gris_p95=float(np.percentile(g, 95)), blanco_medio=float(b.mean()), negro_medio=float(n.mean()),
               dominante_medio=float(dom.mean()), croma_medio=float(np.mean([f["croma_medio"] for f in filas])),
               L_p1=float(np.mean([f["L_p1"] for f in filas])), L_p99=float(np.mean([f["L_p99"] for f in filas])),
               fuera_de_limite=len(malos), fraccion_fuera=len(malos) / max(len(filas), 1))
    if v3:
        out["gris_muerto_medio"] = float(np.mean([f["gris_muerto"] for f in filas]))
        out["masa_3_matices_medio"] = float(np.mean([f["masa_3_matices"] for f in filas]))
        out["luz_tenida_medio"] = float(np.mean([f["luz_tenida"] for f in filas if f["fraccion_brillo"] > 0.003] or [0.0]))
        out["blanco_neutro_medio"] = float(np.mean([f["blanco_neutro"] for f in filas]))
        # estabilidad temporal: salto del matiz dominante entre cuadros contiguos del MISMO plano (grados); los cambios de plano no cuentan
        saltos = []
        for a_, b_ in zip(filas[:-1], filas[1:]):
            if a_["fuente"] == b_["fuente"]:
                saltos.append(abs(((a_["matiz_dominante"] - b_["matiz_dominante"] + 180) % 360) - 180))
        out["salto_matiz_p95"] = float(np.percentile(saltos, 95)) if saltos else 0.0
        out["ok"] = bool(out["gris_muerto_medio"] <= LIM["gris_muerto_medio"] and out["fraccion_fuera"] <= 0.03 and out["masa_3_matices_medio"] >= LIM["masa_3_matices_medio"]
                         and out["luz_tenida_medio"] >= LIM["luz_tenida_medio"] and out["salto_matiz_p95"] <= LIM["salto_matiz_max"])
    else:
        out["ok"] = bool(out["gris_medio"] <= LIM["gris_medio"] and out["fraccion_fuera"] <= 0.03 and out["dominante_medio"] >= LIM["dominante_medio"])
    return out, malos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=str(EP / "video" / "cache" / "v5" / "shots"))
    ap.add_argument("--video", nargs="*", default=None)
    ap.add_argument("--cada", type=float, default=1.0)
    ap.add_argument("--salida", default=str(EP / "video" / "cache" / "v5" / "validacion_color.json"))
    ap.add_argument("--hoja", default=None)
    a = ap.parse_args()
    if a.video:
        entradas = [(Path(v).name, v) for v in a.video]
    else:
        entradas = [(f.stem, f) for f in sorted(Path(a.shots).glob("shot_*.mkv"))]
    if not entradas:
        sys.exit("no hay planos renderizados ni videos para medir")
    filas, mini = medir(entradas, a.cada, a.hoja)
    res, malos = resumen(filas)
    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    Path(a.salida).write_text(json.dumps(dict(resumen=res, limites=LIM, peores=sorted(malos, key=lambda f: -f["gris"])[:40]), ensure_ascii=False, indent=1))
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if malos:
        print("peores cuadros (gris/blanco/negro):")
        for f in sorted(malos, key=lambda f: -(f["gris"] + f["blanco"] + f["negro"]))[:12]:
            print(f"  {f['fuente']} t={f['t']:.1f}s  gris {f['gris']:.3f}  blanco {f['blanco']:.4f}  negro {f['negro']:.4f}")
    if a.hoja and mini:
        cols = 8
        mini += [np.zeros_like(mini[0])] * (-len(mini) % cols)
        filas_ = [np.hstack(mini[i:i + cols]) for i in range(0, len(mini), cols)]
        cv2.imwrite(a.hoja, cv2.cvtColor(np.vstack(filas_), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 82])
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
