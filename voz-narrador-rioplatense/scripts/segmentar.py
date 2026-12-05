#!/usr/bin/env python3
"""Corta la grabación original en frases (con un poco de contexto) para convertirlas una a una.

Los cortes caen en los sitios de pausa de datos/pausas.json (fin de oración o coma mayor), de
modo que cada frase dura menos de 12 s y entra, junto con la referencia, en la ventana de
30 s de Seed-VC. Cada frase se guarda con 0,2 s extra a cada lado: así el modelo ve la
transición completa de las consonantes, y después el ensamblador recorta en el valle de
energía de la voz ya convertida.

Uso: python3 segmentar.py original.wav original.palabras.json datos/pausas.json carpeta_salida
Salida: carpeta_salida/cNN.wav y carpeta_salida/plan.json
"""
import json
import sys
from pathlib import Path

import soundfile as sf

CONTEXTO = 0.20  # segundos de contexto a cada lado
MAX_FRASE = 12.0  # segundos
MIN_FRASE = 1.0


def frontera(W, idx):
    """Instante entre la palabra idx y la siguiente (punto medio del hueco que marca Whisper)."""
    return (W[idx]["fin"] + W[idx + 1]["inicio"]) / 2


def planear(W, sitios, duracion):
    inicio = max(W[0]["inicio"] - 0.05, 0.0)
    fin = min(W[-1]["fin"] + 0.10, duracion)
    t = {s["idx"]: frontera(W, s["idx"]) for s in sitios}
    ordenados = sorted(sitios, key=lambda s: s["idx"])
    bordes, ultimo = [], inicio
    while fin - ultimo > MAX_FRASE:
        alcance = [s for s in ordenados if ultimo + MIN_FRASE < t[s["idx"]] <= ultimo + MAX_FRASE]
        if not alcance:
            sys.exit(f"No hay sitio de pausa entre {ultimo:.1f} s y {ultimo + MAX_FRASE:.1f} s")
        fuertes = [s for s in alcance if s["tipo"] in ("P", "C")]
        elegido = (fuertes or alcance)[-1]  # el más lejano que entra
        bordes.append(elegido)
        ultimo = t[elegido["idx"]]
    ids_borde = {s["idx"] for s in bordes}
    limites = [(None, inicio)] + [(s, t[s["idx"]]) for s in bordes] + [(None, fin)]
    frases = []
    for k in range(len(limites) - 1):
        (s0, t0), (s1, t1) = limites[k], limites[k + 1]
        internos = [
            {"idx": s["idx"], "tipo": s["tipo"], "t": round(t[s["idx"]], 4)}
            for s in ordenados if t0 < t[s["idx"]] < t1 and s["idx"] not in ids_borde
        ]
        frases.append({"t0": round(t0, 4), "t1": round(t1, 4),
                       "sitio_inicio": ({"idx": s0["idx"], "tipo": s0["tipo"]} if s0 else None),
                       "sitio_fin": ({"idx": s1["idx"], "tipo": s1["tipo"]} if s1 else None),
                       "internos": internos})
    return frases


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    audio, palabras, pausas, salida = sys.argv[1:]
    W = [p for s in json.loads(Path(palabras).read_text(encoding="utf-8"))["segmentos"] for p in s["palabras"]]
    sitios = json.loads(Path(pausas).read_text(encoding="utf-8"))["sitios"]
    x, sr = sf.read(audio, dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    frases = planear(W, sitios, len(x) / sr)
    Path(salida).mkdir(parents=True, exist_ok=True)
    for k, f in enumerate(frases):
        a = max(f["t0"] - CONTEXTO, 0.0)
        b = min(f["t1"] + CONTEXTO, len(x) / sr)
        f.update({"archivo": f"c{k:02d}.wav", "t_audio_inicio": round(a, 4), "t_audio_fin": round(b, 4)})
        sf.write(str(Path(salida) / f["archivo"]), x[int(a * sr):int(b * sr)], sr)
        print(f"c{k:02d}: {f['t0']:6.2f}-{f['t1']:6.2f} s ({f['t1'] - f['t0']:4.1f} s) "
              f"borde {f['sitio_inicio'] and f['sitio_inicio']['idx']}→{f['sitio_fin'] and f['sitio_fin']['idx']} "
              f"internos {[i['idx'] for i in f['internos']]}")
    fronteras = {str(s["idx"]): round(frontera(W, s["idx"]), 4) for s in sitios}
    Path(salida, "plan.json").write_text(
        json.dumps({"frecuencia_hz": sr, "fronteras": fronteras, "frases": frases}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
