#!/usr/bin/env python3
"""Habla base en español rioplatense con Kokoro-82M (Apache-2.0): fonemas de espeak es-419 + ajustes rioplatenses.
Ajustes: sheísmo (ll / y -> ʃ), seseo (ya viene en es-419), -s final conservada. La voz final sale de vc_convert.py."""
import re, sys, numpy as np, soundfile as sf, torch
from kokoro import KPipeline
from misaki import espeak

_g2p = espeak.EspeakG2P(language="es-419")
_pipe = None


def fonemas(texto):
    ph, _ = _g2p(texto)
    ph = ph.replace("ʝ", "ʃ").replace("ʎ", "ʃ").replace("jj", "ʃ")       # sheísmo rioplatense
    ph = re.sub(r"ʃʃ", "ʃ", ph)
    return ph


def pipe():
    global _pipe
    if _pipe is None:
        _pipe = KPipeline(lang_code="e", repo_id="hexgrad/Kokoro-82M")
    return _pipe


def sintetizar(texto, voz="em_alex", velocidad=1.0):
    p = pipe(); piezas = []
    for frase in re.split(r"(?<=[.!?…:;])\s+", texto.strip()):
        if not frase: continue
        ph = fonemas(frase)
        for r in p.generate_from_tokens(ph, voice=voz, speed=velocidad):
            piezas.append(r.audio.numpy())
        piezas.append(np.zeros(int(0.18 * 24000), np.float32))
    return np.concatenate(piezas[:-1]), 24000


if __name__ == "__main__":
    voz = sys.argv[3] if len(sys.argv) > 3 else "em_alex"
    x, sr = sintetizar(open(sys.argv[1]).read(), voz); sf.write(sys.argv[2], x, sr); print(len(x) / sr, "s")
