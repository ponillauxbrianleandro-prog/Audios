#!/usr/bin/env python3
"""Conversión de voz con Seed-VC (Plachta/Seed-VC, GPL-3.0; pesos desde Hugging Face).
Toma un audio fuente (habla base) y le pone el timbre de la voz objetivo (referencia de ~20 s), conservando palabras y ritmo de la fuente."""
import os, sys, types
CWD0 = os.getcwd()
from pathlib import Path
AQUI = Path(__file__).resolve().parent
SV = AQUI / "tools" / "seed-vc"
sys.path.insert(0, str(SV))
_sp = types.ModuleType("spaces"); _sp.GPU = lambda f=None, **k: (f if f else (lambda g: g)); sys.modules["spaces"] = _sp
import numpy as np, torch, soundfile as sf
_orig_autocast = torch.autocast
torch.autocast = lambda device_type, dtype=None, enabled=True, **k: _orig_autocast(device_type, dtype=dtype, enabled=(enabled and device_type != "cpu"), **k)
torch.set_num_threads(int(os.environ.get("VC_THREADS", "4")))
os.chdir(SV)
import seed_vc_wrapper as W


class VC(W.SeedVCWrapper):
    def _load_f0_model(self):
        if os.environ.get("VC_F0", "0") != "1":      # sin F0 se ahorra memoria y tiempo
            self.model_f0 = None
        else:
            super()._load_f0_model()

    def convertir(self, fuente, objetivo, pasos=30, cfg=0.7, f0=False, semitonos=0):
        """f0=True: el tono de la fuente se ajusta a la mediana del objetivo y se corre `semitonos` (negativo = más grave)."""
        full = None
        for _, full in self.convert_voice(str(fuente), str(objetivo), diffusion_steps=pasos, inference_cfg_rate=cfg,
                                          f0_condition=f0, auto_f0_adjust=True, pitch_shift=semitonos, stream_output=True):
            pass
        sr, y = full
        return sr, (y.astype(np.float32) / (32768.0 if y.dtype == np.int16 else 1.0))


if __name__ == "__main__":
    import time
    fuente, objetivo, salida = [str((Path(CWD0) / a).resolve()) for a in sys.argv[1:4]]
    pasos = int(sys.argv[4]) if len(sys.argv) > 4 else 30
    semi = float(sys.argv[5]) if len(sys.argv) > 5 else None      # si se da, usa el modo con F0 y corre ese nº de semitonos
    if semi is not None: os.environ["VC_F0"] = "1"
    t = time.time(); vc = VC(device=torch.device("cpu")); print(f"modelos cargados en {time.time()-t:.0f}s", flush=True)
    t = time.time(); sr, y = vc.convertir(fuente, objetivo, pasos, f0=semi is not None, semitonos=semi or 0); sf.write(salida, y, sr)
    print(f"{len(y)/sr:.1f}s de audio en {time.time()-t:.0f}s ({pasos} pasos)", flush=True)
