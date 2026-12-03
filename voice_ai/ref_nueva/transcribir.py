import json, librosa
from pathlib import Path
from faster_whisper import WhisperModel
A = Path(__file__).resolve().parent
y, _ = librosa.load(A / "voz_referencia.mp3", sr=16000)
m = WhisperModel("small", device="cpu", compute_type="int8")
seg, _ = m.transcribe(y, language="es", vad_filter=True, word_timestamps=True)
out = [{"t0": s.start, "t1": s.end, "text": s.text.strip()} for s in seg]
(A / "trans" / "voz_referencia.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
print(len(out), "segmentos")
