import sys, time, json, torch, numpy as np, soundfile as sf, re
from pathlib import Path
from qwen_tts import Qwen3TTSModel
A = Path(__file__).resolve().parent
sys.path.insert(0, str(A))
import grupos_v8 as GR
torch.set_num_threads(4)
g = [x for x in GR.grupos() if x["id"] == "g_04_0"][0]
txt = g["texto"]
m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cpu", dtype=torch.float32)
def prompt(c, solo_x=False):
    return m.create_voice_clone_prompt(ref_audio=str(A / f"ref/{c}.wav"), ref_text=(A / f"ref/{c}.txt").read_text(), x_vector_only_mode=solo_x)
P = {"c3": prompt("c3"), "c1": prompt("c1"), "c4": prompt("c4"), "c3x": prompt("c3", True)}
coma = re.sub(r"\.\s+", ", ", txt)           # los puntos internos pasan a comas: menos «reinicios» de entonación y de aliento
V = {
    "a_t060":  dict(p="c3", t=txt, temp=0.60, top_k=20),
    "b_coma":  dict(p="c3", t=coma, temp=0.75, top_k=40),
    "c_c4":    dict(p="c4", t=txt, temp=0.75, top_k=40),
    "d_xvec":  dict(p="c3x", t=txt, temp=0.75, top_k=40),
    "e_t095":  dict(p="c3", t=txt, temp=0.95, top_k=50),
}
for k, v in V.items():
    out = A / f"exp/{k}.wav"
    if out.exists(): continue
    torch.manual_seed(11); t0 = time.time()
    w, sr = m.generate_voice_clone(text=v["t"], language="Spanish", voice_clone_prompt=P[v["p"]], max_new_tokens=int(g["pal"] * 9 + 48), temperature=v["temp"], top_k=v["top_k"], subtalker_temperature=v["temp"])
    w = np.asarray(w[0], np.float32); sf.write(out, w, sr)
    print(k, "%.1f s audio en %.0f s" % (len(w) / sr, time.time() - t0), flush=True)
