"""Guion técnico del short #1 (GTA 6: 3 formas de escapar de la cana). Tiempos anclados a timing.json de la narración."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
TIM = json.load(open(os.path.join(HERE, "audio/narracion/timing.json")))["timing"]
DUR_VOZ = json.load(open(os.path.join(HERE, "audio/narracion/timing.json")))["dur"]
FR = {f["id"]: f["texto"] for f in json.load(open(os.path.join(HERE, "frases.json")))}
FPS = 30
T_END = round(DUR_VOZ + 0.45, 3)          # cola corta de música tras la última palabra


def cue(pid, word, k=0.0):
    """Instante (s) aproximado en que arranca 'word' dentro de la frase pid (interpolado por posición de caracteres) + k."""
    t0, t1 = TIM[pid]; txt = FR[pid].lower(); i = txt.find(word.lower())
    assert i >= 0, (pid, word)
    return t0 + (t1 - t0) * i / max(len(txt), 1) + k


# (id, t0, t1)
SHOTS = [
    ("hook", 0.0, 6.10),
    ("t1a", 6.10, 7.95), ("t1b", 7.95, 10.50), ("t1c", 10.50, 13.85), ("t1d", 13.85, 14.80), ("t1e", 14.80, 17.25), ("t1f", 17.25, 19.15),
    ("t2a", 19.15, 21.05), ("t2b", 21.05, 22.95), ("t2c", 22.95, 25.60), ("t2d", 25.60, 29.95),
    ("t3a", 29.95, 32.25), ("t3b", 32.25, 34.55), ("t3c", 34.55, 36.65), ("t3d", 36.65, 40.30), ("t3e", 40.30, 44.00), ("t3f", 44.00, 47.60),
    ("out", 47.60, T_END),
]

# Marcas clave (s)
K = dict(
    flip_wipe0=2.45, flip_wipe1=3.20,
    press1_0=cue("a2", "círculo"), press1_1=cue("a3", "pasan") - 0.15,
    tap1=cue("b2", "triángulo", 0.30), tap2=cue("b2", "triángulo", 0.78),
    launch=cue("b3", "rajar", -0.15),
    flip_land=30.95, magia=cue("c1", "magia"),
    cuadrado=cue("c2", "cuadrado"), vuelta=cue("c2", "para darlo") - 0.1,
    aire0=cue("c3", "no tenés"), aire1=cue("c3", "ni se mueve"),
    app=cue("c4", "la app"), noanda=cue("c4", "no anda"),
    guardar=cue("o1", "guardá"),
)
K["vuelta"] = min(K["vuelta"], 39.55)

# Efectos de sonido (t, nombre, dB)
EVENTS = [
    (0.00, "whoosh", -6), (0.06, "impact", -3), (1.30, "riser", -10), (2.28, "siren", -14), (K["flip_wipe0"] + 0.05, "impact", -2), (K["flip_wipe0"], "whoosh", -8),
    (2.78, "pop", -8), (3.18, "pop", -8), (3.58, "pop", -8), (4.30, "pop", -9),
    (6.10, "whoosh_dn", -6), (6.10, "siren", -13), (6.22, "pop", -8),
    (7.95, "whoosh", -8), (8.05, "impact", -14), (8.00, "siren", -17),
    (10.50, "whoosh", -9), (10.60, "siren", -16), (12.20, "pop", -9),
    (13.85, "whoosh", -9), (14.00, "idle", -22),
    (K["press1_0"], "click", -8), (K["press1_1"], "click", -10),
    (17.25, "whoosh", -6), (17.30, "siren", -18),
    (19.15, "whoosh", -6), (19.15, "idle", -14), (21.05, "whoosh", -10), (21.20, "impact", -20),
    (22.95, "whoosh", -10), (K["tap1"], "pop", -7), (K["tap2"], "pop", -7),
    (25.60, "whoosh", -8), (25.65, "idle", -11), (K["launch"] - 0.3, "rev", -9), (K["launch"], "screech", -11), (K["launch"] + 0.15, "dust", -10), (K["launch"], "whoosh", -6),
    (29.95, "whoosh", -4), (K["flip_land"], "flip", -4), (K["flip_land"] + 0.05, "dust", -12),
    (32.25, "whoosh", -9), (K["magia"] + 0.15, "pop", -8),
    (34.55, "whoosh", -9), (36.65, "whoosh", -9), (36.80, "click", -10), (K["cuadrado"] + 0.2, "click", -8), (K["vuelta"] + 0.05, "flip", -5), (K["vuelta"] + 0.1, "dust", -12),
    (40.30, "whoosh", -9), (K["aire1"] + 0.1, "impact", -12),
    (44.00, "whoosh", -9), (44.20, "siren", -20), (K["app"], "pop", -7), (K["noanda"] + 0.05, "buzzer", -6),
    (47.60, "whoosh", -5), (K["guardar"] + 0.1, "pop", -7), (K["guardar"] + 0.45, "click", -9),
]
