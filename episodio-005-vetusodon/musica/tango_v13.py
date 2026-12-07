#!/usr/bin/env python3
"""Tango ORIGINAL v13 · «Pelusón de fuelle» — composición propia, instrumentos reales por muestras (sfizz) + fuelle de SoundFont. Re menor, 4/4, 134 BPM, ≈ 4 min.

Qué cambia respecto de v12 (por qué; devolución del autor: «el tango tiene demasiados agudos», «que no sea lento, que no sea aburrido»):
  · REGISTRO: toda la melodía baja una octava (A3–A5 en vez de A4–D6; el violín solo y los violines ya no tocan a D6), los acordes del fuelle y del piano bajan ≈ 9 semitonos y
    ya no se dobla nada hacia arriba (la segunda exposición dobla una octava ABAJO). El master corta desde 3,2–3,8 kHz (master_tango.py).
  · TEMPO Y ENERGÍA: 134 BPM (v12: 122), ritardando final de solo ≈ 8 % (v12: ×1,45), forma más compacta (132 compases en lugar de 148), síncopa 3-3-2 en los compases
    pares del marcato del fuelle, «paradas» tangueras (la orquesta calla y vuelve con la anacrusa) al final de A2, B2 y C2, relleno de güiro y de piano cada 4 compases,
    percusión real de VSCO-2-CE (güiro y bombo) y contraste entre secciones (A suave / C picada y fuerte / puente casi a solas).
Los temas son los mismos de v12 (motivo M1 = 3-3-2 con paso ascendente, M2 = arpegio descendente): lo que cambia es dónde y cómo se tocan.
Instrumentos reales por muestras:
  piano      = Splendid Grand Piano (dominio público)         · sfizz
  contrabajo = Karoryfer Meatbass (CC0), pizzicato y arco     · sfizz
  violines, violonchelos, violín solo, güiro, bombo = VSCO-2-CE (CC0) · sfizz (SFZ generados por sfz_vsco.py)
  bandoneón  = «Tango Accordion»/«Accordion» de SoundFont (no hay bandoneón libre en SFZ; ver HERRAMIENTAS.md) · fluidsynth, con fuelle por CC11 y arrastres por pitch-bend
Humanización: mapa de tiempo común, jitter gaussiano ±10–15 ms por instrumento, curvas de velocidad por frase y acento tanguero (1 y 3 fuertes, marcato), notas ligadas con solape.

  voice_ai/.venv_ears/bin/python episodio-005-vetusodon/musica/tango_v13.py [--semilla N] [--salida carpeta]
Salida: musica/stems_v13/<instrumento>.wav (estéreo/mono 44,1 kHz, SIN master), forma_v13.json. El master y la mezcla están en master_tango.py.
"""
import argparse
import zlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import mido
import numpy as np
import soundfile as sf

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
SFIZZ = RAIZ / "ext" / "sfizz" / "build" / "library" / "bin" / "sfizz_render"
SF2 = AQUI / "sf2"
BPM = 134.0
BEAT = 60.0 / BPM
SR = 44100
PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
CALIDAD = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m6": (0, 3, 7, 9)}


def nota(s):
    m = re.match(r"([A-G][#b]?)(\d)$", s)
    return 12 * (int(m.group(2)) + 1) + PC[m.group(1)]


def compas(txt):
    """'D5:1.5 R:0.5 F5:2' → [(midi|None, duración en pulsos)]; cada compás suma 4 pulsos."""
    out = []
    for tok in txt.split():
        p, d = tok.split(":")
        out.append((None if p == "R" else nota(p), float(d)))
    assert abs(sum(d for _, d in out) - 4.0) < 1e-6, ("el compás no suma 4 pulsos", txt)
    return out


# ------------------------------------------------------------------------------------------------ MATERIAL TEMÁTICO (escrito a mano)
# Armonía: un acorde por compás; una tupla = dos acordes de 2 pulsos.
ARMONIA = {
    "A": ["Dm", "Dm", "Gm", "A7", "Dm", "Dm", "Bb", "A7", "Dm", "Gm", "A7", "Dm", "Bb", "Gm6", "A7", "A7"],
    "B": ["F", "C7", "F", "D7", "Gm", "C7", "F", ("C7", "F"), "Dm", "Gm", "A7", "Dm", "Gm", "A7", "Dm", ("A7", "A7")],
    "C": ["D", "A7", "D", "D7", "G", "Gm", "D", "A7", "D", "B7", "Em", "A7", "D", "Bm", "A7", "A7"],
    "I": ["Dm", "Dm", "A7", "A7"],
    "P": ["Dm", "Gm", "Dm", "A7", "Dm", "Gm", "A7", "A7"],
    "K": ["Dm", "Gm", "Dm", "A7", "Dm", "A7", "Dm", "Dm"],
}
# Tema A — pregunta (c. 1–8, termina en la dominante) y respuesta (c. 9–16). Motivo M1 = D D (3-3-2) con paso ascendente; M2 = arpegio descendente.
MELODIA = {
    "A": ["D5:1.5 D5:1.5 E5:0.5 F5:0.5", "A5:1.5 F5:1.5 D5:1", "Bb5:1 A5:0.5 G5:0.5 F5:1 D5:1", "E5:1.5 C#5:1.5 E5:1",
          "D5:1.5 D5:1.5 E5:0.5 F5:0.5", "A5:1.5 G5:0.5 F5:1 E5:1", "F5:1.5 D5:1.5 Bb4:1", "C#5:1 E5:1 A5:2",
          "D5:1.5 D5:1.5 E5:0.5 F5:0.5", "G5:1.5 Bb5:0.5 A5:1 G5:1", "A5:1 G5:0.5 F5:0.5 E5:1 C#5:1", "D5:2 R:1 A4:1",
          "Bb5:1.5 A5:0.5 G5:1 F5:1", "G5:1.5 E5:1.5 Bb4:1", "C#5:1 E5:1 G5:1 E5:1", "A4:1.5 C#5:0.5 E5:1 R:1"],
    # Tema B — lírico, notas largas, sube por grados hasta la cima (c. 10: Bb5) y vuelve a la dominante
    "B": ["A4:2 C5:1 A4:1", "G4:1 C5:1.5 E5:0.5 G5:1", "F5:3 E5:1", "F#5:2 A5:1 F#5:1",
          "G5:1.5 F5:0.5 D5:2", "E5:1 G5:1 Bb5:2", "A5:3 F5:1", "E5:1 G5:1 F5:2",
          "D5:1.5 F5:0.5 A5:2", "Bb5:2 A5:1 G5:1", "A5:1.5 G5:0.5 E5:1 C#5:1", "D5:3 R:1",
          "G5:1.5 F5:0.5 D5:1 Bb4:1", "A4:1 C#5:1 E5:1 A5:1", "F5:1.5 E5:0.5 D5:2", "E5:2 C#5:1 A4:1"],
    # Tema C (trío, re mayor) — saltarín, picado, ritmo 1,5-0,5-1-1
    "C": ["F#5:1.5 A5:0.5 F#5:1 D5:1", "E5:1.5 G5:0.5 E5:1 C#5:1", "F#5:1.5 A5:0.5 D6:1 A5:1", "C6:1.5 A5:0.5 F#5:1 D5:1",
          "B5:1.5 G5:0.5 D5:1 B4:1", "Bb5:1.5 G5:0.5 D5:1 Bb4:1", "A5:1.5 F#5:0.5 D5:1 F#5:1", "E5:2 C#5:1 E5:1",
          "F#5:1.5 A5:0.5 F#5:1 D5:1", "D#5:1.5 F#5:0.5 B5:1 F#5:1", "G5:1.5 E5:0.5 B4:1 E5:1", "E5:1 G5:1 C#6:1 A5:1",
          "D6:1.5 A5:0.5 F#5:1 D5:1", "B5:1.5 F#5:0.5 D5:1 B4:1", "C#5:1 E5:1 G5:1 E5:1", "A5:3 R:1"],
    # Puente (8 c.) — alude al motivo M1 en el registro grave, para respirar antes de la última exposición
    "P": ["D4:1.5 D4:1.5 E4:0.5 F4:0.5", "A4:1.5 F4:1.5 D4:1", "F4:1.5 F4:1.5 A4:0.5 Bb4:0.5", "C#5:1.5 E5:1.5 A4:1",
          "D5:1.5 D5:1.5 E5:0.5 F5:0.5", "G5:1.5 Bb5:0.5 A5:1 G5:1", "A5:1 G5:0.5 F5:0.5 E5:1 C#5:1", "E5:2 R:2"],
    "I": ["D4:1.5 D4:1.5 E4:0.5 F4:0.5", "A4:1.5 F4:1.5 D4:1", "E4:1.5 G4:1.5 C#5:1", "E5:3 R:1"],
    # Coda (8 c.) — M1 una última vez, arpegio descendente y cadencia final
    "K": ["D5:1.5 D5:1.5 E5:0.5 F5:0.5", "G5:1.5 Bb5:0.5 A5:1 G5:1", "F5:1.5 D5:1.5 A4:1", "E5:1 C#5:1 E5:2",
          "D5:1.5 F5:1.5 A5:1", "G5:1.5 E5:1.5 C#5:1", "D5:1.5 E5:0.5 F5:1 A4:1", "D5:4"],
}
# Forma: (id, tema, compases, nivel 1–4, guía, variante). 132 compases a 134 BPM ≈ 3 min 55 s.
FORMA = [
    ("intro", "I", 4, 1, "bn", {}),
    ("A", "A", 16, 2, "bn", {}),
    ("A2", "A", 16, 3, "bn", {"octava": True, "violines": True, "parada": True}),
    ("B", "B", 16, 2, "vln", {"arco": True, "cellos": True}),
    ("B2", "B", 16, 3, "bn", {"arco": True, "cellos": True, "contra": True, "parada": True}),
    ("C", "C", 16, 4, "bn", {"picado": True}),
    ("C2", "C", 16, 4, "solo", {"picado": True, "cellos": True, "parada": True}),
    ("A3", "A", 16, 4, "bn", {"octava": True, "violines": True, "cellos": True}),
    ("puente", "P", 8, 1, "bn", {"arpegio": True}),
    ("coda", "K", 8, 3, "bn", {"rit": True}),
]
REG = -12          # toda la melodía escrita baja una octava (la partitura de v12 sigue siendo la fuente)
TOPE_MELODIA = 81  # A5: nada de la melodía pasa de ahí (se comprueba en componer())


def acorde(c):
    m = re.match(r"([A-G][#b]?)(m6|m|7|)$", c)
    return PC[m.group(1)], CALIDAD[m.group(2)]


def cerca(pc, ref):
    """Altura MIDI con clase de altura `pc` más cercana a `ref`."""
    k = int(round((ref - pc) / 12.0))
    return pc + 12 * k


def acorde_cerca(c, previo, centro):
    """Inversión del acorde `c` con mínimo movimiento respecto de `previo` (conducción de voces)."""
    raiz, cal = acorde(c)
    pcs = [(raiz + i) % 12 for i in cal]
    best = None
    for inv in range(len(pcs)):
        ps = pcs[inv:] + pcs[:inv]
        base = cerca(ps[0], centro - 4)
        v = [base]
        for q in ps[1:]:
            x = cerca(q, v[-1] + 3)
            while x <= v[-1]:
                x += 12
            v.append(x)
        costo = (sum(abs(a - b) for a, b in zip(sorted(v), sorted(previo))) if previo else abs(np.mean(v) - centro))
        if best is None or costo < best[0]:
            best = (costo, v)
    return best[1]


# ------------------------------------------------------------------------------------------------ MAPA DE TIEMPO (rubato común a todos los instrumentos)
class Tiempo:
    def __init__(self, secciones):
        self.dur = []
        self.sec_de = []
        total = 0
        for si, (nom, tema, nc, nivel, guia, var) in enumerate(secciones):
            for k in range(nc):
                f = 1.0
                if k % 4 == 3:
                    f += 0.010                                    # el último compás de cada frase respira apenas
                if k % 8 == 7:
                    f += 0.014                                    # y el de cada semifrase un poco más
                if var.get("rit"):                                 # ritardando de la coda: los últimos 4 compases frenan hasta ×1,08 (v12: ×1,45)
                    r = max(0, k - (nc - 5)) / 4.0
                    f *= 1.0 + 0.08 * r ** 1.5
                if si == 0 and k < 2:
                    f *= 1.0 + 0.02 * (2 - k) / 2             # la intro arranca un pelo más lenta
                self.dur.append(4 * BEAT * f)
                self.sec_de.append(si)
            total += nc
        self.inicio = np.concatenate([[0.0], np.cumsum(self.dur)])
        self.n = total

    def t(self, beat):
        b = int(min(max(beat // 4, 0), self.n - 1))
        return float(self.inicio[b] + (beat - 4 * b) / 4.0 * self.dur[b])

    @property
    def fin(self):
        return float(self.inicio[-1])


# ------------------------------------------------------------------------------------------------ PARTES (listas de eventos en pulsos)
# evento: dict(b=pulso global, d=duración en pulsos, p=altura MIDI, v=velocidad base)
class Compositor:
    def __init__(self, semilla=7):
        self.rng = np.random.RandomState(semilla)
        self.sec = []
        pos = 0
        for (nom, tema, nc, nivel, guia, var) in FORMA:
            self.sec.append(dict(nom=nom, tema=tema, nc=nc, nivel=nivel, guia=guia, var=var, c0=pos))
            pos += nc
        self.nc_total = pos
        self.tm = Tiempo(FORMA)
        self.partes = {k: [] for k in ("bn_lead", "bn_marc", "piano", "bajo_pizz", "bajo_arco", "violines", "violines_spic", "cellos", "violin_solo", "contrabajo", "cellos_spic", "perc")}

    def ev(self, parte, b, d, p, v):
        self.partes[parte].append(dict(b=float(b), d=float(d), p=int(p), v=float(v)))

    def acordes_de(self, s):
        out = []
        for c in ARMONIA[s["tema"]]:
            out.append(c if isinstance(c, tuple) else (c, c))
        return out

    # -- melodía (con las notas escritas)
    def melodia(self, s):
        mel = [compas(t) for t in MELODIA[s["tema"]]]
        return mel

    def curva(self, k, nc, nivel):
        """Dinámica de frase: arco de 4 compases (sube hasta el tercero) sobre una subida lenta de la sección."""
        arco = math.sin(math.pi * (0.15 + 0.7 * (k % 4) / 3.0))
        return 0.46 + 0.10 * nivel + 0.16 * arco + 0.06 * (k / max(1, nc - 1))

    def reg(self, s, k, p):
        """Registro de la melodía: una octava abajo (REG), salvo en los 4 primeros compases de la intro y del puente, que ya estaban escritos en el registro grave."""
        if s["tema"] in ("I", "P") and k < 4:
            return p
        return p + REG

    def componer(self):
        previo_v = None
        previo_c = None
        for s in self.sec:
            nc, nivel, var, tema = s["nc"], s["nivel"], s["var"], s["tema"]
            acs = self.acordes_de(s)
            mel = self.melodia(s) if tema in MELODIA else None
            for k in range(nc):
                b0 = 4 * (s["c0"] + k)
                a1, a2 = acs[k]
                dyn = self.curva(k, nc, nivel)
                parada = bool(var.get("parada")) and k == nc - 1             # último compás: la orquesta calla y vuelve con la anacrusa
                sincopa = (k % 2 == 1) and nivel >= 3 and tema in ("A", "K", "C") and not parada
                # ---------------- melodía principal
                if mel:
                    pos = 0.0
                    for (p, d) in mel[k]:
                        if p is not None:
                            q = self.reg(s, k, p)
                            assert q <= TOPE_MELODIA, ("melodía demasiado aguda", s["nom"], k, q)
                            vel = 62 + 38 * dyn + (7 if pos in (0.0, 2.0) else 0) + (4 if d >= 1.5 else 0)
                            lig = d * (0.97 if d >= 1.0 else 0.82)
                            if var.get("picado"):
                                lig = min(d * 0.55, 0.62)
                            if s["guia"] == "bn":
                                self.ev("bn_lead", b0 + pos, lig, q, vel)
                                if var.get("octava") and k >= 8 and d >= 1.0:
                                    self.ev("bn_lead", b0 + pos, lig, q - 12, vel - 18)  # segunda exposición: el fuelle dobla una octava ABAJO (más cálido, nunca más agudo)
                            elif s["guia"] == "vln":
                                self.ev("violines", b0 + pos, d * 0.98, q, vel * 0.9)
                                self.ev("bn_lead", b0 + pos, lig, q, vel - 22)
                            elif s["guia"] == "solo":
                                self.ev("violin_solo", b0 + pos, d * (0.95 if not var.get("picado") else 0.8), q, vel)
                                self.ev("bn_lead", b0 + pos, lig, q, vel - 20)
                        pos += d
                # ---------------- marcato del fuelle (acordes cortos) — la «yumba». Compases impares de los niveles 3–4: síncopa 3-3-2; B (lírico): solo pulsos 1 y 3; parada: golpe + anacrusa
                centro = 52
                v1 = acorde_cerca(a1, previo_c, centro)
                v2 = acorde_cerca(a2, v1, centro)
                previo_c = v2
                if tema != "P":
                    if parada:
                        golpes = [(0.0, v1, 0.9, 1.0), (3.0, v2, 0.55, 0.78)]
                    elif tema == "B":
                        golpes = [(0.0, v1, 1.2, 1.0), (2.0, v2, 1.2, 1.0)]
                    elif sincopa:
                        golpes = [(0.0, v1, 1.35, 1.05), (1.5, v1, 1.35, 0.88), (3.0, v2, 0.9, 0.95)]
                    else:
                        golpes = [(0.0, v1, 0.52, 1.0), (1.0, v1, 0.52, 0.82), (2.0, v2, 0.52, 1.0), (3.0, v2, 0.52, 0.82)]
                    for (pulso, voz, dur, acento) in golpes:
                        for p in voz:
                            self.ev("bn_marc", b0 + pulso, dur, p, (48 + 30 * dyn) * acento)
                # ---------------- bajo (marcato en 4: raíz–quinta–raíz–nota de paso), arco sostenido en B, caminando en C; en la parada: raíz y nota de paso (anacrusa)
                for j, (ac, tpos) in enumerate(((a1, 0.0), (a2, 2.0))):
                    raiz, cal = acorde(ac)
                    r = cerca(raiz, 40)
                    r = r if 33 <= r <= 47 else r + 12 * (1 if r < 33 else -1)
                    quinta = r + 7 if r + 7 <= 48 else r - 5
                    nxt = (acs[k + 1][0] if k + 1 < nc else acs[0][0]) if j == 1 else a2
                    rn, _cn = acorde(nxt)
                    paso = cerca((rn + (1 if self.rng.rand() < 0.5 else -1)) % 12, r)         # aproximación cromática a la raíz que viene
                    if parada:
                        if j == 0:
                            self.ev("bajo_pizz", b0, 0.9, r, 104)
                        else:
                            self.ev("bajo_pizz", b0 + 3, 0.5, paso, 84)
                    elif var.get("arco") and tema == "B":
                        self.ev("bajo_arco", b0 + tpos, 1.95, r, 58 + 22 * dyn)
                    elif tema == "C":
                        terc = r + (4 if cal[1] == 4 else 3)
                        for q, pp in enumerate((r, terc, quinta, paso)[:2]):
                            self.ev("bajo_pizz", b0 + tpos + q, 0.9, pp, (76 + 22 * dyn) * (1.0 if q == 0 else 0.85))
                    elif tema == "P":
                        self.ev("bajo_pizz", b0 + tpos, 1.8, r, 70 + 15 * dyn)
                    else:
                        self.ev("bajo_pizz", b0 + tpos, 0.9, r, (82 + 22 * dyn))
                        self.ev("bajo_pizz", b0 + tpos + 1, 0.9, quinta if q_ok(k, tpos) else paso, (68 + 20 * dyn))
                # ---------------- piano
                self.piano(s, k, b0, a1, a2, dyn, nivel, parada)
                # ---------------- cuerdas de apoyo (registro medio-grave: acordes alrededor de Do4, sin pasar de Sol4)
                dd = 0.85 if parada else None
                if var.get("violines") and tema in ("A", "K"):
                    centro_v = 58
                    previo_v = acorde_cerca(a1, previo_v, centro_v)
                    for p in previo_v:
                        self.ev("violines", b0, dd or (3.9 if a1 == a2 else 1.95), p, 46 + 26 * dyn)
                    if a1 != a2:
                        pv2 = acorde_cerca(a2, previo_v, centro_v)
                        for p in pv2:
                            self.ev("violines", b0 + 2, dd or 1.95, p, 46 + 26 * dyn)
                        previo_v = pv2
                if var.get("cellos"):
                    raiz, cal = acorde(a1)
                    r = cerca(raiz, 45)
                    if tema == "B":                                           # contramelodía del cello: la tercera y la quinta del acorde, notas largas
                        self.ev("cellos", b0, dd or 2.0, cerca((raiz + cal[1]) % 12, 52), 52 + 25 * dyn)
                        if not parada:
                            self.ev("cellos", b0 + 2, 2.0, cerca((raiz + 7) % 12, 52), 50 + 25 * dyn)
                    else:
                        self.ev("cellos", b0, dd or (3.95 if a1 == a2 else 1.95), r, 48 + 24 * dyn)
                        if a1 != a2 and not parada:
                            self.ev("cellos", b0 + 2, 1.95, cerca(acorde(a2)[0], 45), 48 + 24 * dyn)
                if var.get("picado") and tema == "C" and not parada:
                    # violines picados en los contratiempos (2 y 4), en el registro medio
                    pv = acorde_cerca(a1, previo_v, 60)
                    for pulso in (1, 3):
                        for p in pv[1:]:
                            self.ev("violines_spic", b0 + pulso, 0.4, p, 56 + 26 * dyn)
                    previo_v = pv
                if var.get("contra") and tema == "B" and k >= 8 and not parada:
                    # contramelodía de violines en terceras bajo la melodía (segunda exposición de B)
                    pos = 0.0
                    for (p, d) in mel[k]:
                        if p is not None and d >= 1.0:
                            q = self.reg(s, k, p)
                            raiz, cal = acorde(a1 if pos < 2 else a2)
                            cand = [cerca((raiz + i) % 12, q - 4) for i in cal]
                            cand = [c for c in cand if c < q - 2 and c >= 55]
                            if cand:
                                self.ev("violines", b0 + pos, d * 0.98, max(cand), 52 + 24 * dyn)
                        pos += d
                # ---------------- percusión real (güiro y bombo de VSCO-2-CE)
                self.percusion(s, k, b0, nivel, parada, sincopa)
        # control: ninguna nota de ninguna parte melódica pasa de TOPE_MELODIA
        for parte in ("bn_lead", "violines", "violin_solo"):
            if self.partes[parte]:
                assert max(e["p"] for e in self.partes[parte]) <= TOPE_MELODIA + 4, (parte, max(e["p"] for e in self.partes[parte]))

    def percusion(self, s, k, b0, nivel, parada, sincopa):
        """Güiro: 3-3-2 en los niveles 2–4 (con «ghost notes» en 8vos desde el 3), relleno rasgado cada 4 compases; bombo suave en 1 y 3 desde el nivel 3 (no en B).
        Parada: un solo golpe de bombo fuerte y un rasgado de anacrusa que lanza la sección que sigue. G = 38 golpe, 39 rasgado rápido, 40 rasgado medio, 36 bombo."""
        tema = s["tema"]
        ult = k == s["nc"] - 1
        if parada:
            self.ev("perc", b0, 1.5, 36, 112)
            self.ev("perc", b0 + 3.0, 1.0, 40, 78)
            return
        if tema == "I":
            if ult:
                self.ev("perc", b0 + 2.0, 2.0, 39, 66)                       # el rasgado que entra en A
            return
        if tema == "P":
            if k % 4 == 3:
                self.ev("perc", b0 + 2.0, 1.8, 39, 46)
            return
        if nivel >= 2:
            fuerte = 0.78 + 0.12 * (nivel - 2)
            for pos, vel in ((0.0, 62), (1.5, 72), (3.0, 66)):                 # 3-3-2
                self.ev("perc", b0 + pos, 0.28, 38, vel * fuerte + self.rng.randint(-3, 4))
            if nivel >= 3:
                for pos in ((1.0, 2.5) if nivel == 3 else (0.5, 1.0, 2.0, 2.5, 3.5)):
                    self.ev("perc", b0 + pos, 0.22, 38, 30 + self.rng.randint(0, 7))
        if nivel >= 3 and tema != "B":
            self.ev("perc", b0, 1.0, 36, 50 + 8 * (nivel - 3) + self.rng.randint(-3, 4))
            self.ev("perc", b0 + 2.0, 1.0, 36, 40 + 8 * (nivel - 3) + self.rng.randint(-3, 4))
        if k % 4 == 3 and nivel >= 2:
            self.ev("perc", b0 + 2.5, 1.5, 39, 62 + 6 * nivel)                  # relleno rasgado hacia la cabeza de la frase que viene

    def piano(self, s, k, b0, a1, a2, dyn, nivel, parada=False):
        tema, var = s["tema"], s["var"]
        for ac, tpos in ((a1, 0.0), (a2, 2.0)):
            raiz, cal = acorde(ac)
            r = cerca(raiz, 38)
            acorde_mano = acorde_cerca(ac, None, 55)                  # mano derecha: acordes alrededor de Sol3–Do4 (v12: alrededor de Do#4)
            if parada:
                if tpos == 0.0:
                    self.ev("piano", b0, 0.9, r, 96)
                    self.ev("piano", b0, 0.9, r + 12, 84)
                    for p in acorde_mano:
                        self.ev("piano", b0, 0.9, p, 78)
                else:
                    for p in acorde_mano:
                        self.ev("piano", b0 + 3.0, 0.55, p, 72)       # anacrusa
                continue
            if var.get("arpegio") or tema == "B":
                # arpegio de corcheas: raíz–quinta–octava–tercera (mano izquierda) y colchón en la derecha
                pat = [r, r + 7, r + 12, r + 16 if cal[1] == 4 else r + 15]
                for q, p in enumerate(pat):
                    self.ev("piano", b0 + tpos + 0.5 * q, 0.55, p, 54 + 24 * dyn + (6 if q == 0 else 0))
                if k % 2 == 0 and tpos == 0.0:
                    for p in acorde_mano:
                        self.ev("piano", b0, 1.8, p, 44 + 22 * dyn)
            else:
                # marcato: octava grave en 1 y 3, acordes en contratiempo; compases impares con 3-3-2
                if (k % 4) in (1, 3) and tema in ("A", "K"):
                    golpes = [0.0, 1.5] if tpos == 0.0 else [0.0 + 1.0]
                else:
                    golpes = [1.0] if tpos == 0.0 else [1.0]
                self.ev("piano", b0 + tpos, 0.9, r, 78 + 24 * dyn)
                self.ev("piano", b0 + tpos, 0.9, r + 12, 64 + 24 * dyn)
                for g in golpes:
                    for p in acorde_mano:
                        self.ev("piano", b0 + tpos + g, 0.5, p, 62 + 26 * dyn)
        # relleno de escala al final de cada frase de 4 compases (carrera de corcheas hacia el acorde siguiente), sin pasar de Do5
        if k % 4 == 3 and tema not in ("I",) and not parada:
            raiz, cal = acorde(a2)
            base = cerca(raiz, 58)
            esc = [0, 2, 3, 5, 7, 8, 10, 12] if cal[1] == 3 else [0, 2, 4, 5, 7, 9, 10, 12]
            for q in range(4):
                self.ev("piano", b0 + 3 + q * 0.25, 0.25, min(base + esc[q + 2], 72), 60 + 24 * dyn)


def q_ok(k, tpos):
    return (k + int(tpos)) % 3 != 2


# ------------------------------------------------------------------------------------------------ HUMANIZAR → MIDI (1 tick = 1 ms)
JITTER = dict(bn_lead=(0.006, 0.004), bn_marc=(0.005, 0.0), piano=(0.007, 0.0), bajo_pizz=(0.006, -0.004), bajo_arco=(0.008, 0.0), violines=(0.010, 0.012),
              violines_spic=(0.007, 0.0), cellos=(0.010, 0.008), violin_solo=(0.009, 0.006), contrabajo=(0.008, 0.0), cellos_spic=(0.007, 0.0), perc=(0.004, 0.0))


def a_midi(comp, nombre, canal=0, programa=None, cc11=False, arrastres=False, seed=0):
    rng = np.random.RandomState(100 + seed)
    sig, sesgo = JITTER[nombre]
    ev = comp.partes[nombre]
    msgs = []                       # (t seg, orden, mensaje)
    if programa is not None:
        msgs.append((0.0, 0, mido.Message("program_change", program=programa, channel=canal, time=0)))
    msgs.append((0.0, 0, mido.Message("control_change", control=7, value=100, channel=canal, time=0)))
    msgs.append((0.0, 0, mido.Message("pitchwheel", pitch=0, channel=canal, time=0)))
    ev = sorted(ev, key=lambda e: (e["b"], e["p"]))
    prev_fin = 0.0
    for i, e in enumerate(ev):
        t0 = comp.tm.t(e["b"]) + sesgo + float(np.clip(rng.normal(0, sig), -2.2 * sig, 2.2 * sig))
        t1 = comp.tm.t(e["b"] + e["d"]) + 0.5 * sesgo
        t0, t1 = max(0.0, t0), max(t0 + 0.04, t1)
        vel = int(np.clip(e["v"] + rng.normal(0, 3.5), 18, 122))
        if cc11:                    # el fuelle: la nota nace baja, crece y se afloja al final
            n = 6
            for j in range(n + 1):
                x = j / n
                v11 = 70 + 40 * math.sin(math.pi * min(1.0, x * 1.05) ** 0.8) * (e["d"] >= 0.9 or j == 0) + (10 if e["d"] < 0.9 else 0) + int(rng.randint(-2, 3))
                msgs.append((t0 + (t1 - t0) * x * 0.96, 0, mido.Message("control_change", control=11, value=int(np.clip(v11, 40, 127)), channel=canal, time=0)))
        if arrastres and e["d"] >= 1.4 and rng.rand() < 0.6 and t0 - prev_fin > 0.004:     # arrastre: la nota nace ~0,6 semitono abajo y sube en 70–110 ms
            dur = float(rng.uniform(0.07, 0.11))
            msgs.append((t0 - 0.002, 0, mido.Message("pitchwheel", pitch=int(-0.6 * 4096), channel=canal, time=0)))
            for j in range(1, 6):
                msgs.append((t0 + dur * j / 5.0, 0, mido.Message("pitchwheel", pitch=int(-0.6 * 4096 * (1 - j / 5.0)), channel=canal, time=0)))
        msgs.append((t0, 1, mido.Message("note_on", note=e["p"], velocity=vel, channel=canal, time=0)))
        msgs.append((t1, 0, mido.Message("note_off", note=e["p"], velocity=0, channel=canal, time=0)))
        prev_fin = max(prev_fin, t1)
    msgs.sort(key=lambda x: (x[0], x[1]))
    m = mido.MidiFile(ticks_per_beat=1000)
    tr = mido.MidiTrack()
    m.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=1000000, time=0))
    t_prev = 0
    for t, _o, msg in msgs:
        tk = int(round(t * 1000))
        msg = msg.copy(time=max(0, tk - t_prev))
        tr.append(msg)
        t_prev = max(t_prev, tk)
    return m


# ------------------------------------------------------------------------------------------------ RENDER
def render_sfizz(sfz, midi_path, wav, quality=3):
    r = subprocess.run([str(SFIZZ), "--sfz", str(sfz), "--midi", str(midi_path), "--wav", str(wav), "--samplerate", str(SR), "--quality", str(quality)], capture_output=True, text=True, timeout=3600)
    if r.returncode != 0 or not Path(wav).exists():
        raise RuntimeError("sfizz falló con %s: %s" % (sfz, (r.stderr or r.stdout)[-300:]))


def render_fluid(sf2, midi_path, wav, ganancia=0.9):
    r = subprocess.run(["fluidsynth", "-ni", "-g", str(ganancia), "-r", str(SR), "-o", "synth.reverb.active=0", "-o", "synth.chorus.active=0", "-o", "synth.polyphony=256",
                        "-F", str(wav), str(sf2), str(midi_path)], capture_output=True, text=True, timeout=3600)
    if r.returncode != 0 or not Path(wav).exists():
        raise RuntimeError("fluidsynth falló: %s" % r.stderr[-300:])


INSTR = {   # parte → (render, archivo, canal/programa)
    "piano": ("sfz", RAIZ / "ext" / "SplendidGrandPiano" / "Splendid Grand Piano.sfz"),
    "bajo_pizz": ("sfz", RAIZ / "ext" / "karoryfer.meatbass" / "Programs" / "pizz_basic.sfz"),
    "bajo_arco": ("sfz", RAIZ / "ext" / "karoryfer.meatbass" / "Programs" / "03_arco_5vel.sfz"),
    "violines": ("sfz", AQUI / "sfz" / "vsco_violines_sus.sfz"),
    "violines_spic": ("sfz", AQUI / "sfz" / "vsco_violines_spic.sfz"),
    "cellos": ("sfz", AQUI / "sfz" / "vsco_cellos_sus.sfz"),
    "violin_solo": ("sfz", AQUI / "sfz" / "vsco_violin_solo.sfz"),
    "perc": ("sfz", AQUI / "sfz" / "vsco_perc.sfz"),
}
BN = {   # candidatos de fuelle: (SoundFont, programa GM)
    "ms_tango": (SF2 / "MuseScore_General.sf3", 23),
    "ms_acordeon": (SF2 / "MuseScore_General.sf3", 21),
    "fl_acordeon": (SF2 / "FluidR3_GM.sf2", 21),
    "fl_tango": (SF2 / "FluidR3_GM.sf2", 23),
    "gu_acordeon": (SF2 / "GeneralUser-GS.sf2", 21),
    "gu_tango": (SF2 / "GeneralUser-GS.sf2", 23),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--semilla", type=int, default=7)
    ap.add_argument("--salida", default=str(AQUI / "stems_v13"))
    ap.add_argument("--solo-bn", action="store_true", help="solo renderiza el fuelle con todos los candidatos (para elegirlo con mediciones)")
    ap.add_argument("--bn", default="ms_acordeon,ms_tango", help="candidatos de fuelle a renderizar (elegidos con medidas: ver HERRAMIENTAS.md); el master los mezcla")
    a = ap.parse_args()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    comp = Compositor(a.semilla)
    comp.componer()
    tmp = out / "_midi"
    tmp.mkdir(exist_ok=True)
    forma = dict(bpm=BPM, compases=comp.nc_total, duracion_s=round(comp.tm.fin, 2), secciones=[dict(nombre=s["nom"], tema=s["tema"], compas_ini=s["c0"], compases=s["nc"], t_ini=round(float(comp.tm.inicio[s["c0"]]), 2), nivel=s["nivel"]) for s in comp.sec],
                 eventos={k: len(v) for k, v in comp.partes.items()})
    print("compases %d · duración %.1f s (%.2f min) · eventos %s" % (comp.nc_total, comp.tm.fin, comp.tm.fin / 60, forma["eventos"]), flush=True)
    # fuelle: líder y marcato
    cands = BN if a.solo_bn else {n: BN[n] for n in a.bn.split(",")}
    for nom, (sf2, prog) in cands.items():
        for parte, arr in (("bn_lead", True), ("bn_marc", False)):
            m = a_midi(comp, parte, canal=0, programa=prog - 1, cc11=True, arrastres=arr, seed=1 if parte == "bn_lead" else 2)
            mp = tmp / ("%s_%s.mid" % (parte, nom))
            m.save(mp)
            render_fluid(sf2, mp, out / ("%s_%s.wav" % (parte, nom)))
            print("  fuelle", parte, nom, flush=True)
    if not a.solo_bn:
        for parte, (tipo, sfz) in INSTR.items():
            if not comp.partes[parte]:
                continue
            m = a_midi(comp, parte, seed=zlib.crc32(parte.encode()) % 97)
            mp = tmp / (parte + ".mid")
            m.save(mp)
            render_sfizz(sfz, mp, out / (parte + ".wav"))
            print("  sfizz", parte, "·", len(comp.partes[parte]), "notas", flush=True)
    (out / "forma_v13.json").write_text(json.dumps(forma, indent=1))
    print("listo:", out)


if __name__ == "__main__":
    main()
