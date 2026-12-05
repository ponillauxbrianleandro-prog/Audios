#!/usr/bin/env python3
"""Cambia el timbre de una voz con Seed-VC, frase por frase, en CPU.

Seed-VC (github.com/Plachtaa/seed-vc) es un modelo de conversión de voz "zero-shot": toma las
palabras de la voz de entrada y le pone el timbre de una grabación de referencia. No es un
modulador: no desplaza el tono ni los formantes con un efecto.

Dos motores:
- v1 (por defecto): modelo "small", 22,05 kHz, sin condición de tono. Reinventa la entonación y
  la aplana (en las pruebas bajó el rango de tono de 16 a 10 semitonos) y corta los agudos.
- f0 (--f0): modelo "base" de 44,1 kHz CONDICIONADO por el contorno de tono de la voz de entrada
  (RMVPE). Conserva la entonación del guión original y genera agudos reales. `--semitonos`
  baja o sube el registro por la condición del modelo (no es un pitch shifter externo).

Este conductor carga el modelo una sola vez, calcula la referencia una sola vez y convierte
cada frase por separado. Con --ajuste 1.0 la salida dura lo mismo que la entrada, así que el
ritmo del original se conserva exacto.

Requiere un Seed-VC preparado con `preparar_seedvc.py` en $VOZ_SEEDVC (por defecto ./seed-vc).
Uso:
  python3 convertir.py --ref referencia.wav --entrada carpeta_con_wavs --salida carpeta \
      [--f0 --semitonos -3 --gamma 1.0] [--pasos 25] [--cfg 0.7] [--ajuste 1.0] [--bf16]
"""
import argparse
import os
import sys
import time
from pathlib import Path

SEEDVC = Path(os.environ.get("VOZ_SEEDVC", "./seed-vc")).resolve()
os.environ.setdefault("HF_HOME", os.environ.get("HF_HOME", str(SEEDVC / "checkpoints" / "hf_home")))


class Convertidor:
    def __init__(self, bf16=False, f0=False):
        import numpy as np  # noqa: F401
        import torch
        self.torch = torch
        os.chdir(SEEDVC)  # Seed-VC busca ./checkpoints y ./configs relativo a su carpeta
        sys.path.insert(0, str(SEEDVC))
        import inference as svc
        self.svc = svc
        self.f0 = f0
        args = argparse.Namespace(checkpoint=None, config=None, f0_condition=f0, fp16=False)
        (self.modelo, self.semantica, self.f0_fn, self.vocoder, self.campplus,
         self.mel, args_mel) = svc.load_models(args)
        self.sr = 44100 if f0 else 22050
        self.hop = 512 if f0 else 256
        self.bf16 = bf16
        self.dispositivo = svc.device

    def referencia(self, señal, sr):
        """Prepara todo lo que depende solo de la referencia (se hace una vez)."""
        import librosa
        import torchaudio
        torch = self.torch
        with torch.no_grad():
            x = librosa.resample(señal.astype("float32"), orig_sr=sr, target_sr=self.sr)[:self.sr * 25]
            x = torch.tensor(x)[None, :].float().to(self.dispositivo)
            x16 = torchaudio.functional.resample(x, self.sr, 16000)
            s_ori = self.semantica(x16)
            mel2 = self.mel(x)
            feat = torchaudio.compliance.kaldi.fbank(x16, num_mel_bins=80, dither=0, sample_frequency=16000)
            feat = feat - feat.mean(dim=0, keepdim=True)
            estilo = self.campplus(feat.unsqueeze(0))
            largo = torch.LongTensor([mel2.size(2)]).to(mel2.device)
            f0_ref = None
            if self.f0:
                f0_ref = torch.from_numpy(self.f0_fn(x16[0], thred=0.03)).to(self.dispositivo)[None]
            prompt, *_ = self.modelo.length_regulator(s_ori, ylens=largo, n_quantizers=3, f0=f0_ref)
        return {"mel2": mel2, "estilo": estilo, "prompt": prompt, "segundos": x.size(-1) / self.sr,
                "f0_mediana_hz": (float(f0_ref[f0_ref > 1].median()) if f0_ref is not None else None)}

    def f0_de(self, x16):
        """Contorno de tono (Hz por cuadro de 10 ms; 0 = sin voz) de una señal a 16 kHz."""
        return self.torch.from_numpy(self.f0_fn(x16[0], thred=0.03)).to(self.dispositivo)[None]

    def convertir(self, señal, sr, ref, pasos=25, cfg=0.7, ajuste=1.0, semitonos=0, gamma=1.0):
        """Devuelve la señal convertida (float32 a self.sr). `ajuste` > 1 alarga el habla."""
        import librosa
        import numpy as np
        import torchaudio
        torch = self.torch
        crossfade = self.svc.crossfade
        with torch.no_grad():
            x = librosa.resample(señal.astype("float32"), orig_sr=sr, target_sr=self.sr)
            x = torch.tensor(x)[None, :].float().to(self.dispositivo)
            x16 = torchaudio.functional.resample(x, self.sr, 16000)
            if x16.size(-1) > 16000 * 30:
                raise ValueError("Cada frase debe durar menos de 30 s; cortala en un silencio.")
            s_alt = self.semantica(x16)
            largo = torch.LongTensor([int(self.mel(x).size(2) * ajuste)]).to(x.device)
            f0_alt = None
            if self.f0:
                f0_alt = self.f0_de(x16)
                if gamma != 1.0:  # compensa el aplanado del modelo: escala las excursiones de tono en torno a la mediana
                    con_voz = f0_alt > 1
                    mediana = f0_alt[con_voz].median()
                    f0_alt = torch.where(con_voz, mediana * (f0_alt / mediana) ** gamma, f0_alt)
                if semitonos:
                    f0_alt = torch.where(f0_alt > 1, f0_alt * 2 ** (semitonos / 12), f0_alt)
            cond, *_ = self.modelo.length_regulator(s_alt, ylens=largo, n_quantizers=3, f0=f0_alt)

            mel2, estilo, prompt = ref["mel2"], ref["estilo"], ref["prompt"]
            ventana = self.sr // self.hop * 30 - mel2.size(2)
            solape_cuadros, solape_muestras = 16, 16 * self.hop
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
    import soundfile as sf
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ref", required=True)
    ap.add_argument("--entrada", required=True, help="carpeta con .wav (uno por frase)")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--pasos", type=int, default=25)
    ap.add_argument("--cfg", type=float, default=0.7)
    ap.add_argument("--ajuste", type=float, default=1.0, help="1.0 = misma duración")
    ap.add_argument("--f0", action="store_true", help="motor de 44,1 kHz condicionado por el tono")
    ap.add_argument("--semitonos", type=float, default=0.0, help="con --f0: baja (<0) o sube (>0) el registro")
    ap.add_argument("--gamma", type=float, default=1.0,
                    help="con --f0: factor sobre las excursiones de tono (1.0 = el contorno original)")
    ap.add_argument("--bf16", action="store_true")
    a = ap.parse_args()
    # las rutas se resuelven antes de que Seed-VC cambie de carpeta
    ref_ruta, entrada, salida = Path(a.ref).resolve(), Path(a.entrada).resolve(), Path(a.salida).resolve()
    salida.mkdir(parents=True, exist_ok=True)
    c = Convertidor(bf16=a.bf16, f0=a.f0)
    r, sr_r = sf.read(str(ref_ruta), dtype="float32", always_2d=True)
    ref = c.referencia(r.mean(axis=1), sr_r)
    print(f"referencia: {ref['segundos']:.1f} s" + (f", F0 {ref['f0_mediana_hz']:.0f} Hz" if a.f0 else ""), flush=True)
    for f in sorted(entrada.glob("*.wav")):
        x, sr = sf.read(str(f), dtype="float32", always_2d=True)
        t = time.time()
        y = c.convertir(x.mean(axis=1), sr, ref, a.pasos, a.cfg, a.ajuste, a.semitonos, a.gamma)
        sf.write(str(salida / f.name), y, c.sr)
        print(f"{f.name}: {len(x) / sr:.1f} s -> {len(y) / c.sr:.1f} s en {time.time() - t:.0f} s", flush=True)


if __name__ == "__main__":
    main()
