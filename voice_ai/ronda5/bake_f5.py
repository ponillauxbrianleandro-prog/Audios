import sys, time, soundfile as sf
from pathlib import Path
from huggingface_hub import hf_hub_download
from f5_tts.api import F5TTS
A = Path(__file__).resolve().parent
sys.path.insert(0, str(A))
from textos_prueba import TODOS
clip = sys.argv[1]; claves = sys.argv[2].split(","); nfe = int(sys.argv[3]) if len(sys.argv) > 3 else 32
ck = hf_hub_download("jpgallegoar/F5-Spanish", "model_1250000.safetensors"); vc = hf_hub_download("jpgallegoar/F5-Spanish", "vocab.txt")
m = F5TTS(model="F5TTS_Base", ckpt_file=ck, vocab_file=vc, device="cpu")
ref = str(A / f"ref/{clip}.wav"); rt = (A / f"ref/{clip}.txt").read_text()
for k in claves:
    out = A / f"bake/f5_{clip}__{k}.wav"
    if out.exists(): continue
    t = time.time()
    wav, sr, _ = m.infer(ref_file=ref, ref_text=rt, gen_text=TODOS[k], nfe_step=nfe, speed=1.0, remove_silence=False, seed=7)
    sf.write(out, wav, sr); d = len(wav) / sr
    print(f"{out.name}: {d:.1f}s en {time.time()-t:.0f}s RTF={(time.time()-t)/d:.2f}", flush=True)
