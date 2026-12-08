import sys, json, time
from pathlib import Path
import numpy as np, soundfile as sf, torch
torch.set_num_threads(2)
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
AQUI = Path(__file__).resolve().parent
ref = AQUI.parent.parent / "ronda2" / "refs" / "ref_1.wav"
tts = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
frases = ["Un solo continente: Panjea.", "Pérmico: el final del Paleozoico.", "Se llama Vetusodón."]
var = {"punto": lambda f: f, "coma": lambda f: f[:-1] + ",", "relleno": lambda f: f + " Sí."}
for i, f in enumerate(frases):
    for nombre, fn in var.items():
        out = AQUI / f"f{i}_{nombre}.wav"
        if out.exists():
            continue
        torch.manual_seed(7)
        t0 = time.time()
        w = tts.generate(fn(f), language_id="es", audio_prompt_path=str(ref), exaggeration=0.58, cfg_weight=0.45, temperature=0.75)
        sf.write(out, w.squeeze().cpu().numpy().astype(np.float32), tts.sr)
        print(out.name, round(time.time() - t0, 1), flush=True)
