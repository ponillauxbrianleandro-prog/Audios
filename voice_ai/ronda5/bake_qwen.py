import sys, time, json, torch, soundfile as sf, numpy as np
from pathlib import Path
from qwen_tts import Qwen3TTSModel
sys.path.insert(0, str(Path(__file__).resolve().parent))
from textos_prueba import TODOS
A = Path(__file__).resolve().parent
modelo = sys.argv[1]            # p. ej. Qwen/Qwen3-TTS-12Hz-0.6B-Base
clip = sys.argv[2]              # c1, c3, c4
claves = sys.argv[3].split(",")
tag = sys.argv[4] if len(sys.argv) > 4 else "q06"
torch.set_num_threads(4)
t0 = time.time()
m = Qwen3TTSModel.from_pretrained(modelo, device_map="cpu", dtype=torch.float32)
print("carga", round(time.time() - t0, 1), "s", flush=True)
ref = str(A / f"ref/{clip}.wav"); rt = (A / f"ref/{clip}.txt").read_text()
prompt = m.create_voice_clone_prompt(ref_audio=ref, ref_text=rt)
for k in claves:
    out = A / f"bake/{tag}_{clip}__{k}.wav"
    if out.exists():
        continue
    t = time.time()
    wavs, sr = m.generate_voice_clone(text=TODOS[k], language="Spanish", voice_clone_prompt=prompt)
    w = np.asarray(wavs[0], dtype=np.float32)
    sf.write(out, w, sr)
    d = len(w) / sr
    print(f"{out.name}: {d:.1f}s audio en {time.time()-t:.0f}s  RTF={(time.time()-t)/d:.2f}", flush=True)
