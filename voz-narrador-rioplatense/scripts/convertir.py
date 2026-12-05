#!/usr/bin/env python3
"""Cambia el timbre de una voz con Seed-VC (v1, 22,05 kHz), frase por frase, en CPU.

Seed-VC (github.com/Plachtaa/seed-vc) es un modelo de conversión de voz "zero-shot": toma las
palabras y la entonación de la voz de entrada y le pone el timbre de una grabación de referencia.
No es un modulador: no desplaza el tono ni los formantes a mano.

Este conductor carga el modelo una sola vez, calcula la referencia una sola vez y convierte
cada frase por separado. Así los empalmes caen en las pausas y no en medio de una palabra.

Requiere un Seed-VC preparado con `preparar_seedvc.py` en $VOZ_SEEDVC (por defecto ./seed-vc).
Uso:
  python3 convertir.py --ref referencia.wav --entrada carpeta_con_wavs --salida carpeta \
      [--pasos 25] [--cfg 0.7] [--ajuste 1.0] [--bf16]
"""
import argparse
import os
import sys
import time
from pathlib import Path

SEEDVC = Path(os.environ.get("VOZ_SEEDVC", "./seed-vc")).resolve()
SR = 22050
HOP = 256
os.environ.setdefault("HF_HOME", os.environ.get("HF_HOME", str(SEEDVC / "checkpoints" / "hf_home")))


class Convertidor:
    def __init__(self, bf16=False):
        import numpy as np  # noqa: F401
        import torch
        self.torch = torch
        os.chdir(SEEDVC)  # Seed-VC busca ./checkpoints y ./configs relativo a su carpeta
        sys.path.insert(0, str(SEEDVC))
        import inference as svc
        self.svc = svc
        args = argparse.Namespace(checkpoint=None, config=None, f0_condition=False, fp16=False)
        (self.modelo, self.semantica, _, self.vocoder, self.campplus,
         self.mel, _) = svc.load_models(args)
        self.bf16 = bf16
        self.dispositivo = svc.device

    def referencia(self, señal, sr):
        """Prepara todo lo que depende solo de la referencia (se hace una vez)."""
        import librosa
        import torchaudio
        torch = self.torch
        with torch.no_grad():
            x = librosa.resample(señal.astype("float32"), orig_sr=sr, target_sr=SR)[:SR * 25]
            x = torch.tensor(x)[None, :].float().to(self.dispositivo)
            x16 = torchaudio.functional.resample(x, SR, 16000)
            s_ori = self.semantica(x16)
            mel2 = self.mel(x)
            feat = torchaudio.compliance.kaldi.fbank(x16, num_mel_bins=80, dither=0, sample_frequency=16000)
            feat = feat - feat.mean(dim=0, keepdim=True)
            estilo = self.campplus(feat.unsqueeze(0))
            largo = torch.LongTensor([mel2.size(2)]).to(mel2.device)
            prompt, *_ = self.modelo.length_regulator(s_ori, ylens=largo, n_quantizers=3, f0=None)
        return {"mel2": mel2, "estilo": estilo, "prompt": prompt, "segundos": x.size(-1) / SR}

    def convertir(self, señal, sr, ref, pasos=25, cfg=0.7, ajuste=1.0):
        """Devuelve la señal convertida (float32, 22,05 kHz). `ajuste` > 1 alarga el habla."""
        import librosa
        import numpy as np
        import torchaudio
        torch = self.torch
        crossfade = self.svc.crossfade
        with torch.no_grad():
            x = librosa.resample(señal.astype("float32"), orig_sr=sr, target_sr=SR)
            x = torch.tensor(x)[None, :].float().to(self.dispositivo)
            x16 = torchaudio.functional.resample(x, SR, 16000)
            if x16.size(-1) > 16000 * 30:
                raise ValueError("Cada frase debe durar menos de 30 s; cortala en un silencio.")
            s_alt = self.semantica(x16)
            largo = torch.LongTensor([int(self.mel(x).size(2) * ajuste)]).to(x.device)
            cond, *_ = self.modelo.length_regulator(s_alt, ylens=largo, n_quantizers=3, f0=None)

            mel2, estilo, prompt = ref["mel2"], ref["estilo"], ref["prompt"]
            ventana = SR // HOP * 30 - mel2.size(2)
            solape_cuadros, solape_muestras = 16, 16 * HOP
            hecho, trozos, previo = 0, [], None
            while hecho < cond.size(1):
                trozo = cond[:, hecho:hecho + ventana]
                ultimo = hecho + ventana >= cond.size(1)
                cat = torch.cat([prompt, trozo], dim=1)
                with torch.autocast(device_type=self.dispositivo.type, dtype=torch.bfloat16,
                                    enabled=self.bf16):
                    vc = self.modelo.cfm.inference(
                        cat, torch.LongTensor([cat.size(1)]).to(mel2.device), mel2, estilo, None,
                        pasos, inference_cfg_rate=cfg)
                    vc = vc[:, :, mel2.size(-1):]
                onda = self.vocoder(vc.float()).squeeze()[None, :]
                if hecho == 0:
                    if ultimo:
                        trozos.append(onda[0].cpu().numpy())
                        break
                    trozos.append(onda[0, :-solape_muestras].cpu().numpy())
                    previo = onda[0, -solape_muestras:]
                    hecho += vc.size(2) - solape_cuadros
                elif ultimo:
                    trozos.append(crossfade(previo.cpu().numpy(), onda[0].cpu().numpy(), solape_muestras))
                    break
                else:
                    trozos.append(crossfade(previo.cpu().numpy(), onda[0, :-solape_muestras].cpu().numpy(),
                                            solape_muestras))
                    previo = onda[0, -solape_muestras:]
                    hecho += vc.size(2) - solape_cuadros
        return np.concatenate(trozos).astype("float32")


def main():
    import librosa
    import soundfile as sf
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ref", required=True)
    ap.add_argument("--entrada", required=True, help="carpeta con .wav (uno por frase)")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--pasos", type=int, default=25)
    ap.add_argument("--cfg", type=float, default=0.7)
    ap.add_argument("--ajuste", type=float, default=1.0, help="1.0 = misma duración")
    ap.add_argument("--bf16", action="store_true")
    a = ap.parse_args()
    # las rutas se resuelven antes de que Seed-VC cambie de carpeta
    ref_ruta, entrada, salida = Path(a.ref).resolve(), Path(a.entrada).resolve(), Path(a.salida).resolve()
    salida.mkdir(parents=True, exist_ok=True)
    c = Convertidor(bf16=a.bf16)
    r, sr_r = sf.read(str(ref_ruta), dtype="float32", always_2d=True)
    ref = c.referencia(r.mean(axis=1), sr_r)
    print(f"referencia: {ref['segundos']:.1f} s", flush=True)
    for f in sorted(entrada.glob("*.wav")):
        x, sr = sf.read(str(f), dtype="float32", always_2d=True)
        t = time.time()
        y = c.convertir(x.mean(axis=1), sr, ref, a.pasos, a.cfg, a.ajuste)
        sf.write(str(salida / f.name), y, SR)
        print(f"{f.name}: {len(x) / sr:.1f} s -> {len(y) / SR:.1f} s en {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
