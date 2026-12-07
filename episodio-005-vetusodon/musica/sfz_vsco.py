#!/usr/bin/env python3
"""Genera archivos SFZ para las cuerdas de VSCO-2-CE (CC0, clonado en ext/VSCO-2-CE): el repositorio trae solo WAV sueltos, sin SFZ.
Cada muestra se mapea por la nota que lleva en el nombre (p. ej. `VlnEns_susVib_A3_v2.wav`), con capas de velocidad (v1, v2, v3 o p/f) y round-robin.

  .venv_ears/bin/python episodio-005-vetusodon/musica/sfz_vsco.py          → musica/sfz/vsco_*.sfz
"""
import re
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
VSCO = RAIZ / "ext" / "VSCO-2-CE" / "Strings"
SALIDA = AQUI / "sfz"
NOTAS = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}

# nombre → (carpeta, atributos SFZ de cada región, ataque, relajación, volumen dB)
INSTRUMENTOS = {
    "vsco_violines_sus": ("Violin Section/susVib", 0.10, 0.45, 0.0),
    "vsco_violines_spic": ("Violin Section/Spic", 0.0, 0.25, 0.0),
    "vsco_cellos_sus": ("Cello Section/susvib", 0.10, 0.50, 0.0),
    "vsco_cellos_spic": ("Cello Section/spic", 0.0, 0.25, 0.0),
    "vsco_violin_solo": ("Solo Violin/Arco Vib", 0.06, 0.40, 0.0),
    "vsco_contrabajo_sus": ("Solo Contrabass/SusNV", 0.08, 0.40, 0.0),
}


def midi(n):
    m = re.match(r"([A-G][#b]?)(-?\d)$", n)
    return 12 * (int(m.group(2)) + 1) + NOTAS[m.group(1)]


def analizar(nombre):
    """→ (nota MIDI, capa de velocidad 1..n o None, round-robin) a partir del nombre del archivo."""
    base = Path(nombre).stem
    m = re.search(r"_([A-G][#b]?\d)(?:_|$)", base)
    if not m:
        return None
    nota = midi(m.group(1))
    v = re.search(r"_v(\d)", base)
    capa = int(v.group(1)) if v else None
    if capa is None:
        d = re.search(r"_([pf])(?:\.|$|_)", base)                       # solo violín: p / f
        capa = {"p": 1, "f": 2}.get(d.group(1)) if d else None
    rr = re.search(r"(?:rr|RR|_)(\d)$", base)
    return nota, capa, (int(rr.group(1)) if rr else 1)


def generar(nombre, carpeta, ataque, relaj, vol):
    d = VSCO / carpeta
    por_nota = defaultdict(lambda: defaultdict(list))
    for f in sorted(d.glob("*.wav")):
        a = analizar(f.name)
        if a is None:
            continue
        nota, capa, rr = a
        por_nota[nota][capa or 1].append(f)
    notas = sorted(por_nota)
    capas_tot = sorted({c for n in notas for c in por_nota[n]})
    nl = len(capas_tot)
    cortes = {1: [(1, 127)], 2: [(1, 85), (86, 127)], 3: [(1, 55), (56, 100), (101, 127)]}.get(nl, [(1, 127)])
    rango = {c: cortes[i] for i, c in enumerate(capas_tot)}
    L = ["// generado por sfz_vsco.py desde VSCO-2-CE (CC0) — %s" % carpeta, "<control>", "default_path=%s/" % (d.as_posix()), "<global>",
         "ampeg_attack=%.3f" % ataque, "ampeg_release=%.3f" % relaj, "volume=%.1f" % vol, "loop_mode=no_loop", ""]
    for i, n in enumerate(notas):
        lo = notas[0] - 8 if i == 0 else (notas[i - 1] + n) // 2 + 1
        hi = notas[-1] + 8 if i == len(notas) - 1 else (n + notas[i + 1]) // 2
        for c in capas_tot:
            fs = por_nota[n].get(c)
            if not fs:
                continue
            for k, f in enumerate(fs):
                L += ["<region>", "sample=%s" % f.name, "lokey=%d hikey=%d pitch_keycenter=%d" % (lo, hi, n), "lovel=%d hivel=%d" % rango[c]]
                if len(fs) > 1:
                    L.append("seq_length=%d seq_position=%d" % (len(fs), k + 1))
                L.append("")
    SALIDA.mkdir(exist_ok=True)
    (SALIDA / (nombre + ".sfz")).write_text("\n".join(L))
    return len(notas), nl, min(notas), max(notas)


PERC = RAIZ / "ext" / "VSCO-2-CE" / "Percussion"


def generar_perc(nombre="vsco_perc"):
    """Percusión de VSCO-2-CE (CC0): tecla 36 = bombo (7 capas de velocidad), 38 = güiro golpe (2 round-robin), 39 = güiro rápido (rasgado), 40 = güiro medio,
    41 = güiro lento, 43 = conga grave (3 capas). Relajación corta: la duración de cada golpe la manda la nota MIDI."""
    L = ["// generado por sfz_vsco.py desde VSCO-2-CE (CC0) — Percussion", "<control>", "default_path=%s/" % PERC.as_posix(), "<global>", "ampeg_attack=0.001", "ampeg_release=0.10",
         "loop_mode=no_loop", ""]
    cortes = [(1, 18), (19, 36), (37, 54), (55, 72), (73, 90), (91, 108), (109, 127)]
    for i, (lo, hi) in enumerate(cortes):
        for rr in (1, 2):
            f = PERC / ("BDrumNewhit_v%d_rr%d_Sum.wav" % (i + 1, rr))
            if f.exists():
                L += ["<region>", "sample=%s" % f.name, "lokey=36 hikey=36 pitch_keycenter=36", "lovel=%d hivel=%d" % (lo, hi), "seq_length=2 seq_position=%d" % rr, "ampeg_release=0.35", ""]
    for rr in (1, 2):
        L += ["<region>", "sample=Guiro-Hit_v1_rr%d_Sum.wav" % rr, "lokey=38 hikey=38 pitch_keycenter=38", "seq_length=2 seq_position=%d" % rr, "ampeg_release=0.06", ""]
    for tecla, arch in ((39, "Guiro-Fast_v1_Sum.wav"), (40, "Guiro-M_v1_Sum.wav"), (41, "Guiro-Slow_v1_Sum.wav")):
        L += ["<region>", "sample=%s" % arch, "lokey=%d hikey=%d pitch_keycenter=%d" % (tecla, tecla, tecla), "ampeg_release=0.12", ""]
    for i, (lo, hi) in enumerate([(1, 50), (51, 90), (91, 127)]):
        for rr in (1, 2):
            f = PERC / ("Conga-HitN_v%d_rr%d_Sum.wav" % (i + 1, rr))
            if f.exists():
                L += ["<region>", "sample=%s" % f.name, "lokey=43 hikey=43 pitch_keycenter=43", "lovel=%d hivel=%d" % (lo, hi), "seq_length=2 seq_position=%d" % rr, "ampeg_release=0.15", ""]
    SALIDA.mkdir(exist_ok=True)
    (SALIDA / (nombre + ".sfz")).write_text("\n".join(L))


if __name__ == "__main__":
    for nombre, (carpeta, a, r, v) in INSTRUMENTOS.items():
        n, nl, lo, hi = generar(nombre, carpeta, a, r, v)
        print("%-22s %2d notas, %d capas de velocidad, notas MIDI %d–%d" % (nombre, n, nl, lo, hi))
    generar_perc()
    print("vsco_perc: bombo(36) güiro(38-41) conga(43)")
