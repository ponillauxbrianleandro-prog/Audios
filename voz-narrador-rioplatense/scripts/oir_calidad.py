#!/usr/bin/env python3
"""Puntajes de calidad/naturalidad sin referencia de la voz: Audiobox Aesthetics, UTMOSv2 y TorchAudio-SQUIM.

- Audiobox Aesthetics (Meta, CC-BY-4.0): CE (disfrute), CU (utilidad), PC (complejidad de producción) y PQ (calidad de
  producción), de 0 a 10. En las pruebas de V2-Y, CE y PC separaron al narrador real de las voces generadas.
- UTMOSv2 (MIT): naturalidad de 1 a 5. OJO: es ESTOCÁSTICO (recortes y máscaras al azar): el mismo archivo da 3,08 y 2,94, o
  3,11 y 3,54. Una sola pasada no sirve para comparar; por eso `--repeticiones` (por defecto 8) promedia varias pasadas y
  se informa también el desvío entre pasadas. Ni así distingue real de generado.
- SQUIM (torchaudio): STOI, PESQ y SI-SDR estimados sin referencia, y MOS subjetivo que necesita una referencia de otra
  grabación (se usa un narrador real). El MOS depende mucho de esa referencia.

Corre en un venv aparte (ver GUIA_PARA_CHAT_NUEVO.md):
  pip install audiobox_aesthetics "git+https://github.com/sarulab-speech/UTMOSv2.git"
  python oir_calidad.py a.wav b.wav --referencia narrador.wav --salida calidad.json
Notas: en CPU hay que pasar device='cpu' a UTMOSv2; Audiobox con torchaudio >= 2.9 pide torchcodec si se le da una ruta, por eso
acá se le pasan tensores a 16 kHz.
"""
import argparse
import json
import time
import traceback
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
import torch


def cargar16(ruta, inicio=0.0, duracion=None):
    x, sr = sf.read(str(ruta), dtype="float32")
    x = x.mean(axis=1) if x.ndim > 1 else x
    x = librosa.resample(x, orig_sr=sr, target_sr=16000)
    a = int(inicio * 16000)
    return x[a:a + int(duracion * 16000)] if duracion else x[a:]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("audios", nargs="+")
    ap.add_argument("--referencia", help="audio de un narrador real para el MOS subjetivo de SQUIM")
    ap.add_argument("--inicio", type=float, default=0.0)
    ap.add_argument("--duracion", type=float, default=None)
    ap.add_argument("--salida")
    ap.add_argument("--repeticiones", type=int, default=8, help="pasadas de UTMOSv2 que se promedian (es estocástico)")
    ap.add_argument("--solo", default="audiobox,utmosv2,squim", help="herramientas a correr, separadas por coma")
    a = ap.parse_args()
    solo = set(a.solo.split(","))
    res = {str(p): {} for p in a.audios}
    señales = {str(p): cargar16(p, a.inicio, a.duracion) for p in a.audios}
    try:
        if "audiobox" not in solo:
            raise StopIteration
        t = time.time()
        from audiobox_aesthetics.infer import initialize_predictor
        salida = initialize_predictor().forward([{"path": torch.from_numpy(x)[None], "sample_rate": 16000}
                                                 for x in señales.values()])
        for k, o in zip(señales, salida):
            res[k]["audiobox"] = {n: round(float(v), 2) for n, v in o.items()}
        print(f"audiobox ok ({time.time() - t:.0f} s)", flush=True)
    except StopIteration:
        pass
    except Exception as e:
        print("audiobox FALLÓ:", repr(e)[:300]); traceback.print_exc()
    try:
        if "utmosv2" not in solo:
            raise StopIteration
        t = time.time()
        import tempfile
        import utmosv2
        modelo = utmosv2.create_model(pretrained=True, device="cpu" if not torch.cuda.is_available() else "auto")
        with tempfile.TemporaryDirectory() as tmp:
            for k, x in señales.items():
                ruta = Path(tmp, "x.wav")
                sf.write(str(ruta), x, 16000)
                pasadas = [float(modelo.predict(input_path=str(ruta), device="cpu" if not torch.cuda.is_available() else "auto"))
                           for _ in range(a.repeticiones)]
                res[k]["utmosv2"] = round(float(np.mean(pasadas)), 2)
                res[k]["utmosv2_desvio_pasadas"] = round(float(np.std(pasadas)), 2)
        print(f"utmosv2 ok ({time.time() - t:.0f} s)", flush=True)
    except StopIteration:
        pass
    except Exception as e:
        print("utmosv2 FALLÓ:", repr(e)[:300]); traceback.print_exc()
    try:
        if "squim" not in solo:
            raise StopIteration
        from torchaudio.pipelines import SQUIM_OBJECTIVE, SQUIM_SUBJECTIVE
        objetivo = SQUIM_OBJECTIVE.get_model()
        subjetivo = SQUIM_SUBJECTIVE.get_model() if a.referencia else None
        ref = torch.from_numpy(cargar16(a.referencia, 0, 20))[None] if a.referencia else None
        for k, x in señales.items():
            w = torch.from_numpy(x)[None]
            with torch.no_grad():
                stoi, pesq, si = objetivo(w)
                r = {"stoi": round(float(stoi), 3), "pesq": round(float(pesq), 2), "si_sdr_db": round(float(si), 1)}
                if subjetivo is not None:
                    r["mos_vs_referencia"] = round(float(subjetivo(w, ref)), 2)
            res[k]["squim"] = r
        print("squim ok", flush=True)
    except StopIteration:
        pass
    except Exception as e:
        print("squim FALLÓ:", repr(e)[:300]); traceback.print_exc()
    if a.salida:
        Path(a.salida).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
