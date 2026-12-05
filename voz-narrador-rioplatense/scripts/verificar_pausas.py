#!/usr/bin/env python3
"""Comprueba, sobre el audio ya ensamblado, que ninguna pausa insertada cae dentro de una palabra.

Alinea de nuevo (CTC, como alinear.py) el texto completo contra el audio final y revisa el silencio
que se agregó en cada sitio del .sitios.json: no debe pisar ninguna palabra, y debe quedar entre la
palabra que lo precede y la que lo sigue. Es una comprobación independiente del ensamblador (que busca
valles de energía): usa el audio resultante, no los tiempos que usó para cortar.

Uso: python3 verificar_pausas.py audio.wav audio.sitios.json palabras.json [--modelo ruta] [--json salida.json]
"""
import argparse
import json
import os
import sys
from pathlib import Path

import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alinear import Alineador, TRABAJO  # noqa: E402

TOLERANCIA = 0.06  # s: una palabra puede rozar el borde de la pausa por la resolución de 20 ms


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("audio")
    ap.add_argument("sitios")
    ap.add_argument("palabras")
    ap.add_argument("--modelo", default=str(TRABAJO / "modelos" / "wav2vec2-es"))
    ap.add_argument("--json")
    a = ap.parse_args()
    W = [p for s in json.loads(Path(a.palabras).read_text(encoding="utf-8"))["segmentos"] for p in s["palabras"]]
    x, sr = sf.read(a.audio, dtype="float32")
    t = Alineador(a.modelo).palabras(x, sr, [w["palabra"] for w in W])
    sitios = [s for s in json.loads(Path(a.sitios).read_text(encoding="utf-8"))["sitios"] if s["pausa_s"] > 0]
    filas, malas = [], 0
    for s in sitios:
        # solo el silencio agregado: los ~50 ms de silencio real que se conservan a cada lado son cierres
        # de consonante o colas de vocal que pertenecen a las palabras vecinas
        ini, fin = s["silencio_agregado_s"]
        i = s["idx"]
        previa, siguiente = t[i], t[i + 1]
        pisadas = [W[k]["palabra"] for k, (a0, b0) in enumerate(t)
                   if a0 is not None and min(fin, b0) - max(ini, a0) > TOLERANCIA]
        entre = previa[1] <= ini + TOLERANCIA and siguiente[0] >= fin - TOLERANCIA
        ok = not pisadas and entre
        malas += not ok
        filas.append({"idx": i, "tipo": s["tipo"], "pausa_inicio_s": round(ini, 2), "pausa_fin_s": round(fin, 2),
                      "fin_palabra_previa_s": round(previa[1], 2), "inicio_palabra_siguiente_s": round(siguiente[0], 2),
                      "palabras_pisadas": pisadas, "ok": ok})
        print(f"idx {i:3d} [{s['tipo']}] pausa {ini:6.2f}-{fin:6.2f} | previa termina {previa[1]:6.2f} | "
              f"siguiente empieza {siguiente[0]:6.2f} | {'ok' if ok else 'REVISAR ' + str(pisadas)}")
    print(f"\n{len(sitios) - malas} de {len(sitios)} pausas caen entre dos palabras alineadas")
    if a.json:
        Path(a.json).write_text(json.dumps({"pausas": filas, "ok": len(sitios) - malas, "total": len(sitios)},
                                           indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
