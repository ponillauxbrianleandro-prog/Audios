"""AUDIO_QA_ENGINE: análisis NUMÉRICO de audio (picos, true-peak, LUFS, clipping, silencios, espectro, fase, bucle).

Importante: es medición, no escucha. Que un archivo pase aquí no demuestra que "suene bien"; demuestra que cumple criterios
técnicos medibles (nivel, recortes, silencios, continuidad del bucle, compatibilidad mono, ancho de banda).
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np

from . import env

EPS = 1e-12
PROFILES_PATH = env.ENGINE / "audio" / "qa" / "profiles.json"
DISCLAIMER = "Análisis numérico automático; no sustituye la escucha humana ni evalúa calidad perceptiva."


def db(x):
    return 20.0 * np.log10(np.maximum(x, EPS))


def load(path) -> tuple[np.ndarray, int]:
    """Devuelve (muestras float32 [n, canales] en -1..1, frecuencia de muestreo)."""
    try:
        import soundfile as sf
        x, sr = sf.read(str(path), dtype="float32", always_2d=True)
        return x, int(sr)
    except Exception:
        pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate,channels",
                             "-of", "json", str(path)], capture_output=True, text=True)
        info = json.loads(pr.stdout)["streams"][0]
        sr, ch = int(info["sample_rate"]), int(info["channels"])
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-acodec", "pcm_f32le", "-"], capture_output=True).stdout
        return np.frombuffer(raw, dtype="<f4").reshape(-1, ch).astype(np.float32), sr


def true_peak_dbtp(x: np.ndarray) -> float:
    from scipy.signal import resample_poly
    return float(db(np.abs(resample_poly(x, 4, 1, axis=0)).max()))


def lufs(x: np.ndarray, sr: int):
    import pyloudnorm as pyln
    if len(x) < int(0.4 * sr):
        return None
    v = pyln.Meter(sr).integrated_loudness(x if x.shape[1] > 1 else x[:, 0])
    return None if not np.isfinite(v) else float(v)


def lra(x: np.ndarray, sr: int):
    """Rango de sonoridad aproximado (EBU R128): P95-P10 de la sonoridad a corto plazo (3 s, salto 1 s) con compuertas."""
    import pyloudnorm as pyln
    if len(x) < 3 * sr:
        return None
    m = pyln.Meter(sr)
    vals = []
    for s in range(0, len(x) - 3 * sr + 1, sr):
        v = m.integrated_loudness(x[s:s + 3 * sr] if x.shape[1] > 1 else x[s:s + 3 * sr, 0])
        if np.isfinite(v):
            vals.append(v)
    vals = np.array([v for v in vals if v > -70.0])
    if len(vals) < 2:
        return 0.0
    vals = vals[vals > 10 * np.log10(np.mean(10 ** (vals / 10))) - 20.0]
    return float(np.percentile(vals, 95) - np.percentile(vals, 10)) if len(vals) > 1 else 0.0


def _frames_db(m: np.ndarray, sr: int, win_s: float = 0.01) -> np.ndarray:
    n = max(1, int(sr * win_s))
    k = len(m) // n
    if k == 0:
        return np.array([float(db(np.sqrt(np.mean(m ** 2) + EPS)))])
    return db(np.sqrt((m[:k * n].reshape(k, n) ** 2).mean(1) + EPS))


def silence_info(m: np.ndarray, sr: int, thr_db: float = -50.0) -> dict:
    f = _frames_db(m, sr)
    loud = np.where(f > thr_db)[0]
    if len(loud) == 0:
        return {"lead": len(m) / sr, "trail": 0.0, "longest_internal": 0.0, "ratio": 1.0}
    a, b = loud[0], loud[-1]
    inner = f[a:b + 1] <= thr_db
    longest = run = 0
    for v in inner:
        run = run + 1 if v else 0
        longest = max(longest, run)
    return {"lead": round(float(a * 0.01), 3), "trail": round(float((len(f) - 1 - b) * 0.01), 3),
            "longest_internal": round(float(longest * 0.01), 3), "ratio": round(float((f <= thr_db).mean()), 4)}


def avg_spectrum(m: np.ndarray, sr: int, n_fft: int = 2048):
    if len(m) < n_fft:
        m = np.pad(m, (0, n_fft - len(m)))
    hop = n_fft // 2
    win = np.hanning(n_fft)
    idx = np.arange(0, len(m) - n_fft + 1, hop)
    frames = np.stack([m[i:i + n_fft] * win for i in idx])
    p = (np.abs(np.fft.rfft(frames, axis=1)) ** 2)
    keep = p.sum(1) > p.sum(1).max() * 1e-6          # ignora cuadros casi silenciosos
    return np.fft.rfftfreq(n_fft, 1 / sr), p[keep].mean(0)


def spectral_info(m: np.ndarray, sr: int) -> dict:
    f, p = avg_spectrum(m, sr)
    tot = p.sum() + EPS
    centroid = float((f * p).sum() / tot)
    roll = float(f[np.searchsorted(np.cumsum(p) / tot, 0.85)])
    edges = [(0, 60, "sub"), (60, 250, "bajo"), (250, 2000, "medio_bajo"), (2000, 6000, "medio_alto"), (6000, 1e9, "agudo")]
    bands = {n: round(float(10 * np.log10(p[(f >= a) & (f < b)].sum() / tot + EPS)), 1) for a, b, n in edges}
    pdb = 10 * np.log10(p + EPS)
    above = np.where(pdb > pdb.max() - 50)[0]  # ancho de banda: última frecuencia a menos de 50 dB del máximo
    bw = float(f[above[-1]]) if len(above) else 0.0
    band = p[f > 100]
    flat = float(np.exp(np.mean(np.log(band + EPS))) / (np.mean(band) + EPS)) if len(band) else 0.0
    return {"centroid_hz": round(centroid, 1), "rolloff85_hz": round(roll, 1), "bandwidth_hz": round(bw, 1), "flatness": round(flat, 4), "bands_db": bands}


def loop_info(x: np.ndarray, sr: int) -> dict:
    """Continuidad de bucle: salto de muestra en la costura frente al paso típico, escalón de nivel y parecido espectral."""
    m = x.mean(axis=1)
    if len(m) < int(0.4 * sr):
        return {"ok": False, "reason": "demasiado corto"}
    step = float(abs(m[0] - m[-1]))
    ref = float(np.percentile(np.abs(np.diff(m)), 99)) + 1e-9
    n = int(0.05 * sr)
    level_db = float(abs(db(np.sqrt(np.mean(m[:n] ** 2) + EPS)) - db(np.sqrt(np.mean(m[-n:] ** 2) + EPS))))
    w = int(0.15 * sr)
    _, pa = avg_spectrum(m[-w:], sr, 1024)
    _, pb = avg_spectrum(m[:w], sr, 1024)
    la, lb = 10 * np.log10(pa + EPS), 10 * np.log10(pb + EPS)
    la, lb = la - la.mean(), lb - lb.mean()
    cos = float((la * lb).sum() / (np.linalg.norm(la) * np.linalg.norm(lb) + EPS))
    ok = step <= 1.5 * ref and level_db < 3.0 and cos > 0.85
    return {"ok": bool(ok), "seam_step": round(step, 5), "typical_step_p99": round(ref, 5), "level_step_db": round(level_db, 2), "spectral_similarity": round(cos, 3)}


def stereo_info(x: np.ndarray) -> dict:
    if x.shape[1] < 2:
        return {"channels": 1}
    l, r = x[:, 0].astype(np.float64), x[:, 1].astype(np.float64)
    if l.std() < 1e-9 or r.std() < 1e-9:
        corr = 1.0
    else:
        corr = float(np.corrcoef(l, r)[0, 1])
    mid = (l + r) / 2
    cancel = float(10 * np.log10((mid ** 2).mean() / (((l ** 2).mean() + (r ** 2).mean()) / 2 + EPS) + EPS))
    return {"channels": 2, "phase_correlation": round(corr, 3), "mono_cancel_db": round(cancel, 2),
            "balance_db": round(float(db(np.sqrt((l ** 2).mean() + EPS)) - db(np.sqrt((r ** 2).mean() + EPS))), 2)}


def analyze(path, profile: str | None = None, *, loop: bool | None = None) -> dict:
    x, sr = load(path)
    m = x.mean(axis=1)
    peak = float(np.abs(x).max())
    clipped = np.abs(x) >= 0.9999
    runs = int((clipped[1:] & clipped[:-1]).sum())  # pares de muestras recortadas adyacentes (recorte sostenido)
    met = {
        "file": str(path), "duration_s": round(len(x) / sr, 3), "sample_rate": sr, "channels": x.shape[1],
        "peak_dbfs": round(float(db(peak)), 2), "true_peak_dbtp": round(true_peak_dbtp(x), 2),
        "rms_dbfs": round(float(db(np.sqrt(np.mean(m ** 2) + EPS))), 2),
        "lufs_integrated": None, "lra": None,
        "clipped_samples": int(clipped.sum()), "clip_adjacent_pairs": runs,
        "dc_offset": round(float(np.abs(x.mean(axis=0)).max()), 5),
        "silence": silence_info(m, sr), "spectral": spectral_info(m, sr), "stereo": stereo_info(x),
    }
    v = lufs(x, sr)
    met["lufs_integrated"] = None if v is None else round(v, 2)
    lr = lra(x, sr)
    met["lra"] = None if lr is None else round(lr, 2)
    if loop or (profile and _profiles().get(profile, {}).get("loop_required")):
        met["loop"] = loop_info(x, sr)
    met["disclaimer"] = DISCLAIMER
    if profile:
        met["profile"] = profile
        met["checks"] = evaluate(met, _profiles()[profile])
        met["ok"] = all(c["ok"] for c in met["checks"].values())
    return met


def _profiles() -> dict:
    return json.loads(PROFILES_PATH.read_text(encoding="utf-8"))


def evaluate(met: dict, prof: dict) -> dict:
    c: dict[str, dict] = {}

    def add(name, value, limit, ok):
        c[name] = {"value": value, "limit": limit, "ok": bool(ok)}

    if "lufs" in prof:
        v = met["lufs_integrated"]
        add("lufs", v, prof["lufs"], v is not None and prof["lufs"][0] <= v <= prof["lufs"][1])
    if "true_peak_max" in prof:
        add("true_peak_dbtp", met["true_peak_dbtp"], f"<= {prof['true_peak_max']}", met["true_peak_dbtp"] <= prof["true_peak_max"])
    if "clip_max" in prof:
        add("clipping", met["clipped_samples"], f"<= {prof['clip_max']}", met["clipped_samples"] <= prof["clip_max"])
    if "lead_silence_max" in prof:
        add("silencio_inicial_s", met["silence"]["lead"], f"<= {prof['lead_silence_max']}", met["silence"]["lead"] <= prof["lead_silence_max"])
    if "trail_silence_max" in prof:
        add("silencio_final_s", met["silence"]["trail"], f"<= {prof['trail_silence_max']}", met["silence"]["trail"] <= prof["trail_silence_max"])
    if "internal_silence_max" in prof:
        add("silencio_interno_s", met["silence"]["longest_internal"], f"<= {prof['internal_silence_max']}", met["silence"]["longest_internal"] <= prof["internal_silence_max"])
    if "duration_max" in prof:
        add("duracion_s", met["duration_s"], f"<= {prof['duration_max']}", met["duration_s"] <= prof["duration_max"])
    if "sample_rate_min" in prof:
        add("frecuencia_muestreo", met["sample_rate"], f">= {prof['sample_rate_min']}", met["sample_rate"] >= prof["sample_rate_min"])
    if "dc_max" in prof:
        add("dc_offset", met["dc_offset"], f"<= {prof['dc_max']}", met["dc_offset"] <= prof["dc_max"])
    if "bandwidth_min" in prof:
        add("ancho_de_banda_hz", met["spectral"]["bandwidth_hz"], f">= {prof['bandwidth_min']}", met["spectral"]["bandwidth_hz"] >= prof["bandwidth_min"])
    if prof.get("loop_required"):
        add("bucle_continuo", met.get("loop", {}).get("ok"), "True", met.get("loop", {}).get("ok") is True)
    if met["stereo"].get("channels") == 2:
        if "phase_min" in prof:
            add("fase_estereo", met["stereo"]["phase_correlation"], f">= {prof['phase_min']}", met["stereo"]["phase_correlation"] >= prof["phase_min"])
        if "mono_cancel_min_db" in prof:
            add("compatibilidad_mono_db", met["stereo"]["mono_cancel_db"], f">= {prof['mono_cancel_min_db']}", met["stereo"]["mono_cancel_db"] >= prof["mono_cancel_min_db"])
    return c


# ----------------------------------------------------------------------------- espectrograma PNG
def _magma(n=256):
    keys = [(0, (0, 0, 4)), (0.25, (60, 15, 110)), (0.5, (180, 55, 120)), (0.75, (250, 135, 90)), (1.0, (252, 253, 191))]
    xs = np.linspace(0, 1, n)
    lut = np.zeros((n, 3), dtype=np.uint8)
    for ch in range(3):
        lut[:, ch] = np.interp(xs, [k[0] for k in keys], [k[1][ch] for k in keys])
    return lut


def spectrogram_png(path, out, *, max_seconds: float = 60.0, width: int = 1000, height: int = 320, floor_db: float = 90.0):
    from PIL import Image, ImageDraw
    x, sr = load(path)
    m = x.mean(axis=1)[: int(max_seconds * sr)]
    n_fft, hop = 1024, 256
    if len(m) < n_fft:
        m = np.pad(m, (0, n_fft - len(m)))
    idx = np.arange(0, len(m) - n_fft + 1, hop)
    win = np.hanning(n_fft)
    mag = np.stack([np.abs(np.fft.rfft(m[i:i + n_fft] * win)) for i in idx], axis=1)            # [freq, tiempo]
    d = 20 * np.log10(mag + 1e-9)
    d = np.clip(d - d.max() + floor_db, 0, floor_db) / floor_db
    freqs = np.fft.rfftfreq(n_fft, 1 / sr)
    fmin, fmax = 40.0, sr / 2
    rows = np.geomspace(fmin, fmax, height)
    ridx = np.clip(np.searchsorted(freqs, rows), 0, len(freqs) - 1)
    img = d[ridx][::-1]                                                                           # frecuencia log, agudos arriba
    cols = np.linspace(0, img.shape[1] - 1, min(width, img.shape[1])).astype(int)
    img = img[:, cols]
    rgb = _magma()[(img * 255).astype(np.uint8)]
    im = Image.fromarray(rgb).resize((width, height), Image.BILINEAR)
    pad = Image.new("RGB", (width + 46, height + 18), (20, 20, 24))
    pad.paste(im, (46, 0))
    dr = ImageDraw.Draw(pad)
    for fq in (100, 1000, 10000):
        if fmin < fq < fmax:
            y = height - 1 - int(np.log(fq / fmin) / np.log(fmax / fmin) * (height - 1))
            dr.line([(40, y), (46, y)], fill=(220, 220, 220))
            dr.text((2, y - 5), f"{fq // 1000}k" if fq >= 1000 else str(fq), fill=(220, 220, 220))
    dur = len(m) / sr
    for t in np.linspace(0, dur, 6):
        xx = 46 + int(t / dur * (width - 1))
        dr.text((xx, height + 3), f"{t:.1f}s", fill=(220, 220, 220))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    pad.save(out)
    return Path(out)
