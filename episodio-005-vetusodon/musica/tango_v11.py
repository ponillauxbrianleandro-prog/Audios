#!/usr/bin/env python3
"""Tango ORIGINAL v11 · clásico rioplatense con pulso de marcato (re menor, 4/4, 122 BPM). Sin violín solista.

Novedades sobre v10 (por qué): el autor dijo «muy lento, sin ritmo, no parece acordeón». v10 iba a 68 BPM y su capa principal era el «Tango Accordion» de GeneralUser
(PANNs: Accordion 0,42); los de MuseScore General y FluidR3 leen como acordeón real (0,94 / 0,92) → son la base ahora. 122 BPM (la referencia del autor mide 125 con madmom),
percusión propia (golpe de caja y «chicharra») para que el pulso se oiga, marcato en los 4 tiempos, 16 secciones (≈ 8,4 min antes de repetir) y
menos rubato en la melodía.

Heredado de v10:

Novedades sobre v9: capas de bancos distintos (GeneralUser + FluidR3 + MuseScore General), rubato de la melodía dentro de cada compás
(el acompañamiento queda estricto: los compases no se mueven, así el mezclador puede hacer bucles exactos), respiración de frase,
arrastres con pitch-bend en el bandoneón, jitter de ±8 ms y velocidades irregulares, dinámica por frase.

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
GU = AQUI / "sf2" / "GeneralUser-GS.sf2"
FL = AQUI / "sf2" / "FluidR3_GM.sf2"
MS = AQUI / "sf2" / "MuseScore_General_Full.sf3"
SR = 44100
CAL = {"Eb": 3}
BPM = 122.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT

PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "Bb": 10, "B": 11, "Eb": 3}
CALIDAD = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m6": (0, 3, 7, 9), "dim": (0, 3, 6), "m7": (0, 3, 7, 10), "7": (0, 4, 7, 10)}
ESCALA = {2, 4, 5, 7, 9, 10, 1}          # re menor armónica: D E F G A Bb C#

# Progresiones (16 compases; un elemento = un compás; una tupla = dos acordes de 2 tiempos)
FORMA = {
    "A": ["Dm", "Dm", "Gm", "A7", "Dm", "Dm", "Bb", "A7", "Dm", "Gm", "A7", "Dm", "Bb", "Gm6", "A7", "A7"],
    "B": ["F", "C7", "F", "D7", "Gm", "C7", "F", ("C7", "F"), "Dm", "Gm", "A7", "Dm", "Gm", "A7", "Dm", ("A7", "A7")],
    "C": ["Dm", "A7", "Dm", "Dm", "Gm", "Gm", "Dm", "A7", "Bb", "F", "C7", "F", "Gm", "A7", "Dm", "Dm"],
    "D": ["Gm", "Gm", "D7", "D7", "Gm", "Cm", "D7", "Gm", "Eb", "Bb", "F7", "Bb", "Cm", "D7", "Gm", "D7"],
    "E": ["F", "F", "C7", "C7", "F", "Bb", "C7", "F", "Dm", "Gm", "C7", "F", "Bb", "C7", "F", "A7"],
}
ORDEN = ["A", "B", "A", "B", "C", "D", "A", "C", "E", "B", "D", "A", "C", "E", "D", "A"]        # 16 secciones × 16 compases ≈ 8,4 min a 122 BPM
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
    ev = {k: [] for k in ("bandoneon", "bajo", "piano", "cuerdas", "perc")}        # (t_beat_abs, dur_beat, nota, vel, extra)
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
                for k in range(n_t):
                    for n in voz_acorde(ac, 55):
                        ev["piano"].append((tb + k, 0.34, n, (72 if k == 0 else 64 if k == 2 else 48), "marcato"))
                # piano síncopa 3-3-2 (nivel alto): golpes en 0, 1.5, 3
                if len(acs) == 1:
                    for k, vv in ((0.0, 58), (1.5, 50), (3.0, 54)):
                        for n in voz_acorde(ac, 63)[1:]:
                            ev["piano"].append((tb + k, 0.4, n, vv, "sincopa"))
                for k in range(n_t):                                  # percusión: golpe de caja en 1 y 3 (fuerte), 2 y 4 (suave); chicharra en 2 y 4
                    ev["perc"].append((tb + k, 0.2, 0, 100 if k == 0 else (84 if k == 2 else 50), "golpe"))
                    if k % 2 == 1:
                        ev["perc"].append((tb + k, 0.2, 0, 78, "chicharra"))
                if len(acs) == 1 and rng.random() < 0.35:
                    ev["perc"].append((tb + 3.5, 0.2, 0, 52, "chicharra"))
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


# -------------------------------------------------------------- humanización
def _warp(u, a):
    """Rubato dentro del compás: u∈[0,1] → u' con extremos fijos (el compás empieza y acaba en su sitio)."""
    return u + a * np.sin(2 * np.pi * u) / (2 * np.pi)


def humanizar(ev, rng, secciones):
    """Melodía con rubato por frase + respiración; resto con jitter fino y velocidades irregulares."""
    out = {k: [] for k in ev}
    a_frase = {}
    for k in ev:
        for (tb, db, nota, vel, extra) in ev[k]:
            bar = int(tb // 4)
            if k == "bandoneon":
                fr = bar // 4
                if fr not in a_frase:
                    a_frase[fr] = float(rng.uniform(-0.09, 0.09))
                u0 = (tb - bar * 4) / 4.0
                u1 = min(1.0, u0 + db / 4.0)
                a = a_frase[fr]
                t1, t2 = bar * 4 + 4 * _warp(u0, a), bar * 4 + 4 * _warp(u1, a)
                pos = bar % 4                                                     # posición en la frase de 4 compases
                arco = {0: 4, 1: 9, 2: 6, 3: -6}[pos]                              # sube hacia el 2.º compás, cae al cerrar
                tarde = 0.04 if (pos == 0 and u0 == 0) else float(rng.normal(0.0, 0.007))
                dur = (t2 - t1) * (1.06 if pos == 3 and u1 >= 0.99 else 1.0)
                out[k].append((max(0.0, t1 + tarde), max(0.1, dur), nota, int(np.clip(vel + arco + rng.normal(0, 4), 28, 118)), extra))
            else:
                j = float(rng.normal(0.0, 0.006 if k != "bajo" else 0.004))
                if k == "bajo" and (tb % 2) == 1:
                    j += 0.008                                                    # el 2 y el 4 un pelo atrás: pulso con balanceo
                v = int(np.clip(vel + rng.normal(0, 4.5), 24, 120))
                out[k].append((max(0.0, tb + j), db, nota, v, extra))
    return out


NIVEL = {0: ("bandoneon", "bajo", "perc"), 1: ("bandoneon", "bajo", "piano", "perc"), 2: ("bandoneon", "bajo", "piano", "cuerdas", "perc"),
         3: ("bandoneon", "bajo", "piano", "cuerdas", "perc")}
# (banco, programa, canal-evento, ganancia dB, desafinación en cents) por instrumento; cada capa es un render aparte y se suman
CAPAS = {
    "bandoneon": [(MS, 23, "todo", 0.0, -6), (FL, 23, "todo", -3.0, +6)],                 # los dos «Tango Accordion» que PANNs reconoce como acordeón (0,94 / 0,92)
    "bajo": [(FL, 32, "todo", 0.0, 0), (GU, 32, "todo", -6.0, 0)],
    "piano": [(FL, 0, "todo", 0.0, 0)],
    "cuerdas": [(FL, 48, "sin_cello", 0.0, 0), (MS, 42, "cello", -1.0, 0)],
}
OBJETIVO_RMS_DB = -22.0
PICO_PERC_DB = -10.0


def sintetizar_capa(evs, banco, programa, filtro, cents, instr, fin_s):
    """Renderiza una capa (un banco, un programa) a estéreo float32 con tinysoundfont."""
    sy = tinysoundfont.Synth(gain=-2.0, samplerate=SR)
    sfid = sy.sfload(str(banco))
    sy.program_select(0, sfid, 0, programa)
    sy.pitchbend_range(0, 2.0)
    base_pb = int(8192 + 8192 * cents / 200.0)
    sy.pitchbend(0, base_pb)
    acciones = []                                                                       # (muestra, orden, función)
    for (tb, db, nota, vel, extra) in evs:
        if filtro == "cello" and extra != "cello":
            continue
        if filtro == "sin_cello" and extra == "cello":
            continue
        t = max(0.0, tb * BEAT)
        n0, n1 = int(t * SR), int((t + db * BEAT) * SR)
        v = int(vel * (0.8 if instr == "bandoneon" else 1.0))
        acciones.append((n0, 1, lambda nota=nota, v=v: sy.noteon(0, nota, v)))
        acciones.append((n1, 0, lambda nota=nota: sy.noteoff(0, nota)))
        if instr == "bandoneon" and extra == "fuelle":
            pasos = max(2, int(db * BEAT / 0.06))
            for k in range(pasos):                                                      # crescendo y caída del fuelle
                x = k / (pasos - 1)
                e = int(62 + 44 * np.sin(np.pi * min(1.0, x * 0.85 + 0.05)) ** 0.8)
                acciones.append((n0 + int(x * (n1 - n0)), 2, lambda e=e: sy.control_change(0, 11, e)))
            if db >= 1.0 and (hash((round(tb, 3), nota)) % 5) == 0:                      # arrastre: sube desde un semitono abajo en ~90 ms
                for k in range(5):
                    b = int(base_pb - 4096 * (1 - (k + 1) / 5.0) ** 1.5)
                    acciones.append((n0 + int(k * 0.018 * SR), 3, lambda b=b: sy.pitchbend(0, b)))
                acciones.append((n0 + int(0.12 * SR), 3, lambda: sy.pitchbend(0, base_pb)))
                acciones.append((n0 - 1, 3, lambda: sy.pitchbend(0, base_pb - 4096)))
    acciones.sort(key=lambda a: (a[0], a[1]))
    total = int((fin_s + 3.0) * SR)
    out = np.zeros((total, 2), np.float32)
    cur = 0
    for (n, _, fn) in acciones:
        n = min(max(n, 0), total)
        if n > cur:
            out[cur:n] = np.frombuffer(bytes(sy.generate(n - cur)), np.float32).reshape(-1, 2)
            cur = n
        fn()
    if cur < total:
        out[cur:] = np.frombuffer(bytes(sy.generate(total - cur)), np.float32).reshape(-1, 2)
    return out


def percusion(evs, fin_s, semilla=9):
    """Golpe de caja (madera/cuero) y «chicharra» (arrastre del arco contra las cuerdas): síntesis propia, sin muestras."""
    from scipy.signal import butter, sosfilt
    rng = np.random.default_rng(semilla)
    total = int((fin_s + 3.0) * SR)
    y = np.zeros((total, 2), np.float32)
    sos_g = butter(2, [1400, 4200], "bp", fs=SR, output="sos")
    sos_c = butter(2, [3200, 7200], "bp", fs=SR, output="sos")
    for (tb, _d, _n, vel, tipo) in evs:
        t0 = tb * BEAT + float(rng.normal(0, 0.003))
        i0 = int(max(0.0, t0) * SR)
        v = vel / 127.0
        if tipo == "golpe":
            n = int(0.16 * SR)
            t = np.arange(n) / SR
            f = 52.0 + 48.0 * np.exp(-t / 0.028)
            tono = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.055)
            clic = sosfilt(sos_g, rng.normal(0, 1, n)) * np.exp(-t / 0.006) * 0.55
            s = (tono * 0.9 + clic) * v
        else:
            n = int(0.075 * SR)
            t = np.arange(n) / SR
            ruido = sosfilt(sos_c, rng.normal(0, 1, n))
            mod = 0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 110 * t))                # el arco raspando: pulsos de ~110 Hz
            s = ruido * mod * np.exp(-t / 0.026) * v * 0.45
        i1 = min(total, i0 + len(s))
        if i0 < total:
            pan = float(rng.uniform(-0.15, 0.15))
            y[i0:i1, 0] += (s[: i1 - i0] * (1 - pan)).astype(np.float32)
            y[i0:i1, 1] += (s[: i1 - i0] * (1 + pan)).astype(np.float32)
    return (y * (10 ** (PICO_PERC_DB / 20) / (np.abs(y).max() + 1e-9))).astype(np.float32)


def sintetizar(evs, instr, fin_s):
    if instr == "perc":
        return percusion(evs, fin_s)
    y = None
    for (banco, prg, filtro, gdb, cents) in CAPAS[instr]:
        c = sintetizar_capa(evs, banco, prg, filtro, cents, instr, fin_s) * (10 ** (gdb / 20))
        y = c if y is None else y + c
    act = np.abs(y).max(1) > 1e-4
    rms = np.sqrt((y[act] ** 2).mean()) if act.any() else 1.0
    return (y * (10 ** (OBJETIVO_RMS_DB / 20) / (rms + 1e-9))).astype(np.float32)               # cada instrumento a −22 dBFS RMS (sobre lo que suena)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--semilla", type=int, default=11)
    ap.add_argument("--prueba", type=float, default=0, help="renderiza solo ~N segundos (para elegir candidatos)")
    ap.add_argument("--salida", default=str(AQUI / "wav_v11"))
    a = ap.parse_args()
    sec = partitura(a.semilla)
    maxc = int(np.ceil(a.prueba / BAR)) if a.prueba else None
    ev = eventos(sec, a.semilla, maxc)
    ev = humanizar(ev, np.random.default_rng(a.semilla + 5), sec)
    total_comp = sum(s["compases"] for s in sec) if not maxc else maxc
    fin = total_comp * BAR
    out = Path(a.salida); out.mkdir(parents=True, exist_ok=True)
    for ins in ("bandoneon", "bajo", "piano", "cuerdas", "perc"):
        y = sintetizar(ev[ins], ins, fin)
        sf.write(out / f"{ins}.wav", y, SR)
        print(ins, f"{len(y)/SR:.1f}s", flush=True)
    (AQUI / ("forma.json" if not maxc else "forma_prueba.json")).write_text(json.dumps(dict(bpm=BPM, beat=BEAT, compas=BAR, niveles={str(k): list(v) for k, v in NIVEL.items()},
                                                      secciones=[dict(nombre=s["nombre"], tipo=s["tipo"], compas0=s["compas0"], compases=s["compases"],
                                                                      t0=s["compas0"] * BAR, dur=s["compases"] * BAR) for s in sec]), indent=1))


if __name__ == "__main__":
    main()
