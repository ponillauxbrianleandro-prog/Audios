#!/usr/bin/env python3
"""Transcribe un audio con faster-whisper (palabras con tiempos) -> JSON + texto."""
import json, sys
from pathlib import Path
from faster_whisper import WhisperModel

ROOT = Path(__file__).resolve().parents[2]
def transcribir(ruta, salida, modelo="small", idioma="es"):
    m = WhisperModel(modelo, device="cpu", compute_type="int8", cpu_threads=4,
                     download_root=str(ROOT / "models" / "hf"))
    segs, info = m.transcribe(str(ruta), language=idioma, word_timestamps=True,
                              vad_filter=True, beam_size=5)
    out = {"idioma": info.language, "prob": info.language_probability, "dur": info.duration, "segmentos": []}
    for s in segs:
        out["segmentos"].append({"ini": s.start, "fin": s.end, "texto": s.text.strip(),
                                 "palabras": [{"w": w.word, "ini": w.start, "fin": w.end, "p": w.probability} for w in (s.words or [])]})
    Path(salida).write_text(json.dumps(out, ensure_ascii=False, indent=1))
    return out

if __name__ == "__main__":
    r = transcribir(sys.argv[1], sys.argv[2], *(sys.argv[3:4] or ["small"]))
    print(r["idioma"], round(r["prob"], 2), round(r["dur"], 1), "s")
    for s in r["segmentos"]:
        print(f'[{s["ini"]:6.1f}-{s["fin"]:6.1f}] {s["texto"]}')
