#!/usr/bin/env python3
"""Descarga los modelos que usa la receta de V2-Y y los "oídos" de análisis, cada uno donde lo espera el código.

Todo viene de Hugging Face (huggingface_hub). Los pesos NO están en el repositorio: se bajan con este script.
Estructura que deja (VOZ_TRABAJO, por defecto ./trabajo):
  modelos/whisper-large-v3/ ........ Systran/faster-whisper-large-v3 (transcribir.py, evaluar.py)       ~3 GB
  modelos/wav2vec2-es/ ............. jonatasgrosman/wav2vec2-large-xlsr-53-spanish (alinear.py, CTC)    ~1,2 GB
  modelos/ecapa/ ................... speechbrain/spkrec-ecapa-voxceleb (parecido de voz)                 ~90 MB
  modelos/utmos22/ ................. prj-beatrice/utmos22-torch-native (naturalidad, evaluar.py)         ~0,4 GB
  modelos/edad-genero/ ............. audeering/wav2vec2-large-robust-24-ft-age-gender (solo análisis)    ~1,2 GB
  modelos/wav2vec2-large-robust-12-ft-emotion-msp-dim/ ... audeering (activación/dominancia/valencia)   ~1,3 GB
  modelos/Deepfake-audio-detection-V2/ ... MelodyMachine (detector de voz sintética, débil)             ~0,4 GB
  modelos/Voxtral-Mini-3B-2507/ .... mistralai (oído en palabras; 9,4 GB en bf16; solo con --voxtral)
  seed-vc/checkpoints/ ............. Plachta/Seed-VC + RMVPE + BigVGAN 44 kHz (motor de la voz; ver preparar_seedvc.py)
DNSMOS sale del paquete pip `speechmos` (trae los ONNX); no se baja aparte.

Uso: python3 descargar_modelos.py [--listar] [--voxtral] [--seedvc ruta_a_seed-vc_preparado]
"""
import argparse
import os
import sys
from pathlib import Path

TRABAJO = Path(os.environ.get("VOZ_TRABAJO", "./trabajo")).resolve()

ANALISIS = {  # carpeta dentro de modelos/  ->  repo de Hugging Face
    "whisper-large-v3": "Systran/faster-whisper-large-v3",
    "wav2vec2-es": "jonatasgrosman/wav2vec2-large-xlsr-53-spanish",
    "ecapa": "speechbrain/spkrec-ecapa-voxceleb",
    "utmos22": "prj-beatrice/utmos22-torch-native",
    "edad-genero": "audeering/wav2vec2-large-robust-24-ft-age-gender",
    "wav2vec2-large-robust-12-ft-emotion-msp-dim": "audeering/wav2vec2-large-robust-12-ft-emotion-msp-dim",
    "Deepfake-audio-detection-V2": "MelodyMachine/Deepfake-audio-detection-V2",
}
VOXTRAL = {"Voxtral-Mini-3B-2507": "mistralai/Voxtral-Mini-3B-2507"}
# archivos de Seed-VC para el motor de 44,1 kHz con tono (v1 pequeño 22 kHz: ver preparar_seedvc.py y la guía)
SEEDVC_44K = [("Plachta/Seed-VC", "DiT_seed_v2_uvit_whisper_base_f0_44k_bigvgan_pruned_ft_ema_v2.pth"),
              ("Plachta/Seed-VC", "config_dit_mel_seed_uvit_whisper_base_f0_44k.yml"),
              ("lj1995/VoiceConversionWebUI", "rmvpe.pt")]
SEEDVC_CARPETAS = ["nvidia/bigvgan_v2_44khz_128band_512x", "openai/whisper-small"]
SEEDVC_ARCHIVOS_V1 = [("funasr/campplus", "campplus_cn_common.bin")]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--listar", action="store_true", help="solo mostrar qué se bajaría")
    ap.add_argument("--voxtral", action="store_true", help="incluir Voxtral-Mini-3B (9,4 GB)")
    ap.add_argument("--seedvc", help="carpeta de Seed-VC ya preparada con preparar_seedvc.py")
    a = ap.parse_args()
    trabajos = dict(ANALISIS)
    if a.voxtral:
        trabajos.update(VOXTRAL)
    for carpeta, repo in trabajos.items():
        print(f"{repo:60s} -> {TRABAJO / 'modelos' / carpeta}")
    if a.seedvc:
        for repo, f in SEEDVC_44K + SEEDVC_ARCHIVOS_V1:
            print(f"{repo + '/' + f:60s} -> {a.seedvc}/checkpoints")
        for repo in SEEDVC_CARPETAS:
            print(f"{repo:60s} -> {a.seedvc}/checkpoints/hf_cache")
    if a.listar:
        return
    from huggingface_hub import hf_hub_download, snapshot_download
    for carpeta, repo in trabajos.items():
        destino = TRABAJO / "modelos" / carpeta
        snapshot_download(repo, local_dir=destino)
        print("ok", destino, flush=True)
    if a.seedvc:
        os.environ["HF_HUB_CACHE"] = str(Path(a.seedvc) / "checkpoints" / "hf_cache")
        for repo, f in SEEDVC_44K + SEEDVC_ARCHIVOS_V1:
            print(hf_hub_download(repo_id=repo, filename=f, cache_dir=str(Path(a.seedvc) / "checkpoints")), flush=True)
        for repo in SEEDVC_CARPETAS:
            print(snapshot_download(repo), flush=True)


if __name__ == "__main__":
    sys.exit(main())
