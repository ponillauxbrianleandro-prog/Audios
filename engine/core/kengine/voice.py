"""Voz del motor: perfiles persistentes (JSON versionado) + ElevenLabs (clave del usuario) + edge-tts (respaldo verificable).

Orden de proveedores: ElevenLabs si hay ELEVENLABS_API_KEY y el perfil tiene voice_id; si no, edge-tts. La clave solo se lee del
entorno: nunca se escribe en disco, en metadatos ni en logs.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import socket
import ssl
import time
from math import gcd
from pathlib import Path

import numpy as np

from . import audioqa, env, sfx

PROFILES_DIR = env.ENGINE / "audio" / "voice" / "profiles"
SCHEMA = env.ENGINE / "audio" / "voice" / "profile.schema.json"


EDGE_HOST = "speech.platform.bing.com"     # servicio en línea (no oficial) que usa edge-tts


class VoiceError(RuntimeError):
    """Error de voz. `unreachable` = host al que no se pudo LLEGAR (sin red, DNS, proxy o política de red que lo rechaza); None si el fallo fue otro."""

    def __init__(self, msg: str, unreachable: str | None = None):
        super().__init__(msg)
        self.unreachable = unreachable


def is_unreachable(ex: BaseException) -> bool:
    """¿Fue un fallo de CONEXIÓN? Separa «este entorno no deja salir a ese host» (se omite, con el host a la vista) de «el servicio, el certificado o el código
    andan mal» (sigue siendo un fallo). Un error de TLS NO cuenta: un certificado roto no se esconde detrás de «sin red»."""
    import aiohttp
    if isinstance(ex, (ssl.SSLError, aiohttp.ClientSSLError)):
        return False
    return isinstance(ex, (aiohttp.ClientConnectorError, aiohttp.ClientHttpProxyError, ConnectionError, socket.gaierror, TimeoutError))


# ----------------------------------------------------------------------------- perfiles
def list_profiles() -> list[str]:
    return sorted(p.stem for p in PROFILES_DIR.glob("*.json"))


def validate_profile(p: dict) -> None:
    import jsonschema
    jsonschema.validate(p, json.loads(SCHEMA.read_text(encoding="utf-8")))


def load_profile(pid: str) -> dict:
    p = json.loads((PROFILES_DIR / f"{pid}.json").read_text(encoding="utf-8"))
    validate_profile(p)
    return p


def save_profile(p: dict) -> Path:
    validate_profile(p)
    path = PROFILES_DIR / f"{p['id']}.json"
    path.write_text(json.dumps(p, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def pick_provider(p: dict, forced: str | None = None) -> str:
    if forced:
        return forced
    el = p.get("elevenlabs") or {}
    return "elevenlabs" if (os.environ.get("ELEVENLABS_API_KEY") and el.get("voice_id")) else "edge-tts"


def _apply_pronunciation(text: str, p: dict) -> str:
    for written, said in (p.get("pronunciation") or {}).items():
        text = text.replace(written, said)
    return text


# ----------------------------------------------------------------------------- proveedores
def synth_edge(text: str, p: dict, out: Path, retries: int = 4) -> Path:
    import edge_tts
    import edge_tts.communicate as ec
    ctx = getattr(ec, "SSL_CTX", None) or getattr(ec, "_SSL_CTX", None)   # el nombre cambió entre versiones de edge-tts
    if ctx is not None and os.environ.get("SSL_CERT_FILE"):
        ctx.load_verify_locations(os.environ["SSL_CERT_FILE"])
    e = p["edge_tts"]

    async def go():
        c = edge_tts.Communicate(text, e["voice"], rate=e.get("rate", "+0%"), pitch=e.get("pitch", "+0Hz"), volume=e.get("volume", "+0%"))
        await c.save(str(out))

    last = None
    for i in range(retries):
        try:
            asyncio.run(go())
            if out.exists() and out.stat().st_size > 1000:
                return out
        except Exception as ex:  # noqa: BLE001
            last = ex
        time.sleep(1.5 * (i + 1))
    raise VoiceError(f"edge-tts falló tras {retries} intentos: {type(last).__name__}: {str(last)[:200]}",
                     unreachable=EDGE_HOST if last is not None and is_unreachable(last) else None)


def synth_elevenlabs(text: str, p: dict, out: Path, retries: int = 3) -> Path:
    import requests
    key = os.environ.get("ELEVENLABS_API_KEY")
    el = p.get("elevenlabs") or {}
    if not key or not el.get("voice_id"):
        raise VoiceError("ElevenLabs: falta ELEVENLABS_API_KEY o voice_id en el perfil")
    base = os.environ.get("ELEVENLABS_BASE_URL", "https://api.elevenlabs.io").rstrip("/")
    url = f"{base}/v1/text-to-speech/{el['voice_id']}"
    body = {"text": text, "model_id": el.get("model_id", "eleven_multilingual_v2"), "voice_settings": el.get("voice_settings", {})}
    if el.get("seed") is not None:
        body["seed"] = el["seed"]
    headers = {"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"}
    for i in range(retries):
        r = requests.post(url, params={"output_format": el.get("output_format", "mp3_44100_128")}, json=body, headers=headers, timeout=120)
        if r.status_code == 200 and r.content:
            out.write_bytes(r.content)
            return out
        if r.status_code in (429, 500, 502, 503) and i < retries - 1:
            time.sleep(float(r.headers.get("retry-after", 1.5 * (i + 1))))
            continue
        detail = r.text[:200].replace(key, "***")
        raise VoiceError(f"ElevenLabs HTTP {r.status_code}: {detail}")
    raise VoiceError("ElevenLabs: reintentos agotados")


# ----------------------------------------------------------------------------- posproceso
def _limit(y: np.ndarray, sr: int, ceiling_db: float, lookahead_s: float = 0.005, release_s: float = 0.06) -> np.ndarray:
    """Limitador de pico con anticipación (implementación compartida en kengine.dsp)."""
    from . import dsp
    return dsp.limit(y, sr, ceiling_db, lookahead_s, release_s)


def postprocess(src: Path, dst: Path, post: dict) -> dict:
    """Mono -> remuestreo -> recorte de silencios (con margen) -> relleno -> ganancia a LUFS objetivo limitada por true-peak -> WAV 16 bits."""
    from scipy.signal import resample_poly
    x, sr = audioqa.load(src)
    m = x.mean(axis=1).astype(np.float64)
    tsr = int(post["sample_rate"])
    if sr != tsr:
        g = gcd(tsr, sr)
        m = resample_poly(m, tsr // g, sr // g)
    if post.get("trim_silence", True):
        n = int(tsr * 0.01)
        k = len(m) // n
        f = audioqa.db(np.sqrt((m[:k * n].reshape(k, n) ** 2).mean(1) + 1e-12))
        loud = np.where(f > post.get("silence_threshold_db", -45.0))[0]
        if len(loud):
            mg = int(post.get("keep_margin_s", 0.08) * tsr)
            a, b = max(0, loud[0] * n - mg), min(len(m), (loud[-1] + 1) * n + mg)
            m = m[a:b]
    m = np.concatenate([np.zeros(int(post.get("lead_pad_s", 0.0) * tsr)), m, np.zeros(int(post.get("tail_pad_s", 0.0) * tsr))])
    y = m[:, None].astype(np.float32)
    # Ganancia hacia el LUFS objetivo + limitador de pico con anticipación (el habla tiene mucha cresta: sin limitador el true-peak
    # impediría llegar al objetivo). Se itera porque limitar baja un poco la sonoridad.
    cur = audioqa.lufs(y, tsr)
    gain_db = 0.0 if cur is None else post["target_lufs"] - cur
    ceil_db = post["true_peak_limit_db"] - 0.3                               # margen para el sobremuestreo del true-peak
    for _ in range(4):
        z = _limit(y * 10 ** (gain_db / 20), tsr, ceil_db)
        got = audioqa.lufs(z, tsr)
        if got is None or abs(got - post["target_lufs"]) < 0.25:
            break
        gain_db += post["target_lufs"] - got
    y = z
    tp = audioqa.true_peak_dbtp(y)
    if tp > post["true_peak_limit_db"]:                                      # última red: bajar lo justo
        y = (y * 10 ** ((post["true_peak_limit_db"] - tp) / 20)).astype(np.float32)
        gain_db += post["true_peak_limit_db"] - tp
    sfx.write_wav(y, dst, tsr)
    return {"gain_db": round(float(gain_db), 2), "limiter_ceiling_db": ceil_db}


def synthesize(profile_id: str, text: str, out_wav, *, provider: str | None = None, asr: bool = False) -> dict:
    p = load_profile(profile_id)
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    prov = pick_provider(p, provider)
    said = _apply_pronunciation(text, p)
    raw = out_wav.with_suffix(".raw.mp3")
    (synth_elevenlabs if prov == "elevenlabs" else synth_edge)(said, p, raw)
    info = postprocess(raw, out_wav, p["post"])
    raw.unlink(missing_ok=True)
    qa = audioqa.analyze(out_wav, "voice")
    meta = {"profile": profile_id, "provider": prov, "text_sha256": hashlib.sha256(text.encode()).hexdigest()[:16],
            "voice": (p["edge_tts"]["voice"] if prov == "edge-tts" else (p.get("elevenlabs") or {}).get("voice_id")),
            "duration_s": qa["duration_s"], "lufs": qa["lufs_integrated"], "true_peak_dbtp": qa["true_peak_dbtp"],
            "qa_ok": qa["ok"], "qa_failed": [k for k, v in qa["checks"].items() if not v["ok"]], "post": info,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if asr:
        from . import asr as asr_mod
        hyp = asr_mod.transcribe(out_wav, p["language"])
        meta["asr"] = {"text": hyp, "wer": round(asr_mod.wer(text, hyp), 3)}
    out_wav.with_suffix(".voice.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return meta
