"""PERFORMANCE_ENGINE: mide fotogramas reales de un proyecto Godot (tiempo por cuadro, draw calls, primitivas, memoria) por perfil de calidad.

Las cifras salen de ESTA máquina: render por software (Mesa llvmpipe, sin GPU). Sirven para comparar perfiles, detectar regresiones y
atrapar presupuestos excedidos; NO son requisitos de hardware ni predicen los FPS en una GPU real.
"""
from __future__ import annotations

import json
import statistics
import tempfile
import time
from pathlib import Path

from . import env, godot

PROFILES = ("LOW", "MEDIUM", "HIGH", "CINEMATIC")
MONITOR = env.ENGINE / "project-templates" / "_shared" / "perf_monitor.gd"

# Presupuestos de diseño orientativos por plataforma objetivo (convenciones de la industria, NO medidos en hardware real).
BUDGETS = {
    "mobile": {"draw_calls": 150, "primitives": 150_000, "rss_peak_mb": 700, "build_mb": 150},
    "desktop": {"draw_calls": 1500, "primitives": 3_000_000, "rss_peak_mb": 3000, "build_mb": 1500},
    "web": {"draw_calls": 400, "primitives": 500_000, "rss_peak_mb": 1000, "build_mb": 60},
}


def profile(project, *, quality: str = "HIGH", frames: int = 120, warmup: int = 20, size: str = "1280x720", scene: str | None = None,
            user_args=(), driver: str = "opengl3", timeout: int = 900) -> dict:
    """Ejecuta el proyecto con el monitor inyectado (override.cfg temporal) y devuelve el informe de rendimiento."""
    p = godot._project(project)
    if quality not in PROFILES:
        raise ValueError(f"perfil desconocido: {quality} (válidos: {PROFILES})")
    rep = Path(tempfile.mkdtemp(prefix="kperf_")) / "perf.json"
    method = {"opengl3": "gl_compatibility", "vulkan": "forward_plus", "mobile": "mobile"}.get(driver, "gl_compatibility")
    drv = "vulkan" if driver in ("vulkan", "mobile") else driver
    cmd = [env.GODOT, "--rendering-method", method, "--rendering-driver", drv, "--path", p, "--disable-vsync",
           "--quit-after", str(warmup + frames * 8 + 600)]
    if scene:
        cmd.append(scene)
    cmd += ["--", f"--perf-report={rep}", f"--quality={quality}", f"--perf-frames={frames}", f"--perf-warmup={warmup}", *user_args]
    lvp = Path("/usr/share/vulkan/icd.d/lvp_icd.json")
    xenv = env.tool_env({"VK_ICD_FILENAMES": str(lvp)}) if (drv == "vulkan" and lvp.exists()) else None
    wh = godot._size(size) or (1280, 720)
    t0 = time.time()
    with godot._Override(p, size, f'[autoload]\nPerfMonitor="*{MONITOR}"\n'):
        r = env.run(env.with_xvfb(cmd, f"{wh[0]}x{wh[1]}"), timeout=timeout, env=xenv)
    out = json.loads(rep.read_text()) if rep.exists() else {"ok": False}
    out["wall_seconds"] = round(time.time() - t0, 2)
    if not out.get("ok"):
        out["log"] = env.clean(r.stdout + r.stderr)[-1200:]
    return out


def compare_profiles(project, profiles=PROFILES, **kw) -> dict:
    return {q: profile(project, quality=q, **kw) for q in profiles}


def build_size_mb(path) -> float:
    path = Path(path)
    if path.is_file():
        return round(path.stat().st_size / 1048576, 2)
    return round(sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) / 1048576, 2)


def budget_check(report: dict, budget: str | dict, *, build_path=None) -> dict:
    """Compara un informe con un presupuesto (nombre de BUDGETS o dict). Devuelve cada comprobación con valor y límite."""
    b = BUDGETS[budget] if isinstance(budget, str) else budget
    vals = {"draw_calls": report.get("draw_calls"), "primitives": report.get("primitives"), "rss_peak_mb": report.get("rss_peak_mb")}
    if build_path is not None:
        vals["build_mb"] = build_size_mb(build_path)
    checks = {k: {"value": v, "limit": b[k], "ok": v is not None and v <= b[k]} for k, v in vals.items() if k in b}
    return {"ok": all(c["ok"] for c in checks.values()), "checks": checks,
            "note": "Presupuestos de diseño orientativos; las cifras vienen de render por software en esta máquina."}


def median_runs(project, runs: int = 3, **kw) -> dict:
    """Repite la medición y devuelve la corrida con el tiempo medio por cuadro mediano (robusto al ruido de la máquina)."""
    reps = [profile(project, **kw) for _ in range(runs)]
    reps = [r for r in reps if r.get("ok")]
    if not reps:
        return {"ok": False}
    avgs = [r["frame_ms"]["avg"] for r in reps]
    best = sorted(reps, key=lambda r: r["frame_ms"]["avg"])[len(reps) // 2]
    best["runs"] = runs
    best["avg_ms_spread"] = [round(min(avgs), 2), round(statistics.median(avgs), 2), round(max(avgs), 2)]
    return best


def markdown_report(rows: dict, title: str = "Informe de rendimiento") -> str:
    """Tabla Markdown (perfil -> métricas) con el aviso de línea base por software."""
    L = [f"# {title}", "",
         "> Medido con render por software (Mesa llvmpipe, sin GPU) en la máquina de desarrollo: sirve para **comparar perfiles y detectar regresiones**, "
         "no como requisito de hardware ni como predicción de FPS en una GPU real.", "",
         "| Perfil | ms/cuadro (media) | p95 | p99 | FPS | draw calls | primitivas | RSS pico MB | Mem. de vídeo MB |", "|---|---|---|---|---|---|---|---|---|"]
    for q, r in rows.items():
        f = r["frame_ms"]
        L.append(f"| {q} | {f['avg']:.1f} | {f['p95']:.1f} | {f['p99']:.1f} | {r['fps_avg']:.1f} | {r['draw_calls']:.0f} | {r['primitives']:.0f} | "
                 f"{r['rss_peak_mb']:.0f} | {r['video_mem_mb']:.0f} |")
    any_r = next(iter(rows.values()))
    L += ["", f"Renderizador: `{any_r['renderer']}` / `{any_r['driver']}` — dispositivo: {any_r['device']} — viewport {any_r['viewport'][0]:.0f}×{any_r['viewport'][1]:.0f} — {any_r['godot']}", ""]
    return "\n".join(L)
