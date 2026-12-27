"""Carga segura de imágenes. Kernel decodifica en memoria con límites (píxeles, bytes) y nunca ejecuta nada del archivo."""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

MAX_PIXELS = 64_000_000      # límite duro contra bombas de descompresión
MAX_BYTES = 80 * 1024 * 1024


class ImageError(ValueError):
    pass


def _check_pixels(im):
    if im.width * im.height > MAX_PIXELS:
        raise ImageError(f"imagen demasiado grande ({im.width}x{im.height} px; el máximo es {MAX_PIXELS // 1_000_000} Mpx)")


def open_image(src) -> Image.Image:
    """src: ruta, bytes, archivo abierto o PIL.Image. Aplica orientación EXIF."""
    if isinstance(src, Image.Image):
        im = src
    elif isinstance(src, np.ndarray):
        a = src
        if a.dtype != np.uint8:                                  # flotantes en [0,1] -> 8 bits
            a = (np.clip(a.astype(np.float32), 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
        if a.ndim == 3 and a.shape[2] == 1:
            a = a[..., 0]
        if a.ndim not in (2, 3) or (a.ndim == 3 and a.shape[2] not in (3, 4)):
            raise ImageError(f"arreglo con forma no válida para imagen: {src.shape}")
        im = Image.fromarray(a)
    else:
        if isinstance(src, (str, Path)):
            p = Path(src)
            if p.stat().st_size > MAX_BYTES:
                raise ImageError(f"archivo demasiado grande ({p.stat().st_size} bytes)")
            data = p.read_bytes()
        elif isinstance(src, (bytes, bytearray)):
            data = bytes(src)
        else:
            data = src.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ImageError("imagen demasiado grande")
        old = Image.MAX_IMAGE_PIXELS
        Image.MAX_IMAGE_PIXELS = MAX_PIXELS
        try:
            im = Image.open(io.BytesIO(data))
            _check_pixels(im)          # Pillow solo ADVIERTE entre 1x y 2x de su límite: acá el tope es duro, antes de decodificar
            im.load()
        except (OSError, Image.DecompressionBombError, ValueError, SyntaxError) as e:
            if isinstance(e, ImageError):
                raise
            raise ImageError(f"no se pudo leer la imagen: {e}") from None
        finally:
            Image.MAX_IMAGE_PIXELS = old
    _check_pixels(im)
    try:
        im = ImageOps.exif_transpose(im)
    except Exception:
        pass
    return im


def load_rgba(src, max_side: int | None = None):
    """-> (rgb float32 HxWx3 [0,1], alpha float32 HxW [0,1], info). Si no hay alfa, alfa=1.
    Las imágenes con transparencia se devuelven SIN premultiplicar (el color de píxeles transparentes no cuenta)."""
    im = open_image(src)
    info = {"orig_size": im.size, "mode": im.mode, "format": getattr(im, "format", None)}
    if im.mode in ("P", "PA"):
        im = im.convert("RGBA")
    elif im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
    if max_side and max(im.size) > max_side:
        k = max_side / max(im.size)
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    arr = np.asarray(im, np.float32) / 255.0
    if arr.shape[-1] == 4:
        rgb, alpha = arr[..., :3], arr[..., 3]
    else:
        rgb, alpha = arr, np.ones(arr.shape[:2], np.float32)
    info["has_alpha"] = bool(alpha.min() < 0.999)
    return np.ascontiguousarray(rgb), np.ascontiguousarray(alpha), info


def load_rgb(src, max_side: int | None = None, background=(1.0, 1.0, 1.0)):
    """Como load_rgba pero compone sobre un fondo (blanco por defecto)."""
    rgb, a, info = load_rgba(src, max_side)
    bg = np.asarray(background, np.float32)
    return (rgb * a[..., None] + bg * (1 - a[..., None])).astype(np.float32), info


def save_rgb(path, rgb, alpha=None) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    a = np.clip(np.asarray(rgb, np.float32), 0, 1)
    if alpha is not None:
        a = np.concatenate([a, np.clip(np.asarray(alpha, np.float32), 0, 1)[..., None]], -1)
    Image.fromarray((a * 255 + 0.5).astype(np.uint8)).save(path)
    return path


def to_pil(rgb) -> Image.Image:
    return Image.fromarray((np.clip(np.asarray(rgb, np.float32), 0, 1) * 255 + 0.5).astype(np.uint8))


def resize(rgb, size, resample=Image.LANCZOS):
    """size=(w,h)."""
    return np.asarray(to_pil(rgb).resize(tuple(size), resample), np.float32) / 255.0


def _area_weights(n: int, m: int) -> np.ndarray:
    """Matriz (m×n): cuánto aporta cada una de las n celdas de entrada a cada una de las m de salida. Es la superficie compartida, calculada con enteros
    (la celda de salida i cubre [i·n, (i+1)·n) y la de entrada j cubre [j·m, (j+1)·m) en una unidad común), así que cada fila suma exactamente 1."""
    j = np.arange(n, dtype=np.int64)
    out = np.empty((m, n), np.float32)
    step = max(1, 4_000_000 // max(1, n))                      # por bloques de filas: la matriz intermedia no crece con la imagen
    for i0 in range(0, m, step):
        i = np.arange(i0, min(m, i0 + step), dtype=np.int64)
        lo = np.maximum(i[:, None] * n, j[None, :] * m)
        hi = np.minimum((i[:, None] + 1) * n, (j[None, :] + 1) * m)
        out[i0:i0 + len(i)] = np.clip(hi - lo, 0, None) / float(n)
    return out


def area_resize(img, size):
    """Cambia el tamaño de una imagen en coma flotante (H×W o H×W×C) promediando por SUPERFICIE: cada píxel de salida es el promedio, ponderado por el
    área que cubre, de los píxeles de entrada. Al reducir equivale a `cv2.resize(..., INTER_AREA)`, pero sin OpenCV (que no viaja en el ejecutable
    ni en Termux). No inventa colores nuevos ni deja pasar un píxel suelto: conserva la media de la imagen. size=(w,h)."""
    a = np.asarray(img, np.float32)
    if a.ndim not in (2, 3) or a.shape[0] < 1 or a.shape[1] < 1:
        raise ValueError(f"se esperaba una imagen de alto×ancho[×canales] y llegó {a.shape}")
    w, h = int(size[0]), int(size[1])
    if w < 1 or h < 1:
        raise ValueError(f"el tamaño de salida tiene que ser positivo y llegó {tuple(size)}")
    a3 = a if a.ndim == 3 else a[..., None]
    rows = np.tensordot(_area_weights(a3.shape[0], h), a3, axes=([1], [0]))        # (h, W, C)
    cols = np.tensordot(_area_weights(a3.shape[1], w), rows, axes=([1], [1]))      # (w, h, C)
    out = np.ascontiguousarray(np.transpose(cols, (1, 0, 2)), dtype=np.float32)
    return out if a.ndim == 3 else out[..., 0]


def resize_mask(mask, size):
    m = Image.fromarray((np.asarray(mask, np.float32) * 255).astype(np.uint8)).resize(tuple(size), Image.BILINEAR)
    return np.asarray(m, np.float32) / 255.0


def fit_side(rgb, side):
    """Escala para que el lado mayor sea `side` (no agranda si ya es menor)."""
    h, w = rgb.shape[:2]
    if max(h, w) <= side:
        return rgb
    k = side / max(h, w)
    return resize(rgb, (max(1, round(w * k)), max(1, round(h * k))))
