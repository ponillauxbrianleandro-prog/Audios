#!/usr/bin/env python3
"""Ficha de "oído" de un audio: lo que sí se puede medir de lo que un oyente nota.

No reemplaza escuchar. Sirve para comparar versiones y descartar defectos:
- energía de la voz: activación (arousal), dominancia y valencia (audEERING wav2vec2, solo análisis,
  CC BY-NC-SA). Una voz "triste" tiene activación baja y valencia baja; una "enérgica", activación alta.
- puntaje de voz generada: probabilidad media de "falso" de un detector de voces sintéticas
  (MelodyMachine/Deepfake-audio-detection-V2, Apache-2.0). Es relativo: se compara contra narradores
  reales y contra el original, no se lee como verdad absoluta.
- calidez, presencia y brillo: reparto de la energía por bandas (espectro medio) y pendiente espectral.
- entonación: rango de tono (p5-p95), variación y cuántos saltos; velocidad de articulación.

Uso: python3 oir.py audio.wav [--json salida.json] [--hasta segundos]
Necesita $VOZ_TRABAJO/modelos/{wav2vec2-large-robust-12-ft-emotion-msp-dim,Deepfake-audio-detection-V2}.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voz_comun import TRABAJO  # noqa: E402

BANDAS = {"cuerpo_100_300": (100, 300), "calidez_300_800": (300, 800), "voz_800_2000": (800, 2000),
          "presencia_2000_4000": (2000, 4000), "brillo_4000_8000": (4000, 8000), "aire_8000_16000": (8000, 16000)}
_emocion = _sintetica = None


def _cargar_emocion():
    global _emocion
    if _emocion is None:
        import torch
        import torch.nn as nn
        from transformers import Wav2Vec2Model, Wav2Vec2PreTrainedModel

        class Cabeza(nn.Module):
            def __init__(self, config):
                super().__init__()
                self.dense = nn.Linear(config.hidden_size, config.hidden_size)
                self.dropout = nn.Dropout(config.final_dropout)
                self.out_proj = nn.Linear(config.hidden_size, config.num_labels)

            def forward(self, x):
                x = torch.tanh(self.dense(self.dropout(x)))
                return self.out_proj(self.dropout(x))

        class Emocion(Wav2Vec2PreTrainedModel):
            def __init__(self, config):
                super().__init__(config)
                self.wav2vec2 = Wav2Vec2Model(config)
                self.classifier = Cabeza(config)
                self.init_weights()

            def forward(self, x):
                return self.classifier(self.wav2vec2(x)[0].mean(dim=1))

        _emocion = Emocion.from_pretrained(
            str(TRABAJO / "modelos" / "wav2vec2-large-robust-12-ft-emotion-msp-dim")).eval()
    return _emocion


def emocion(x, sr, ventana=8.0):
    """(activación, dominancia, valencia) medias en ventanas de `ventana` s; valores ~0 a 1."""
    import librosa
    import torch
    x16 = librosa.resample(x.astype("float32"), orig_sr=sr, target_sr=16000)
    n = int(ventana * 16000)
    trozos = [x16[i:i + n] for i in range(0, len(x16), n) if len(x16[i:i + n]) > 3 * 16000] or [x16]
    salidas = []
    with torch.no_grad():
        for t in trozos:
            t = (t - t.mean()) / (t.std() + 1e-7)
            salidas.append(_cargar_emocion()(torch.from_numpy(t)[None, :])[0].numpy())
    m = np.mean(salidas, axis=0)
    return {"activacion": round(float(m[0]), 3), "dominancia": round(float(m[1]), 3), "valencia": round(float(m[2]), 3)}


def sintetica(x, sr, ventana=5.0):
    """Probabilidad media de que el audio sea generado (0 = real, 1 = sintético) según el detector."""
    global _sintetica
    import librosa
    import torch
    from transformers import AutoFeatureExtractor, AutoModelForAudioClassification
    ruta = str(TRABAJO / "modelos" / "Deepfake-audio-detection-V2")
    if _sintetica is None:
        _sintetica = (AutoFeatureExtractor.from_pretrained(ruta), AutoModelForAudioClassification.from_pretrained(ruta).eval())
    fe, m = _sintetica
    etiquetas = {int(k): v.lower() for k, v in m.config.id2label.items()}
    falso = [k for k, v in etiquetas.items() if v in ("fake", "spoof", "synthetic", "ai")]
    x16 = librosa.resample(x.astype("float32"), orig_sr=sr, target_sr=16000)
    n = int(ventana * 16000)
    trozos = [x16[i:i + n] for i in range(0, len(x16), n) if len(x16[i:i + n]) > 2 * 16000] or [x16]
    ps = []
    with torch.no_grad():
        for t in trozos:
            ent = fe(t, sampling_rate=16000, return_tensors="pt")
            p = torch.softmax(m(**ent).logits, dim=-1)[0]
            ps.append(float(p[falso].sum()) if falso else float("nan"))
    return {"p_sintetica_media": round(float(np.mean(ps)), 3), "p_sintetica_ventanas": [round(p, 2) for p in ps],
            "etiquetas": etiquetas}


def espectro(x, sr):
    """Reparto de energía por bandas (en % del total, solo cuadros con voz) y pendiente espectral (dB/octava)."""
    import librosa
    S = np.abs(librosa.stft(x.astype("float32"), n_fft=4096, hop_length=1024)) ** 2
    rms = np.sqrt((S.sum(axis=0)))
    con_voz = rms > np.percentile(rms, 30)  # descarta silencios y pausas
    p = S[:, con_voz].mean(axis=1)
    f = np.fft.rfftfreq(4096, 1 / sr)
    total = p[(f >= 60) & (f < min(16000, sr / 2))].sum()
    out = {k: round(float(100 * p[(f >= a) & (f < min(b, sr / 2))].sum() / total), 2) for k, (a, b) in BANDAS.items()}
    # pendiente: regresión de dB contra log2(f) entre 200 Hz y 6 kHz
    m = (f >= 200) & (f <= 6000)
    pend = np.polyfit(np.log2(f[m]), 10 * np.log10(p[m] + 1e-20), 1)[0]
    out["pendiente_db_octava"] = round(float(pend), 2)
    out["ltas_db_por_octava"] = {f"{c}Hz": round(float(10 * np.log10(p[(f >= c / 1.414) & (f < c * 1.414)].mean() + 1e-20)), 1)
                                 for c in (125, 250, 500, 1000, 2000, 4000, 8000) if c * 1.414 < sr / 2}
    return out


def oir(ruta, hasta=None):
    from medir import medir_señal
    x, sr = sf.read(str(ruta), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if hasta:
        x = x[: int(hasta * sr)]
    medidas, _ = medir_señal(x, sr, Path(ruta).name)
    entonacion = {k: medidas[k] for k in ("f0_mediana_hz", "f0_p5_hz", "f0_p95_hz", "f0_rango_p5_p95_st", "f0_desvio_st",
                                           "f0_saltos_mayores_7st", "ritmo_articulacion_sil_s", "pausas_por_minuto",
                                           "pausas_fraccion_tiempo") if k in medidas}
    return {"archivo": Path(ruta).name, "duracion_s": round(len(x) / sr, 2), "entonacion": entonacion,
            "espectro": espectro(x, sr), "energia": emocion(x, sr), "voz_generada": sintetica(x, sr)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("audio")
    ap.add_argument("--json")
    ap.add_argument("--hasta", type=float)
    a = ap.parse_args()
    r = oir(a.audio, a.hasta)
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(r, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
