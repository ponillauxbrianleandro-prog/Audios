#!/usr/bin/env python3
"""Segundo "oyente" en palabras: Gemma 4 E2B-it (Google, Apache-2.0) con las mismas tres preguntas que oir_voxtral.py.

Gemma 4 E2B/E4B/12B aceptan audio de hasta 30 s (25 tokens por segundo). La documentación oficial las presenta para
transcripción y traducción de voz; describir el timbre es un uso fuera de lo documentado, así que sus respuestas son
orientativas y se calibran contra un audio humano real y contra el original, igual que Voxtral.

Corre en un venv aparte con transformers >= 5.10.1 (ver guia-para-chat-nuevo.md):
  python oir_gemma.py a.wav b.wav --inicio 0 --duracion 20 --salida ficha.json
Necesita $VOZ_TRABAJO/modelos/gemma-4-E2B-it (snapshot de google/gemma-4-E2B-it, ~10 GB en bf16).
"""
import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import librosa
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oir_voxtral import PREGUNTAS, tramo  # noqa: E402

TRABAJO = Path(os.environ.get("VOZ_TRABAJO", "./trabajo")).resolve()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("audios", nargs="+")
    ap.add_argument("--inicio", type=float, default=0.0)
    ap.add_argument("--duracion", type=float, default=20.0, help="máximo 30 s")
    ap.add_argument("--preguntas", nargs="*", default=list(PREGUNTAS), choices=list(PREGUNTAS))
    ap.add_argument("--max-tokens", type=int, default=90)
    ap.add_argument("--salida")
    a = ap.parse_args()

    import torch
    from transformers import AutoModelForMultimodalLM, AutoProcessor
    ruta = str(TRABAJO / "modelos" / "gemma-4-E2B-it")
    t0 = time.time()
    procesador = AutoProcessor.from_pretrained(ruta)
    modelo = AutoModelForMultimodalLM.from_pretrained(ruta, dtype=torch.bfloat16).eval()
    print(f"modelo cargado en {time.time() - t0:.0f} s", flush=True)
    resultado = {}
    with tempfile.TemporaryDirectory() as tmp:
        for audio in a.audios:
            wav = Path(tmp, Path(audio).stem + ".wav")
            sf.write(str(wav), tramo(audio, a.inicio, min(a.duracion, 30.0)), 16000)
            resultado[audio] = {}
            for nombre in a.preguntas:
                # la documentación recomienda poner el audio después del texto
                conversacion = [{"role": "user", "content": [{"type": "text", "text": PREGUNTAS[nombre]},
                                                             {"type": "audio", "audio": str(wav)}]}]
                entrada = procesador.apply_chat_template(conversacion, tokenize=True, return_dict=True,
                                                         return_tensors="pt", add_generation_prompt=True).to(modelo.device)
                largo = entrada["input_ids"].shape[-1]
                t = time.time()
                with torch.inference_mode():
                    salida = modelo.generate(**entrada, max_new_tokens=a.max_tokens, do_sample=False)
                crudo = procesador.decode(salida[0][largo:], skip_special_tokens=False)
                try:
                    texto = procesador.parse_response(crudo, prefix=entrada["input_ids"])
                except Exception:
                    texto = procesador.decode(salida[0][largo:], skip_special_tokens=True)
                if isinstance(texto, dict):
                    texto = texto.get("content", json.dumps(texto, ensure_ascii=False))
                texto = texto if isinstance(texto, str) else json.dumps(texto, ensure_ascii=False)
                resultado[audio][nombre] = texto.strip()
                print(f"[{Path(audio).name}] {nombre} ({time.time() - t:.0f} s): {texto.strip()}", flush=True)
    if a.salida:
        Path(a.salida).write_text(json.dumps(resultado, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
