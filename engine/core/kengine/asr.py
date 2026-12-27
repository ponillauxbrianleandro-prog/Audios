"""Reconocimiento de voz local (faster-whisper, MIT; modelo Systran/faster-whisper-small, MIT) como prueba OBJETIVA de inteligibilidad.

Un WER bajo en ida y vuelta (texto -> TTS -> ASR) indica que el audio contiene lo que debía decir; no mide naturalidad ni calidad perceptiva.
"""
from __future__ import annotations

import re
import unicodedata
from math import gcd

import numpy as np

from . import audioqa, env

_MODEL = None
MODEL_DIR = env.HOME / "models" / "whisper-small"     # lo deja el paso `whisper` de bootstrap.sh (curl + SHA-256 de una revisión fija); este código solo pide ese paso, no baja nada por su cuenta


def _model():
    global _MODEL
    if _MODEL is None:
        if not (MODEL_DIR / "model.bin").is_file():
            from . import install
            install.ensure_step("whisper")    # paso blando: si la instalación del núcleo no llegó al CDN del modelo, se baja ahora (curl + SHA-256 de la revisión fija)
        if not (MODEL_DIR / "model.bin").is_file():
            raise RuntimeError(f"falta el modelo de reconocimiento de voz en {MODEL_DIR}: corré `engine ensure` (paso whisper de bootstrap.sh)")
        from faster_whisper import WhisperModel
        _MODEL = WhisperModel(str(MODEL_DIR), device="cpu", compute_type="int8")
    return _MODEL


def transcribe(path, language: str | None = None) -> str:
    from scipy.signal import resample_poly
    x, sr = audioqa.load(path)
    m = x.mean(axis=1).astype(np.float32)
    g = gcd(16000, sr)
    m16 = resample_poly(m, 16000 // g, sr // g).astype(np.float32)
    segs, _ = _model().transcribe(m16, language=language, beam_size=1)
    return " ".join(s.text.strip() for s in segs).strip()


def _norm(t: str) -> list[str]:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.findall(r"[a-z0-9]+", t)


def wer(ref: str, hyp: str) -> float:
    r, h = _norm(ref), _norm(hyp)
    if not r:
        return 0.0 if not h else 1.0
    d = np.zeros((len(r) + 1, len(h) + 1), dtype=int)
    d[:, 0] = np.arange(len(r) + 1)
    d[0, :] = np.arange(len(h) + 1)
    for i in range(1, len(r) + 1):
        for j in range(1, len(h) + 1):
            d[i, j] = min(d[i - 1, j] + 1, d[i, j - 1] + 1, d[i - 1, j - 1] + (r[i - 1] != h[j - 1]))
    return float(d[len(r), len(h)] / len(r))
