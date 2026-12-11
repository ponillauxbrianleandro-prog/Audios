"""Textos comunes del bake-off de voz (ronda 5): 4 líneas sueltas y 2 párrafos de 2–4 oraciones del guion real."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import guion_lineas as GL

L = {l["id"]: l for l in GL.lineas()}
SUELTAS = {k: L[k]["tts"] for k in ("01_0", "01_3", "04_1", "05_0")}
PARRAFOS = {
    "p1": " ".join(L[k]["tts"] for k in ("01_0", "01_1", "01_2", "01_3")),
    "p2": " ".join(L[k]["tts"] for k in ("04_0", "04_1", "04_2")),
}
TODOS = {**SUELTAS, **PARRAFOS}
if __name__ == "__main__":
    for k, v in TODOS.items():
        print(k, len(v.split()), v)
