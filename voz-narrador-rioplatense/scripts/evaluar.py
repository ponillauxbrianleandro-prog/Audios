#!/usr/bin/env python3
"""Evalúa una grabación con medidas objetivas, para comparar candidatos sin oído.

Mide: tono, pausas y calidad de voz (Praat); sonoridad (ffmpeg); naturalidad (UTMOS22 y
DNSMOS); inteligibilidad (Whisper large-v3 contra el texto del original); ritmo desde el
texto transcripto; parecido de timbre con la voz original y con las referencias (ECAPA);
y edad y género estimados (wav2vec2 de audEERING, solo análisis).

Ninguna medida reemplaza escuchar el audio: sirven para descartar defectos y comparar.

Uso: python3 evaluar.py candidato.wav --texto-ref original.palabras.json
         [--original original.wav] [--ref ref1.wav ref2.wav] [--hasta 66.5] [--json salida.json]
         [--sin-asr]
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from medir import medir_señal, sonoridad  # noqa: E402
from voz_comun import TRABAJO, coseno, edad_genero, huella, palabras, silabas  # noqa: E402

_utmos = None


def utmos(señal, sr):
    """Naturalidad estimada (1 a 5) con UTMOS22. Requiere $VOZ_TRABAJO/modelos/utmos22."""
    global _utmos
    import torch
    from transformers import AutoModel
    if _utmos is None:
        _utmos = AutoModel.from_pretrained(str(TRABAJO / "modelos" / "utmos22"),
                                           trust_remote_code=True).eval()
    with torch.inference_mode():
        return float(_utmos(torch.from_numpy(np.asarray(señal, dtype=np.float32)),
                            sampling_rate=sr).scores[0])


def utmos_ventanas(señal, sr, ventana=10.0):
    """UTMOS22 promediado en ventanas de ~10 s. Sobre un audio largo entero UTMOS baja solo por el largo
    (86 s dieron 2,0 donde las ventanas de 10 s daban 2,5), así que así se compara con clips cortos."""
    n = int(ventana * sr)
    if len(señal) <= 1.5 * n:
        u = utmos(señal, sr)
        return u, [round(u, 2)]
    trozos = [señal[i:i + n] for i in range(0, len(señal), n)]
    if len(trozos[-1]) < n // 2:  # el resto corto se une al trozo anterior
        trozos[-2] = np.concatenate([trozos[-2], trozos.pop()])
    valores = [utmos(t, sr) for t in trozos]
    return float(np.mean(valores)), [round(v, 2) for v in valores]


def dnsmos(señal, sr):
    """DNSMOS P.835: calidad de la señal de voz, del fondo y global (1 a 5)."""
    import librosa
    from speechmos import dnsmos as d
    x = librosa.resample(np.clip(np.asarray(señal, dtype=np.float32), -1, 1), orig_sr=sr, target_sr=16000)
    r = d.run(x, 16000, return_df=False)
    return {"sig": round(float(r["sig_mos"]), 2), "bak": round(float(r["bak_mos"]), 2),
            "ovrl": round(float(r["ovrl_mos"]), 2)}


def normalizar(texto):
    return " ".join(palabras(texto))


def texto_de_json(ruta):
    d = json.loads(Path(ruta).read_text(encoding="utf-8"))
    return " ".join(s["texto"] for s in d["segmentos"])


def evaluar(ruta, texto_ref=None, original=None, referencias=(), hasta=None, asr=True):
    ruta = Path(ruta)
    x, sr = sf.read(str(ruta), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if hasta:
        x = x[: int(hasta * sr)]
    r, _ = medir_señal(x, sr, ruta.name)
    if not hasta:
        r.update(sonoridad(ruta))  # LUFS y pico real, solo cuando se mide el archivo entero
    out = {"medidas": {k: v for k, v in r.items() if k != "pausas"}}

    u_medio, u_ventanas = utmos_ventanas(x, sr)
    out["naturalidad"] = {"utmos22": round(u_medio, 2), "utmos22_ventanas_10s": u_ventanas, "dnsmos": dnsmos(x, sr)}

    if asr:
        from transcribir import transcribir
        segs, _ = transcribir(ruta, os.environ.get("VOZ_MODELO_WHISPER", "large-v3"), None, hasta)
        hip = " ".join(s["texto"] for s in segs)
        conf = [p["prob"] for s in segs for p in s["palabras"]]
        habla = max((segs[-1]["fin"] - segs[0]["inicio"]) if segs else 1e-6, 1e-6)
        sil = silabas(hip)
        res = {"palabras": len(palabras(hip)), "silabas": sil,
               "ritmo_global_sil_s": round(sil / habla, 2),
               "ritmo_articulacion_sil_s": round(sil / max(habla * (1 - r["pausas_fraccion_tiempo"]), 1e-6), 2),
               "confianza_media_asr": round(float(np.mean(conf)), 3) if conf else None,
               "transcripcion": hip}
        if texto_ref:
            import jiwer
            ref = normalizar(texto_ref)
            res["wer_vs_original"] = round(jiwer.wer(ref, normalizar(hip)), 3)
            res["cer_vs_original"] = round(jiwer.cer(ref, normalizar(hip)), 3)
        out["inteligibilidad"] = res

    h = huella(x, sr)
    sim = {}
    if original:
        xo, so = sf.read(str(original), dtype="float32", always_2d=True)
        sim["con_original"] = round(coseno(h, huella(xo.mean(axis=1), so)), 3)
    refs = []
    for p in referencias:
        xr, sr_r = sf.read(str(p), dtype="float32", always_2d=True)
        e = huella(xr.mean(axis=1), sr_r)
        refs.append(e)
        sim[f"con_ref_{Path(p).stem}"] = round(coseno(h, e), 3)
    if len(refs) > 1:
        sim["con_promedio_refs"] = round(coseno(h, np.mean(refs, axis=0)), 3)
    out["parecido_timbre"] = sim

    paso = int(8 * sr)
    ventanas = [x[i:i + paso] for i in range(0, max(len(x) - paso, 1), paso) if len(x[i:i + paso]) == paso] or [x]
    est = [edad_genero(v, sr) for v in ventanas]
    out["edad_genero"] = {
        "edad_mediana": round(float(np.median([e["edad_anios"] for e in est])), 1),
        "p_hombre": round(float(np.mean([e["p_hombre"] for e in est])), 3),
        "p_mujer": round(float(np.mean([e["p_mujer"] for e in est])), 3),
        "p_nino": round(float(np.mean([e["p_nino"] for e in est])), 3),
        "ventanas": len(est)}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("audio")
    ap.add_argument("--texto-ref")
    ap.add_argument("--original")
    ap.add_argument("--ref", nargs="*", default=[])
    ap.add_argument("--hasta", type=float)
    ap.add_argument("--json")
    ap.add_argument("--sin-asr", action="store_true")
    a = ap.parse_args()
    texto = texto_de_json(a.texto_ref) if a.texto_ref and a.texto_ref.endswith(".json") else (
        Path(a.texto_ref).read_text(encoding="utf-8") if a.texto_ref else None)
    r = evaluar(a.audio, texto, a.original, a.ref, a.hasta, not a.sin_asr)
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(r, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
