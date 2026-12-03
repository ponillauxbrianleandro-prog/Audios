import sys, time, soundfile as sf, numpy as np
from pathlib import Path
from huggingface_hub import hf_hub_download
from f5_tts.api import F5TTS
A = Path(__file__).resolve().parent
ck = hf_hub_download("jpgallegoar/F5-Spanish", "model_1250000.safetensors")
vc = hf_hub_download("jpgallegoar/F5-Spanish", "vocab.txt")
m = F5TTS(model="F5TTS_Base", ckpt_file=ck, vocab_file=vc, device="cpu")
TXT = ("Hace doscientos cincuenta y dos millones de años, en el Karoo, Sudáfrica, vivió un animal que casi nadie conoce, "
       "y que, te guste o no, es pariente tuyo.")
for k in sys.argv[1:]:
    ref = str(A / f"ref_nueva/clips/{k}.wav"); rt = (A / f"ref_nueva/clips/{k}.txt").read_text()
    t = time.time()
    wav, sr, _ = m.infer(ref_file=ref, ref_text=rt, gen_text=TXT, nfe_step=32, speed=1.0, remove_silence=False, seed=7)
    sf.write(str(A / f"pruebas/f5_{k}.wav"), wav, sr)
    print(f"F5 {k}: {len(wav)/sr:.1f}s en {time.time()-t:.0f}s", flush=True)
