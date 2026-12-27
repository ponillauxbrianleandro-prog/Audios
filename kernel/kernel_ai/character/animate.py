"""Animaciones cortas en bucle: acción -> cuadros (con sombra en el piso y movimiento secundario de lo blando) -> WebP y GIF."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import poses, puppet as puppet_mod
from .rig import body_height

FPS = 12
CANVAS_BG = (244, 243, 239)


def _margins(puppet):
    """Lienzo con lugar para brazos arriba, saltos y pasos."""
    W, H = puppet.width, puppet.height
    body = body_height(puppet.joints)
    xs = [p[0] for p in puppet.joints.values()]
    ys = [p[1] for p in puppet.joints.values()]
    cx = (min(xs) + max(xs)) / 2
    top, bottom = min(ys), max(ys)
    half = max(cx - min(xs), max(xs) - cx, body * 0.55) + body * 0.14
    x0, x1 = cx - half, cx + half
    y0, y1 = top - body * 0.34, bottom + body * 0.14
    x0, x1 = min(x0, 0 if W < 2 * half else x0), x1
    return (int(x0), int(y0), int(x1), int(y1)), (W, H)


def fit_box(puppet, pose_list):
    """El recorte de siempre, agrandado si en alguna de las poses una pieza se sale (un brazo en alto, un salto largo)."""
    (x0, y0, x1, y1), _size = _margins(puppet)
    pad = body_height(puppet.joints) * 0.03
    boxes = []
    for part in puppet.parts:
        bb = part.image.getchannel("A").getbbox()
        if bb:
            left, right = part.origin[0] + bb[0], part.origin[0] + bb[2]
            top, bottom = part.origin[1] + bb[1], part.origin[1] + bb[3]
            boxes.append((part.name, np.array([[left, right, right, left], [top, top, bottom, bottom], [1, 1, 1, 1]], np.float64)))
    for pose_deg in pose_list:
        T = puppet_mod.transforms(puppet, poses.to_puppet_pose(puppet, pose_deg))
        for name, corners in boxes:
            p = (T.get(name, T["torso"]) @ corners)[:2]
            x0, x1 = min(x0, p[0].min() - pad), max(x1, p[0].max() + pad)
            y0, y1 = min(y0, p[1].min() - pad), max(y1, p[1].max() + pad)
    return (int(math.floor(x0)), int(math.floor(y0)), int(math.ceil(x1)), int(math.ceil(y1)))


def _shadow(size, cx, ground, width, height_off, body):
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    k = max(0.45, 1.0 - height_off / (body * 0.5))           # al saltar, la sombra se achica
    w, h = width * k, width * 0.17 * k
    d.ellipse([cx - w / 2, ground - h / 2, cx + w / 2, ground + h / 2], fill=(30, 28, 40, int(70 * k)))
    return layer.filter(ImageFilter.GaussianBlur(max(1.0, width * 0.035)))


def frame(puppet, pose_deg, *, box=None, textures=None, background=None, shadow=True, sway=0.0, scale=1.0):
    """Un cuadro de la pose `pose_deg` sobre el fondo dado (color RGB o imagen PIL ya del tamaño del recorte)."""
    if box is None:
        box, _ = _margins(puppet)
    x0, y0, x1, y1 = box
    size = (x1 - x0, y1 - y0)
    pose = poses.to_puppet_pose(puppet, pose_deg)
    im = puppet_mod.render(puppet, pose, size=size, offset=(-x0, -y0), textures=textures, soft_sway=sway)
    if isinstance(background, Image.Image):
        base = background.convert("RGBA").resize(size) if background.size != size else background.convert("RGBA")
        base = base.copy()
    else:
        base = Image.new("RGBA", size, tuple(background or CANVAS_BG) + (255,))
    if shadow:
        J = puppet.joints
        ground = max(J["ankle_L"][1], J["ankle_R"][1]) + body_height(J) * 0.045 - y0
        cx = (J["ankle_L"][0] + J["ankle_R"][0]) / 2 + pose["root"][0] - x0
        width = abs(J["ankle_R"][0] - J["ankle_L"][0]) + body_height(J) * 0.28
        base.alpha_composite(_shadow(size, cx, ground, width, max(0.0, -pose["root"][1]), body_height(J)))
    base.alpha_composite(im)
    out = base.convert("RGB")
    if scale != 1.0:
        out = out.resize((max(1, int(out.width * scale)), max(1, int(out.height * scale))), Image.LANCZOS)
    return out


def sway_series(puppet, action: str, n: int) -> list:
    """Retraso de las piezas blandas: un resorte amortiguado que sigue el movimiento de la cabeza y del cuerpo."""
    body = body_height(puppet.joints)
    anchor = []
    for i in range(n):
        pose = poses.to_puppet_pose(puppet, poses.action_pose(action, i / n))
        J = puppet_mod.joints_posed(puppet, puppet_mod.transforms(puppet, pose))
        anchor.append((J["neck"][0] + J["head_top"][0]) / 2)
    off, vel, series = 0.0, 0.0, []
    wind = 0.012 * body if action in ("correr", "caminar", "saltar") else 0.006 * body
    for loop in range(3):                                      # se repite hasta que el bucle cierra
        for i in range(n):
            drive = -(anchor[i] - anchor[i - 1]) * 2.2
            vel = vel * 0.72 - off * 0.22 + drive
            off += vel
            off = float(np.clip(off, -0.09 * body, 0.09 * body))
            if loop == 2:
                series.append(off + wind * math.sin(2 * math.pi * i / n * 2))
    return series


def render_action(puppet, action: str, *, frames: int = 24, textures=None, background=None, max_side: int = 640, check=None,
                  progress=None, blink: dict | None = None) -> list:
    """Cuadros PIL RGB del bucle. `blink`: texturas con los ojos cerrados para parpadear."""
    loop = [poses.action_pose(action, i / frames) for i in range(frames)]
    box = fit_box(puppet, loop)
    bw, bh = box[2] - box[0], box[3] - box[1]
    scale = min(1.0, max_side / max(bw, bh))
    sway = sway_series(puppet, action, frames) if any(p.soft for p in puppet.parts) else [0.0] * frames
    out = []
    bg = background
    if isinstance(bg, Image.Image):
        bg = bg.convert("RGB").resize((bw, bh), Image.LANCZOS)
    for i in range(frames):
        if check:
            check()
        tex = textures
        if blink and action in ("natural", "pensar", "triste", "cruzar", "jarra") and i % frames in (frames // 2, frames // 2 + 1):
            tex = dict(textures or {})
            tex.update(blink)
        out.append(frame(puppet, loop[i], box=box, textures=tex, background=bg, sway=sway[i], scale=scale))
        if progress:
            progress((i + 1) / frames)
    return out


def save(frames: list, folder: Path, name: str, fps: int = FPS) -> dict:
    """Guarda <name>.webp (liviano) y <name>.gif (compatible con todo)."""
    folder.mkdir(parents=True, exist_ok=True)
    ms = int(1000 / fps)
    webp = folder / f"{name}.webp"
    frames[0].save(webp, save_all=True, append_images=frames[1:], duration=ms, loop=0, quality=86, method=4)
    gif = folder / f"{name}.gif"
    pal = frames[len(frames) // 2].convert("P", palette=Image.ADAPTIVE, colors=255)
    seq = [f.quantize(palette=pal, dither=Image.FLOYDSTEINBERG) for f in frames]
    seq[0].save(gif, save_all=True, append_images=seq[1:], duration=ms, loop=0, disposal=1, optimize=False)
    return {"webp": webp.name, "gif": gif.name, "frames": len(frames), "fps": fps}


def filmstrip(frames: list, cols: int = 6) -> Image.Image:
    idx = np.linspace(0, len(frames) - 1, cols * 2).round().astype(int)
    w, h = frames[0].size
    sheet = Image.new("RGB", (w * cols, h * 2), CANVAS_BG)
    for k, i in enumerate(idx):
        sheet.paste(frames[i], ((k % cols) * w, (k // cols) * h))
    return sheet
