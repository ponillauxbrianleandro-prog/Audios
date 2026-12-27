"""Análisis EN MEMORIA de imágenes y videos de la red.

Nada se escribe a disco: los bytes llegan al proceso, se decodifican con límites (píxeles, bytes) y se descartan. De cada referencia
solo se conservan rasgos derivados (paleta, luz, línea, textura, composición…) y su procedencia (URL, autor, licencia). Para el video,
ffmpeg lee un archivo anónimo en RAM (memfd) y devuelve fotogramas por una tubería; en sistemas sin memfd lee por stdin."""
from __future__ import annotations

import json
import os
import shutil
import subprocess

import numpy as np

from ..core import jsonio
from ..evaluation import metrics
from ..vision import describe
from ..vision.imageio import ImageError
from .http import FetchError, Polite

MAX_IMAGE_BYTES = 16 * 1024 * 1024
MAX_VIDEO_BYTES = 64 * 1024 * 1024
LIMITS = ["Se analizó un número limitado de fotogramas/píxeles: son rasgos medidos sobre una muestra, no el original.",
          "El «estilo» propuesto es una clasificación por reglas (estimada), no una verdad artística."]


def compact(d: dict) -> dict:
    """De la descripción completa deja solo los rasgos derivados que Kernel conserva de una referencia en línea (sin píxeles)."""
    pick = lambda src, keys: {k: src.get(k) for k in keys}                                  # noqa: E731
    tex = d["texture"]
    return {
        "size": [d["image"]["width"], d["image"]["height"]],
        "content_sha256": d["image"]["content_sha256"],
        "palette": [{"hex": c["hex"], "weight": round(float(c["weight"]), 3)} for c in d["palette"]["colors"][:8]],
        "palette_summary": d["palette"]["summary"],
        "subject": pick(d["subject"], ("found", "confidence", "area_frac")),
        "lighting": pick(d["lighting"], ("available", "azimuth_deg", "azimuth_coherence", "contrast", "softness", "tonal_bands", "shading_style")),
        "lines": pick(d["lines"], ("outlined", "outline_coverage", "outline_thickness_rel", "inner_line_density", "edge_hardness")),
        "texture": {**pick(tex, ("grain", "flat_fraction", "edge_hardness", "orientation_coherence", "orientation_entropy", "dominant_stroke_deg")),
                    "scale_spectrum": tex.get("scale_spectrum")},
        "pixel_art": pick(d["pixel_art"], ("is_pixel_art", "cell_size", "native_resolution")),
        "composition": pick(d["composition"], ("aspect", "centered", "negative_space", "subject_scale")),
        "style_guess": {"label": d["style_guess"]["label"], "scores": d["style_guess"]["scores"], "kind": "estimated"},
        "kind": "measured+estimated",
    }


def analyze_bytes(data: bytes, *, source: dict | None = None, max_side: int = 384, full: bool = False) -> dict:
    """-> {'source': procedencia, 'features': rasgos derivados[, 'description': completa], 'bytes': n, 'stored': False}."""
    d = describe.describe(data, max_side=max_side)
    out = {"source": dict(source or {}), "features": compact(d), "bytes": len(data), "stored": False, "limits": LIMITS}
    if full:
        out["description"] = d
    return json.loads(jsonio.dumps(out))                                                   # solo JSON plano (sin tipos de NumPy)


def analyze_image_url(client: Polite, url: str, *, source: dict | None = None, compact: bool = True, max_bytes: int = MAX_IMAGE_BYTES, max_side: int = 384) -> dict:
    r = client.get(url, accept=("image/*",), max_bytes=max_bytes)
    try:
        return analyze_bytes(r.body, source={**(source or {}), "url": url, "content_type": r.content_type}, max_side=max_side, full=not compact)
    except ImageError as e:
        raise FetchError("content_type", f"no es una imagen utilizable: {e}") from None


# ---------------------------------------------------------------------------------------------------------- video
def _bin(name):
    p = shutil.which(name)
    if p is None:
        eng = f"/opt/kernel-engine/bin/{name}"
        p = eng if os.path.exists(eng) else None
    return p


def _open_input(data: bytes):
    """-> (ruta para ffmpeg, fds a heredar, cierre, stdin). memfd si existe (archivo anónimo en RAM, con búsqueda); si no, stdin."""
    if hasattr(os, "memfd_create"):
        fd = os.memfd_create("kernel-video", 0)
        mv, off = memoryview(data), 0
        while off < len(data):
            off += os.write(fd, mv[off:off + (1 << 20)])
        return f"/dev/fd/{fd}", (fd,), (lambda: os.close(fd)), None
    return "pipe:0", (), (lambda: None), data


def probe_video(data: bytes, timeout=60) -> dict:
    ffprobe = _bin("ffprobe")
    if not ffprobe:
        raise FetchError("content_type", "ffprobe no está disponible")
    path, fds, close, stdin = _open_input(data)
    try:
        p = subprocess.run([ffprobe, "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path], input=stdin, capture_output=True,
                           timeout=timeout, pass_fds=fds)
    finally:
        close()
    if p.returncode != 0:
        raise FetchError("content_type", "no es un video que ffprobe pueda leer")
    j = json.loads(p.stdout or b"{}")
    vs = [s for s in j.get("streams", []) if s.get("codec_type") == "video"]
    if not vs:
        raise FetchError("content_type", "el archivo no tiene pista de video")
    v = vs[0]
    dur = float(v.get("duration") or j.get("format", {}).get("duration") or 0)
    num, _, den = (v.get("avg_frame_rate") or "0/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    return {"width": int(v["width"]), "height": int(v["height"]), "duration_s": dur, "fps": fps, "codec": v.get("codec_name"),
            "has_audio": any(s.get("codec_type") == "audio" for s in j.get("streams", []))}


def video_frames(data: bytes, n_frames: int = 6, side: int = 320, timeout=120):
    """Fotogramas repartidos en el tiempo, como arreglos RGB uint8, sin tocar el disco."""
    ffmpeg = _bin("ffmpeg")
    if not ffmpeg:
        raise FetchError("content_type", "ffmpeg no está disponible")
    info = probe_video(data)
    w, h = info["width"], info["height"]
    k = side / max(w, h)
    ow, oh = max(2, int(round(w * min(1.0, k)))), max(2, int(round(h * min(1.0, k))))
    dur = info["duration_s"]
    vf = f"fps={n_frames / dur:.6f}," if dur > 0 else ""
    path, fds, close, stdin = _open_input(data)
    try:
        p = subprocess.run([ffmpeg, "-v", "error", "-i", path, "-vf", f"{vf}scale={ow}:{oh}:flags=area", "-frames:v", str(n_frames), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           input=stdin, capture_output=True, timeout=timeout, pass_fds=fds)
    finally:
        close()
    fsz = ow * oh * 3
    n = len(p.stdout) // fsz
    if p.returncode != 0 or n == 0:
        raise FetchError("content_type", "no se pudieron decodificar fotogramas del video")
    return info, [np.frombuffer(p.stdout[i * fsz:(i + 1) * fsz], np.uint8).reshape(oh, ow, 3) for i in range(n)]


def analyze_video_bytes(data: bytes, *, n_frames: int = 6, side: int = 320, source: dict | None = None) -> dict:
    info, frames = video_frames(data, n_frames, side)
    descs = [describe.describe(f, max_side=min(side, 320)) for f in frames]
    diffs = [round(float(np.abs(frames[i].astype(np.float32) - frames[i + 1].astype(np.float32)).mean() / 255), 4) for i in range(len(frames) - 1)]
    pal = [d["palette"]["colors"] for d in descs]
    drift = [round(float(metrics.palette_distance(pal[i], pal[i + 1])), 2) for i in range(len(pal) - 1)]
    labels = [d["style_guess"]["label"] for d in descs]
    out = {"source": dict(source or {}), "video": {**info, "frames_analyzed": len(frames), "kind": "measured"},
           "frames": [compact(d) for d in descs],
           "temporal": {"frame_diff": diffs, "palette_drift_delta_e": drift, "style_labels": {k: labels.count(k) for k in sorted(set(labels))},
                        "note": "los fotogramas están muy separados en el tiempo: las diferencias grandes indican cambio de escena, no movimiento fino", "kind": "measured"},
           "bytes": len(data), "stored": False, "limits": LIMITS}
    return json.loads(jsonio.dumps(out))


def analyze_video_url(client: Polite, url: str, *, n_frames: int = 6, source: dict | None = None, max_bytes: int = MAX_VIDEO_BYTES) -> dict:
    r = client.get(url, accept=("video/*", "application/octet-stream"), max_bytes=max_bytes)
    return analyze_video_bytes(r.body, n_frames=n_frames, source={**(source or {}), "url": url, "content_type": r.content_type})
