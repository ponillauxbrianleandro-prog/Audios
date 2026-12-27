"""Comprobaciones de audio: AUDIO_QA con señales analíticas y controles negativos, y el catálogo SFX procedural."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import numpy as np

from . import audioqa, imaging, sfx
from .registry import check, ev

SR = 44100


def _wav(x, name="t.wav", sr=SR) -> Path:
    d = Path(tempfile.mkdtemp(prefix="kaud_"))
    return sfx.write_wav(np.asarray(x, dtype=np.float32), d / name, sr)


def _sine(f, dur, amp=0.1, sr=SR, phase=0.0):
    t = np.arange(int(dur * sr)) / sr
    return amp * np.sin(2 * np.pi * f * t + phase)


@check("audio-qa", "métricas exactas con señales analíticas (pico, RMS, LUFS, true-peak, duración)")
def _qa_exact():
    m = audioqa.analyze(_wav(_sine(1000, 5.0, 0.1)))
    exp_rms = 20 * np.log10(0.1 / np.sqrt(2))
    ok = (abs(m["peak_dbfs"] - (-20.0)) < 0.1 and abs(m["rms_dbfs"] - exp_rms) < 0.1 and abs(m["duration_s"] - 5.0) < 0.01
          and m["lufs_integrated"] is not None and abs(m["lufs_integrated"] - (-23.0)) < 0.6 and m["true_peak_dbtp"] < -19.0)
    return ok, f"pico={m['peak_dbfs']} (esp. -20) rms={m['rms_dbfs']} (esp. {exp_rms:.2f}) LUFS={m['lufs_integrated']} (esp. ~-23) dBTP={m['true_peak_dbtp']}", []


@check("audio-qa", "controles negativos: recorte, silencio inicial, fase invertida, bucle con salto y ancho de banda bajo se detectan")
def _qa_negative():
    res = {}
    clipped = np.clip(_sine(500, 1.0, 2.0), -1, 1)
    r = audioqa.analyze(_wav(clipped), "sfx")
    res["recorte"] = (not r["checks"]["clipping"]["ok"]) and r["clipped_samples"] > 100
    padded = np.concatenate([np.zeros(SR), _sine(800, 0.5, 0.3)])
    r = audioqa.analyze(_wav(padded), "sfx")
    res["silencio_inicial"] = (not r["checks"]["silencio_inicial_s"]["ok"]) and abs(r["silence"]["lead"] - 1.0) < 0.05
    s = _sine(440, 3.0, 0.3)
    r = audioqa.analyze(_wav(np.stack([s, -s], 1)), "music")
    res["fase_invertida"] = (not r["checks"]["fase_estereo"]["ok"]) and r["stereo"]["phase_correlation"] < -0.99 and r["stereo"]["mono_cancel_db"] < -30
    r = audioqa.analyze(_wav(_sine(440.0, 0.9, 0.3, phase=1.0)[: int(0.9 * SR) - 37]), "ambient")
    res["bucle_con_salto"] = not r["checks"]["bucle_continuo"]["ok"]
    r = audioqa.analyze(_wav(sfx.wind_loop(3, loop=False)), "ambient")
    res["bucle_sin_fundido"] = not r["checks"]["bucle_continuo"]["ok"]
    rng = np.random.default_rng(1)
    sos = __import__("scipy.signal", fromlist=["butter"]).butter(8, 3000, "lowpass", fs=SR, output="sos")
    low = __import__("scipy.signal", fromlist=["sosfilt"]).sosfilt(sos, rng.standard_normal(5 * SR)) * 0.2
    r = audioqa.analyze(_wav(low), "music")
    res["ancho_de_banda"] = (not r["checks"]["ancho_de_banda_hz"]["ok"]) and r["spectral"]["bandwidth_hz"] < 9000
    quiet = _sine(300, 3.0, 0.002)
    r = audioqa.analyze(_wav(quiet), "voice")
    res["demasiado_bajo"] = not r["checks"]["lufs"]["ok"]
    return all(res.values()), "; ".join(f"{k}={'detectado' if v else 'NO detectado'}" for k, v in res.items()), []


@check("audio-qa", "espectrograma PNG: un tono de 1 kHz aparece en la fila de 1 kHz (eje de frecuencia correcto)")
def _qa_spectrogram():
    from PIL import Image
    wav = _wav(_sine(1000, 3.0, 0.3))
    out = ev("audio-qa") / "spectrogram_1khz.png"
    audioqa.spectrogram_png(wav, out, height=320, width=600)
    a = np.asarray(Image.open(out).convert("L")).astype(float)[:320, 46:]
    row = int(a.mean(axis=1).argmax())
    fmin, fmax = 40.0, SR / 2
    freq = fmin * (fmax / fmin) ** ((320 - 1 - row) / (320 - 1))
    return abs(freq - 1000) / 1000 < 0.06 and out.stat().st_size > 3000, f"fila más brillante = {freq:.0f} Hz (esperado 1000)", [out]


@check("sfx-procedural", "catálogo de 13 SFX/ambientes: determinista, cumple su perfil, espectros coherentes y bucles continuos")
def _sfx_catalog():
    d = Path(tempfile.mkdtemp(prefix="ksfx_"))
    rows, fails, specs = {}, [], []
    for name in sfx.CATALOG:
        p, cat = sfx.render(name, d / f"{name}.wav", seed=7)
        r = audioqa.analyze(p, cat)
        rows[name] = {"cat": cat, "dur": r["duration_s"], "peak": r["peak_dbfs"], "lufs": r["lufs_integrated"], "centroid": r["spectral"]["centroid_hz"], "ok": r["ok"]}
        if not r["ok"]:
            fails.append((name, [k for k, v in r["checks"].items() if not v["ok"]]))
        if name in ("coin", "explosion", "whoosh", "wind_loop"):
            specs.append(audioqa.spectrogram_png(p, d / f"{name}.png", width=420, height=200))
    det = np.array_equal(sfx.explosion(7), sfx.explosion(7)) and not np.array_equal(sfx.explosion(7), sfx.explosion(8))
    coherent = rows["explosion"]["centroid"] < 1500 < rows["coin"]["centroid"] and rows["click"]["centroid"] > 2500
    e = ev("sfx-procedural")
    sheet = imaging.contact_sheet(specs, e / "catalog_spectrograms.jpg", cols=2, thumb=520, labels=["coin", "explosion", "whoosh", "wind_loop"])
    (e / "catalog_report.json").write_text(json.dumps(rows, indent=1) + "\n")
    return (not fails) and det and coherent, f"{len(rows)} efectos; fallan={fails}; determinista={det}; espectros coherentes={coherent} (explosión {rows['explosion']['centroid']} Hz < moneda {rows['coin']['centroid']} Hz)", [sheet, e / "catalog_report.json"]


@check("music-procedural", "música procedural: 5 estilos cumplen el perfil music; determinista; en escala y en tempo (con controles negativos); bucle sin costura", quick=False)
def _music_procedural():
    import hashlib
    from . import music
    d = Path(tempfile.mkdtemp(prefix="kmus_"))
    rows, fails, specs = {}, [], []
    for style in music.STYLES:
        meta = music.write(style, d / f"{style}.wav", seed=3)
        x, sr = audioqa.load(d / f"{style}.wav")
        r = audioqa.analyze(d / f"{style}.wav", "music")
        frac = music.scale_fraction(x, sr, meta["scale_pitch_classes"])
        beat = music.beat_strength(x, sr, meta["bpm_effective"])
        exact = abs(meta["duration_s"] - meta["bars"] * 16 * round(60 / meta["bpm"] / 4 * SR) / SR) < 1e-3
        rows[style] = {"dur": r["duration_s"], "lufs": r["lufs_integrated"], "tp": r["true_peak_dbtp"], "scale_fraction": round(frac, 3),
                       "beat_ratio": float(beat["ratio"]), "qa_ok": r["ok"], "duration_exact": exact}
        if not (r["ok"] and frac >= 0.80 and beat["ratio"] >= 3.0 and exact):
            fails.append((style, [k for k, v in r["checks"].items() if not v["ok"]], round(frac, 2), float(beat["ratio"]), exact))
        if style in ("adventure", "battle"):
            specs.append(audioqa.spectrogram_png(d / f"{style}.wav", d / f"{style}.png", width=520, height=220))
    # determinismo: misma semilla -> mismos bytes; otra semilla -> otro audio
    h = lambda seed: hashlib.sha256(music.render("adventure", seed)[0].tobytes()).hexdigest()   # noqa: E731
    det = h(5) == h(5) and h(5) != h(6)
    # controles negativos musicales: subir un semitono saca el audio de la escala; declarar otro tempo rompe la periodicidad
    x, sr = audioqa.load(d / "adventure.wav")
    meta = json.loads((d / "adventure.music.json").read_text())
    from scipy.signal import resample_poly
    shifted = resample_poly(x, 1000, 1059, axis=0)       # remuestreo: sube ~1 semitono (2^(1/12) = 1.0595) y acelera
    frac_ctrl = music.scale_fraction(shifted, sr, meta["scale_pitch_classes"])
    beat_ctrl = music.beat_strength(x, sr, meta["bpm_effective"] * 1.2)   # x1.2 cae fuera de la rejilla de corcheas/semicorcheas (x1.37 o x0.83 coinciden con múltiplos y no sirven de control)
    ctrl_ok = frac_ctrl < 0.65 and beat_ctrl["ratio"] < 1.0
    # bucle: dos pasadas seguidas == el bucle repetido dos veces (error relativo < -40 dB); sin plegar la cola, no
    one, _ = music.render("calm", 2)
    two, _ = music.render("calm", 2, loops=2)
    n = len(one)
    err = lambda a, b: 10 * np.log10(((a - b) ** 2).sum() / ((b ** 2).sum() + 1e-12) + 1e-12)   # noqa: E731
    e_fold = err(np.concatenate([one, one]), two)
    cut, _ = music.render("calm", 2, fold=False)
    e_cut = err(np.concatenate([cut, cut]), two)
    seam_ok = e_fold < -40 and e_cut > -30
    e = ev("music-procedural")
    sheet = imaging.contact_sheet(specs, e / "music_spectrograms.jpg", cols=2, thumb=520, labels=["adventure", "battle"])
    (e / "music_report.json").write_text(json.dumps(rows, indent=1) + "\n")
    return (not fails) and det and ctrl_ok and seam_ok, (
        f"{len(rows)} estilos; fallan={fails}; determinista={det}; control tonal: en-escala {frac_ctrl:.2f} (< 0.65) y ritmo {float(beat_ctrl['ratio']):.2f} (< 1.0, tempo declarado x1.2) detectados={ctrl_ok}; "
        f"bucle: error de costura {e_fold:.1f} dB (< -40) frente a {e_cut:.1f} dB sin plegar (> -30) -> {seam_ok}"), [sheet, e / "music_report.json"]


# ----------------------------------------------------------------------------- voz
@check("voice-profiles", "perfiles de voz persistentes: todos validan contra el esquema; uno inválido se rechaza")
def _voice_profiles():
    import jsonschema
    from . import voice
    ids = voice.list_profiles()
    loaded = [voice.load_profile(i) for i in ids]
    bad1 = {**loaded[0]}
    bad1.pop("post")
    bad2 = {**loaded[0], "campo_inventado": 1}
    rejected = 0
    for b in (bad1, bad2):
        try:
            voice.validate_profile(b)
        except jsonschema.ValidationError:
            rejected += 1
    return len(ids) >= 3 and rejected == 2, f"{len(ids)} perfiles válidos ({', '.join(ids)}); perfiles inválidos rechazados={rejected}/2", []


@check("edge-tts", "síntesis real (red) con el perfil del narrador: QA de voz OK, LUFS -16 y ida y vuelta ASR (WER <= 0.2; texto ajeno >= 0.6)", quick=False)
def _edge_tts():
    from . import voice
    d = Path(tempfile.mkdtemp(prefix="kvoice_"))
    text = "Los pingüinos emperador viven en la Antártida. Cuando llega el invierno, caminan muchos kilómetros para reunirse."
    try:
        meta = voice.synthesize("narrador_es_py", text, d / "voz.wav", provider="edge-tts", asr=True)
    except voice.VoiceError as ex:
        if ex.unreachable:      # sin conexión (p. ej. entorno de nube con lista de hosts permitidos): se omite con el host a la vista; cualquier otro fallo sigue siendo fallo
            return None, f"omitido: sin conexión con {ex.unreachable} (el entorno no deja salir a ese host o no hay red). {str(ex)[:150]}", []
        raise
    e = ev("edge-tts")
    png = audioqa.spectrogram_png(d / "voz.wav", e / "narrador_spectrogram.png", width=700, height=240)
    (e / "narrador_meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
    from . import asr as asr_mod
    wrong = asr_mod.wer("El tren sale de la estación a las ocho de la mañana con destino a Buenos Aires", meta["asr"]["text"])  # control negativo: texto ajeno
    ok = (meta["provider"] == "edge-tts" and meta["qa_ok"] and meta["asr"]["wer"] <= 0.2 and wrong >= 0.6
          and abs(meta["lufs"] - (-16.0)) < 0.6 and meta["true_peak_dbtp"] <= -1.4)
    return ok, (f"proveedor={meta['provider']} dur={meta['duration_s']} s LUFS={meta['lufs']} (obj. -16) dBTP={meta['true_peak_dbtp']} QA={meta['qa_ok']} "
                f"WER={meta['asr']['wer']} ('{meta['asr']['text'][:60]}'); control negativo (texto ajeno) WER={wrong:.2f}"), [png, e / "narrador_meta.json"]


@check("edge-tts", "sin conexión se OMITE con el host a la vista, pero un fallo del servicio, de TLS o del código sigue siendo fallo (proxy local que rechaza con 403, puerto cerrado, certificado ajeno y error de código)", quick=True)
def _edge_tts_unreachable():
    import asyncio
    import http.server
    import threading
    import aiohttp
    from . import voice

    class Deny(http.server.BaseHTTPRequestHandler):                 # proxy que rechaza todo CONNECT, como la política de red de la nube
        def log_message(self, *a):
            pass

        def do_CONNECT(self):
            self.send_response(403, "Forbidden"); self.end_headers()

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Deny)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    saved = {k: os.environ.get(k) for k in ("WSS_PROXY", "wss_proxy", "NO_PROXY", "no_proxy")}
    got: dict = {}

    def via(proxy: str):
        """voz de edge-tts por un proxy dado. aiohttp busca el proxy del entorno por ESQUEMA: para wss:// solo mira WSS_PROXY (HTTPS_PROXY no se usa)."""
        for k in ("wss_proxy", "NO_PROXY", "no_proxy"):
            os.environ.pop(k, None)
        os.environ["WSS_PROXY"] = proxy
        try:
            voice.synth_edge("hola", {"edge_tts": {"voice": "es-PY-MarioNeural"}}, Path(tempfile.mkdtemp(prefix="kvoice_")) / "x.mp3", retries=1)
            return "no falló"
        except voice.VoiceError as ex:
            return ex.unreachable, ex.__cause__ and type(ex.__cause__).__name__ or str(ex).split(": ")[1][:40]
    try:
        # 1) camino completo de la voz con un proxy que rechaza (403) y con otro que no existe: tiene que quedar marcado «sin conexión» con el host
        got["proxy_403"] = via(f"http://127.0.0.1:{srv.server_address[1]}")
        got["proxy_cerrado"] = via("http://127.0.0.1:1")
    finally:
        srv.shutdown()
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    async def real(url):                                            # excepciones REALES de aiohttp, no inventadas
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as s:
                async with s.get(url):
                    return None
        except Exception as ex:  # noqa: BLE001
            return ex
    closed = asyncio.run(real("http://127.0.0.1:1/"))               # puerto cerrado → ClientConnectorError
    # 2) clasificación de cada tipo de fallo
    import ssl as _ssl
    cls = {
        "puerto_cerrado": (closed, True),
        "conexion_reseteada": (ConnectionResetError("reset"), True),
        "tiempo_agotado": (TimeoutError("lento"), True),
        "dns": (__import__("socket").gaierror(-2, "sin nombre"), True),
        "tls": (_ssl.SSLCertVerificationError("certificado ajeno"), False),
        "codigo": (RuntimeError("bug nuestro"), False),
        "valor": (ValueError("voz inexistente"), False),
    }
    wrong = {k: (type(e).__name__, voice.is_unreachable(e), want) for k, (e, want) in cls.items() if voice.is_unreachable(e) != want}
    # 3) un fallo que NO es de conexión dentro de synth_edge no se marca como «sin conexión»
    import edge_tts

    class Boom:
        def __init__(self, *a, **k):
            raise RuntimeError("bug nuestro")
    real_comm, edge_tts.Communicate = edge_tts.Communicate, Boom
    try:
        voice.synth_edge("hola", {"edge_tts": {"voice": "x"}}, Path(tempfile.mkdtemp(prefix="kvoice_")) / "x.mp3", retries=1)
        got["codigo"] = "no falló"
    except voice.VoiceError as ex:
        got["codigo"] = ex.unreachable
    finally:
        edge_tts.Communicate = real_comm
    ok = (isinstance(got.get("proxy_403"), tuple) and got["proxy_403"][0] == voice.EDGE_HOST and isinstance(got.get("proxy_cerrado"), tuple)
          and got["proxy_cerrado"][0] == voice.EDGE_HOST and got.get("codigo") is None and not wrong and closed is not None)
    return ok, (f"proxy que rechaza (403) → {got.get('proxy_403')}; proxy inexistente → {got.get('proxy_cerrado')}; error de código → unreachable={got.get('codigo')}; "
                f"clasificación mal={wrong or 'ninguna'}; puerto cerrado={type(closed).__name__}"), []


@check("elevenlabs", "cliente contra un servidor local simulado: forma de la petición, reintento 429, error 401 sin filtrar la clave", quick=True)
def _elevenlabs_mock():
    import http.server
    import threading
    from . import voice
    seen = {"calls": 0, "headers": None, "path": None, "body": None}
    wav = _wav(_sine(300, 1.0, 0.3), "mock.wav")
    audio = wav.read_bytes()

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            seen["calls"] += 1
            n = int(self.headers.get("content-length", 0))
            body = self.rfile.read(n)
            if self.headers.get("xi-api-key") == "bad-key":
                self.send_response(401); self.end_headers(); self.wfile.write(b'{"detail":"invalid api key bad-key"}'); return
            if seen["calls"] == 1:                                  # primer intento: límite de tasa
                self.send_response(429); self.send_header("retry-after", "0"); self.end_headers(); return
            seen.update(headers=dict(self.headers), path=self.path, body=json.loads(body))
            self.send_response(200); self.send_header("content-type", "audio/mpeg"); self.end_headers(); self.wfile.write(audio)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    old = {k: os.environ.get(k) for k in ("ELEVENLABS_API_KEY", "ELEVENLABS_BASE_URL")}
    os.environ["ELEVENLABS_BASE_URL"] = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        prof = voice.load_profile("narrador_es_py")
        prof["elevenlabs"]["voice_id"] = "VOZ_DE_PRUEBA"
        os.environ["ELEVENLABS_API_KEY"] = "clave-de-prueba-123"
        out = Path(tempfile.mkdtemp(prefix="kel_")) / "x.mp3"
        voice.synth_elevenlabs("Hola mundo", prof, out)
        shape_ok = (seen["calls"] == 2 and seen["path"].startswith("/v1/text-to-speech/VOZ_DE_PRUEBA?output_format=mp3_44100_128")
                    and seen["headers"].get("xi-api-key") == "clave-de-prueba-123" and seen["body"]["text"] == "Hola mundo"
                    and seen["body"]["model_id"] == "eleven_multilingual_v2" and "stability" in seen["body"]["voice_settings"] and out.stat().st_size > 1000)
        os.environ["ELEVENLABS_API_KEY"] = "bad-key"
        leaked, raised = False, False
        try:
            voice.synth_elevenlabs("Hola", prof, out)
        except voice.VoiceError as e:
            raised, leaked = True, "bad-key" in str(e)
        provider_auto = voice.pick_provider(prof)
        os.environ.pop("ELEVENLABS_API_KEY")
        provider_nokey = voice.pick_provider(prof)
    finally:
        srv.shutdown()
        for k, v in old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
    ok = shape_ok and raised and not leaked and provider_auto == "elevenlabs" and provider_nokey == "edge-tts"
    return ok, (f"petición correcta tras reintento 429={shape_ok}; 401 lanza VoiceError={raised} sin filtrar la clave={not leaked}; "
                f"proveedor con clave={provider_auto}, sin clave={provider_nokey} (SOLO servidor simulado)"), []


@check("elevenlabs", "API real de ElevenLabs (requiere ELEVENLABS_API_KEY y voice_id)", quick=False)
def _elevenlabs_real():
    from . import voice
    if not os.environ.get("ELEVENLABS_API_KEY"):
        return None, "OMITIDA: no hay ELEVENLABS_API_KEY en el entorno (la clave se pide con request_credential)", []
    vid = os.environ.get("ELEVENLABS_VOICE_ID")
    if not vid:
        return None, "OMITIDA: falta ELEVENLABS_VOICE_ID (voz de la cuenta a probar)", []
    prof = voice.load_profile("narrador_es_py")
    prof["elevenlabs"]["voice_id"] = vid
    voice.PROFILES_DIR  # perfil temporal en memoria: no se escribe la clave ni el voice_id en el repositorio
    out = Path(tempfile.mkdtemp(prefix="kel_")) / "real.mp3"
    voice.synth_elevenlabs("Hola, esta es una prueba del motor.", prof, out)
    m = audioqa.analyze(out, "voice")
    return out.stat().st_size > 2000 and m["duration_s"] > 0.8, f"audio real {m['duration_s']} s, LUFS {m['lufs_integrated']}", []


# ----------------------------------------------------------------------------- plantilla de audio de Godot
AUDIO_TPL = None


def _audio_project() -> Path:
    from . import env as _env
    d = Path(tempfile.mkdtemp(prefix="kgodotaudio_")) / "audio"
    import shutil
    shutil.copytree(_env.ENGINE / "project-templates" / "audio", d, ignore=shutil.ignore_patterns(".godot", "reports", "addons", "override.cfg"))
    return d


def _make_assets(dest: Path) -> None:
    from scipy import signal
    dest.mkdir(parents=True, exist_ok=True)
    t = np.arange(int(8.0 * SR)) / SR
    pad = 0.30 * np.sin(2 * np.pi * 220.0 * t)                                 # cama de música: tono puro de 220 Hz (8 s = 1760 ciclos exactos, bucle sin salto)
    rng = np.random.default_rng(5)
    tv = np.arange(int(3.0 * SR)) / SR
    sos = signal.butter(8, [1000, 4000], "bandpass", fs=SR, output="sos")      # sin energía cerca de 220 Hz: la medición de la música queda limpia
    voice = signal.sosfilt(sos, rng.standard_normal(len(tv))) * (0.5 + 0.5 * np.sin(2 * np.pi * 4 * tv)) ** 2   # "voz": ruido 1-4 kHz con sílabas a 4 Hz
    voice = voice / np.abs(voice).max() * 0.6
    sfx.write_wav(pad.astype(np.float32), dest / "pad.wav")
    sfx.write_wav(voice.astype(np.float32), dest / "voice.wav")
    sfx.write_wav(sfx.coin(), dest / "coin.wav")


def _band_db(x: np.ndarray, sr: int, f0: float, t0: float, t1: float) -> float:
    seg = x[int(t0 * sr):int(t1 * sr)] * np.hanning(int(t1 * sr) - int(t0 * sr))
    spec = np.abs(np.fft.rfft(seg)) / len(seg)           # normalizado por la longitud de la ventana (ventanas de distinta duración son comparables)
    k = int(round(f0 * len(seg) / sr))
    return float(20 * np.log10(spec[k - 2:k + 3].max() + 1e-12))


@check("godot-audio", "plantilla de audio: 5 pruebas GdUnit4 (buses, envíos, limitador, sidechain, API) + ducking medido grabando con Movie Maker", quick=False)
def _godot_audio():
    from . import godot
    proj = _audio_project()
    r = godot.run_tests(proj, "res://test", render=False)
    suite_ok = r["ok"] and r["tests"] == 5 and r["failures"] == 0 and r["errors"] == 0
    assets = proj.parent / "assets"
    _make_assets(assets)
    rec = {}
    for duck in (1, 0):
        out = Path(tempfile.mkdtemp(prefix=f"kduck{duck}_"))
        info = godot.capture_frames(proj, out, frames=240, fps=30, scene="res://ducking_test.tscn", size="320x180",
                                    user_args=[f"--duck={duck}", f"--dir={assets}"])
        w = out / "frame.wav"
        if not (info["ok"] and w.exists()):
            return False, f"no se grabó el audio (duck={duck}): {info.get('log', '')[-200:]}", []
        rec[duck] = audioqa.load(w)
    (xa, sra), (xb, srb) = rec[1], rec[0]
    ma, mb = xa.mean(axis=1), xb.mean(axis=1)
    win_music, win_voice = (0.6, 1.9), (2.6, 4.6)
    a_drop = _band_db(ma, sra, 220.0, *win_voice) - _band_db(ma, sra, 220.0, *win_music)
    b_drop = _band_db(mb, srb, 220.0, *win_voice) - _band_db(mb, srb, 220.0, *win_music)
    # sonido de la moneda a los 6.0 s: primer instante con energía clara después de 5.5 s
    from scipy import signal as _sg
    hp = _sg.sosfilt(_sg.butter(4, 900, "highpass", fs=sra, output="sos"), ma)      # quita la cama de 220 Hz para ver solo la moneda
    env_a = np.abs(hp[int(5.5 * sra):])
    onset = 5.5 + float(np.argmax(env_a > 0.02)) / sra if (env_a > 0.02).any() else -1.0
    ok = suite_ok and a_drop < -4.0 and abs(b_drop) < 1.5 and 5.9 <= onset <= 6.15 and (a_drop - b_drop) < -4.0
    return ok, (f"GdUnit4 {r['tests']} pruebas ok={suite_ok}; nivel de la música al hablar la voz: con sidechain {a_drop:+.1f} dB, "
                f"sin sidechain {b_drop:+.1f} dB; moneda a los {onset:.3f} s (esperado 6.0)"), []
