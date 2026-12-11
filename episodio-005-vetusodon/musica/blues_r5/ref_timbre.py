#!/usr/bin/env python3
"""Referencia de TIMBRE libre (CC0) para el generador: guitarras electricas Gretsch/Hofner grabadas de verdad (Karoryfer «Black And Green Guitars», CC0)
+ contrabajo real (Karoryfer «Meatbass», CC0), tocando frases de blues escritas por mi (esqueleto.py). No se usa como musica: solo da el timbre a ace-synth --ref-audio.
Uso: python ref_timbre.py SALIDA.wav [--compases 8] [--bpm 72]"""
import argparse, subprocess, sys, tempfile
from pathlib import Path
import pretty_midi as pm
sys.path.insert(0, str(Path(__file__).parent))
import esqueleto as E
SFZ = "/home/user/Audios/ext/sfizz/build/library/bin/sfizz_render"
GTR = "/home/user/Audios/ext/karoryfer.black-and-green-guitars/Programs/04-green_twang.sfz"
GTR2 = "/home/user/Audios/ext/karoryfer.black-and-green-guitars/Programs/07-black_twang.sfz"
BAJO = "/home/user/Audios/ext/karoryfer.meatbass/Programs/04_pizz.sfz"
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("salida"); ap.add_argument("--compases", type=int, default=8); ap.add_argument("--bpm", type=float, default=72); a = ap.parse_args()
    m, forma = E.construir(a.bpm, 1, a.compases, 5)
    tmp = Path(tempfile.mkdtemp())
    def parte(nombres, sfz, nom):
        n = pm.PrettyMIDI(initial_tempo=a.bpm)
        for ins in m.instruments:
            if ins.name in nombres:
                n.instruments.append(ins)
        mid = tmp / (nom + ".mid"); n.write(str(mid)); wav = tmp / (nom + ".wav")
        subprocess.run([SFZ, "--sfz", sfz, "--midi", str(mid), "--wav", str(wav), "--samplerate", "48000", "--quality", "3"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return wav
    g = parte({"guitarra_limpia"}, GTR, "gtr"); s = parte({"guitarra_solo"}, GTR2, "solo"); b = parte({"contrabajo"}, BAJO, "bajo")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(g), "-i", str(s), "-i", str(b), "-filter_complex",
                    "[0]volume=0.8[a];[1]volume=1.0[b];[2]volume=1.1[c];[a][b][c]amix=inputs=3:normalize=0,alimiter=limit=0.9", a.salida], check=True)
    print(a.salida)
main()
