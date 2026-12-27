"""Render realista del personaje con Blender (Cycles), para la PC. Kernel no trae Blender: usa el que esté instalado (o el de KERNEL_BLENDER).

El guion de la escena (`blender_scene.bpy`) corre dentro de Blender y no importa nada de Kernel. Acá se lo lanza, se sigue su avance, se puede cancelar y sus
imágenes (transparentes, con la sombra del piso) se componen sobre un fondo de estudio. Con esto se arma la sección «blender» de un entrenamiento."""
from __future__ import annotations

import json
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image

from ..character import animate, gltf

SCRIPT = Path(__file__).with_name("blender_scene.bpy")
ENGINE_PREFIX = Path(os.environ.get("KERNEL_ENGINE_PREFIX", "/opt/kernel-engine"))
QUALITY = {
    "rapida": {"height": 640, "samples": 16, "turn_frames": 12, "turn_height": 420, "turn_samples": 8},
    "normal": {"height": 1200, "samples": 40, "turn_frames": 20, "turn_height": 560, "turn_samples": 12},
    "alta": {"height": 1800, "samples": 128, "turn_frames": 36, "turn_height": 800, "turn_samples": 32},
}
MISSING = "no encontré Blender en esta computadora: instalalo desde blender.org (es gratis) o poné su ruta en la variable KERNEL_BLENDER"


class BlenderError(Exception):
    """No se pudo renderizar (el mensaje es para la persona)."""


def _version_key(p: Path) -> list[int]:
    return [int(x) for x in re.findall(r"\d+", p.parent.name)]


def find() -> str | None:
    """Ruta de Blender o None: KERNEL_BLENDER, BLENDER, el PATH y las ubicaciones habituales de cada sistema."""
    for var in ("KERNEL_BLENDER", "BLENDER"):
        p = os.environ.get(var)
        if p and Path(p).is_file() and os.access(p, os.X_OK):
            return p
    w = shutil.which("blender")
    if w:
        return w
    candidates = [ENGINE_PREFIX / "blender" / "current" / "blender", Path("/Applications/Blender.app/Contents/MacOS/Blender")]
    for var in ("ProgramW6432", "ProgramFiles"):
        base = os.environ.get(var)
        if base:
            candidates += sorted(Path(base).glob("Blender Foundation/Blender */blender.exe"), key=_version_key, reverse=True)
    for c in candidates:
        if c.is_file() and os.access(c, os.X_OK):
            return str(c)
    return None


def execute(exe: str, params: dict, *, progress=None, check=None, timeout: float = 3 * 3600) -> None:
    """Corre el guion dentro de Blender. `check()` puede cancelar (lanzando); Blender se corta y no queda corriendo."""
    Path(params["out"]).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kernel-blender-") as tmp:
        script, pfile = Path(tmp) / "escena.py", Path(tmp) / "parametros.json"
        script.write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")
        pfile.write_text(json.dumps(params), encoding="utf-8")
        proc = subprocess.Popen([exe, "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(script), "--", str(pfile)],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        lines: queue.Queue = queue.Queue()

        def read():
            for line in proc.stdout:
                lines.put(line)

        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        tail: list[str] = []
        end = time.monotonic() + timeout
        try:
            while True:
                if check:
                    check()
                if time.monotonic() > end:
                    raise BlenderError("Blender tardó demasiado y se cortó")
                try:
                    line = lines.get(timeout=0.3).rstrip()
                except queue.Empty:
                    if proc.poll() is not None and not reader.is_alive():
                        break
                    continue
                tail = (tail + [line])[-60:]
                if line.startswith("KERNEL_PROGRESS ") and progress:
                    _, frac, message = line.split(" ", 2)
                    progress(float(frac), message)
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait(30)
            proc.stdout.close()
    if proc.returncode != 0:
        errors = [x for x in tail if "Error" in x or "error" in x] or tail[-6:]
        raise BlenderError("Blender no pudo renderizar: " + " | ".join(errors[-4:])[:600])


def _backdrop_color(run_dir: Path) -> np.ndarray:
    """El color del fondo de tu imagen (su borde) mezclado con gris de estudio: parecido al original pero sin quemarse."""
    base = np.array([0.72, 0.74, 0.79], np.float32)
    f = run_dir / "original.png"
    if f.exists():
        with Image.open(f) as im:
            a = np.asarray(im.convert("RGB"), np.float32) / 255.0
        edge = np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3), a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)])
        base = 0.45 * np.median(edge, axis=0).astype(np.float32) + 0.55 * base
    return base


def compose(shot: Path, color: np.ndarray) -> Image.Image:
    """Pone un render transparente sobre una pared de estudio con un degradé suave."""
    with Image.open(shot) as im:
        a = np.asarray(im.convert("RGBA"), np.float32) / 255.0
    h, w = a.shape[:2]
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    xx = np.linspace(-1, 1, w, dtype=np.float32)[None, :, None]
    wall = np.clip(color * (1.08 - 0.22 * yy) * (1 - 0.1 * xx ** 2), 0, 0.93)
    out = a[..., :3] * a[..., 3:] + wall * (1 - a[..., 3:])
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))


def model_section(run: dict) -> dict | None:
    """La sección con el modelo 3D (GLB) del personaje. La de la pose también tiene un campo «model», pero es una imagen."""
    return next((s for s in run.get("sections", []) if s.get("key") == "model" and str(s.get("model", "")).endswith(".glb")), None)


def render_section(run_dir: Path, run: dict, *, quality: str = "normal", action: str | None = None, progress=None, check=None, exe: str | None = None) -> dict:
    """Renderiza el modelo de un entrenamiento. Las imágenes quedan en `run_dir/blender/`; devuelve la sección «blender» del resultado."""
    if quality not in QUALITY:
        raise BlenderError("la calidad es rapida, normal o alta")
    exe = exe or find()
    if not exe:
        raise BlenderError(MISSING)
    model = model_section(run)
    if not model:
        raise BlenderError("este entrenamiento no tiene un modelo 3D: entrenalo como 3D o 3D + 2D")
    pose = next((s for s in run["sections"] if s["key"] == "pose"), {})
    if action not in gltf.ACTIONS:
        action = pose.get("pose") if pose.get("pose") in gltf.ACTIONS else "saludar"
    started = time.time()
    out, raw = run_dir / "blender", run_dir / "blender-crudo"
    shutil.rmtree(raw, ignore_errors=True)
    params = dict(QUALITY[quality], glb=str(run_dir / model["model"]), out=str(raw), action=action, fraction=0.45)
    try:
        execute(exe, params, progress=(lambda f, m: progress(0.93 * f, m)) if progress else None, check=check)
        info = json.loads((raw / "blender.json").read_text(encoding="utf-8"))
        color = _backdrop_color(run_dir)
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir()
        names = {}
        for name in ("paso_arcilla", "paso_textura", "paso_luces", "frente", "tres_cuartos", "espalda", "pose"):
            if (raw / f"{name}.png").exists():
                compose(raw / f"{name}.png", color).save(out / f"{name}.png")
                names[name] = f"blender/{name}.png"
        frames = [compose(p, color) for p in sorted(raw.glob("vuelta_*.png"))]
        turn = animate.save(frames, out, "vuelta", fps=max(8, len(frames) // 2)) if frames else {}    # una vuelta ≈ 2 s
    finally:
        shutil.rmtree(raw, ignore_errors=True)
    if progress:
        progress(1.0, "listo")

    def step(title, detail, key):
        return {"title": title, "detail": detail, "image": names[key], "strokes": 0}

    steps = [step("Forma del modelo", "La malla sola, sin pintura: así se ve el volumen que armó Kernel desde tu silueta.", "paso_arcilla"),
             step("Tu personaje pintado sobre el modelo", "Las texturas, sin luces todavía.", "paso_textura"),
             step("Luces de estudio", "Luz principal, relleno y contraluz, sombra en el piso y relieve fino a partir del dibujo.", "paso_luces"),
             step("Render final", f"{params['samples']} muestras por punto con Cycles en {info.get('device', 'CPU')}.", "frente")]
    extra = [{"title": title, "image": names[key]} for key, title in (("tres_cuartos", "Tres cuartos"), ("pose", f"En movimiento ({action})"), ("espalda", "De espalda"))
             if key in names]
    section = {"key": "blender", "title": "Render realista con Blender", "image": names["frente"], "extra": extra, "steps": steps,
               "device": info.get("device"), "quality": quality, "seconds": round(time.time() - started, 1),
               "notes": ["Es un render de estudio del modelo 3D: la iluminación es nueva, así que no es píxel por píxel igual a tu imagen."]}
    if turn:
        section["turntable"], section["gif"] = f"blender/{turn['webp']}", f"blender/{turn['gif']}"
    return section
