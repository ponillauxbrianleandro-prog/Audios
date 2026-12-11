import sys, time, torch, numpy as np, soundfile as sf
from pathlib import Path
A = Path(__file__).resolve().parent
sys.path.insert(0, str(A))
from textos_prueba import TODOS
clip = sys.argv[1]; claves = sys.argv[2].split(","); tag = "cb"
torch.set_num_threads(4)
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
tts = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
ref = str(A / f"ref/{clip}.wav")
for k in claves:
    out = A / f"bake/{tag}_{clip}__{k}.wav"
    if out.exists(): continue
    t = time.time(); torch.manual_seed(7)
    w = tts.generate(TODOS[k], language_id="es", audio_prompt_path=ref, exaggeration=0.55, cfg_weight=0.35, temperature=0.75)
    w = w.squeeze().cpu().numpy().astype(np.float32); sf.write(out, w, tts.sr)
    d = len(w) / tts.sr
    print(f"{out.name}: {d:.1f}s audio en {time.time()-t:.0f}s RTF={(time.time()-t)/d:.2f}", flush=True)
