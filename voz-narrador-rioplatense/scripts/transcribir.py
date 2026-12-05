#!/usr/bin/env python3
"""Transcribe una grabación en español con marcas de tiempo por palabra (faster-whisper).

El texto sirve de referencia para medir inteligibilidad (WER) y para ubicar dónde
poner las pausas. Todo corre localmente: el audio no sale de esta máquina.

Requiere: pip install faster-whisper, y los pesos de Systran/faster-whisper-large-v3.
Uso: python3 transcribir.py audio.wav salida.json [--modelo carpeta_del_modelo]
"""
import argparse
import json
import os
import subprocess
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

MODELO = os.environ.get("VOZ_MODELO_WHISPER", "large-v3")


def decodificar(audio):
    """Audio a 16 kHz mono float32, decodificado con ffmpeg."""
    crudo = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(audio), "-map", "0:a", "-ac", "1", "-ar", "16000",
         "-f", "f32le", "-"],
        check=True, capture_output=True,
    ).stdout
    return np.frombuffer(crudo, dtype=np.float32)


def transcribir(audio, modelo=MODELO, desde=None, hasta=None):
    """Devuelve [{'inicio','fin','texto','palabras':[{'inicio','fin','palabra','prob'}]}]."""
    m = WhisperModel(modelo, device="cpu", compute_type="int8", cpu_threads=4)
    señal = decodificar(audio)
    if desde is not None or hasta is not None:
        a = int((desde or 0) * 16000)
        b = int(hasta * 16000) if hasta else len(señal)
        señal = señal[a:b]
    segmentos, info = m.transcribe(
        señal, language="es", beam_size=5, word_timestamps=True,
        vad_filter=False, condition_on_previous_text=False, temperature=0.0,
    )
    salida = []
    for s in segmentos:
        salida.append({
            "inicio": round(s.start + (desde or 0), 3),
            "fin": round(s.end + (desde or 0), 3),
            "texto": s.text.strip(),
            "palabras": [
                {"inicio": round(p.start + (desde or 0), 3), "fin": round(p.end + (desde or 0), 3),
                 "palabra": p.word, "prob": round(p.probability, 3)}
                for p in (s.words or [])
            ],
        })
    return salida, {"idioma": info.language, "prob_idioma": round(info.language_probability, 3)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("audio")
    ap.add_argument("salida")
    ap.add_argument("--modelo", default=MODELO)
    ap.add_argument("--desde", type=float)
    ap.add_argument("--hasta", type=float)
    a = ap.parse_args()
    segmentos, info = transcribir(a.audio, a.modelo, a.desde, a.hasta)
    Path(a.salida).write_text(
        json.dumps({"info": info, "segmentos": segmentos}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    for s in segmentos:
        print(f"[{s['inicio']:6.2f} - {s['fin']:6.2f}] {s['texto']}")


if __name__ == "__main__":
    main()
