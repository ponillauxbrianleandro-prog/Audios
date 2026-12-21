"""Comprobaciones del núcleo: Godot (render, Movie Maker), GdUnit4 y godot-mcp."""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from . import env, godot, imaging
from .registry import SMOKE, check, ev, ffprobe_frames, tmp_copy


@check("godot", "versión 4.8 estable")
def _godot_version():
    v = godot.version()
    return v.startswith("4.8.stable"), v, []


@check("godot", "render por software: captura con luz y color")
def _godot_render():
    out = ev("godot") / "smoke_shot.png"
    godot.shot(SMOKE, out, size="640x360")
    st = imaging.stats(out) if out.exists() else {"unique_colors": 0}
    # el cubo es naranja (R alto, B bajo): debe ocupar una fracción visible y haber iluminación (varios tonos)
    cube = imaging.color_fraction(out, lambda r, g, b: (r > 150) & (b < 110) & (r > g + 40)) if out.exists() else 0.0
    ok = out.exists() and st["unique_colors"] >= 5 and cube > 0.004
    return ok, f"{st} | fracción de píxeles del cubo={cube:.4f}", [out]


@check("godot", "Movie Maker: 1 s a 30 fps, 30 fotogramas, con movimiento", quick=False)
def _godot_movie():
    ev = ev("godot")
    mp4 = ev / "smoke_movie.mp4"
    frames_dir = Path(tempfile.mkdtemp(prefix="kmov_"))
    info = godot.movie(SMOKE, mp4, seconds=1.0, fps=30, size="640x360", keep_frames=str(frames_dir))
    n = ffprobe_frames(mp4) if mp4.exists() else 0
    pngs = sorted(frames_dir.glob("frame*.png"))
    moved = imaging.changed_fraction(pngs[0], pngs[-1]) if len(pngs) > 1 else 0.0
    sheet = imaging.contact_sheet([pngs[0], pngs[len(pngs) // 2], pngs[-1]], ev / "smoke_movie_sheet.jpg", labels=["frame 0", "frame 15", "frame 29"])
    shutil.rmtree(frames_dir, ignore_errors=True)
    meta = mp4.with_suffix(".capture.json")
    ok = info.get("ok", False) and n == 30 and moved > 0.001 and meta.exists()
    return ok, f"mp4 fotogramas={n}, píxeles que cambian entre primer y último={moved:.4f}", [sheet, meta]


@check("gdunit4", "suite con render 3/3 + control negativo (un fallo provocado se detecta)")
def _gdunit():
    ev = ev("gdunit4")
    p = tmp_copy(SMOKE)
    r = godot.run_tests(p, "res://test", render=True)
    good = r["ok"] and r["tests"] == 3 and r["failures"] == 0 and r["errors"] == 0
    if r.get("junit"):
        shutil.copy(r["junit"], ev / "results_ok.xml")
    # Control negativo: un test que DEBE fallar tiene que producir fallo y salida distinta de 0
    q = tmp_copy(SMOKE)
    (q / "test" / "test_must_fail.gd").write_text("extends GdUnitTestSuite\nfunc test_must_fail() -> void:\n\tassert_int(1).is_equal(2)\n")
    n = godot.run_tests(q, "res://test", render=False)
    detected = (not n["ok"]) and (n["failures"] or 0) >= 1
    if n.get("junit"):
        shutil.copy(n["junit"], ev / "results_negative_control.xml")
    return good and detected, f"suite ok={good} ({r['tests']} tests); control negativo detectado={detected} (failures={n['failures']})", \
        [ev / "results_ok.xml", ev / "results_negative_control.xml"]


@check("godot-mcp-fulviuus", "MCP real: 11 pasos contra Godot 4.8 (info, validar, build, run, árbol, eval, captura, stop)", quick=False)
def _mcp():
    sys.path.insert(0, str(env.ENGINE / "tests"))
    import mcp_godot_check
    ev = ev("godot-mcp-fulviuus")
    mcp_dir = env.HOME / "mcp" / "godot-mcp"
    r = mcp_godot_check.run(str(SMOKE), str(mcp_dir), str(env.GODOT), str(ev))
    failed = [s["step"] for s in r["steps"] if not s["ok"]]
    return r["ok"], f"{len(r['steps'])} pasos; fallidos={failed}", [Path(e) for e in r["evidence"]]
