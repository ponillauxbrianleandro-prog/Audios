#!/usr/bin/env python3
"""Paso 4 del pedido: compara el video renderizado con las referencias del autor (color y composición).

  python comparar_referencias.py [--shots video/cache/v5/shots] [--n 24] [--salida video/cache/v5/comparacion_referencias.json] [--hoja hoja.jpg]

Por cada paleta de escena (verde, ámbar, violeta, rojo, azul, ocre, ceniza) toma 1 cuadro del medio de hasta N planos de paisaje/gag y lo compara con su imagen de
referencia (assets/ref_local/*.jpg):
  · K-means (6 grupos, OKLab) de los píxeles: color más abundante (dominante), segundo (hojas/luz) y presencia del amarillo (matiz 80-110°, L > 0,55);
  · distancia de paleta ΔE (OKLab ×100) en los dos sentidos (cada grupo de la referencia → el grupo más cercano del video y al revés), ponderada por abundancia;
  · diferencia de matiz dominante y de matiz del segundo color (en grados).
«ocre» se compara con la mejor de otoño y bosque verde (es el tránsito entre ambos); «ceniza» con el bosque rojo.
Para opening / final (planos «intro» y «hotel») la referencia es el libro: la distancia de cada píxel a las rampas burdeos / oliva-dorado / crema de `PALETAS["libro"]`.
Los resultados son medidas, no veredictos: el video lleva animales, plantas y cielo que la foto de referencia no tiene.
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
REF = EP / "assets" / "ref_local"
MAPA = {"verde": ["bosque_verde"], "ambar": ["otono_naranja"], "violeta": ["cerezos_rosa"], "rojo": ["bosque_rojo"], "azul": ["noche_azul"],
        "ocre": ["otono_naranja", "bosque_verde"], "ceniza": ["bosque_rojo"]}
K = 6


def a_lab(img_rgb_u8, lado=240):
    h, w = img_rgb_u8.shape[:2]
    s = lado / max(h, w)
    im = cv2.resize(img_rgb_u8, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
    return CS.a_oklab(im.astype(np.float32) / 255).reshape(-1, 3)


def agrupar(lab, k=K):
    lab = np.ascontiguousarray(lab, np.float32)
    if len(lab) > 60000:
        lab = lab[np.random.default_rng(1).choice(len(lab), 60000, replace=False)]
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.2)
    _c, et, cen = cv2.kmeans(lab, k, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    n = np.bincount(et.ravel(), minlength=k).astype(np.float64)
    o = np.argsort(-n)
    return cen[o], n[o] / n.sum()


def lch_de(c):
    C = float(np.hypot(c[1], c[2]))
    return dict(L=round(float(c[0]), 3), C=round(C, 3), h=round(float((np.degrees(np.arctan2(c[2], c[1])) + 360) % 360), 1))


def difh(a, b):
    return float(abs(((a - b + 180) % 360) - 180))


def matices(lab):
    a, b = lab[:, 1], lab[:, 2]
    c = np.hypot(a, b)
    h = (np.degrees(np.arctan2(b, a)) + 360) % 360
    m = c > 0.03
    if m.sum() < 50:
        return 0.0, 0.0, 0.0
    hist = np.bincount((h[m] // 10).astype(np.int32) % 36, weights=c[m], minlength=36)
    hist = np.convolve(np.r_[hist[-3:], hist, hist[:3]], np.ones(7), mode="same")[3:-3]
    h1 = (int(np.argmax(hist)) * 10 + 5) % 360
    d = np.abs(((np.arange(36) * 10 + 5 - h1 + 180) % 360) - 180)
    hist2 = np.where(d < 40, 0, hist)
    h2 = (int(np.argmax(hist2)) * 10 + 5) % 360
    amar = float(((h > 80) & (h < 110) & (c > 0.06) & (lab[:, 0] > 0.55)).mean())
    return float(h1), float(h2), amar


def dist_paletas(cr, wr, cv, wv):
    """ΔE OKLab×100: cada grupo de la referencia → el más cercano del video (ponderado por la referencia) y al revés; media de ambos sentidos."""
    d = np.linalg.norm(cr[:, None, :] - cv[None, :, :], axis=-1) * 100
    return float((d.min(1) * wr).sum()), float((d.min(0) * wv).sum())


def cuadro_medio(ruta):
    cap = cv2.VideoCapture(str(ruta))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, n // 2))
    ok, im = cap.read()
    cap.release()
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB) if ok else None


def tira(cen, w, ancho=320, alto=22):
    rgb = CS.de_oklab(cen.astype(np.float32))
    x = np.r_[0, np.cumsum(w)] * ancho
    out = np.zeros((alto, ancho, 3), np.uint8)
    for i in range(len(cen)):
        out[:, int(x[i]):int(x[i + 1]) + 1] = (rgb[i] * 255 + .5).astype(np.uint8)
    return out


def libro_rampas():
    pts = {}
    for r in "ABC":
        pts[r] = np.array([CS.lch(*p) for p in CS.PALETAS["libro"][r]], np.float32)
    return pts


def comparar_libro(frames):
    R = libro_rampas()
    nombres = list(R)
    todos = np.concatenate([R[r] for r in nombres])
    et = np.concatenate([[i] * len(R[r]) for i, r in enumerate(nombres)])
    de, cuota = [], np.zeros(3)
    cuadros = []
    for im in frames:
        lab = a_lab(im)
        d = np.linalg.norm(lab[:, None, :] - todos[None, :, :], axis=-1)
        j = d.argmin(1)
        de.append(float(d.min(1).mean() * 100))
        cuota += np.bincount(et[j], minlength=3) / len(j)
        cuadros.append(lab)
    cen, w = agrupar(np.concatenate(cuadros))
    return dict(frames=len(frames), de_medio_a_la_rampa_mas_cercana=round(float(np.mean(de)), 2), cuota_rampas={r: round(float(c / len(frames)), 3) for r, c in zip(nombres, cuota)},
                grupos=[dict(lch_de(c), frac=round(float(f), 3)) for c, f in zip(cen, w)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=str(EP / "video" / "cache" / "v5" / "shots"))
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--salida", default=str(EP / "video" / "cache" / "v5" / "comparacion_referencias.json"))
    ap.add_argument("--hoja", default=str(EP / "video" / "cache" / "v5" / "comparacion_referencias.jpg"))
    a = ap.parse_args()
    planos = json.loads((AQUI / "planos.json").read_text())
    shots = Path(a.shots)
    salida, filas_hoja = {}, []
    refs = {}
    for nom in {n for v in MAPA.values() for n in v}:
        im = cv2.cvtColor(cv2.imread(str(REF / (nom + ".jpg"))), cv2.COLOR_BGR2RGB)
        lab = a_lab(im)
        cen, w = agrupar(lab)
        refs[nom] = dict(img=im, lab=lab, cen=cen, w=w, mat=matices(lab))
    for pal, nombres in MAPA.items():
        idx = [i for i, p in enumerate(planos) if p["paleta"] == pal and p["modo"] in ("paisaje", "gag") and (shots / ("shot_%04d.mkv" % i)).exists()]
        if not idx:
            salida[pal] = dict(error="sin planos renderizados")
            continue
        idx = [idx[int(k)] for k in np.linspace(0, len(idx) - 1, min(a.n, len(idx)))]
        frames = [f for f in (cuadro_medio(shots / ("shot_%04d.mkv" % i)) for i in idx) if f is not None]
        lab = np.concatenate([a_lab(f) for f in frames])
        cen, w = agrupar(lab)
        mat = matices(lab)
        mejor = None
        for nom in nombres:
            r = refs[nom]
            d1, d2 = dist_paletas(r["cen"], r["w"], cen, w)
            dm = (d1 + d2) / 2
            if mejor is None or dm < mejor["delta_e_medio"]:
                mejor = dict(referencia=nom, delta_e_ref_a_video=round(d1, 2), delta_e_video_a_ref=round(d2, 2), delta_e_medio=round(dm, 2),
                             dif_matiz_dominante=round(difh(mat[0], r["mat"][0]), 1), dif_matiz_segundo=round(difh(mat[1], r["mat"][1]), 1),
                             amarillo_ref=round(r["mat"][2], 3), amarillo_video=round(mat[2], 3))
        mejor.update(planos=len(idx), cuadros=len(frames), dominante_video=lch_de(cen[0]), segundo_video=lch_de(cen[1]),
                     dominante_ref=lch_de(refs[mejor["referencia"]]["cen"][0]), segundo_ref=lch_de(refs[mejor["referencia"]]["cen"][1]))
        salida[pal] = mejor
        r = refs[mejor["referencia"]]
        ref_img = cv2.resize(r["img"], (320, 180), interpolation=cv2.INTER_AREA)
        muestra = [cv2.resize(frames[k], (320, 180), interpolation=cv2.INTER_AREA) for k in np.linspace(0, len(frames) - 1, 3).astype(int)]
        fila = np.vstack([np.hstack([ref_img] + muestra), np.hstack([tira(r["cen"], r["w"])] + [tira(cen, w)] * 3)[:, :1280]])
        cv2.putText(fila, "%s  (dE %.1f)" % (pal, mejor["delta_e_medio"]), (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2, cv2.LINE_AA)
        filas_hoja.append(fila)
    # opening / final contra el libro
    libro = [i for i, p in enumerate(planos) if p["modo"] in ("intro", "hotel") and (shots / ("shot_%04d.mkv" % i)).exists()]
    if libro:
        idx = [libro[int(k)] for k in np.linspace(0, len(libro) - 1, min(a.n, len(libro)))]
        fr = [f for f in (cuadro_medio(shots / ("shot_%04d.mkv" % i)) for i in idx) if f is not None]
        salida["libro_opening_final"] = comparar_libro(fr)
        cen_l = np.array([CS.lch(*p) for r_ in "ABC" for p in CS.PALETAS["libro"][r_]], np.float32)
        tira_l = tira(cen_l, np.ones(len(cen_l)) / len(cen_l), 1280, 22)
        m = [cv2.resize(fr[k], (320, 180), interpolation=cv2.INTER_AREA) for k in np.linspace(0, len(fr) - 1, 4).astype(int)]
        filas_hoja.append(np.vstack([np.hstack(m), tira_l]))
    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    Path(a.salida).write_text(json.dumps(salida, ensure_ascii=False, indent=1))
    if filas_hoja:
        cv2.imwrite(a.hoja, cv2.cvtColor(np.vstack(filas_hoja), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print("%-10s %6s %6s %7s %7s  %s" % ("paleta", "ΔE", "Δh1°", "Δh2°", "amar.", "referencia"))
    for pal, r in salida.items():
        if "delta_e_medio" in r:
            print("%-10s %6.1f %6.0f %7.0f  %.2f/%.2f  %s" % (pal, r["delta_e_medio"], r["dif_matiz_dominante"], r["dif_matiz_segundo"], r["amarillo_video"], r["amarillo_ref"], r["referencia"]))
        elif "de_medio_a_la_rampa_mas_cercana" in r:
            print("libro (opening/final): ΔE medio a la rampa más cercana %.1f · cuota burdeos/oliva/crema %s" % (r["de_medio_a_la_rampa_mas_cercana"], r["cuota_rampas"]))
        else:
            print(pal, r)


if __name__ == "__main__":
    main()
