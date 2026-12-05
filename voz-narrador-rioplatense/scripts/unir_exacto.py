#!/usr/bin/env python3
"""Une las frases convertidas SIN tocar el ritmo: la salida dura lo mismo que el original y cada palabra
queda donde estaba (el guión da el ritmo a la voz, no al revés).

Cada frase se convirtió con 0,2 s de contexto de cada lado, así que dos frases vecinas se superponen
~0,4 s. En esa zona se elige el instante de menor energía (idealmente el hueco entre dos palabras, que
se conoce por la alineación CTC si se pasa --alineado) y se pasa de una frase a la otra con un cruce corto
corto cuyo ancho es el de la zona silenciosa común a las dos versiones (4-25 ms): así el corte cae en la oclusión de una
consonante o en el hueco entre palabras y no atraviesa una explosión. No se agrega ni se quita silencio.

Uso: python3 unir_exacto.py plan.json carpeta_convertida salida.wav [--alineado alineado.json] [--cruce 0.025]
Salida: salida.wav (misma frecuencia que las frases convertidas) y salida.cortes.json con cada unión.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HOP, VENTANA = 0.001, 0.006


def energia_db(y, sr):
    """Energía (dB, RMS) en ventanas de VENTANA s cada HOP s. El inicio de la ventana i es round(i * HOP * sr): no se redondea el
    paso en muestras (int(0,001 * 44100) = 44 en vez de 44,1 corría la escala de tiempo un 0,23 %, o sea 25 ms a los 11 s)."""
    ven = int(round(VENTANA * sr))
    n = max(int((len(y) - ven) / (HOP * sr)), 1)
    inicios = np.round(np.arange(n) * HOP * sr).astype(int)
    marcos = np.lib.stride_tricks.sliding_window_view(y, ven)[inicios]
    return 20 * np.log10(np.sqrt((marcos ** 2).mean(axis=1)) + 1e-9)


def t_de(i):
    return i * HOP + VENTANA / 2


def corte_optimo(ys, sr, frases, al, k, margen, ancho_max):
    """Corte entre la frase k y la k+1: silencioso en las DOS versiones. Devuelve (T, ancho del cruce, energía, profundidad, hueco).
    Cada versión de una misma palabra sale del modelo con hasta ~20 ms de diferencia, así que las oclusiones de las dos
    versiones coinciden solo en unos pocos ms; el cruce se limita a esa zona común para no mezclar la explosión de una
    versión con el silencio de la otra."""
    f0, f1 = frases[k], frases[k + 1]
    zona = (f1["t_audio_inicio"] + margen, f0["t_audio_fin"] - margen)  # contenida en ambas frases
    e0, e1 = energia_db(ys[k], sr), energia_db(ys[k + 1], sr)
    ts = np.arange(zona[0], zona[1], HOP)
    i0 = np.clip(np.round((ts - f0["t_audio_inicio"] - VENTANA / 2) / HOP).astype(int), 0, len(e0) - 1)
    i1 = np.clip(np.round((ts - f1["t_audio_inicio"] - VENTANA / 2) / HOP).astype(int), 0, len(e1) - 1)
    comb = np.maximum(e0[i0], e1[i1])
    hueco = None
    if al[k] and al[k + 1]:
        idx = str(f0["sitio_fin"]["idx"])
        fp = al[k]["fronteras"].get(idx, {}).get("fin_previa")
        sg = al[k + 1]["fronteras"].get(idx, {}).get("inicio_siguiente")
        if fp is not None and sg is not None:
            hueco = (f0["t_audio_inicio"] + fp, f1["t_audio_inicio"] + sg)
    penal = np.zeros(len(ts))
    if hueco:  # fuera del hueco entre palabras (según la alineación), el corte "cuesta" 10 dB
        penal = np.where((ts >= hueco[0] - 0.02) & (ts <= hueco[1] + 0.02), 0.0, 10.0)
    costo = comb + penal
    j = int(np.argmin(costo))
    umbral = costo[j] + 5.0  # zona común "igual de silenciosa": hasta 5 dB sobre el mínimo
    r0 = r1 = j
    while r0 > 0 and costo[r0 - 1] <= umbral:
        r0 -= 1
    while r1 < len(ts) - 1 and costo[r1 + 1] <= umbral:
        r1 += 1
    T = float((ts[r0] + ts[r1]) / 2)
    ancho = float(np.clip(ts[r1] - ts[r0], 0.004, ancho_max))
    T = float(np.clip(T, zona[0] + ancho / 2, zona[1] - ancho / 2))
    local = comb[max(j - 120, 0):j + 120]
    return T, ancho, float(comb[j]), float(np.percentile(local, 90) - comb[j]), hueco


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plan")
    ap.add_argument("convertidas")
    ap.add_argument("salida")
    ap.add_argument("--alineado")
    ap.add_argument("--cruce", type=float, default=0.025, help="ancho máximo del cruce entre frases (s)")
    ap.add_argument("--margen", type=float, default=0.04, help="margen (s) con el borde de la zona superpuesta")
    a = ap.parse_args()
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    frases = plan["frases"]
    al = json.loads(Path(a.alineado).read_text(encoding="utf-8"))["frases"] if a.alineado else [None] * len(frases)

    ys, sr = [], None
    for f in frases:
        y, s = sf.read(str(Path(a.convertidas) / f["archivo"]), dtype="float32")
        sr = sr or s
        assert s == sr, "todas las frases deben tener la misma frecuencia"
        ys.append(y)
    total = frases[-1]["t_audio_fin"]
    n_total = int(round(total * sr))
    cortes = []
    for k in range(len(frases) - 1):
        T, ancho, e, prof, hueco = corte_optimo(ys, sr, frases, al, k, a.margen, a.cruce)
        cortes.append({"entre": [frases[k]["archivo"], frases[k + 1]["archivo"]], "corte_s": round(T, 4),
                       "ancho_cruce_ms": round(ancho * 1000, 1), "energia_db": round(e, 1), "profundidad_db": round(prof, 1),
                       "hueco_entre_palabras_s": [round(h, 3) for h in hueco] if hueco else None,
                       "dentro_del_hueco": bool(hueco and hueco[0] - 0.02 <= T <= hueco[1] + 0.02)})
    salida = np.zeros(n_total, dtype="float32")
    t_ = np.arange(n_total) / sr
    for k, f in enumerate(frases):
        g = np.ones(n_total, dtype="float32")
        if k > 0:  # entra con un fundido (cos² / sin² complementarios) centrado en su corte inicial
            T, w = cortes[k - 1]["corte_s"], cortes[k - 1]["ancho_cruce_ms"] / 1000
            x = np.clip((t_ - (T - w / 2)) / w, 0, 1)
            g *= np.sin(x * np.pi / 2) ** 2
        if k < len(frases) - 1:
            T, w = cortes[k]["corte_s"], cortes[k]["ancho_cruce_ms"] / 1000
            x = np.clip((t_ - (T - w / 2)) / w, 0, 1)
            g *= np.cos(x * np.pi / 2) ** 2
        i0 = int(round(f["t_audio_inicio"] * sr))
        # solo se suma donde la ganancia no es cero y la frase existe
        activo = np.flatnonzero(g > 0)
        if len(activo) == 0:
            continue
        lo, hi = max(activo[0], i0), min(activo[-1] + 1, i0 + len(ys[k]), n_total)
        salida[lo:hi] += g[lo:hi] * ys[k][lo - i0:hi - i0]
    sf.write(a.salida, salida, sr)
    # control de clics: salto máximo de muestra a muestra a ±3 ms de cada unión, frente al percentil 99 de ±250 ms
    for c in cortes:
        i, w, W = int(c["corte_s"] * sr), int(0.003 * sr), int(0.25 * sr)
        c["salto_union"] = round(float(np.abs(np.diff(salida[i - w:i + w])).max()), 4)
        c["salto_p99_alrededor"] = round(float(np.percentile(np.abs(np.diff(salida[max(i - W, 0):i + W])), 99)), 4)
    Path(a.salida).with_suffix(".cortes.json").write_text(
        json.dumps({"duracion_s": round(len(salida) / sr, 3), "cortes": cortes}, indent=1, ensure_ascii=False), encoding="utf-8")
    prof = [c["profundidad_db"] for c in cortes]
    print(f"{a.salida}: {len(salida) / sr:.2f} s (original {total:.2f} s) | {len(cortes)} uniones, profundidad mediana "
          f"{np.median(prof):.0f} dB, mínima {min(prof):.0f} dB | en el hueco entre palabras: "
          f"{sum(c['dentro_del_hueco'] for c in cortes)} de {len(cortes)} | clics (salto > 2x el p99): "
          f"{sum(c['salto_union'] > 2 * c['salto_p99_alrededor'] for c in cortes)} de {len(cortes)}")


if __name__ == "__main__":
    sys.exit(main())
