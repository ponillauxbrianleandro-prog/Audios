"""Godot: ejecución headless, captura por Movie Maker, video, pruebas GdUnit4 y exportación."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
import time
from pathlib import Path

from . import env


def version() -> str:
    return env.run([env.GODOT, "--version"], timeout=60).stdout.strip()


def _project(project) -> Path:
    p = Path(project).resolve()
    if not (p / "project.godot").exists():
        raise FileNotFoundError(f"no hay project.godot en {p}")
    return p


def _size(size) -> tuple[int, int] | None:
    if not size:
        return None
    if isinstance(size, str):
        w, h = size.lower().split("x")
        return int(w), int(h)
    return int(size[0]), int(size[1])


class _Override:
    """override.cfg temporal junto a project.godot: fija resolución sin tocar el proyecto."""

    def __init__(self, project: Path, size=None, extra: str = ""):
        self.path = project / "override.cfg"
        self.size = _size(size)
        self.extra = extra
        self.backup = None

    def __enter__(self):
        if not self.size and not self.extra:
            return self
        if self.path.exists():
            self.backup = self.path.read_text()
        lines = []
        if self.size:
            w, h = self.size
            lines += ["[display]", f"window/size/viewport_width={w}", f"window/size/viewport_height={h}",
                      f"window/size/window_width_override={w}", f"window/size/window_height_override={h}", ""]
        self.path.write_text("\n".join(lines) + self.extra)
        return self

    def __exit__(self, *a):
        if not self.size and not self.extra:
            return
        if self.backup is not None:
            self.path.write_text(self.backup)
        elif self.path.exists():
            self.path.unlink()


def import_project(project, timeout: int = 600) -> tuple[bool, str]:
    p = _project(project)
    r = env.run([env.GODOT, "--headless", "--path", p, "--import"], timeout=timeout)
    return r.returncode == 0, env.clean(r.stdout + r.stderr)


def check_script(project, script: str) -> tuple[bool, str]:
    """Valida un GDScript con el propio Godot del proyecto (--check-only)."""
    p = _project(project)
    r = env.run([env.GODOT, "--headless", "--path", p, "--check-only", "--script", script], timeout=120)
    out = env.clean(r.stdout + r.stderr)
    bad = r.returncode != 0 or "SCRIPT ERROR" in out or "Parse Error" in out
    return (not bad), out


def project_hash(project) -> str:
    p = _project(project)
    h = hashlib.sha256()
    for f in sorted(p.rglob("*")):
        if f.is_file() and f.suffix in {".gd", ".tscn", ".tres", ".godot", ".cfg", ".gdshader", ".json"} \
                and ".godot/" not in str(f.relative_to(p)) + "/" and f.name != "override.cfg":
            h.update(str(f.relative_to(p)).encode())
            h.update(f.read_bytes())
    return h.hexdigest()[:16]


def capture_frames(project, out_dir, *, frames: int = 30, fps: int = 30, scene: str | None = None,
                   size=None, driver: str = "opengl3", user_args=(), timeout: int = 900) -> dict:
    """Graba `frames` PNG con Movie Maker a paso fijo (determinista). Devuelve info de la toma."""
    p = _project(project)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in list(out_dir.glob("frame*.png")) + list(out_dir.glob("frame.wav")):
        old.unlink()
    method = {"opengl3": "gl_compatibility", "vulkan": "forward_plus", "mobile": "mobile"}.get(driver, "gl_compatibility")
    drv = "vulkan" if driver in ("vulkan", "mobile") else driver
    cmd = [env.GODOT, "--rendering-method", method, "--rendering-driver", drv, "--path", p, "--write-movie", out_dir / "frame.png",
           "--fixed-fps", str(fps), "--quit-after", str(frames)]
    if scene:
        cmd.append(scene)
    if user_args:
        cmd += ["--", *user_args]
    wh = _size(size) or (1280, 720)
    t0 = time.time()
    lvp = Path("/usr/share/vulkan/icd.d/lvp_icd.json")  # Vulkan por software (lavapipe) cuando no hay GPU
    xenv = env.tool_env({"VK_ICD_FILENAMES": str(lvp)}) if (drv == "vulkan" and lvp.exists()) else None
    with _Override(p, size):
        r = env.run(env.with_xvfb(cmd, f"{max(wh[0], 1280)}x{max(wh[1], 720)}"), timeout=timeout, env=xenv)
    pngs = sorted(out_dir.glob("frame*.png"))
    log = env.clean(r.stdout + r.stderr)
    return {"ok": len(pngs) >= frames, "frames": len(pngs), "dir": str(out_dir), "fps": fps,
            "size": list(wh) if size else None, "seconds": round(time.time() - t0, 2),
            "driver": driver, "log": log[-1500:]}


def shot(project, out_png, *, frames: int = 8, **kw) -> dict:
    """Captura de pantalla de una escena tras `frames` fotogramas (deja que física/animación se asienten)."""
    with tempfile.TemporaryDirectory() as td:
        info = capture_frames(project, td, frames=frames, **kw)
        pngs = sorted(Path(td).glob("frame*.png"))
        if pngs:
            Path(out_png).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(pngs[-1], out_png)
            info["out"] = str(out_png)
        info["dir"] = None
    return info


def movie(project, out_mp4, *, seconds: float = 2.0, fps: int = 30, scene: str | None = None, size=None,
          driver: str = "opengl3", user_args=(), crf: int = 20, keep_frames: str | None = None) -> dict:
    """Toma repetible: PNG sin pérdida -> MP4 (H.264) con audio de Godot si existe + JSON de metadatos."""
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    frames = int(round(seconds * fps))
    work = Path(keep_frames) if keep_frames else Path(tempfile.mkdtemp(prefix="kcap_"))
    info = capture_frames(project, work, frames=frames, fps=fps, scene=scene, size=size, driver=driver, user_args=user_args)
    if not info["ok"]:
        return info
    cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", str(work / "frame%08d.png")]
    wav = work / "frame.wav"
    has_audio = wav.exists() and wav.stat().st_size > 1000
    if has_audio:
        cmd += ["-i", str(wav)]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf)]
    if has_audio:
        cmd += ["-c:a", "aac", "-b:a", "160k", "-shortest"]
    cmd.append(str(out_mp4))
    r = env.run(cmd, timeout=900)
    meta = {"video": out_mp4.name, "godot": version(), "project": str(_project(project)), "project_hash": project_hash(project),
            "scene": scene, "fps": fps, "frames": frames, "seconds": seconds, "size": info["size"], "driver": driver,
            "user_args": list(user_args), "audio_track": has_audio, "render_seconds": info["seconds"],
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    out_mp4.with_suffix(".capture.json").write_text(json.dumps(meta, indent=2) + "\n")
    if not keep_frames:
        shutil.rmtree(work, ignore_errors=True)
    info.update(ok=(r.returncode == 0 and out_mp4.exists()), out=str(out_mp4), meta=meta, ffmpeg=r.stderr[-300:])
    return info


def ensure_gdunit(project) -> Path:
    """Copia el addon GdUnit4 vendorizado al proyecto si falta (copia real: Godot no escanea bien los symlinks)."""
    p = _project(project)
    dst = p / "addons" / "gdUnit4"
    if not dst.exists():
        shutil.copytree(env.ENGINE / "vendor" / "gdUnit4" / "addons" / "gdUnit4", dst)
    return dst


def run_tests(project, tests: str = "res://test", *, render: bool = False, timeout: int = 900) -> dict:
    """GdUnit4 por línea de comandos. Con render=True usa pantalla virtual + OpenGL (tests que leen píxeles)."""
    p = _project(project)
    fresh = not (p / "addons" / "gdUnit4").exists()
    ensure_gdunit(p)
    if fresh or not (p / ".godot" / "global_script_class_cache.cfg").exists():
        import_project(p)  # genera la caché de clases globales que GdUnitCmdTool necesita
    base = [env.GODOT] + ([] if render else ["--headless"])
    if render:
        base += ["--rendering-driver", "opengl3"]
    cmd = base + ["--path", p, "-s", "-d", "--remote-debug", "tcp://127.0.0.1:0",
                  "res://addons/gdUnit4/bin/GdUnitCmdTool.gd", "-a", tests, "-c"]
    t0 = time.time()
    r = env.run(env.with_xvfb(cmd) if render else cmd, timeout=timeout)
    out = env.clean(r.stdout + r.stderr)
    reports = sorted((p / "reports").glob("report_*/results.xml"), key=lambda x: x.stat().st_mtime) if (p / "reports").exists() else []
    stats = {"tests": None, "failures": None, "errors": None}
    if reports:
        head = reports[-1].read_text(errors="ignore")[:2000]
        for k in stats:
            m = re.search(rf'{k}="(\d+)"', head)
            stats[k] = int(m.group(1)) if m else None
    return {"ok": r.returncode == 0, "exit": r.returncode, "seconds": round(time.time() - t0, 2),
            "junit": str(reports[-1]) if reports else None, **stats, "log": out[-2500:]}


def export(project, preset: str, out_path, *, debug: bool = False, timeout: int = 1800) -> dict:
    p = _project(project)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    r = env.run([env.GODOT, "--headless", "--path", p, "--export-debug" if debug else "--export-release", preset, out_path], timeout=timeout)
    return {"ok": r.returncode == 0 and Path(out_path).exists(), "out": str(out_path),
            "size": Path(out_path).stat().st_size if Path(out_path).exists() else 0, "log": env.clean(r.stdout + r.stderr)[-1500:]}
