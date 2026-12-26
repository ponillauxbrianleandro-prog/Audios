"""Cuadros de un video (o de una animación) que la PERSONA eligió compartir con Kernel.

Kernel no baja videos de ningún sitio ni se hace pasar por un navegador o un teléfono para eso: el archivo llega porque lo compartiste. De él saca unos cuadros
repartidos en el tiempo, descarta los casi idénticos y los trata como una galería (cada cuadro es una imagen más del personaje: se estudia, se aprende el estilo y se
rehace desde cero igual que cualquier otra imagen).

Formatos: GIF, WebP y PNG animados (solo con Pillow: andan en el teléfono) y MP4/MOV/3GP, WebM/MKV y AVI cuando hay `ffmpeg` en la máquina. Cada formato se reconoce por
sus primeros bytes (no por el nombre) y `ffmpeg` solo ve archivos locales: se rechazan las listas de reproducción y todo protocolo que no sea `file`."""
from __future__ import annotations

import io
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageSequence

MAX_FRAMES = 24                 # cuadros que se conservan como mucho
OVERSAMPLE = 3                  # se sacan 3 veces más para poder descartar repetidos y vacíos
MAX_SIDE = 960                  # el lado mayor de cada cuadro
DUP_MAD = 1.5                   # diferencia media < 1,5 niveles (de 255) en la miniatura = «el mismo cuadro»
FFMPEG_TIMEOUT = 180


class VideoError(Exception):
    """Un video que no se puede leer, con el motivo en castellano."""


def sniff(head: bytes) -> str | None:
    """-> «animated» (GIF/WebP/PNG), «video» o None, según los primeros bytes."""
    if head[:4] in (b"GIF8",) or head[:8] == b"\x89PNG\r\n\x1a\n" or (head[:4] == b"RIFF" and head[8:12] == b"WEBP"):
        return "animated"
    if head[4:8] == b"ftyp" or head[:4] == b"\x1a\x45\xdf\xa3" or (head[:4] == b"RIFF" and head[8:12] == b"AVI "):
        return "video"
    return None


def classify_file(path) -> str | None:
    """«video» o «animation» si el archivo es un video o una animación (más de un cuadro); None si es una imagen quieta o algo que no se reconoce (esos siguen el camino de siempre)."""
    try:
        with open(path, "rb") as f:
            head = f.read(16)
        kind = sniff(head)
        if kind == "video":
            return "video"
        if kind == "animated" and Path(path).stat().st_size <= 96 * 1024 * 1024:
            with Image.open(path) as im:
                return "animation" if int(getattr(im, "n_frames", 1) or 1) > 1 else None
    except Exception:   # noqa: BLE001 — si no se puede ni abrir, sigue el camino de las imágenes, que da su propio mensaje
        return None
    return None


def ffmpeg_path() -> str | None:
    return shutil.which("ffmpeg")


def can_read(kind: str) -> bool:
    return kind == "animated" or (kind == "video" and ffmpeg_path() is not None)


def _fit(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA") if im.mode in ("P", "LA", "RGBA") else im.convert("RGB")
    s = max(im.size)
    if s > MAX_SIDE:
        k = MAX_SIDE / s
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    return im


def _spread(n_total: int, want: int) -> list:
    if n_total <= want:
        return list(range(n_total))
    return sorted({int(round(i * (n_total - 1) / (want - 1))) for i in range(want)}) if want > 1 else [0]


def _animated_frames(data: bytes, want: int) -> list:
    try:
        im = Image.open(io.BytesIO(data))
        n = int(getattr(im, "n_frames", 1) or 1)
        out = []
        for i in _spread(n, want):
            im.seek(i)
            out.append(_fit(im.copy()))
    except Exception as e:   # noqa: BLE001 — cualquier error de decodificación es «no se puede leer», con el motivo
        raise VideoError(f"no pude leer los cuadros de la animación ({type(e).__name__})") from None
    if n < 2:
        raise VideoError("es una imagen quieta, no una animación: sumala como imagen")
    return out


def _duration(path: str) -> float:
    probe = shutil.which("ffprobe")
    if probe:
        try:
            r = subprocess.run([probe, "-v", "error", "-protocol_whitelist", "file", "-show_entries", "format=duration", "-of", "json", path],
                               capture_output=True, timeout=30, check=False, stdin=subprocess.DEVNULL)
            d = float(json.loads(r.stdout or b"{}").get("format", {}).get("duration") or 0.0)
            if d > 0:
                return d
        except Exception:   # noqa: BLE001 — sin duración se prueba con una tasa fija
            pass
    return 0.0


def _video_frames(src: Path, want: int, ext: str) -> list:
    ff = ffmpeg_path()
    if not ff:
        raise VideoError("en este aparato no puedo leer videos MP4/MOV/WebM (falta ffmpeg); compartí un GIF o WebP animado, o capturas de cuadros")
    with tempfile.TemporaryDirectory(prefix="kernel_video_") as td:
        link = Path(td) / f"in{ext}"                     # nombre propio y con la extensión que dicen los bytes: ffmpeg no ve nunca el nombre que trajo el archivo
        try:
            link.symlink_to(src)
        except OSError:                                  # Windows sin permiso de enlaces: se copia
            shutil.copyfile(src, link)
        dur = _duration(str(link))
        rate = max(0.2, min(30.0, want / dur)) if dur > 0 else 1.0
        cmd = [ff, "-nostdin", "-v", "error", "-protocol_whitelist", "file", "-i", str(link), "-vf", f"fps={rate:.4f},scale='min({MAX_SIDE},iw)':-2", "-frames:v", str(want),
               "-vsync", "vfr", str(Path(td) / "f_%04d.png")]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=FFMPEG_TIMEOUT, check=False, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise VideoError("el video tardó demasiado en leerse; probá con uno más corto") from None
        files = sorted(Path(td).glob("f_*.png"))
        if not files:
            tail = r.stderr.decode("utf-8", "replace").strip().splitlines()
            raise VideoError("no pude sacar cuadros de ese video" + (f" ({tail[-1][:120]})" if tail else ""))
        return [_fit(Image.open(f).copy()) for f in files]


# ------------------------------------------------------------------------------------------ repetidos y vacíos
def signature(im: Image.Image) -> np.ndarray:
    """Miniatura gris de 32×32: lo bastante fina para distinguir dos poses de un sprite y lo bastante gruesa para no ver el ruido de la compresión."""
    return np.asarray(im.convert("L").resize((32, 32), Image.BOX), np.float32)


def distance(a: Image.Image, b: Image.Image) -> float:
    """Diferencia media por píxel (0–255) entre dos cuadros."""
    return float(np.abs(signature(a) - signature(b)).mean())


def _is_blank(im: Image.Image) -> bool:
    return float(np.asarray(im.convert("L"), np.float32).std()) < 3.0


def dedupe(images: list, min_dist: float = DUP_MAD) -> tuple:
    """-> (conservadas, descartadas {«repetido»: n, «vacío»: n}). Un cuadro se descarta si es casi idéntico a uno ya conservado o si es de un solo color (el negro de una transición)."""
    keep, sigs, drop = [], [], {"repetido": 0, "vacío": 0}
    for im in images:
        if _is_blank(im):
            drop["vacío"] += 1
            continue
        sg = signature(im)
        if any(float(np.abs(sg - k).mean()) < min_dist for k in sigs):
            drop["repetido"] += 1
            continue
        keep.append(im)
        sigs.append(sg)
    return keep, drop


def _finish(kind: str, raw: list, want: int) -> dict:
    keep, drop = dedupe(raw)
    if not keep:
        raise VideoError("todos los cuadros eran iguales o vacíos")
    if len(keep) > want:
        keep = [keep[i] for i in _spread(len(keep), want)]
    return {"kind": kind, "frames": keep, "read": len(raw), "dropped": drop}


def _ext_of(head: bytes) -> str:
    return ".mp4" if head[4:8] == b"ftyp" else (".mkv" if head[:4] == b"\x1a\x45\xdf\xa3" else ".avi")


def frames_from_file(path, want: int = 12) -> dict:
    """-> {"kind", "frames": [PIL], "read": n sacados, "dropped": {...}}. Levanta `VideoError` con el motivo si no se puede. El archivo no se carga entero en memoria."""
    path = Path(path)
    want = max(1, min(int(want), MAX_FRAMES))
    with open(path, "rb") as f:
        head = f.read(16)
    kind = sniff(head)
    if kind is None:
        raise VideoError("no reconozco ese formato: sirven GIF, WebP o PNG animados y videos MP4, MOV, WebM, MKV y AVI")
    if kind == "animated":
        if path.stat().st_size > 96 * 1024 * 1024:
            raise VideoError("esa animación pesa demasiado; probá con un video MP4 o con una más corta")
        return _finish(kind, _animated_frames(path.read_bytes(), want * OVERSAMPLE), want)
    return _finish(kind, _video_frames(path, want * OVERSAMPLE, _ext_of(head)), want)


def frames(data: bytes, want: int = 12) -> dict:
    """Igual que `frames_from_file`, para bytes que ya están en memoria."""
    with tempfile.TemporaryDirectory(prefix="kernel_video_in_") as td:
        p = Path(td) / "entrada.bin"
        p.write_bytes(data)
        return frames_from_file(p, want)


def png_bytes(im: Image.Image) -> bytes:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()
