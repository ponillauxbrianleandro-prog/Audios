#!/usr/bin/env python3
"""Subtítulos (.srt) del documental v5 con los tiempos REALES de la voz (no se queman en el video).

  python srt_v5.py [salida.srt]          → ../video/vetusodon.srt
  python srt_v5.py --partes N ...        → además un .srt por parte (tiempos relativos a cada parte), con los cortes de ensamblar_v5

Cada línea del guion → cues de ≤ 2 renglones de ≤ 38 caracteres; el tiempo de la línea se reparte por caracteres.
Los globos de los científicos NO se subtitulan (ya están escritos en pantalla).
"""
import argparse
import re
import sys
import textwrap
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import tiempos_v4  # noqa: E402

MAXC = 38
SALIDA = AQUI.parent / "video" / "vetusodon.srt"


def tc(t):
    ms = int(round(max(0.0, t) * 1000))
    return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def limpiar(txt):
    txt = re.sub(r"\[[^\]]*\]", "", txt)                     # marcas de actuación [pausa], [énfasis: x]
    return re.sub(r"\s+", " ", txt).strip()


def cues_de_linea(texto, t0, dur):
    rengs = textwrap.wrap(limpiar(texto), MAXC, break_long_words=False) or [""]
    grupos = [rengs[i:i + 2] for i in range(0, len(rengs), 2)]
    pesos = [sum(len(r) for r in g) + 4 for g in grupos]
    tot = float(sum(pesos))
    out, t = [], t0
    for g, p in zip(grupos, pesos):
        d = dur * p / tot
        out.append((t, t + d - 0.04, "\n".join(g)))
        t += d
    return out


def construir():
    cues = []
    for e in tiempos_v4.cargar():
        for l in e["lineas"]:
            cues += cues_de_linea(l["texto"], e["t0"] + l["t"], l["dur"])
    return cues


def escribir(ruta, cues, t_ini=0.0, t_fin=1e9):
    n = 0
    with open(ruta, "w", encoding="utf-8") as f:
        for a, b, tx in cues:
            if b <= t_ini or a >= t_fin:
                continue
            n += 1
            f.write("%d\n%s --> %s\n%s\n\n" % (n, tc(max(a, t_ini) - t_ini), tc(min(b, t_fin) - t_ini), tx))
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("salida", nargs="?", default=str(SALIDA))
    ap.add_argument("--cortes", default="", help="segundos de inicio de cada parte separados por coma, p. ej. 0,300,600 (genera un .srt por parte)")
    ap.add_argument("--total", type=float, default=0.0, help="duración total (para el último corte)")
    a = ap.parse_args()
    cues = construir()
    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    n = escribir(a.salida, cues)
    print(f"{a.salida}: {n} cues · último termina en {cues[-1][1]:.1f} s")
    if a.cortes:
        cs = [float(x) for x in a.cortes.split(",")] + [a.total or 1e9]
        base = Path(a.salida)
        for k in range(len(cs) - 1):
            m = escribir(base.with_name(f"{base.stem}_parte{k + 1}.srt"), cues, cs[k], cs[k + 1])
            print(f"  parte {k + 1}: {m} cues")


if __name__ == "__main__":
    main()
