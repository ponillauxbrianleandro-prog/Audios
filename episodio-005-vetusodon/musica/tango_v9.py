#!/usr/bin/env python3
"""Tango ORIGINAL v9 · clásico rioplatense, lento y de fondo (re menor, 4/4, ~68 BPM). Sin violín solista ni timbres agudos.

Todo es composición propia (no copia la referencia del autor; de ella solo se toma la sensación: marcato en cuatro,
síncopa 3-3-2, bandoneón con fuelle). Se sintetiza con el SoundFont GeneralUser-GS (licencia: uso libre, también comercial):
  · bandoneón  = «Tango Accordion» (dos capas levemente desafinadas) con crescendo de fuelle (CC11)
  · bajo       = contrabajo pizzicato marcando 1-2-3-4 con «arrastre» antes de cada compás
  · piano      = marcato en 1 y 3; con síncopa 3-3-2 en los niveles altos
  · cuerdas + violonchelo = colchón suave (niveles 2 y 3)
Salida: musica/wav/<instrumento>.wav (estéreo 44,1 kHz, sin master) y musica/forma.json (compases de cada sección).
El mezclador (`render/mezcla_v11.py`) elige secciones e intensidad por escena y aplica el master (low-pass, sala).

  python3 tango_v9.py [--semilla N] [--prueba 25]     # --prueba: solo un fragmento de ~N s para escuchar candidatos
"""
import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf
import tinysoundfont

AQUI = Path(__file__).resolve().parent
SF2 = AQUI / "sf2" / "GeneralUser-GS.sf2"
SR = 44100
BPM = 68.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT

PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "Bb": 10, "B": 11}
CALIDAD = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m6": (0, 3, 7, 9), "dim": (0, 3, 6), "m7": (0, 3, 7, 10)}
ESCALA = {2, 4, 5, 7, 9, 10, 1}          # re menor armónica: D E F G A Bb C#

# Progresiones (16 compases; un elemento = un compás; una tupla = dos acordes de 2 tiempos)
FORMA = {
    "A": ["Dm", "Dm", "Gm", "A7", "Dm", "Dm", "Bb", "A7", "Dm", "Gm", "A7", "Dm", "Bb", "Gm6", "A7", "A7"],
    "B": ["F", "C7", "F", "D7", "Gm", "C7", "F", ("C7", "F"), "Dm", "Gm", "A7", "Dm", "Gm", "A7", "Dm", ("A7", "A7")],
    "C": ["Dm", "A7", "Dm", "Dm", "Gm", "Gm", "Dm", "A7", "Bb", "F", "C7", "F", "Gm", "A7", "Dm", "Dm"],
}
ORDEN = ["A", "B", "A", "B", "C", "A", "C", "A"]            # ~7,5 min; el mezclador recorta en compás
RITMOS = {"R1": [1.5, 1.5, 1.0], "R2": [2, 1, 1], "R3": [1, 1, 2], "R4": [3, 1], "R5": [1.5, 0.5, 1, 1], "R6": [4]}


def acorde(s):
    raiz = s[:2] if len(s) > 1 and s[1] in "b#" else s[:1]
    cal = s[len(raiz):]
    return PC[raiz], CALIDAD[cal]


def pcs(s):
    r, c = acorde(s)
    return {(r + i) % 12 for i in c}


def cerca(pc_set, ref, lo, hi):
    c = [n for n in range(lo, hi + 1) if n % 12 in pc_set]
    return min(c, key=lambda n: abs(n - ref))


def melodia_seccion(prog, rng, lo=62, hi=79, octava=0):
    """Melodía por frases de 4 compases (pregunta/respuesta), con arco y cadencia. Devuelve [(compás, tiempo, dur, nota, vel)]."""
    notas, p = [], 69
    for b, ch in enumerate(prog):
        acs = [ch] if isinstance(ch, str) else list(ch)
        ac_bar = acs[0]
        perm = pcs(ac_bar) | ({10} if acorde(ac_bar)[0] == 2 else set()) | ESCALA
        pos = b % 4
        fr = (b // 4) % 2
        ritmo = {0: rng.choice(["R4", "R2"]), 1: "R1", 2: rng.choice(["R5", "R3"]), 3: "R6"}[pos]
        t = 0.0
        for i, d in enumerate(RITMOS[ritmo]):
            ac = acs[0] if (len(acs) == 1 or t < 2) else acs[1]
            tonos = pcs(ac)
            if i == 0 and t == 0:
                p = cerca(tonos, p + (2 if pos in (0, 1) else -2), lo, hi)
            elif pos == 3 and i == len(RITMOS[ritmo]) - 1:
                raiz = {acorde(ac)[0]}
                fin = raiz if fr == 1 else ((tonos - raiz) or tonos)       # 1.ª frase: semicadencia · 2.ª: reposa en la raíz
                p = cerca(fin, p, lo, hi)
            else:
                sube = pos in (0, 1)
                paso = int(rng.choice([1, 1, 1, 2, 2, 3, 0], p=[.24, .2, .12, .16, .12, .06, .10]))
                paso = paso if rng.random() < (0.62 if sube else 0.38) else -paso
                p2 = p
                for _ in range(abs(paso)):
                    q = p2 + (1 if paso > 0 else -1)
                    while q % 12 not in perm and lo <= q <= hi:
                        q += 1 if paso > 0 else -1
                    p2 = q
                p = int(np.clip(p2, lo, hi))
            v = 78 if t == 0 else (70 if d >= 1.5 else 64)
            notas.append((b, t, d, p + 12 * octava, v))
            t += d
    return notas


def partitura(semilla=7, max_compases=None):
    rng = np.random.default_rng(semilla)
    secciones, comp0, mel = [], 0, {}
    for k, s in enumerate(ORDEN):
        prog = FORMA[s]
        if s not in mel or k % 3 == 2:                       # variantes de la melodía en cada vuelta
            mel[s] = melodia_seccion(prog, rng)
        secciones.append(dict(nombre=f"{s}{k}", tipo=s, compas0=comp0, compases=len(prog), prog=prog, mel=mel[s]))
        comp0 += len(prog)
    return secciones


# -------------------------------------------------------------- orquestación
def voz_acorde(s, base):
    r, c = acorde(s)
    return [cerca({(r + i) % 12}, base + i * 2, base - 6, base + 14) for i in c]


def eventos(secciones, semilla=7, max_compases=None):
    rng = np.random.default_rng(semilla + 1)
    ev = {k: [] for k in ("bandoneon", "bajo", "piano", "cuerdas")}        # (t_beat_abs, dur_beat, nota, vel, extra)
    for s in secciones:
        for b, ch in enumerate(s["prog"]):
            if max_compases is not None and s["compas0"] + b >= max_compases:
                break
            t0 = (s["compas0"] + b) * 4
            acs = [ch] if isinstance(ch, str) else list(ch)
            for j, ac in enumerate(acs):
                tb = t0 + (0 if len(acs) == 1 else j * 2)
                r, c = acorde(ac)
                root = cerca({r}, 41, 33, 50)
                quinta = cerca({(r + 7) % 12}, root + 7, 33, 52)
                n_t = 4 if len(acs) == 1 else 2
                for k in range(n_t):
                    nota = root if k % 2 == 0 else quinta
                    ev["bajo"].append((tb + k, 0.78, nota, 96 if k == 0 else (84 if k == 2 else 68), None))
                # piano: marcato en 1 y 3
                for k in (0, 2)[: n_t // 2 or 1]:
                    for n in voz_acorde(ac, 55):
                        ev["piano"].append((tb + k, 0.55, n, 62 if k == 0 else 52, "marcato"))
                # piano síncopa 3-3-2 (nivel alto): golpes en 0, 1.5, 3
                if len(acs) == 1:
                    for k, vv in ((0.0, 58), (1.5, 50), (3.0, 54)):
                        for n in voz_acorde(ac, 63)[1:]:
                            ev["piano"].append((tb + k, 0.4, n, vv, "sincopa"))
                # cuerdas: colchón de compás completo
                for n in voz_acorde(ac, 58):
                    ev["cuerdas"].append((tb, (4 if len(acs) == 1 else 2) + 0.2, n, 44, None))
                ev["cuerdas"].append((tb, (4 if len(acs) == 1 else 2) + 0.1, root + 12, 40, "cello"))
            # arrastre al final del compás hacia la raíz del siguiente
            sig = s["prog"][b + 1] if b + 1 < len(s["prog"]) else None
            if sig is not None:
                s0 = sig if isinstance(sig, str) else sig[0]
                rs = acorde(s0)[0]
                ev["bajo"].append((t0 + 3.5, 0.45, cerca({(rs - 1) % 12}, 40, 33, 50), 62, None))
        for (b, t, d, nota, v) in s["mel"]:
            if max_compases is not None and s["compas0"] + b >= max_compases:
                continue
            ev["bandoneon"].append(((s["compas0"] + b) * 4 + t, d * 0.97, nota, v, "fuelle"))
            if rng.random() < 0.12 and d >= 1:                                # mordente tanguero
                ev["bandoneon"].append(((s["compas0"] + b) * 4 + t - 0.12, 0.12, nota + 2, 60, None))
    return ev


NIVEL = {0: ("bandoneon", "bajo"), 1: ("bandoneon", "bajo", "piano"), 2: ("bandoneon", "bajo", "piano", "cuerdas"),
         3: ("bandoneon", "bajo", "piano", "cuerdas")}
PROGRAMAS = {"bandoneon": 23, "bajo": 32, "piano": 0, "cuerdas": 48}


def sintetizar(evs, instr, fin_s):
    """Renderiza un instrumento (lista de eventos) a estéreo float32 con tinysoundfont."""
    sy = tinysoundfont.Synth(gain=-2.0, samplerate=SR)
    sfid = sy.sfload(str(SF2))
    canales = {"bandoneon": [0, 1], "bajo": [2], "piano": [3], "cuerdas": [4, 5]}[instr]
    for i, ch in enumerate(canales):
        prg = 42 if (instr == "cuerdas" and i == 1) else PROGRAMAS[instr]            # canal 5 = violonchelo
        sy.program_select(ch, sfid, 0, prg)
        sy.pitchbend_range(ch, 2.0)
    if instr == "bandoneon":
        sy.pitchbend(0, int(8192 - 8192 * 7 / 200)); sy.pitchbend(1, int(8192 + 8192 * 7 / 200))   # dos lengüetas, ±7 cents
    acciones = []                                                                       # (muestra, orden, función)
    for (tb, db, nota, vel, extra) in evs:
        t = max(0.0, tb * BEAT)
        n0, n1 = int(t * SR), int((t + db * BEAT) * SR)
        if instr == "bandoneon":
            for ch in (0, 1):
                acciones.append((n0, 1, lambda ch=ch, nota=nota, vel=vel: sy.noteon(ch, nota, int(vel * 0.8))))
                acciones.append((n1, 0, lambda ch=ch, nota=nota: sy.noteoff(ch, nota)))
            if extra == "fuelle":                                                       # crescendo y caída del fuelle
                pasos = max(2, int(db * BEAT / 0.06))
                for k in range(pasos):
                    x = k / (pasos - 1)
                    e = int(62 + 44 * np.sin(np.pi * min(1.0, x * 0.85 + 0.05)) ** 0.8)
                    acciones.append((n0 + int(x * (n1 - n0)), 2, lambda e=e: [sy.control_change(0, 11, e), sy.control_change(1, 11, e)]))
        elif instr == "cuerdas":
            ch = 5 if extra == "cello" else 4
            acciones.append((n0, 1, lambda ch=ch, nota=nota, vel=vel: sy.noteon(ch, nota, vel)))
            acciones.append((n1, 0, lambda ch=ch, nota=nota: sy.noteoff(ch, nota)))
        else:
            ch = canales[0]
            acciones.append((n0, 1, lambda ch=ch, nota=nota, vel=vel: sy.noteon(ch, nota, vel)))
            acciones.append((n1, 0, lambda ch=ch, nota=nota: sy.noteoff(ch, nota)))
    acciones.sort(key=lambda a: (a[0], a[1]))
    total = int((fin_s + 3.0) * SR)
    out = np.zeros((total, 2), np.float32)
    cur = 0
    for (n, _, fn) in acciones:
        n = min(n, total)
        if n > cur:
            out[cur:n] = np.frombuffer(bytes(sy.generate(n - cur)), np.float32).reshape(-1, 2)
            cur = n
        fn()
    if cur < total:
        out[cur:] = np.frombuffer(bytes(sy.generate(total - cur)), np.float32).reshape(-1, 2)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--semilla", type=int, default=7)
    ap.add_argument("--prueba", type=float, default=0, help="renderiza solo ~N segundos (para elegir candidatos)")
    ap.add_argument("--salida", default=str(AQUI / "wav"))
    a = ap.parse_args()
    sec = partitura(a.semilla)
    maxc = int(np.ceil(a.prueba / BAR)) if a.prueba else None
    ev = eventos(sec, a.semilla, maxc)
    total_comp = sum(s["compases"] for s in sec) if not maxc else maxc
    fin = total_comp * BAR
    out = Path(a.salida); out.mkdir(parents=True, exist_ok=True)
    for ins in ("bandoneon", "bajo", "piano", "cuerdas"):
        y = sintetizar(ev[ins], ins, fin)
        sf.write(out / f"{ins}.wav", y, SR)
        print(ins, f"{len(y)/SR:.1f}s", flush=True)
    (AQUI / "forma.json").write_text(json.dumps(dict(bpm=BPM, beat=BEAT, compas=BAR, niveles={str(k): list(v) for k, v in NIVEL.items()},
                                                      secciones=[dict(nombre=s["nombre"], tipo=s["tipo"], compas0=s["compas0"], compases=s["compases"],
                                                                      t0=s["compas0"] * BAR, dur=s["compases"] * BAR) for s in sec]), indent=1))


if __name__ == "__main__":
    main()
