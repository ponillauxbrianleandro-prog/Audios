#!/usr/bin/env python3
"""Prueba REAL de los «ojos» y «oídos» nuevos de la ronda 2 (cada uno con una salida medida; si falla, se registra la falla y NO se reemplaza en silencio).

  voice_ai/.venv_eval/bin/python episodio-005-vetusodon/herramientas_prueba_v2.py [prueba ...]      (sin argumentos: todas)
Resultado: episodio-005-vetusodon/herramientas_prueba_v2.json (se mezcla con lo que ya haya: se pueden correr de a una).
Pruebas: ecapa · squim · dnsmos · emocion · clip_imagen · clip_iqa · piq_brisque · clap_musica · pyiqa
"""
import json
import subprocess
import sys
import time
import traceback
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
TMP = Path("/tmp/claude-0/s/541263171189/scratchpad/hp2")
TMP.mkdir(parents=True, exist_ok=True)
SALIDA = AQUI / "herramientas_prueba_v2.json"
VOZ = RAIZ / "voice_ai" / "ref_nueva" / "voz_referencia.mp3"
VOZ_VIEJA = RAIZ / "voice_ai" / "muestras" / "muestra-v6-inicio.mp3"
TANGO = AQUI / "musica" / "tango_v12.mp3"
PRUEBAS = {}


def registrar(n):
    def d(f):
        PRUEBAS[n] = f
        return f
    return d


def wav(src, nombre, sr, ini=0.0, dur=10.0):
    out = TMP / nombre
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(ini), "-t", str(dur), "-i", str(src), "-ac", "1", "-ar", str(sr), str(out)], check=True)
    return out


def leer(p):
    import soundfile as sf
    x, sr = sf.read(str(p), dtype="float32")
    return x, sr


@registrar("ecapa")
def _():
    import torch
    from speechbrain.inference.speaker import EncoderClassifier
    m = EncoderClassifier.from_hparams(source="speechbrain/spkrec-ecapa-voxceleb", savedir=str(TMP / "ecapa"), run_opts={"device": "cpu"})

    def emb(p):
        x, sr = leer(p)
        return m.encode_batch(torch.tensor(x)[None, :]).squeeze().numpy()

    def cos(a, b):
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
    a = emb(wav(VOZ, "r1.wav", 16000, 10, 10))
    b = emb(wav(VOZ, "r2.wav", 16000, 200, 10))
    c = emb(wav(VOZ_VIEJA, "v6.wav", 16000, 0, 10))
    return dict(misma_voz_trozos_distintos=round(cos(a, b), 3), referencia_vs_voz_v6_descartada=round(cos(a, c), 3))


@registrar("squim")
def _():
    import torch
    import torchaudio
    m = torchaudio.pipelines.SQUIM_OBJECTIVE.get_model()
    x, sr = leer(wav(VOZ, "sq.wav", 16000, 30, 8))
    stoi, pesq, si_sdr = m(torch.tensor(x)[None, :])
    return dict(stoi=round(float(stoi), 3), pesq=round(float(pesq), 2), si_sdr_db=round(float(si_sdr), 1))


@registrar("dnsmos")
def _():
    from speechmos import dnsmos
    x, sr = leer(wav(VOZ, "dn.wav", 16000, 30, 8))
    r = dnsmos.run(x, sr)
    return {k: round(float(v), 3) for k, v in r.items()}


@registrar("emocion")
def _():
    """Arousal/valencia/dominancia (modelo audeering, wav2vec2) — mide cuán «viva» suena una voz; solo medición."""
    import torch
    import torch.nn as nn
    from transformers import Wav2Vec2Processor
    from transformers.models.wav2vec2.modeling_wav2vec2 import Wav2Vec2Model, Wav2Vec2PreTrainedModel

    class Cabeza(nn.Module):
        def __init__(s, c):
            super().__init__()
            s.dense = nn.Linear(c.hidden_size, c.hidden_size)
            s.dropout = nn.Dropout(c.final_dropout)
            s.out_proj = nn.Linear(c.hidden_size, 3)

        def forward(s, f):
            return s.out_proj(torch.tanh(s.dense(s.dropout(f))))

    class Modelo(Wav2Vec2PreTrainedModel):
        def __init__(s, c):
            super().__init__(c)
            s.wav2vec2 = Wav2Vec2Model(c)
            s.classifier = Cabeza(c)
            s.post_init()

        def forward(s, x):
            h = s.wav2vec2(x).last_hidden_state.mean(1)
            return h, s.classifier(h)
    nombre = "audeering/wav2vec2-large-robust-12-ft-emotion-msp-dim"
    proc = Wav2Vec2Processor.from_pretrained(nombre)
    mod = Modelo.from_pretrained(nombre).eval()
    out = {}
    for etiqueta, src, ini in (("referencia", VOZ, 30), ("voz_v6_descartada", VOZ_VIEJA, 0)):
        x, sr = leer(wav(src, "em_%s.wav" % etiqueta, 16000, ini, 8))
        y = proc(x, sampling_rate=16000).input_values[0]
        with torch.no_grad():
            _h, p = mod(torch.tensor(y)[None, :])
        a, d, v = [round(float(t), 3) for t in p[0]]
        out[etiqueta] = dict(arousal=a, dominancia=d, valencia=v)
    return out


def _imagen():
    cand = sorted((AQUI / "assets" / "mascota3d" / "clips").glob("*.png"))
    return cand[0]


@registrar("clip_imagen")
def _():
    import open_clip
    import torch
    from PIL import Image
    modelo, _t, prep = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
    tok = open_clip.get_tokenizer("ViT-B-32")
    modelo.eval()
    im = Image.open(_imagen()).convert("RGBA")
    fondo = Image.new("RGBA", im.size, (70, 80, 90, 255))
    fondo.alpha_composite(im)
    textos = ["a fat thick book full of paper pages", "a flat thin closed book", "a solid block of wood", "a stool with four legs"]
    with torch.no_grad():
        fi = modelo.encode_image(prep(fondo.convert("RGB"))[None, :])
        ft = modelo.encode_text(tok(textos))
        fi, ft = fi / fi.norm(dim=-1, keepdim=True), ft / ft.norm(dim=-1, keepdim=True)
        p = (100 * fi @ ft.T).softmax(dim=-1)[0]
    return {t: round(float(v), 3) for t, v in zip(textos, p)}


@registrar("clip_iqa")
def _():
    """CLIP-IQA hecho a mano (pares de antónimos de la propuesta CLIP-IQA): calidad, nitidez, brillo de una imagen."""
    import open_clip
    import torch
    from PIL import Image
    modelo, _t, prep = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
    tok = open_clip.get_tokenizer("ViT-B-32")
    modelo.eval()
    im = Image.open(_imagen()).convert("RGBA")
    fondo = Image.new("RGBA", im.size, (70, 80, 90, 255))
    fondo.alpha_composite(im)
    pares = dict(calidad=("Good photo.", "Bad photo."), nitidez=("Sharp photo.", "Blurry photo."), ruido=("Clean photo.", "Noisy photo."), color=("Colorful photo.", "Dull photo."))
    out = {}
    with torch.no_grad():
        fi = modelo.encode_image(prep(fondo.convert("RGB"))[None, :])
        fi = fi / fi.norm(dim=-1, keepdim=True)
        for k, (a, b) in pares.items():
            ft = modelo.encode_text(tok([a, b]))
            ft = ft / ft.norm(dim=-1, keepdim=True)
            out[k] = round(float((100 * fi @ ft.T).softmax(dim=-1)[0, 0]), 3)
    return out


@registrar("piq_brisque")
def _():
    import piq
    import torch
    from PIL import Image
    im = Image.open(_imagen()).convert("RGB").resize((512, 512))
    x = torch.tensor(np.asarray(im), dtype=torch.float32).permute(2, 0, 1)[None, :] / 255.0
    return dict(brisque=round(float(piq.brisque(x, data_range=1.0)), 2))


@registrar("clap_musica")
def _():
    import torch
    from transformers import ClapModel, ClapProcessor
    nombre = "laion/clap-htsat-unfused"
    proc = ClapProcessor.from_pretrained(nombre)
    mod = ClapModel.from_pretrained(nombre).eval()
    x, sr = leer(wav(TANGO, "cl.wav", 48000, 60, 10))
    textos = ["a lively warm tango with bandoneon and strings", "a harsh shrill high pitched sound", "a slow boring tango", "noise and static"]
    ent = proc(text=textos, audio=[x], sampling_rate=48000, return_tensors="pt", padding=True)
    with torch.no_grad():
        s = mod(**ent).logits_per_audio.softmax(dim=-1)[0]
    return {t: round(float(v), 3) for t, v in zip(textos, s)}


@registrar("pyiqa")
def _():
    import pyiqa
    import torch
    from PIL import Image
    out = {}
    im = Image.open(_imagen()).convert("RGB").resize((512, 512))
    x = torch.tensor(np.asarray(im), dtype=torch.float32).permute(2, 0, 1)[None, :] / 255.0
    for nom in ("brisque", "nima"):
        try:
            m = pyiqa.create_metric(nom, device="cpu")
            out[nom] = round(float(m(x)), 3)
        except Exception as e:
            out[nom] = "FALLA: %s: %s" % (type(e).__name__, str(e)[:120])
    return out


def main():
    quiero = sys.argv[1:] or list(PRUEBAS)
    previo = json.loads(SALIDA.read_text()) if SALIDA.exists() else {}
    for n in quiero:
        t0 = time.time()
        try:
            r = dict(estado="probada", segundos=round(time.time() - t0, 1), salida=PRUEBAS[n]())
            r["segundos"] = round(time.time() - t0, 1)
        except Exception as e:
            r = dict(estado="falla", segundos=round(time.time() - t0, 1), error="%s: %s" % (type(e).__name__, str(e)[:300]), traza=traceback.format_exc()[-600:])
        previo[n] = r
        print("%-12s %-8s %s" % (n, r["estado"], json.dumps(r.get("salida", r.get("error")), ensure_ascii=False)[:300]), flush=True)
        SALIDA.write_text(json.dumps(previo, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
