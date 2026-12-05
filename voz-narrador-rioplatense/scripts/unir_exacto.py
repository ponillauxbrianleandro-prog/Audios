#!/usr/bin/env python3
"""Une las frases convertidas SIN tocar el ritmo: la salida dura lo mismo que el original y cada palabra
queda donde estaba (el guión da el ritmo a la voz, no al revés).

Cada frase se convirtió con 0,2 s de contexto de cada lado, así que dos frases vecinas se superponen
~0,4 s. En esa zona se elige el instante de menor energía (idealmente el hueco entre dos palabras, que
se conoce por la alineación CTC si se pasa --alineado) y se pasa de una frase a la otra con un cruce corto
de potencia constante. No se agrega ni se quita silencio.

Uso: python3 unir_exacto.py plan.json carpeta_convertida salida.wav [--alineado alineado.json] [--cruce 0.025]
Salida: salida.wav (misma frecuencia que las frases convertidas) y salida.cortes.json con cada unión.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HOP, VENTANA = 0.0025, 0.010


def energia_db(y, sr):
    paso, ven = int(HOP * sr), int(VENTANA * sr)
    n = max((len(y) - ven) // paso, 1)
    marcos = np.lib.stride_tricks.sliding_window_view(y, ven)[::paso][:n]
    return 20 * np.log10(np.sqrt((marcos ** 2).mean(axis=1)) + 1e-9)


def t_de(i):
    return i * HOP + VENTANA / 2


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plan")
    ap.add_argument("convertidas")
    ap.add_argument("salida")
    ap.add_argument("--alineado")
    ap.add_argument("--cruce", type=float, default=0.025, help="duración del cruce entre frases (s)")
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
    salida = np.zeros(int(round(total * sr)) + sr, dtype="float32")
    cortes, T_prev = [], None  # T_prev: instante (s, línea de tiempo original) donde empieza la frase actual

    # instantes de corte entre cada par de frases, en la línea de tiempo original
    for k in range(len(frases) - 1):
        f0, f1 = frases[k], frases[k + 1]
        zona = (f1["t_audio_inicio"] + a.margen, f0["t_audio_fin"] - a.margen)  # contenida en ambas frases
        e0 = energia_db(ys[k], sr)
        e1 = energia_db(ys[k + 1], sr)
        ts = np.arange(zona[0], zona[1], HOP)
        i0 = np.clip(np.round((ts - f0["t_audio_inicio"] - VENTANA / 2) / HOP).astype(int), 0, len(e0) - 1)
        i1 = np.clip(np.round((ts - f1["t_audio_inicio"] - VENTANA / 2) / HOP).astype(int), 0, len(e1) - 1)
        comb = np.maximum(e0[i0], e1[i1])  # el corte tiene que ser silencioso en las DOS versiones
        # el hueco entre palabras, si hay alineación: fin de la última palabra de k, inicio de la primera de k+1
        hueco = None
        if al[k] and al[k + 1]:
            idx = str(f0["sitio_fin"]["idx"])
            fp = al[k]["fronteras"].get(idx, {}).get("fin_previa")
            sg = al[k + 1]["fronteras"].get(idx, {}).get("inicio_siguiente")
            if fp is not None and sg is not None:
                hueco = (f0["t_audio_inicio"] + fp, f1["t_audio_inicio"] + sg)
        penal = np.zeros(len(ts))
        if hueco:  # fuera del hueco entre palabras, el corte "cuesta" 10 dB
            penal = np.where((ts >= hueco[0] - 0.02) & (ts <= hueco[1] + 0.02), 0.0, 10.0)
        j = int(np.argmin(comb + penal))
        T = float(ts[j])
        local = comb[max(j - 120, 0):j + 120]
        cortes.append({"entre": [f0["archivo"], f1["archivo"]], "corte_s": round(T, 3), "energia_db": round(float(comb[j]), 1),
                       "profundidad_db": round(float(np.percentile(local, 90) - comb[j]), 1),
                       "hueco_entre_palabras_s": [round(h, 3) for h in hueco] if hueco else None,
                       "dentro_del_hueco": bool(hueco and hueco[0] - 0.02 <= T <= hueco[1] + 0.02)})
    cruce = int(a.cruce * sr)
    Ts = [None] + [c["corte_s"] for c in cortes] + [None]
    for k, f in enumerate(frases):
        ini = 0.0 if Ts[k] is None else Ts[k]
        fin = total if Ts[k + 1] is None else Ts[k + 1]
        a_i = int(round((ini - f["t_audio_inicio"]) * sr))
        a_f = int(round((fin - f["t_audio_inicio"]) * sr))
        trozo = ys[k][max(a_i, 0):a_f].copy()
        destino = int(round(ini * sr))
        # cruce de potencia constante alrededor de cada corte: medio cruce antes y medio después
        if Ts[k] is not None and cruce > 1:
            n = min(cruce, len(trozo))
            trozo[:n] *= np.cos(np.linspace(np.pi / 2, 0, n)) ** 2
        # lo que hay de la frase anterior más allá del corte se desvanece; aquí se suma el comienzo de esta
        salida[destino:destino + len(trozo)] += trozo
        if Ts[k + 1] is not None and cruce > 1:
            # prolonga esta frase `cruce` muestras más allá del corte, con fundido de salida
            extra = ys[k][a_f:a_f + cruce].copy()
            n = len(extra)
            if n > 1:
                extra *= np.cos(np.linspace(0, np.pi / 2, n)) ** 2
                salida[destino + len(trozo):destino + len(trozo) + n] += extra
    salida = salida[:int(round(total * sr))]
    sf.write(a.salida, salida, sr)
    Path(a.salida).with_suffix(".cortes.json").write_text(
        json.dumps({"duracion_s": round(len(salida) / sr, 3), "cortes": cortes}, indent=1, ensure_ascii=False),
        encoding="utf-8")
    prof = [c["profundidad_db"] for c in cortes]
    print(f"{a.salida}: {len(salida) / sr:.2f} s (original {total:.2f} s) | {len(cortes)} uniones, profundidad mediana "
          f"{np.median(prof):.0f} dB, mínima {min(prof):.0f} dB | en el hueco entre palabras: "
          f"{sum(c['dentro_del_hueco'] for c in cortes)} de {len(cortes)}")


if __name__ == "__main__":
    sys.exit(main())
