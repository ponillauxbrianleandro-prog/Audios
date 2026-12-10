#!/usr/bin/env python3
"""«Oídos» de la voz del autor — un solo objeto que mide un audio contra la voz de referencia. Corre con voice_ai/.venv_eval.

  from ojos_voz import OjosVoz
  o = OjosVoz()                                  # usa ronda2/refs/ref_*.wav como voz objetivo
  o.medir("linea.wav", texto="el texto que debía decir")   → dict
Mide: parecido de hablante (ECAPA, coseno medio contra los trozos de referencia; misma voz ≈ 0,89, otra voz ≈ 0,32), WER (Whisper small), pal/min,
pausas, rango y desvío de F0, energía, índice de vitalidad (ritmo_voz), calidad (DNSMOS ovrl/sig/bak) y arousal/valencia/dominancia (wav2vec2 de audeering).
"""
import json
import re
import sys
import unicodedata
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import ritmo_voz as RV  # noqa: E402

REFS = AQUI / "ronda2" / "refs"
SR = 16000


def _cifras(t):
    """Whisper escribe «252»; el guion dice «doscientos cincuenta y dos»: se pasan las cifras a palabras antes de comparar."""
    from num2words import num2words
    t = re.sub(r"(\d)\s*\.\s*(\d{3})", r"\1\2", t)
    t = t.replace("km2", "kilómetros cuadrados").replace("km²", "kilómetros cuadrados")
    return re.sub(r"\d+(?:[.,]\d+)?", lambda m: num2words(int(m.group(0).replace(".", "").split(",")[0]), lang="es"), t)


def _norm(t):
    t = _cifras(t)
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", t)).strip()


class OjosVoz:
    def __init__(self, refs=None, con_arousal=True):
        import torch
        self.torch = torch
        from speechbrain.inference.speaker import EncoderClassifier
        self.ecapa = EncoderClassifier.from_hparams(source="speechbrain/spkrec-ecapa-voxceleb", savedir=str(AQUI / "ronda2" / "_ecapa"), run_opts={"device": "cpu"})
        archivos = refs or sorted(REFS.glob("ref_*.wav"))
        self.emb_refs = [self._emb(RV.cargar16(a)) for a in archivos]
        self.aro = None
        if con_arousal:
            self._cargar_arousal()

    def _emb(self, x):
        e = self.ecapa.encode_batch(self.torch.tensor(x, dtype=self.torch.float32)[None, :]).squeeze().numpy()
        return e / np.linalg.norm(e)

    def _cargar_arousal(self):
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
                return s.out_proj(self.torch.tanh(s.dense(s.dropout(f))))

        class Modelo(Wav2Vec2PreTrainedModel):
            def __init__(s, c):
                super().__init__(c)
                s.wav2vec2 = Wav2Vec2Model(c)
                s.classifier = Cabeza(c)
                s.post_init()

            def forward(s, x):
                h = s.wav2vec2(x).last_hidden_state.mean(1)
                return s.classifier(h)
        n = "audeering/wav2vec2-large-robust-12-ft-emotion-msp-dim"
        self.aro_proc = Wav2Vec2Processor.from_pretrained(n)
        self.aro = Modelo.from_pretrained(n).eval()

    def arousal(self, x):
        y = self.aro_proc(x[: SR * 20].astype(np.float32), sampling_rate=SR).input_values[0]
        with self.torch.no_grad():
            p = self.aro(self.torch.tensor(y)[None, :])[0]
        return dict(arousal=round(float(p[0]), 3), dominancia=round(float(p[1]), 3), valencia=round(float(p[2]), 3))

    def medir(self, ruta, texto=None):
        import jiwer
        from speechmos import dnsmos
        x = RV.cargar16(ruta)
        r = dict(archivo=str(ruta), dur_s=round(len(x) / SR, 1))
        e = self._emb(x[: SR * 15])
        r["similitud_hablante"] = round(float(np.mean([e @ b for b in self.emb_refs])), 3)
        d = dnsmos.run(x.astype(np.float32)[: SR * 20], SR)
        r["dnsmos_ovrl"], r["dnsmos_sig"], r["dnsmos_bak"] = round(float(d["ovrl_mos"]), 2), round(float(d["sig_mos"]), 2), round(float(d["bak_mos"]), 2)
        pal = RV.palabras_whisper(x)
        m = RV.medir(x=x, palabras=pal, usar_whisper=False)
        m.pop("_palabras", None)
        r.update(m)
        if texto:
            hip = " ".join(p["w"] for p in pal)
            r["wer"] = round(float(jiwer.wer(_norm(texto), _norm(hip))), 3)
            r["_texto_oido"] = hip[:200]
        if self.aro is not None:
            r.update(self.arousal(x))
        return r


if __name__ == "__main__":
    o = OjosVoz()
    for a in sys.argv[1:]:
        print(json.dumps(o.medir(a), indent=1, ensure_ascii=False))
