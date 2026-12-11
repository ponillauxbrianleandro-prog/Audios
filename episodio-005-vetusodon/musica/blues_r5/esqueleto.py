#!/usr/bin/env python3
"""Esqueleto de blues de 12 compases (MIDI propio -> audio guia con SoundFont GM).

Es SOLO la guia de armonia/pulso/forma para el generador de musica con IA (ACE-Step, modo
«cover»): el sonido final lo produce el generador. Todo el material (acordes, linea de bajo,
frases) lo escribo yo aqui; no se usa ninguna grabacion de blues como fuente.

Forma: I7 I7 I7 I7 | IV7 IV7 I7 I7 | V7 IV7 I7 V7 (tonalidad de La, shuffle 12/8 lento).
Uso:  python esqueleto.py SALIDA_BASE [--bpm 72] [--choruses 6] [--compases N] [--semilla 7]
Escribe SALIDA_BASE.mid, SALIDA_BASE.wav (48 kHz) y SALIDA_BASE.json (forma por compas).
"""
import argparse, json, random, subprocess, sys
from pathlib import Path
import pretty_midi as pm

SF2 = "/usr/share/sounds/sf2/FluidR3_GM.sf2"
RAIZ = {"I": 45, "IV": 50, "V": 52}            # A2, D3, E3 (MIDI)
FORMA = ["I", "I", "I", "I", "IV", "IV", "I", "I", "V", "IV", "I", "V"]
ESCALA = [0, 3, 5, 6, 7, 10]                   # blues menor: 1 b3 4 b5 5 b7
PLAN = [  # por chorus: (guitarra_ritmo, melodia, armonica, bateria, organo)
    dict(nombre="intro",   gtr=1, mel="gtr", arm=0, bat=1, org=0),
    dict(nombre="tema",    gtr=1, mel="gtr", arm=0, bat=2, org=0),
    dict(nombre="armonica", gtr=1, mel="arm", arm=1, bat=2, org=0),
    dict(nombre="solo",    gtr=1, mel="gtr", arm=0, bat=3, org=1),
    dict(nombre="tema2",   gtr=1, mel="arm", arm=1, bat=2, org=1),
    dict(nombre="cierre",  gtr=1, mel="gtr", arm=0, bat=1, org=0),
]


def frase(rng, raiz, comp, tipo):
    """Frase de 1 compas (4 pulsos = 12 corcheas de tresillo) en escala de blues, registro medio-grave."""
    base = raiz + 12 + (7 if tipo == "arm" else 0)   # A3.. (guitarra) / E4.. (armonica)
    notas = []
    t = 0.0   # en pulsos
    grado = rng.choice([0, 3, 4, 5])
    while t < 3.5:
        dur = rng.choice([1.0, 0.667, 0.333, 1.5, 0.5])
        if rng.random() < 0.28:
            t += dur                               # silencio: blues = espacio
            continue
        grado = (grado + rng.choice([-2, -1, -1, 0, 1, 1, 2])) % len(ESCALA)
        alt = 12 if (grado >= 4 and rng.random() < 0.3) else 0
        notas.append((t, min(dur, 4 - t), base + ESCALA[grado] + alt))
        t += dur
    return notas


def construir(bpm, choruses, compases_max, semilla):
    rng = random.Random(semilla)
    m = pm.PrettyMIDI(initial_tempo=bpm)
    gtr = pm.Instrument(program=27, name="guitarra_limpia")      # Electric Guitar (clean)
    gtr2 = pm.Instrument(program=26, name="guitarra_solo")       # Electric Guitar (jazz)
    bajo = pm.Instrument(program=32, name="contrabajo")          # Acoustic Bass
    arm = pm.Instrument(program=22, name="armonica")             # Harmonica
    org = pm.Instrument(program=16, name="organo")               # Drawbar organ
    bat = pm.Instrument(program=0, is_drum=True, name="bateria")
    sp = 60.0 / bpm
    forma_json = []
    comp = 0
    for ch in range(choruses):
        plan = PLAN[min(ch, len(PLAN) - 1)] if ch < len(PLAN) else PLAN[(ch % 4) + 1]
        for c, grado in enumerate(FORMA):
            if comp >= compases_max:
                break
            t0 = comp * 4 * sp
            r = RAIZ[grado]
            forma_json.append(dict(compas=comp, chorus=ch, seccion=plan["nombre"], acorde=grado + "7"))
            # bajo: caminando 1-3-5-6 (arpegio 7a) con tresillos suaves
            camino = [0, 4, 7, 9] if grado != "V" else [0, 4, 7, 6]
            for k, iv in enumerate(camino):
                bajo.notes.append(pm.Note(velocity=70 + 6 * (k == 0), pitch=r + iv, start=t0 + k * sp, end=t0 + (k + 0.9) * sp))
            # guitarra ritmica: acorde 7a (3a, b7, 9) en contratiempo de shuffle (2 y 4) y «stab» al final
            acorde = [r + 12 + 4, r + 12 + 10, r + 12 + 14 if grado != "V" else r + 12 + 13]
            for beat in (1, 3):
                for p in acorde:
                    gtr.notes.append(pm.Note(velocity=58, pitch=p, start=t0 + beat * sp + 0.0, end=t0 + (beat + 0.55) * sp))
            if c in (3, 7, 11):
                for p in acorde:
                    gtr.notes.append(pm.Note(velocity=64, pitch=p, start=t0 + 3.33 * sp, end=t0 + 3.9 * sp))
            # organo: pad suave en los coros con organo
            if plan["org"]:
                for p in (r + 12, r + 12 + 4, r + 12 + 10):
                    org.notes.append(pm.Note(velocity=38, pitch=p, start=t0, end=t0 + 3.95 * sp))
            # melodia (guitarra o armonica) en compases pares/impares segun llamada y respuesta
            if plan["mel"] != "none" and (c % 2 == 0 or c in (3, 7, 11)):
                tipo = plan["mel"]
                for (t, d, p) in frase(rng, r if grado == "I" else 45, grado, tipo):
                    inst = arm if tipo == "arm" else (gtr2 if plan["nombre"] == "solo" else gtr2)
                    inst.notes.append(pm.Note(velocity=84, pitch=int(p), start=t0 + t * sp, end=t0 + (t + d * 0.92) * sp))
            if plan["arm"] and plan["mel"] != "arm" and c in (3, 7, 11):
                for (t, d, p) in frase(rng, 45, grado, "arm"):
                    arm.notes.append(pm.Note(velocity=62, pitch=int(p), start=t0 + t * sp, end=t0 + (t + d * 0.9) * sp))
            # bateria: shuffle con escobillas (ride/hi-hat en 1 y 3a corchea de tresillo, caja en 2 y 4)
            niv = plan["bat"]
            for beat in range(4):
                tb = t0 + beat * sp
                bat.notes.append(pm.Note(velocity=44 + 10 * niv, pitch=51, start=tb, end=tb + 0.1))               # ride
                bat.notes.append(pm.Note(velocity=34 + 8 * niv, pitch=51, start=tb + sp * 0.667, end=tb + sp * 0.667 + 0.1))
                if beat in (1, 3):
                    bat.notes.append(pm.Note(velocity=40 + 10 * niv, pitch=38, start=tb, end=tb + 0.1))          # caja
                if beat in (0, 2) and niv >= 2:
                    bat.notes.append(pm.Note(velocity=48, pitch=36, start=tb, end=tb + 0.1))                       # bombo
            comp += 1
    for ins in (bajo, gtr, org, bat, arm, gtr2):
        if ins.notes:
            m.instruments.append(ins)
    return m, forma_json


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("salida")
    ap.add_argument("--bpm", type=float, default=72)
    ap.add_argument("--choruses", type=int, default=6)
    ap.add_argument("--compases", type=int, default=10 ** 6)
    ap.add_argument("--semilla", type=int, default=7)
    a = ap.parse_args()
    base = Path(a.salida)
    base.parent.mkdir(parents=True, exist_ok=True)
    m, forma = construir(a.bpm, a.choruses, a.compases, a.semilla)
    mid = base.with_suffix(".mid")
    m.write(str(mid))
    wav = base.with_suffix(".wav")
    subprocess.run(["fluidsynth", "-ni", "-g", "0.8", "-r", "48000", "-F", str(wav), SF2, str(mid)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base.with_suffix(".json").write_text(json.dumps(dict(bpm=a.bpm, forma=forma), indent=1))
    print(wav, "compases:", len(forma), "segundos ~", len(forma) * 4 * 60 / a.bpm)


if __name__ == "__main__":
    main()
