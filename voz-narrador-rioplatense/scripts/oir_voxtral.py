#!/usr/bin/env python3
"""Le hace preguntas fijas a Voxtral-Mini-3B sobre un tramo de audio ("oído" en palabras).

Voxtral (Mistral, Apache-2.0) entiende audio de entrada y responde en texto. Acá se usa para describir
cómo suena la voz (natural o robótica, energía, claridad, grosor, ritmo). Sus respuestas son orientativas:
se calibran siempre contra un audio humano real y contra el original, y no reemplazan la escucha de una persona.

Corre en un venv aparte con transformers >= 4.54 y mistral-common (ver guia-para-chat-nuevo.md):
  python oir_voxtral.py a.wav b.wav --inicio 5 --duracion 20 --salida ficha.json
  python oir_voxtral.py --preguntas natural_o_robotica --pares original.wav,narrador.wav Y.wav,narrador.wav   (A/B, ambos órdenes)
Necesita $VOZ_TRABAJO/modelos/Voxtral-Mini-3B-2507 y ~10 GB de RAM; en CPU tarda ~1-3 min por pregunta.
"""
import argparse
import json
import os
import tempfile
import time
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

TRABAJO = Path(os.environ.get("VOZ_TRABAJO", "./trabajo")).resolve()
PREGUNTAS = {
    "natural_o_robotica": "Escuchá la voz. ¿Suena una persona real hablando o una voz generada/robótica? "
                          "Respondé en máximo 2 frases y nombrá los rasgos concretos que te hacen pensar eso.",
    "energia_y_emocion": "Describí la energía y el estado de ánimo de quien habla (enérgico, calmo, triste, monótono, "
                         "expresivo) y qué tan rápido habla. Máximo 2 frases.",
    "claridad_y_grosor": "Describí el timbre: ¿es claro y nítido o apagado/opaco? ¿Es una voz gruesa y grave, o fina y aguda? "
                         "¿Suena adulta o joven? Máximo 2 frases.",
}


PREGUNTA_PAR = ("Vas a escuchar dos grabaciones, el Audio 1 y el Audio 2, del mismo tipo de texto. Una de las dos puede ser una voz "
                "generada por computadora. Respondé en máximo 3 frases: ¿en cuál la voz suena más humana y natural, en cuál más "
                "artificial o robótica, y cuál tiene la voz más gruesa y grave?")


def tramo(ruta, inicio, duracion):
    x, sr = sf.read(str(ruta), dtype="float32", always_2d=True)
    x = librosa.resample(x.mean(axis=1), orig_sr=sr, target_sr=16000)
    a = int(inicio * 16000)
    return x[a:a + int(duracion * 16000)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("audios", nargs="*", default=[])
    ap.add_argument("--inicio", type=float, default=0.0)
    ap.add_argument("--duracion", type=float, default=20.0)
    ap.add_argument("--preguntas", nargs="*", default=list(PREGUNTAS), choices=list(PREGUNTAS))
    ap.add_argument("--max-tokens", type=int, default=90)
    ap.add_argument("--pares", nargs="*", default=[],
                    help="comparaciones A/B: 'uno.wav,dos.wav' (cada par se pregunta en los dos órdenes, por el sesgo de posición)")
    ap.add_argument("--salida")
    a = ap.parse_args()

    import torch
    from transformers import AutoProcessor, VoxtralForConditionalGeneration
    ruta_modelo = str(TRABAJO / "modelos" / "Voxtral-Mini-3B-2507")
    t0 = time.time()
    procesador = AutoProcessor.from_pretrained(ruta_modelo)
    modelo = VoxtralForConditionalGeneration.from_pretrained(ruta_modelo, torch_dtype=torch.bfloat16).eval()
    print(f"modelo cargado en {time.time() - t0:.0f} s", flush=True)
    resultado = {}
    with tempfile.TemporaryDirectory() as tmp:
        for audio in a.audios:
            wav = Path(tmp, Path(audio).stem + ".wav")
            sf.write(str(wav), tramo(audio, a.inicio, a.duracion), 16000)
            resultado[audio] = {}
            for nombre in a.preguntas:
                conversacion = [{"role": "user", "content": [{"type": "audio", "path": str(wav)},
                                                             {"type": "text", "text": PREGUNTAS[nombre]}]}]
                entrada = procesador.apply_chat_template(conversacion)
                entrada = entrada.to(modelo.device, dtype=torch.bfloat16)
                t = time.time()
                with torch.inference_mode():
                    salida = modelo.generate(**entrada, max_new_tokens=a.max_tokens, do_sample=False)
                texto = procesador.batch_decode(salida[:, entrada.input_ids.shape[1]:], skip_special_tokens=True)[0].strip()
                resultado[audio][nombre] = texto
                print(f"[{Path(audio).name}] {nombre} ({time.time() - t:.0f} s): {texto}", flush=True)
        for par in a.pares:
            for x, y in (par.split(","), par.split(",")[::-1]):
                wavs = []
                for k, audio in enumerate((x, y)):
                    wav = Path(tmp, f"par{k}_" + Path(audio).stem + ".wav")
                    sf.write(str(wav), tramo(audio, a.inicio, a.duracion), 16000)
                    wavs.append(wav)
                conversacion = [{"role": "user", "content": [{"type": "audio", "path": str(wavs[0])},
                                                             {"type": "audio", "path": str(wavs[1])},
                                                             {"type": "text", "text": PREGUNTA_PAR}]}]
                entrada = procesador.apply_chat_template(conversacion).to(modelo.device, dtype=torch.bfloat16)
                t = time.time()
                with torch.inference_mode():
                    salida = modelo.generate(**entrada, max_new_tokens=a.max_tokens, do_sample=False)
                texto = procesador.batch_decode(salida[:, entrada.input_ids.shape[1]:], skip_special_tokens=True)[0].strip()
                clave = f"AUDIO1={Path(x).stem} | AUDIO2={Path(y).stem}"
                resultado.setdefault("pares", {})[clave] = texto
                print(f"[{clave}] ({time.time() - t:.0f} s): {texto}", flush=True)
    if a.salida:
        Path(a.salida).write_text(json.dumps(resultado, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
