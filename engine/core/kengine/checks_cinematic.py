"""Comprobaciones de la cadena cinematográfica «tiempo detenido» (plantilla engine/project-templates/timestop).

Cubren lo que SÍ se puede medir sin escuchar ni «opinar»: que los scripts compilan, que la línea de tiempo hace lo que dice
(se mueve antes de T_STOP, queda congelada exactamente después, la cámara orbita, el estallido nace al final, hay fundido),
que la toma fija no está en blanco y depende de los personajes (control negativo: ocultarlos cambia la imagen), que el clip
grabado con Movie Maker tiene el desfase de fotogramas esperado, y que la pista sonora procedural es determinista, no recorta
y su pico máximo cae en el instante del impacto (control negativo: desplazada 0,5 s deja de cumplirlo).
Lo estético (que el cuadro «se vea bien») NO se verifica aquí: se juzga mirando las imágenes (ver engine/QA/evidence/engine-t1/)."""
from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from . import audioqa, env, godot, imaging, manifest
from .registry import check, ev, tmp_copy

TOOL = "timestop-cinematic"
TPL = env.ENGINE / "project-templates" / "timestop"
T_STOP = 3.2


def _meta():
    manifest.set_tool(TOOL, role="Cinemática estilizada (Blender→GLB→Godot): personajes con rig, escena «tiempo detenido», cámara, FX, clip y pista sonora procedural",
                      decision="build", license="propia (código); sin modelos ni muestras de terceros",
                      notes="Render por software (lavapipe): números de esta VM, no requisitos. Las pruebas miden estructura/tiempo/determinismo; "
                            "la calidad artística se juzga mirando evidencia (engine/QA/evidence/engine-t1/).")


def _timeline() -> dict:
    r = env.run([env.GODOT, "--headless", "--path", str(TPL), "--script", "res://check_timeline.gd"], timeout=300)
    line = next((ln for ln in (r.stdout + r.stderr).splitlines() if ln.startswith("T1CHECK ")), None)
    if line is None:
        raise RuntimeError("check_timeline.gd no imprimió T1CHECK: " + env.clean(r.stdout + r.stderr)[-600:])
    return json.loads(line[len("T1CHECK "):])


def _snaps(d: dict) -> dict:
    return {k: v for k, v in d.items() if k.startswith("t=")}


def _by_t(d: dict, t: float, first: bool = True) -> dict:
    ks = [k for k in _snaps(d) if float(k[2:].split("#")[0]) == t]
    return d[ks[0] if first else ks[-1]]


def _dist(a, b) -> float:
    return float(np.linalg.norm(np.asarray(a, dtype=float) - np.asarray(b, dtype=float)))


@check(TOOL, "scripts GDScript de la plantilla compilan (host, escena, comprobación); un script roto SÍ falla (control negativo)")
def _parse():
    bad = []
    for s in ("res://timestop.gd", "res://t1_scene.gd", "res://check_timeline.gd"):
        ok, out = godot.check_script(TPL, s)
        if not ok:
            bad.append((s, out[-200:]))
    d = tmp_copy(TPL)
    (d / "roto.gd").write_text("extends Node\nfunc _ready() -> void:\n\tvar x := = 3\n\tprint(x\n")
    ok_bad, _ = godot.check_script(d, "res://roto.gd")
    shutil.rmtree(d.parent, ignore_errors=True)
    _meta()
    return (not bad) and (not ok_bad), f"errores={bad}; script roto detectado como fallo={not ok_bad}", []


@check(TOOL, "línea de tiempo (headless): se mueve antes de T_STOP, congelación exacta después, cámara en órbita, estallido al final, fundido")
def _timeline_check():
    d = _timeline()
    out = ev(TOOL) / "timeline_snapshots.json"
    out.write_text(json.dumps(d, indent=1) + "\n")
    c = d["consts"]
    t10, t10b, t20, t26, t30, t32, t34, t60, t75, t86 = (_by_t(d, 1.0), _by_t(d, 1.0, False), _by_t(d, 2.0), _by_t(d, 2.6), _by_t(d, 3.0),
                                                           _by_t(d, 3.2), _by_t(d, 3.4), _by_t(d, 6.0), _by_t(d, 7.5), _by_t(d, 8.6))
    chars = ("hero", "brute", "rusher", "drone")
    moved = {k: round(_dist(t10[k][3:], t20[k][3:]), 3) for k in chars}                       # posición de la raíz entre 1 s y 2 s
    hand_moved = round(_dist(t10["hero"][:3], t20["hero"][:3]), 3)                              # mano del héroe (pose del esqueleto)
    still = {k: max(_dist(t32[k], s[k]) for s in (t34, t60, t75, t86)) for k in chars}          # tras la detención nada se mueve
    cam_before = _dist(_by_t(d, 0.0)["cam"], t32["cam"])
    cam_after = _dist(t34["cam"], t60["cam"])
    control_same = max(_dist(t10[k], t10b[k]) for k in chars)                                   # mismo instante -> idéntico (el medidor distingue)
    rain = [_by_t(d, t)["rain_clock"] for t in (0.0, 1.0, 2.0, 3.0, 3.2, 3.4, 6.0, 8.6)]
    ok = (abs(c["T_STOP"] - T_STOP) < 1e-6 and d["ok_build"]
          and all(v > 0.1 for v in moved.values()) and hand_moved > 0.3
          and all(v < 1e-5 for v in still.values()) and control_same < 1e-9
          and cam_before > 1.0 and cam_after > 1.5
          and rain == [0.0, 1.0, 2.0, 3.0, 3.2, 3.2, 3.2, 3.2]
          and not t26["sparks_visible"] and t26["shards_visible"] == 0 and t30["sparks_visible"] and t30["shards_visible"] > 10
          and t32["flash"] > 0.5 > t34["flash"] > 0.0 and t60["flash"] < 0.01
          and t75["fade"] == 0.0 and t86["fade"] == 1.0 and t30["trail_progress"] < 1.0 and t32["trail_progress"] == 1.0)
    note = (f"raíces movidas 1→2 s={moved}; mano héroe={hand_moved} m; congelación tras T_STOP (máx. desvío)={ {k: float(f'{v:.2g}') for k, v in still.items()} }; "
            f"cámara: dolly previo={cam_before:.2f} m, órbita={cam_after:.2f} m; control mismo-instante={control_same}; reloj de lluvia={rain}; "
            f"chispas ocultas a 2,6 s y visibles a 3,0 s; destello {t32['flash']:.2f}→{t34['flash']:.3f}→{t60['flash']:.0e}; fundido 7,5 s={t75['fade']}, 8,6 s={t86['fade']}")
    return ok, note, [out]


def _still(out_png: Path, t: str, extra=(), size="640x360", warm: int = 4) -> bool:
    with tempfile.TemporaryDirectory() as td:
        h = int(size.split("x")[1])
        info = godot.capture_frames(TPL, td, frames=warm + 1, fps=30, size=size, driver="vulkan",
                                    user_args=["--mode=scene", f"--views=", f"--warm={warm}", f"--height={h}", f"--t={t}", "--rain=300", *extra], timeout=600)
        pngs = sorted(Path(td).glob("frame*.png"))
        if len(pngs) < warm + 1:
            return False
        shutil.copy(pngs[warm - 1], out_png)
    return True


def _hue_fraction(path, lo: float, hi: float, smin: float = 0.4, vmin: float = 0.5) -> float:
    """Fracción de píxeles con matiz en [lo, hi] grados, saturación ≥ smin y valor ≥ vmin (HSV; más robusto que umbrales RGB bajo tonemapping)."""
    a = np.asarray(imaging.load(path)).astype(np.float32) / 255
    mx, mn = a.max(2), a.min(2)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    return float(((h >= lo) & (h <= hi) & (sat >= smin) & (mx >= vmin)).mean())


@check(TOOL, "toma fija 640×360 (Vulkan por software): no está en blanco, es determinista y depende de los personajes (control: ocultos → cambia)", quick=False)
def _still_check():
    e = ev(TOOL)
    a, b, c = e / "still_a.png", e / "still_b.png", e / "still_sin_personajes.png"
    if not (_still(a, "stop") and _still(b, "stop") and _still(c, "stop", extra=["--hide=hero,brute,rusher,drone"])):
        return False, "falló el render de alguna toma", []
    st = imaging.stats(a)
    rep = imaging.changed_fraction(a, b)
    hidden = imaging.changed_fraction(a, c)
    pink = _hue_fraction(a, 300, 340, 0.4, 0.6)       # neón rosa del cartel
    cyan = _hue_fraction(a, 170, 200, 0.4, 0.6)       # neón cian, estela, núcleo del bruto, iris
    orange = _hue_fraction(a, 15, 48, 0.55, 0.55)     # bufanda y ventanales cálidos
    ok = (st["std"] > 25 and 20 < sum(st["mean"]) / 3 < 190 and st["unique_colors"] > 5000 and rep < 0.002 and 0.04 < hidden < 0.6
          and pink > 0.002 and cyan > 0.003 and orange > 0.005)
    sheet = imaging.contact_sheet([a, c], e / "still_vs_sin_personajes.jpg", cols=2, thumb=640, labels=["con personajes", "control: personajes ocultos"])
    return ok, (f"std={st['std']} media={st['mean']} colores únicos={st['unique_colors']}; repetición cambia {rep:.4f} (<0.002); personajes ocultos cambia {hidden:.3f} (0.04–0.6); "
                f"rosa={pink:.4f} cian={cyan:.4f} naranja={orange:.4f}"), [sheet]


@check(TOOL, "clip Movie Maker: el fotograma k equivale a la toma fija en t=(k−warm+1)/fps (desfase verificado; control: otro instante no coincide)", quick=False)
def _clip_offset():
    e = ev(TOOL)
    warm, fps, size = 4, 30, "480x270"
    with tempfile.TemporaryDirectory() as td:
        info = godot.capture_frames(TPL, td, frames=warm + 7, fps=fps, size=size, driver="vulkan",
                                    user_args=["--mode=scene", "--clip=1", f"--warm={warm}", f"--fps={fps}", "--height=270", "--rain=300"], timeout=600)
        pngs = sorted(Path(td).glob("frame*.png"))
        if len(pngs) < warm + 7:
            return False, "faltan fotogramas del clip", []
        sel = {k: np.asarray(Image.open(pngs[warm - 1 + k]).convert("RGB")).astype(float) for k in (0, 3, 6)}
        shutil.copy(pngs[warm - 1 + 6], e / "clip_frame_k6.png")
    refs = {}
    for k in (0, 3, 6):
        p = e / f"still_t{k}.png"
        if not _still(p, f"{k / fps:.7f}", size=size, warm=4):
            return False, f"falló la toma fija de referencia t={k}/{fps}", []
        refs[k] = np.asarray(Image.open(p).convert("RGB")).astype(float)
    d = {k: round(float(np.abs(sel[k] - refs[k]).mean()), 2) for k in (0, 3, 6)}                  # coincidencias esperadas
    ctl = round(float(np.abs(sel[6] - refs[0]).mean()), 2)                                          # control: fotograma 6 contra t=0
    ok = all(v < 1.5 for v in d.values()) and ctl > 2.0 * max(d.values())
    return ok, f"diferencia media (0–255) fotograma k vs toma fija en t=k/{fps}: {d} (<1.5); control fotograma 6 vs t=0: {ctl} (> 2× la mayor coincidencia)", [e / "clip_frame_k6.png"]


def _onsets(power: np.ndarray, sr: int, t_min: float = 0.3, t_max: float = 8.0, top: int = 6) -> list[tuple[float, float]]:
    """Mayores subidas de energía: nivel en tramos de 10 ms (dB de potencia) menos el de 20 ms antes. `power` = potencia instantánea (x²).
    Devuelve [(t, dB)] ordenadas de mayor a menor, separadas ≥ 0,1 s."""
    hop = int(0.01 * sr)
    n = len(power) // hop
    lev = np.array([10 * np.log10(power[i * hop:(i + 1) * hop].mean() + 1e-12) for i in range(n)])
    ts = (np.arange(n) + 0.5) * 0.01
    jump = np.array([lev[i] - lev[max(i - 2, 0)] for i in range(n)])
    order = np.argsort(np.where((ts > t_min) & (ts < t_max), jump, -1e9))[::-1]
    out: list[tuple[float, float]] = []
    for i in order:
        if all(abs(ts[i] - t) > 0.1 for t, _ in out):
            out.append((float(ts[i]), float(jump[i])))
        if len(out) >= top:
            break
    return out


def _loudest_window(power: np.ndarray, sr: int, win_s: float = 0.1) -> float:
    """Inicio (s) de la ventana de `win_s` con más potencia (`power` = x²)."""
    w = int(win_s * sr)
    c = np.concatenate([[0.0], np.cumsum(power.astype(np.float64))])
    pw = (c[w:] - c[:-w]) / w
    return float(int(np.argmax(pw)) / sr)


@check(TOOL, "pista sonora procedural: determinista, estéreo 44,1 kHz de 8,6 s, sin recorte, la mayor subida de energía cae en el impacto (control: desplazada 0,5 s falla)")
def _soundtrack():
    import soundfile as sf
    d = Path(tempfile.mkdtemp(prefix="ksnd_"))
    py = env.VENV / "bin" / "python"
    outs = []
    for i in (1, 2):
        r = env.run([str(py), str(TPL / "make_soundtrack.py"), str(d / f"a{i}.wav")], timeout=300)
        if r.returncode != 0:
            return False, "make_soundtrack.py falló: " + env.clean(r.stdout + r.stderr)[-300:], []
        outs.append(d / f"a{i}.wav")
    same = hashlib.sha256(outs[0].read_bytes()).hexdigest() == hashlib.sha256(outs[1].read_bytes()).hexdigest()
    m = audioqa.analyze(outs[0])
    x, sr = sf.read(str(outs[0]))
    pw = (x ** 2).mean(axis=1)                                   # potencia media de los dos canales
    ons = _onsets(pw, sr)
    t_on, j_on = ons[0]
    j_second = ons[1][1] if len(ons) > 1 else 0.0
    t_loud = _loudest_window(pw, sr)
    shifted = np.roll(pw, int(0.5 * sr))
    t_on_ctl = _onsets(shifted, sr, t_min=0.8)[0][0]            # control: la misma pista corrida 0,5 s
    t_loud_ctl = _loudest_window(shifted, sr)
    mono = x.mean(axis=1)
    head = 20 * np.log10(np.sqrt((mono[: int(0.02 * sr)] ** 2).mean()) + 1e-12)
    tail = 20 * np.log10(np.sqrt((mono[-int(0.1 * sr):] ** 2).mean()) + 1e-12)
    e = ev(TOOL)
    audioqa.spectrogram_png(outs[0], e / "soundtrack_spectrogram.png", width=1000, height=300)
    (e / "soundtrack_qa.json").write_text(json.dumps({**m, "onsets_db_per_20ms": [[round(t, 2), round(j, 1)] for t, j in ons], "loudest_100ms_window_start_s": round(t_loud, 2)}, indent=1) + "\n")
    sync = abs(t_on - T_STOP) <= 0.03 and j_on - j_second >= 3.0 and T_STOP - 0.05 <= t_loud <= T_STOP + 0.4
    sync_ctl = abs(t_on_ctl - T_STOP) <= 0.03 or T_STOP - 0.05 <= t_loud_ctl <= T_STOP + 0.4     # debe ser falso para la pista desplazada
    ok = (same and abs(m["duration_s"] - 8.6) < 0.01 and m["channels"] == 2 and m["sample_rate"] == 44100 and m["clipped_samples"] == 0
          and m["true_peak_dbtp"] <= -1.0 and -20 <= m["lufs_integrated"] <= -15 and sync and not sync_ctl and head < -45 and tail < -45)
    return ok, (f"determinista={same}; {m['duration_s']} s, {m['channels']} canales, {m['sample_rate']} Hz; pico real {m['true_peak_dbtp']} dBTP; {m['lufs_integrated']} LUFS; "
                f"recortes={m['clipped_samples']}; mayor subida de energía: +{j_on:.1f} dB en t={t_on:.2f} s (impacto={T_STOP}), la siguiente +{j_second:.1f} dB; "
                f"ventana de 100 ms más fuerte desde {t_loud:.2f} s; control desplazada 0,5 s → subida en {t_on_ctl:.2f} s / ventana {t_loud_ctl:.2f} s (debe incumplir); "
                f"inicio={head:.0f} dBFS, final={tail:.0f} dBFS"), [e / "soundtrack_spectrogram.png", e / "soundtrack_qa.json"]


def _gray_frames(mp4: Path, w: int = 240, h: int = 135) -> np.ndarray:
    """Decodifica un vídeo a cuadros en gris reducidos (N, h, w) float32 con ffmpeg."""
    import subprocess
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", f"scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"], capture_output=True, timeout=600)
    return np.frombuffer(r.stdout, dtype=np.uint8).reshape(-1, h, w).astype(np.float32)


def _repeated(frames: np.ndarray, thr: float = 0.05) -> list[int]:
    """Índices de cuadros prácticamente idénticos al anterior (tirones por cuadros duplicados). En esta cinemática siempre se mueve algo:
    la cámara, el grano o la lluvia; un cuadro repetido delata un error de tiempos en la codificación."""
    return [i for i in range(1, len(frames)) if float(np.abs(frames[i] - frames[i - 1]).mean()) < thr]


def _detector_control(frames: np.ndarray) -> tuple[bool, str]:
    """Control negativo: un clip al que se le duplica un cuadro cada 6 (el defecto real del demuxer concat) DEBE ser detectado; el original, no."""
    ctrl = np.stack([frames[i - (1 if i % 6 == 2 else 0)] for i in range(len(frames))])
    clean, dirty = _repeated(frames), _repeated(ctrl)
    return (not clean) and len(dirty) >= len(frames) // 6 - 2, f"limpio={len(clean)} repetidos; con duplicado cada 6 → {len(dirty)} detectados"


@check(TOOL, "pipeline de grabación (record_clip.py) a 320×180: sin cuadros duplicados ni perdidos, 16 cuadros, BT.709, audio; el demuxer «concat» antiguo SÍ falla (control)", quick=False)
def _record_pipeline():
    import subprocess
    e = ev(TOOL)
    d = Path(tempfile.mkdtemp(prefix="kclip_"))
    wav = d / "silencio.wav"
    import soundfile as sf
    sf.write(str(wav), np.zeros((int(1.0 * 44100), 2), dtype=np.float32), 44100)
    out = d / "mini.mp4"
    py = env.VENV / "bin" / "python"
    r = env.run([str(py), str(TPL / "record_clip.py"), str(out), "--size", "320x180", "--fps", "30", "--seconds", "1.0", "--warm", "4", "--audio", str(wav), "--rain=200"], timeout=900)
    if r.returncode != 0 or not out.exists():
        return False, "record_clip.py falló: " + env.clean(r.stdout + r.stderr)[-300:], []
    pr = env.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries", "stream=codec_type,nb_read_frames,color_space,color_primaries,color_transfer,color_range,r_frame_rate",
                  "-of", "json", str(out)], timeout=60)
    st = {s["codec_type"]: s for s in json.loads(pr.stdout)["streams"]}
    v = st["video"]
    fr = _gray_frames(out, 160, 90)
    rep = _repeated(fr)
    # control: reconstruir el MISMO clip con el demuxer concat + fps (el método viejo) → debe producir cuadros repetidos
    work = out.with_name(out.stem + "_frames")
    pngs = sorted(work.glob("frame*.png"))[3:3 + 31]
    lst = d / "list.txt"
    lst.write_text("".join(f"file '{p}'\nduration 0.033333\n" for p in pngs))
    old = d / "viejo.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "18", str(old)], capture_output=True)
    fr_old = _gray_frames(old, 160, 90) if old.exists() else np.zeros((0, 90, 160), np.float32)
    rep_old = _repeated(fr_old)
    shutil.copy(pngs[len(pngs) // 2], e / "pipeline_frame_ejemplo.png")
    ok = (r.returncode == 0 and len(fr) == 31 and not rep and v["nb_read_frames"] == "31" and v["color_space"] == "bt709" and v["color_primaries"] == "bt709"
          and v["color_transfer"] == "bt709" and v["color_range"] == "tv" and v["r_frame_rate"] == "30/1" and "audio" in st and len(rep_old) >= 3)
    shutil.rmtree(d, ignore_errors=True)
    return ok, (f"cuadros={len(fr)} (esperados 31), repetidos={rep}, etiquetas={v['color_space']}/{v['color_primaries']}/{v['color_transfer']}/{v['color_range']}, audio={'audio' in st}; "
                f"control con demuxer concat: cuadros repetidos={rep_old} (debe haber ≥3)"), [e / "pipeline_frame_ejemplo.png"]


@check(TOOL, "entregable de vídeo (si existe en demo/timestop/): 1080p30, 8,6 s, BT.709, con audio, sin cuadros duplicados, empieza con imagen y termina en negro", quick=False)
def _video():
    mp4 = env.REPO / "demo" / "timestop" / "timestop_clip.mp4"
    if not mp4.exists():
        return None, "no hay clip en demo/timestop/ (se omite)", []
    import subprocess
    pr = env.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                  "stream=codec_type,codec_name,width,height,r_frame_rate,nb_read_frames,duration,color_space,color_primaries,color_transfer,color_range",
                  "-of", "json", str(mp4)], timeout=120)
    st = {s["codec_type"]: s for s in json.loads(pr.stdout)["streams"]}
    v, a = st.get("video", {}), st.get("audio")
    fr = _gray_frames(mp4)
    rep = _repeated(fr)
    ctrl_ok, ctrl_note = _detector_control(fr)

    l0, lmid, lend = float(fr[0].mean()), float(fr[len(fr) // 2].mean()), float(fr[-1].mean())
    dec = env.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-f", "null", "-"], timeout=600)
    size_mb = mp4.stat().st_size / 1e6
    ok = (v.get("codec_name") == "h264" and (v["width"], v["height"]) == (1920, 1080) and v["r_frame_rate"] == "30/1" and int(v["nb_read_frames"]) == 259
          and v.get("color_space") == "bt709" and v.get("color_range") == "tv" and a is not None and a["codec_name"] == "aac"
          and not rep and ctrl_ok and l0 > 20 and lmid > 20 and lend < 3 and dec.returncode == 0 and not dec.stderr.strip() and size_mb < 25)
    return ok, (f"{v.get('codec_name')} {v.get('width')}×{v.get('height')} @ {v.get('r_frame_rate')}, {v.get('nb_read_frames')} cuadros, {v.get('color_space')}/{v.get('color_range')}, "
                f"audio={a['codec_name'] if a else None}, {size_mb:.1f} MB; cuadros repetidos={rep}; control del detector: {ctrl_note}; "
                f"luminancia inicio={l0:.0f} medio={lmid:.0f} final={lend:.0f}; decodifica sin errores={dec.returncode == 0 and not dec.stderr.strip()}"), []
