"""Piezas compartidas: sílabas en español, huella de voz (ECAPA) y estimación de edad y género.

Las rutas de los modelos salen de la variable de entorno VOZ_TRABAJO (por defecto ./trabajo).
Estructura esperada dentro de esa carpeta:
    modelos/ecapa/            speechbrain/spkrec-ecapa-voxceleb
    modelos/edad-genero/      audeering/wav2vec2-large-robust-24-ft-age-gender (solo análisis)
"""
import os
import re
import unicodedata
from pathlib import Path

import numpy as np

TRABAJO = Path(os.environ.get("VOZ_TRABAJO", "./trabajo")).resolve()

# --------------------------------------------------------------------------- sílabas
_FUERTES = set("aeoáéóíú")
_VOCALES = _FUERTES | set("iuü")


def silabas(texto):
    """Cuenta sílabas de un texto en español (diptongos, hiatos y u muda de que/gue)."""
    total = 0
    for palabra in re.findall(r"[a-záéíóúüñ]+", texto.lower()):
        p = re.sub(r"(?<=[qg])u(?=[eéií])", "", palabra)  # que, qui, gue, gui
        if p.endswith("y"):
            p = p[:-1] + "i"  # hoy, muy, y
        letras = [c for c in p if c in _VOCALES or c.isalpha()]
        grupos, actual = [], []
        for c in letras:
            if c in _VOCALES:
                actual.append(c)
            elif c == "h" and actual:
                continue  # la h no separa vocales
            else:
                if actual:
                    grupos.append(actual)
                actual = []
        if actual:
            grupos.append(actual)
        for g in grupos:
            total += 1 + sum(1 for a, b in zip(g, g[1:]) if a in _FUERTES and b in _FUERTES)
    return total


def palabras(texto):
    return re.findall(r"[a-záéíóúüñ]+", texto.lower())


def sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


# --------------------------------------------------------------------------- huella de voz
_ecapa = None


def _cargar_ecapa():
    global _ecapa
    if _ecapa is None:
        from speechbrain.inference.speaker import EncoderClassifier
        _ecapa = EncoderClassifier.from_hparams(
            source=str(TRABAJO / "modelos" / "ecapa"),
            savedir=str(TRABAJO / "modelos" / "ecapa_cache"),
            run_opts={"device": "cpu"},
        )
    return _ecapa


def huella(señal, sr):
    """Vector ECAPA (192 valores) de una señal mono. Se remuestrea a 16 kHz."""
    import librosa
    import torch
    x = librosa.resample(np.asarray(señal, dtype=np.float32), orig_sr=sr, target_sr=16000)
    with torch.no_grad():
        e = _cargar_ecapa().encode_batch(torch.from_numpy(x)[None, :])
    return e.squeeze().cpu().numpy()


def coseno(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


# --------------------------------------------------------------------------- edad y género
_edad = None


def _cargar_edad():
    global _edad
    if _edad is None:
        import torch
        import torch.nn as nn
        from transformers import Wav2Vec2Model, Wav2Vec2PreTrainedModel

        class Cabeza(nn.Module):
            def __init__(self, config, n):
                super().__init__()
                self.dense = nn.Linear(config.hidden_size, config.hidden_size)
                self.dropout = nn.Dropout(config.final_dropout)
                self.out_proj = nn.Linear(config.hidden_size, n)

            def forward(self, x):
                x = self.dropout(x)
                x = torch.tanh(self.dense(x))
                return self.out_proj(self.dropout(x))

        class EdadGenero(Wav2Vec2PreTrainedModel):
            def __init__(self, config):
                super().__init__(config)
                self.wav2vec2 = Wav2Vec2Model(config)
                self.age = Cabeza(config, 1)
                self.gender = Cabeza(config, 3)
                self.init_weights()

            def forward(self, x):
                h = self.wav2vec2(x)[0].mean(dim=1)
                return self.age(h), torch.softmax(self.gender(h), dim=1)

        m = EdadGenero.from_pretrained(str(TRABAJO / "modelos" / "edad-genero")).eval()
        _edad = m
    return _edad


def edad_genero(señal, sr):
    """Estima edad (años) y probabilidades (mujer, hombre, niño) de un fragmento mono."""
    import librosa
    import torch
    x = librosa.resample(np.asarray(señal, dtype=np.float32), orig_sr=sr, target_sr=16000)
    x = (x - x.mean()) / (x.std() + 1e-7)
    with torch.no_grad():
        edad, genero = _cargar_edad()(torch.from_numpy(x)[None, :])
    g = genero[0].numpy()
    return {"edad_anios": round(float(edad[0, 0]) * 100, 1),
            "p_mujer": round(float(g[0]), 3), "p_hombre": round(float(g[1]), 3),
            "p_nino": round(float(g[2]), 3)}
